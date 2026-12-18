"""Independent raw-output/config/source checks for the deployed runtime patch."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"scripts")]
from benchmark_phase_a_safe_runtime import read,sha,save
from compare_phase_a_performance_outputs import projection,differences


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--evidence",type=Path,required=True);parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--tests",type=Path,required=True);parser.add_argument("--smoke-audit",type=Path,required=True)
    parser.add_argument("--activation",type=Path,required=True)
    args=parser.parse_args();evidence=args.evidence.resolve();report=args.report.resolve()
    from ocr_runtime.fingerprint import extraction_fingerprint,source_fingerprint,code_fingerprints
    import yaml
    import psutil
    plan=read(evidence/"pages_001/plan.json")
    assert sha(plan["parent_plan"])==plan["parent_plan_sha256"]
    parent_plan=read(plan["parent_plan"])
    fingerprint=extraction_fingerprint();assert fingerprint==plan["source_fingerprint"]
    options=dict(causal_mask_cache=False,gpu_token_selection=True)
    assert plan["options"]==options
    baseline_manifest=read(evidence/"baseline_source_manifest.json")
    assert sha(evidence/"baseline_source.zip")==baseline_manifest["zip_sha256"]
    with zipfile.ZipFile(evidence/"baseline_source.zip")as archive:
        original=yaml.safe_load(archive.read("config/profiles.yaml"))
    expected=copy.deepcopy(original);expected["profiles"]["unified_gpu_full_ocr"]["vietocr_inference"]=options
    current=yaml.safe_load((ROOT/"config/profiles.yaml").read_text(encoding="utf-8"))
    assert current==expected,"Unexpected profile change"
    frozen_baseline=ROOT/"benchmark/baselines/rq3-20261202.yaml"
    assert sha(frozen_baseline)=="6a925c3109284e2abe11e3b190982ed43d73fb76142ddae9adff180326b422ef"
    with zipfile.ZipFile(evidence/"baseline_source.zip")as archive:
        assert frozen_baseline.read_bytes()==archive.read("config/profiles.yaml")
    changed=[name for name,digest in baseline_manifest["files"].items()if sha(ROOT/name)!=digest]
    wanted={"config/profiles.yaml","src/ocr_runtime/torch_placement.py","src/ocr_recognition/vietnamese_seq2seq_engine.py","src/ocr_workers/page_engines.py"}
    assert set(changed)==wanted,changed
    new_sources={p.relative_to(ROOT).as_posix()for p in ROOT.glob("src/**/*.py")}-set(baseline_manifest["files"])
    assert new_sources=={"src/ocr_recognition/vietocr_runtime.py"},new_sources
    selection=read(evidence/"supplementary_selection.json")
    roots=[evidence/"pages_001",evidence/selection["selected_directory"]]
    comparisons=0;row_count=0;observations=[];documents=set();targets=set();snapshot_checks=0
    for batch in roots:
        control=read(batch/"controller.json")
        assert control["state"]=="COMPLETED" and control["temporary_awake_request"]=="RELEASED"
        for worker in control["workers"]:
            assert worker["exit_code"]==0
            directory=Path(worker["output"]);manifest=read(directory/"manifest.json")
            assert manifest["source_fingerprint"]==manifest["final_source_fingerprint"]==fingerprint
            assert manifest["quality_gate"]=="EXACT_PARITY"
            assert manifest["resource_continuity"]["uninterrupted_at_30_second_threshold"]
            assert sha(directory/"source_snapshot.zip")==manifest["source_snapshot_sha256"]
            with zipfile.ZipFile(directory/"source_snapshot.zip")as archive:
                for name in archive.namelist():
                    if name.endswith(".py"):
                        assert hashlib.sha256(archive.read(name)).hexdigest()==sha(ROOT/name),name
                        snapshot_checks+=1
            for name,digest in manifest["files"].items():assert sha(name)==digest,name
            rows=read(directory/"benchmarks.json")
            for row in rows:
                assert row["errors"]==0 and sha(row["output"])==row["output_sha256"]
                if row["excluded"]:continue
                row_count+=1;documents.add(row["document"]);targets.add((row["document"],row["page"]))
                if batch==roots[0]:observations.append(row)
                if row["case"]=="candidate"and row["recognized_lines"]:
                    assert row["runtime"]["supported"] and row["runtime"]["gpu_token_steps"]>0
                    assert row["runtime"]["causal_mask_cache"]is False
            for item in read(directory/"comparisons.json"):
                pair={row["case"]:row for row in rows if not row["excluded"]and row["page"]==item["page"]and row["repetition"]==item["repetition"]}
                assert len(pair)==2
                left,right=read(pair["baseline"]["output"]),read(pair["candidate"]["output"])
                assert not list(differences(projection(left),projection(right)))
                assert pair["baseline"]["placement"]["forward_calls"]==pair["candidate"]["placement"]["forward_calls"]
                comparisons+=1
    assert row_count==68 and comparisons==34 and len(targets)==32 and len(documents)==10
    summary=read(report/"summary.json")
    identity=read(report/"analysis_identity.json")
    assert identity["script_sha256"]==sha(ROOT/"scripts/report_phase_a_safe_runtime.py")
    assert identity["plan_sha256"]==sha(evidence/"pages_001/plan.json")
    assert identity["source_fingerprint"]==fingerprint and summary["options"]==options
    for case in ("baseline","candidate"):
        values=[r["seconds"]for r in observations if r["case"]==case and r["repetition"]==0]
        assert len(values)==30
        assert abs(summary["aggregate"][case]["mean"]-statistics.mean(values))<1e-10
    assert summary["reduction"]>0
    # A real counterexample ensures the projection does not just compare empty page.raw_text.
    old=read(ROOT/"docs/performance/phase_a_crosspdf_20261211/strict_paired_regression.json")["comparisons"]
    negative=next(item for item in old if item["document"].startswith("SMC_")and item["page"]==45 and item["repetition"]==0)
    assert list(differences(projection(read(negative["baseline"])),projection(read(negative["candidate"]))))
    assert negative["numeric_literal_sequence_equal"]is False
    tests=read(args.tests/"run.json");assert tests["status"]=="FINISHED"and tests["exit_code"]==0
    assert {"tests/unit","tests/scientific","tests/legacy_compat"}<=set(tests["command"])
    junit=ET.parse(args.tests/"evidence/junit.xml").getroot()
    assert not junit.findall(".//failure")and not junit.findall(".//error")
    smoke=read(args.smoke_audit)
    smoke_backend=smoke["batch_identity"]["config"]["backend"]
    assert smoke_backend["source_fingerprint"]==fingerprint
    assert smoke_backend["code_fingerprints"]==code_fingerprints()
    assert smoke_backend["config"]["vietocr_inference"]==options
    assert smoke_backend["config"]["batch_size"]==4
    original_request=read(parent_plan["documents"][0]["request"])
    for key in ("model_hashes","lock_hashes"):
        assert smoke_backend[key]==original_request[key]
        assert smoke_backend[key]
        for name,digest in smoke_backend[key].items():assert sha(name)==digest,name
    assert smoke["documents"]
    for document in smoke["documents"]:
        assert document["source_fingerprint"]==source_fingerprint()
        assert document["completion_valid"]and document["full_coverage"]and document["gpu_source_gate"]=="PASS"
        assert document["validation"]["errors"]==0 and not document.get("audit_error")
    activation=read(args.activation/"activation.json")
    assert activation["status"]=="VERIFIED_ACTUAL_INFERENCE"and activation["source_fingerprint"]==fingerprint
    assert activation["runtime"]["gpu_token_steps"]>0 and activation["config_options"]==options
    assert sha(args.activation/"page-0001.json")==activation["output_sha256"]
    for folder,receipt in [("phase_a_20261211",ROOT/"scratch/phase_a_perf_20261211/evidence_validation.json"),
                           ("phase_a_crosspdf_20261211",ROOT/"scratch/phase_a_crosspdf_20261211_001/final_verification.json")]:
        old_hashes=read(receipt)
        old_deliverables=old_hashes.get("deliverable_sha256",old_hashes.get("report_sha256",{}))
        assert set(old_deliverables)=={"PERFORMANCE_AUDIT.md","PROFILING_RESULTS.csv","OPTIMIZATION_PLAN.md","BENCHMARK_RESULTS.csv","ACCURACY_REGRESSION_REPORT.md"}
        for name,digest in old_deliverables.items():
            assert sha(ROOT/"docs/performance"/folder/name)==digest,name
    for doc in parent_plan["documents"]:assert sha(doc["pdf"])==doc["pdf_sha256"]
    for doc in plan["documents"]:assert sha(doc["request"])==doc["request_sha256"]
    installed=read(ROOT/"scratch/phase_a_crosspdf_20261211_001/runs/ASM_Baocaothuongnien_2020/manifest.json")["installed_vietocr_sources"]
    for name,digest in installed.items():assert sha(name)==digest
    assert sha(ROOT/"third_party/vietocr/LICENSE")==sha(ROOT/".venv-v62/text/Lib/site-packages/vietocr-0.3.13.dist-info/LICENSE")
    names={"benchmark_phase_a_safe_pages.py","run_known_regressions.py","recover_known_regressions.py","check_phase_a_runtime_activation.py","smoke_unified.py","run_pytest_scratch.py","docling_structure_worker.py"}
    processes=list(psutil.process_iter(["pid","name","cmdline"]))
    assert not [p.info for p in processes if "python"in(p.info["name"]or"").lower()and not p.info["cmdline"]],"Cannot verify Python process command lines"
    remaining=[p.info for p in processes if any(str(a).replace("\\","/").rsplit("/",1)[-1]in names or str(a).startswith(("ocr_workers.","ocr_pipeline.document_owner")) for a in p.info["cmdline"]or[])]
    assert not remaining,remaining
    result=dict(status="VERIFIED_EXECUTION_OPTIMIZATION",source_fingerprint=fingerprint,config_sha256=sha(ROOT/"config/profiles.yaml"),
                options=options,exact_paired_comparisons=comparisons,distinct_pages=len(targets),pdfs=len(documents),benchmark_observations=row_count,
                main_speed_sample=30,observed_reduction=summary["reduction"],source_snapshot_files_checked=snapshot_checks,
                source_changes=changed,added_sources=sorted(new_sources),pytest_cases=len(junit.findall(".//testcase")),pytest_skips=len(junit.findall(".//skipped")),
                test_run=str(args.tests),smoke_audit_sha256=sha(args.smoke_audit),activation_sha256=sha(args.activation/"activation.json"),
                historical_rq3_baseline_sha256=sha(frozen_baseline),smoke_review_warnings=sum(d["validation"]["warnings"]for d in smoke["documents"]),
                verified_model_files=len(smoke_backend["model_hashes"]),verified_lock_files=len(smoke_backend["lock_hashes"]),
                verification_script_sha256=sha(Path(__file__)),
                negative_control="Original batch32 SMC45 numeric change detected",remaining_related_processes=remaining,
                independent_GT_accuracy="NOT_EVALUATED",accuracy_scope="Exact baseline regression on tested inputs, not absolute GT acceptance",
                report_sha256={p.name:sha(p)for p in report.iterdir()if p.is_file()and p.name!="deployment_verification.json"})
    save(report/"deployment_verification.json",result)
    print(json.dumps({key:result[key]for key in ("status","source_fingerprint","exact_paired_comparisons","distinct_pages","observed_reduction","pytest_cases","pytest_skips")},ensure_ascii=False))


if __name__=="__main__":main()
