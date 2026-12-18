"""Independent artifact/coverage checks for the paired 100-page experiment."""
import argparse
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"scripts")]
from profile_phase_a import sha,save
from phase_a_crosspdf_selection import selection,directory_for,resource_continuity


def read(path):return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--evidence",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    evidence=args.evidence.resolve();report=args.report.resolve()
    from ocr_runtime.fingerprint import extraction_fingerprint
    plan=read(evidence/"plan.json");controller=read(evidence/"controller.json")
    assert controller["state"]=="COMPLETED" and not controller["failed_documents"]
    assert len(plan["documents"])==len(controller["completed_documents"])==10
    assert extraction_fingerprint()==plan["source_fingerprint"]=="d585dc6a7ac523f8"
    review=selection(evidence)
    if review.get("replacements"):
        rerun=read(evidence/"rerun_controller.json")
        assert rerun["state"]=="COMPLETED" and rerun["exit_code"]==0
        assert rerun["max_resource_sampling_gap_seconds"]<=30
    frozen={};snapshot_hashes={};config_hashes=set();runtime_signatures=set();primary=[];all_rows=[]
    for record in plan["documents"]:
        seed=int(hashlib.sha256(("phase-a-crosspdf-20261211:"+record["pdf_sha256"]).encode()).hexdigest(),16)
        expected=sorted(random.Random(seed).sample(range(1,record["total_pages"]+1),10))
        assert expected==record["pages"] and str(seed)==record["seed"]
        directory=directory_for(evidence,record["id"],review)
        assert resource_continuity(directory)["uninterrupted_at_30_second_threshold"]
        manifest=read(directory/"manifest.json")
        assert manifest["status"]=="COMPLETED" and manifest["final_source_fingerprint"]==plan["source_fingerprint"]
        assert manifest["plan_sha256"]==sha(evidence/"plan.json")
        assert manifest["request_sha256"]==sha(record["request"])
        expected_config=copy.deepcopy(read(record["request"])["config"])
        expected_config["docling"]["enabled"]=False
        assert expected_config["batch_size"]==4 and expected_config["render_dpi"]==180 and expected_config["page_timeout_seconds"]==180
        assert expected_config==read(directory/"config.json")
        config_hashes.add(sha(directory/"config.json"))
        runtime_signatures.add(json.dumps({k:manifest[k]for k in ["python","torch","cuda","gpu","packages","cudnn_benchmark","matmul_allow_tf32"]},sort_keys=True))
        for name,digest in manifest["snapshots"].items():
            assert sha(directory/"snapshots"/name)==digest
            assert sha(ROOT/"scripts"/name)==digest,"Timed harness changed since run"
            if name in snapshot_hashes:assert snapshot_hashes[name]==digest
            snapshot_hashes[name]=digest
        for collection in [manifest["files"],manifest["installed_vietocr_sources"]]:
            for file,digest in collection.items():
                if file in frozen:assert frozen[file]==digest
                frozen[file]=digest
        rows=read(directory/"benchmarks.json")
        sentinel=record["pages"][len(record["pages"])//2]
        wanted={(p,0,c)for p in record["pages"]for c in plan["cases"]}
        wanted|={(sentinel,r,c)for r in (1,2)for c in plan["cases"]}
        actual={(r["page"],r["repetition"],r["case"])for r in rows}
        assert actual==wanted and len(rows)==24
        assert read(directory/"warmup.json")["excluded_from_benchmark"] is True
        assert read(directory/"warmup.json")["errors"]==0
        for row in rows:
            assert row["mode"]=="benchmark_uninstrumented" and row["stage_cache"]=="miss"
            assert math.isfinite(row["wall_seconds"]) and row["wall_seconds"]>0
            assert sha(row["output"])==row["output_sha256"]
            page=read(row["output"])
            assert page["page_num"]==row["page"]
            assert page["quality"]["errors"]==row["errors"]
            assert page["quality"]["recognized_lines"]==row["recognized_lines"]
            if row["recognized_lines"]:assert row["module_forward_calls_delta"]>0
            all_rows.append(row)
            if row["repetition"]==0:primary.append(row)
    assert len(config_hashes)==len(runtime_signatures)==1
    for file,digest in frozen.items():assert sha(file)==digest,file
    assert len(all_rows)==240 and len(primary)==200
    primary_index={(r["document_id"],r["page"],r["case"]):r for r in primary}
    valid={(r["document_id"],r["page"]) for r in primary if r["case"]=="baseline" and r["errors"]==0 and primary_index[(r["document_id"],r["page"],"E01_virtual32")]["errors"]==0}
    failures=[r for r in all_rows if r["errors"]]
    summary=read(report/"summary.json")
    identity=read(report/"analysis_identity.json")
    assert identity["script_sha256"]==sha(ROOT/"scripts/analyze_phase_a_crosspdf.py")
    assert identity["plan_sha256"]==sha(evidence/"plan.json")
    assert identity["run_selection_sha256"]==sha(evidence/"run_selection.json")
    assert summary["paired_distinct_pages"]==100 and summary["measured_observations"]==240
    assert summary["successful_paired_distinct_pages"]==len(valid)
    failure_identity=lambda row:(row["output"],row["output_sha256"],row["page"],row["case"],row["repetition"],row["errors"])
    assert [failure_identity(r)for r in summary["failed_page_observations"]]==[failure_identity(r)for r in failures]
    for case in plan["cases"]:
        attempted=[r["wall_seconds"]for r in primary if r["case"]==case]
        assert len(attempted)==100
        assert summary["errors"][case]==sum(r["errors"]for r in primary if r["case"]==case)
        assert math.isclose(summary["all_attempted_aggregate"][case]["total"],sum(attempted),rel_tol=1e-12)
        values=[r["wall_seconds"]for r in primary if r["case"]==case and (r["document_id"],r["page"]) in valid]
        assert len(values)==len(valid)
        assert math.isclose(summary["aggregate"][case]["mean"],statistics.mean(values),rel_tol=1e-12)
        assert math.isclose(summary["aggregate"][case]["total"],sum(values),rel_tol=1e-12)
    comparisons=read(report/"strict_paired_regression.json")["comparisons"]
    assert len(comparisons)==120 and sum(r["repetition"]==0 for r in comparisons)==100
    from ocr_text.numeric_guard import protected_numeric_fragments
    def content(page):
        return ([tuple(block.get(key)for key in ("text","text_raw"))for block in page["blocks"]],
                [(table.get("caption"),[cell.get("text","")for cell in table["cells"]])for table in page["tables"]])
    def literals(page):
        strings=[block["text_raw"]if isinstance(block.get("text_raw"),str)else block.get("text","")for block in page["blocks"]]
        for table in page["tables"]:
            if table.get("caption")is not None:strings.append(table["caption"])
            strings.extend(cell.get("text","")for cell in table["cells"])
        return [part for value in strings for part in protected_numeric_fragments(value)]
    for item in comparisons:
        assert sha(item["baseline"])==item["baseline_sha256"]
        assert sha(item["candidate"])==item["candidate_sha256"]
        assert item["strict_difference_count"]==len(item["differences"])
        assert item["strict_semantic_equal"]==(not item["differences"])
        assert item["successful_pair"]==(item["baseline_errors"]==item["candidate_errors"]==0)
        if not item["successful_pair"]:assert item["observed_reduction_fraction"] is None
        baseline=read(item["baseline"]);candidate=read(item["candidate"])
        assert item["selected_text_equal"]==(content(baseline)==content(candidate))
        assert item["page_raw_text_equal"]==(baseline["raw_text"]==candidate["raw_text"])
        assert item["numeric_literal_sequence_equal"]==(literals(baseline)==literals(candidate))
    # Real failed-output controls catch vacuous equality of unpopulated page.raw_text.
    failed_pairs=[item for item in comparisons if not item["successful_pair"]]
    assert failed_pairs and all(not item["selected_text_equal"]for item in failed_pairs)
    repeated=read(report/"repeat_determinism.json")["comparisons"]
    assert len(repeated)==40
    for item in repeated:
        assert sha(item["reference"])==item["reference_sha256"]
        assert sha(item["observed"])==item["observed_sha256"]
        assert item["difference_count"]==len(item["differences"])
        assert item["selected_text_equal"]==(content(read(item["reference"]))==content(read(item["observed"])))
    diagnostic_comparisons=read(report/"diagnostic_output_regression.json")["comparisons"]
    for item in diagnostic_comparisons:
        assert sha(item["reference"])==item["reference_sha256"]
        assert sha(item["diagnostic"])==item["diagnostic_sha256"]
        assert item["difference_count"]==len(item["differences"])
        assert item["strict_semantic_equal"]==(not item["differences"])
        assert item["selected_text_equal"]==(content(read(item["reference"]))==content(read(item["diagnostic"])))
    counts={}
    for name in ["BENCHMARK_RESULTS.csv","PROFILING_RESULTS.csv","PAIRED_PAGE_RESULTS.csv"]:
        with (report/name).open(encoding="utf-8-sig",newline="")as stream:rows=list(csv.DictReader(stream))
        assert rows and all(None not in row for row in rows)
        counts[name]=len(rows)
    assert counts["BENCHMARK_RESULTS.csv"]==240 and counts["PAIRED_PAGE_RESULTS.csv"]==120
    assert counts["PROFILING_RESULTS.csv"]==identity["csv_row_counts"]["profiling"]
    quarantined=[]
    for name,change in review.get("replacements",{}).items():
        original=evidence/change["original_directory"]
        assert not resource_continuity(original)["uninterrupted_at_30_second_threshold"]
        raw=read(original/"benchmarks.json")
        assert len(raw)==24
        for item in raw:assert sha(item["output"])==item["output_sha256"]
        quarantined.extend(raw)
    if quarantined:
        with (report/"QUARANTINED_OBSERVATIONS.csv").open(encoding="utf-8-sig",newline="")as stream:quarantine_csv=list(csv.DictReader(stream))
        assert len(quarantine_csv)==len(quarantined)==summary["quarantined_observations"]
        assert {r["output_sha256"]for r in quarantine_csv}=={r["output_sha256"]for r in quarantined}
    names=["PERFORMANCE_AUDIT.md","PROFILING_RESULTS.csv","OPTIMIZATION_PLAN.md","BENCHMARK_RESULTS.csv","ACCURACY_REGRESSION_REPORT.md"]
    result=dict(status="PASSED_ARTIFACT_CHECKS_WITH_PROCESSING_ERRORS" if failures else "PASSED_ARTIFACT_CHECKS",
                scope="Coverage, frozen identity, CUDA observations and artifact integrity; incomplete attempts retained separately, not certified as completed OCR or independent GT accuracy",
                source_fingerprint=extraction_fingerprint(),distinct_pdf_count=10,distinct_page_count=100,
                successful_paired_distinct_pages=len(valid),failed_observations=len(failures),quarantined_observations=len(quarantined),
                benchmark_observations=240,paired_comparisons=120,verified_frozen_files=len(frozen),
                common_harness_snapshots=snapshot_hashes,csv_rows=counts,
                report_sha256={name:sha(report/name)for name in names},
                supplementary_report_sha256={p.name:sha(p)for p in report.iterdir()if p.is_file() and p.name not in names},
                independent_GT_accuracy="NOT_EVALUATED",production_promotion="HOLD")
    save(evidence/"final_verification.json",result)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
