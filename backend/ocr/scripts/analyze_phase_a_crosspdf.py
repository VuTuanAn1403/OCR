"""Summarize paired timing and preserve strict quality differences.

Run after GPU workers finish; source/model/GT/product receipts remain read-only.
"""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
import json
import math
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"scripts")]
from profile_phase_a import sha,save,emit
from phase_a_crosspdf_selection import selection,directory_for,resource_continuity
from compare_phase_a_performance_outputs import projection,differences
from ocr_text.numeric_guard import protected_numeric_fragments

STAGES=("inspect","native_extract","image_region_ocr","render_and_refine","primary_ocr","fallback",
        "table","docling_structure","layout_model","reading_order","postprocess")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def selected_content(page):
    """Compare selected block/cell strings; phase-A page.raw_text is unpopulated."""
    return dict(blocks=[{key:block.get(key) for key in ("text", "text_raw")} for block in page["blocks"]],
                tables=[dict(caption=table.get("caption"), cells=[cell.get("text", "") for cell in table["cells"]])
                        for table in page["tables"]])


def selected_strings(page):
    values=[block.get("text_raw") if isinstance(block.get("text_raw"),str) else block.get("text", "")
            for block in page["blocks"]]
    for table in page["tables"]:
        if table.get("caption") is not None:values.append(table["caption"])
        values.extend(cell.get("text", "") for cell in table["cells"])
    return values


def numeric_literals(page):
    return [fragment for value in selected_strings(page) for fragment in protected_numeric_fragments(value)]


def supplementary_targets(page):
    """Compare recorded input regions, independently of their OCR strings."""
    fields=("bbox","crop_bbox","crop_shape","crop_bgr_sha256","dpi","page")
    return {name:[{key:line[key]for key in fields if key in line}
                  for line in page["metadata"].get(name,{}).get("lines",[])]
            for name in ("diacritic_retry","short_token_retry")}


def distribution(values):
    values=sorted(values)
    if not values:return dict(n=0,mean=None,median=None,p95=None,maximum=None,total=None)
    return dict(n=len(values),mean=statistics.mean(values),median=statistics.median(values),
                p95=values[math.ceil(.95*len(values))-1],maximum=max(values),total=sum(values),
                stdev=statistics.stdev(values) if len(values)>1 else None)


def csv_write(path,rows,fields):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction="raise")
        writer.writeheader();writer.writerows(rows)
    with path.open(encoding="utf-8-sig",newline="") as stream:
        check=list(csv.DictReader(stream))
    assert len(check)==len(rows) and list(check[0])==fields


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--diagnostics",type=Path)
    args=parser.parse_args()
    evidence=args.input.resolve();out=args.output.resolve()
    controller=read(evidence/"controller.json")
    if controller["state"]!="COMPLETED":raise ValueError("Original controller must finish before analysis")
    diagnostic_controller=read(evidence/"diagnostic_controller.json") if (evidence/"diagnostic_controller.json").exists() else None
    if diagnostic_controller and diagnostic_controller["state"]in ("RUNNING","WAITING_FOR_TIMED_WORKERS"):
        raise ValueError("Diagnostic GPU workers must finish before analysis")
    supplemental=read(evidence/"supplementary_diagnostic_controller.json") if (evidence/"supplementary_diagnostic_controller.json").exists() else None
    if supplemental and supplemental["state"]=="RUNNING":raise ValueError("Supplementary diagnostic is still running")
    review=selection(evidence)
    selected={d["id"]:directory_for(evidence,d["id"],review) for d in read(evidence/"plan.json")["documents"]}
    continuity={}
    for name,directory in selected.items():
        if read(directory/"manifest.json")["status"]!="COMPLETED":raise ValueError("Selected worker is not complete: "+name)
        continuity[name]=resource_continuity(directory)
        if not continuity[name]["uninterrupted_at_30_second_threshold"]:raise ValueError("Selected session has a resource discontinuity: "+name)
    if out.exists():raise ValueError("New report directory required")
    out.mkdir(parents=True)
    plan=read(evidence/"plan.json")
    rows=[];profile=[];pairs=[];documents=[];repeats=[];repeat_checks=[];snapshots=defaultdict(set)
    cold_boot_total=warmup_total=0.
    original_rows=[];quarantined=[];original_cold=original_warmup=0.
    for document in plan["documents"]:
        original=evidence/"runs"/document["id"]
        original_rows.extend(read(original/"benchmarks.json"))
        original_cold+=read(original/"initialization.json")["cold_boot_to_ready_seconds_including_validation"]
        original_warmup+=read(original/"warmup.json")["wall_seconds"]
        if document["id"] in review.get("replacements",{}):
            for row in read(original/"benchmarks.json"):
                quarantined.append(dict(document=document["id"],page=row["page"],repetition=row["repetition"],case=row["case"],
                    wall_seconds=row["wall_seconds"],errors=row["errors"],output=row["output"],output_sha256=row["output_sha256"],
                    raw_benchmarks=str(original/"benchmarks.json"),reason=review["replacements"][document["id"]]["reason"]))
    for document in plan["documents"]:
        directory=selected[document["id"]]
        path=directory/"benchmarks.json"
        if not path.exists():
            documents.append(dict(id=document["id"],status="NOT_MEASURED",selected_pages=document["pages"]))
            continue
        manifest=read(directory/"manifest.json")
        assert manifest["source_fingerprint"]==plan["source_fingerprint"]
        for name,digest in manifest["snapshots"].items():
            assert sha(directory/"snapshots"/name)==digest
            snapshots[name].add(digest)
        measurements=read(path)
        index={(r["page"],r["repetition"],r["case"]):r for r in measurements}
        if (directory/"resources.jsonl").exists():
            sensors=[json.loads(line) for line in (directory/"resources.jsonl").read_text(encoding="utf-8").splitlines()]
        else:sensors=[]
        init=read(directory/"initialization.json")
        cold_boot_total+=init["cold_boot_to_ready_seconds_including_validation"]
        warmup_total+=read(directory/"warmup.json")["wall_seconds"]
        for component,value in init.items():
            profile.append(dict(document=document["id"],page="",case="cold_process",repetition="",component=component,
                                value=value,unit="seconds",samples=1,scope="cold_process_inclusive",source=str(directory/"initialization.json")))
        for row in measurements:
            assert sha(row["output"])==row["output_sha256"]
            page_data=read(row["output"])
            meta=page_data["metadata"]
            export={k:row[k] for k in ("page","repetition","case","wall_seconds","mode","warm_state","stage_cache",
                                      "peak_allocated_bytes","peak_reserved_bytes","errors","recognized_lines","review_required_count",
                                      "module_forward_calls_delta","output","output_sha256","started_unix","finished_unix")}
            export.update(document=document["id"],source_fingerprint=manifest["source_fingerprint"],manifest=str(directory/"manifest.json"))
            export.update(ocr_engine_calls=page_data["quality"].get("ocr_calls"),
                          page_type=page_data["page_type"],
                          regional_views=len(meta.get("regional_ocr",{}).get("views",[])),
                          superseded_primary_hypotheses=sum(item.get("disposition")=="SUPERSEDED_BY_REGIONAL_GPU_INFERENCE" for item in meta.get("regional_ocr",{}).get("baseline_hypotheses",[])),
                          diacritic_attempts=meta.get("diacritic_retry",{}).get("attempted"),
                          short_token_attempts=meta.get("short_token_retry",{}).get("attempted"),
                          page_raw_text_characters=len(page_data["raw_text"]),
                          selected_content_characters=sum(map(len,selected_strings(page_data))),phase_a_table_count=len(page_data["tables"]))
            export.update({"stage_"+name:row["stage_seconds"].get(name,"") for name in STAGES})
            rows.append(export)
            for component,value in row["stage_seconds"].items():
                profile.append(dict(document=document["id"],page=row["page"],case=row["case"],repetition=row["repetition"],
                     component=component,value=value,unit="seconds",samples=1,scope="existing_product_timing_rounded_ms",source=row["output"]))
            window=[s for s in sensors if row["started_unix"]<=s["time_unix"]<=row["finished_unix"]]
            for name,field,operation,unit in [("cpu_process_mean","cpu_percent_one_core_scale",statistics.mean,"percent_one_core_scale"),
                      ("rss_peak_sampled","process_rss_bytes",max,"bytes"),("system_ram_peak_sampled","system_ram_used_bytes",max,"bytes")]:
                if window:profile.append(dict(document=document["id"],page=row["page"],case=row["case"],repetition=row["repetition"],
                    component=name,value=operation(s[field] for s in window),unit=unit,samples=len(window),
                    scope="wall_window_sampled_not_kernel_active",source=str(directory/"resources.jsonl")))
            gpu=[s["gpu"].split(",") for s in window if "gpu" in s]
            for name,i,operation,unit in [("gpu_device_util_mean",0,statistics.mean,"percent"),("device_vram_peak_sampled",1,max,"MiB"),
                                         ("temperature_peak",3,max,"celsius"),("power_mean",4,statistics.mean,"watts"),("sm_clock_mean",5,statistics.mean,"MHz")]:
                values=[]
                for sample in gpu:
                    try:value=float(sample[i])
                    except (ValueError,IndexError):continue
                    if math.isfinite(value):values.append(value)
                if values:profile.append(dict(document=document["id"],page=row["page"],case=row["case"],repetition=row["repetition"],
                    component=name,value=operation(values),unit=unit,samples=len(values),
                    scope="whole_device_wall_window_sampled_not_exclusive",source=str(directory/"resources.jsonl")))
        doc_pairs=[]
        for page,repetition,case in sorted(index):
            if case!="baseline" or (page,repetition,"E01_virtual32") not in index:continue
            baseline=index[(page,repetition,"baseline")];candidate=index[(page,repetition,"E01_virtual32")]
            a=read(baseline["output"]);b=read(candidate["output"])
            diff=list(differences(projection(a),projection(b)))
            comparison=dict(document=document["id"],page=page,repetition=repetition,
                baseline=baseline["output"],candidate=candidate["output"],baseline_sha256=baseline["output_sha256"],candidate_sha256=candidate["output_sha256"],
                baseline_seconds=baseline["wall_seconds"],candidate_seconds=candidate["wall_seconds"],
                successful_pair=baseline["errors"]==candidate["errors"]==0,
                observed_reduction_fraction=1-candidate["wall_seconds"]/baseline["wall_seconds"] if baseline["errors"]==candidate["errors"]==0 else None,
                strict_semantic_equal=not diff,strict_difference_count=len(diff),differences=diff,
                selected_text_equal=selected_content(a)==selected_content(b),
                page_raw_text_equal=a["raw_text"]==b["raw_text"],
                markdown_equal=a["markdown_content"]==b["markdown_content"],
                tables_equal=a["tables"]==b["tables"],
                supplementary_retry_input_targets_equal=supplementary_targets(a)==supplementary_targets(b),
                numeric_literal_sequence_equal=numeric_literals(a)==numeric_literals(b),
                baseline_errors=baseline["errors"],candidate_errors=candidate["errors"])
            pairs.append(comparison)
            if repetition==0:doc_pairs.append(comparison)
        paired_pages={r["page"] for r in doc_pairs if r["successful_pair"]}
        values={case:[r["wall_seconds"] for r in measurements if r["case"]==case and r["repetition"]==0 and r["page"] in paired_pages] for case in plan["cases"]}
        base_total=sum(values["baseline"]);candidate_total=sum(values["E01_virtual32"])
        doc_summary=dict(id=document["id"],status=manifest["status"],selected_pages=document["pages"],paired_distinct_pages=len(doc_pairs),
                         successful_paired_distinct_pages=len(paired_pages),selected_run_directory=str(directory),
                         baseline=distribution(values["baseline"]),candidate=distribution(values["E01_virtual32"]),
                         all_attempted={case:distribution([r["wall_seconds"] for r in measurements if r["case"]==case and r["repetition"]==0]) for case in plan["cases"]},
                         observed_reduction_fraction=1-candidate_total/base_total if base_total else None,
                         selected_text_changed_pages=sum(not r["selected_text_equal"] for r in doc_pairs),
                         numeric_sequence_changed_pages=sum(not r["numeric_literal_sequence_equal"] for r in doc_pairs),
                         strict_semantic_changed_pages=sum(not r["strict_semantic_equal"] for r in doc_pairs),
                         errors={case:sum(r["errors"] for r in measurements if r["case"]==case and r["repetition"]==0) for case in plan["cases"]})
        documents.append(doc_summary)
        sentinel=document["pages"][len(document["pages"])//2]
        for case in plan["cases"]:
            values=[r["wall_seconds"] for r in measurements if r["case"]==case and r["page"]==sentinel]
            repeats.append(dict(document=document["id"],page=sentinel,case=case,**distribution(values)))
            reference=index.get((sentinel,0,case))
            if reference:
                expected=read(reference["output"])
                for repetition in (1,2):
                    actual=index.get((sentinel,repetition,case))
                    if not actual:continue
                    observed=read(actual["output"])
                    delta=list(differences(projection(expected),projection(observed)))
                    repeat_checks.append(dict(document=document["id"],page=sentinel,case=case,repetition=repetition,
                        reference=reference["output"],observed=actual["output"],reference_sha256=reference["output_sha256"],
                        observed_sha256=actual["output_sha256"],strict_semantic_equal=not delta,
                        selected_text_equal=selected_content(expected)==selected_content(observed),difference_count=len(delta),differences=delta))
    assert all(len(v)==1 for v in snapshots.values()),"Harness changed between document workers"
    main_pairs=[r for r in pairs if r["repetition"]==0]
    matched={(r["document"],r["page"]) for r in main_pairs if r["successful_pair"]}
    all_primary=[r for r in rows if r["repetition"]==0]
    primary=[r for r in rows if r["repetition"]==0 and (r["document"],r["page"]) in matched]
    aggregate={case:distribution([r["wall_seconds"] for r in primary if r["case"]==case]) for case in plan["cases"]}
    stages={case:{name:sum(r["stage_"+name] for r in primary if r["case"]==case and r["stage_"+name]!="") for name in STAGES} for case in plan["cases"]}
    strict_summaries={}
    for label,collection in [("all_100_r0_attempted_pairs",main_pairs),("successful_r0_pairs",[r for r in main_pairs if r["successful_pair"]]),("all_120_pairs_including_sentinels",pairs)]:
        details=[d for r in collection for d in r["differences"]]
        confidence=[d for d in details if "confidence"in d["path"]]
        probabilities=[d for d in confidence if (d["path"].rsplit("/",1)[-1]=="confidence" or d["path"].endswith("_confidence"))
                       and all(isinstance(d.get(k),(int,float)) and not isinstance(d.get(k),bool) and 0<=d[k]<=1 for k in ("baseline","candidate"))]
        strict_summaries[label]=dict(pairs=len(collection),strict_changed_pairs=sum(not r["strict_semantic_equal"]for r in collection),
            selected_text_changed=sum(not r["selected_text_equal"]for r in collection),markdown_changed=sum(not r["markdown_equal"]for r in collection),
            tables_changed=sum(not r["tables_equal"]for r in collection),numeric_literal_sequence_changed=sum(not r["numeric_literal_sequence_equal"]for r in collection),
            difference_count=len(details),by_top_level_field=dict(Counter(d["path"].split("/")[1]for d in details)),
            confidence_related_field_difference_count=len(confidence),
            confidence_probability_difference_count=len(probabilities),
            maximum_confidence_probability_abs_delta=max((d["abs_delta"]for d in probabilities if "abs_delta"in d),default=None))
    summary=dict(schema="phase-a-crosspdf-summary-v1",controller_state=controller["state"],
        planned_distinct_pages=100,paired_distinct_pages=len(main_pairs),successful_paired_distinct_pages=len(matched),measured_observations=len(rows),
        source_fingerprint=plan["source_fingerprint"],aggregate=aggregate,stage_totals_seconds=stages,
        selected_text_protocol="Exact selected block text/text_raw plus table captions/cell text in serialized order; page.raw_text is recorded separately and is empty in phase-A artifacts, not a text-parity signal",
        numeric_literal_protocol="protected_numeric_fragments per selected block text_raw (text fallback), then table caption/cell strings in serialized order; no normalization, not cell accuracy or a complete numeric guard",
        strict_regression_summary=strict_summaries,
        aggregate_scope="Same r0 pages with zero processing errors in both cases; incomplete pages retained separately, never certified as completed-page speedups",
        all_attempted_aggregate={case:distribution([r["wall_seconds"] for r in all_primary if r["case"]==case]) for case in plan["cases"]},
        completed_per_case_aggregate={case:distribution([r["wall_seconds"] for r in all_primary if r["case"]==case and r["errors"]==0]) for case in plan["cases"]},
        failed_page_observations=[r for r in rows if r["errors"]],
        observed_reduction_fraction=1-aggregate["E01_virtual32"]["total"]/aggregate["baseline"]["total"] if main_pairs else None,
        selected_text_changed_pages=sum(not r["selected_text_equal"] for r in main_pairs),
        errors={case:sum(r["errors"] for r in all_primary if r["case"]==case) for case in plan["cases"]},
        latency_counts={case:{"over_30_seconds":sum(r["wall_seconds"]>30 for r in all_primary if r["case"]==case),
                              "over_60_seconds":sum(r["wall_seconds"]>60 for r in all_primary if r["case"]==case),
                              "supplementary_ocr_over_half_wall":sum(r["stage_fallback"]>.5*r["wall_seconds"] for r in all_primary if r["case"]==case)}
                        for case in plan["cases"]},
        workload={case:{field:sum(r[field] for r in all_primary if r["case"]==case and r[field] is not None)
                       for field in ("recognized_lines","ocr_engine_calls","regional_views","superseded_primary_hypotheses","diacritic_attempts","short_token_attempts","module_forward_calls_delta")}
                  for case in plan["cases"]},
        numeric_literal_sequence_changed_pages=sum(not r["numeric_literal_sequence_equal"] for r in main_pairs),
        supplementary_retry_input_targets_changed_pages=sum(not r["supplementary_retry_input_targets_equal"] for r in main_pairs),
        strict_semantic_changed_pages=sum(not r["strict_semantic_equal"] for r in main_pairs),
        documents=documents,sentinel_repeats=repeats,
        repeat_output_stability=dict(comparisons=len(repeat_checks),strict_semantic_changed=sum(not r["strict_semantic_equal"]for r in repeat_checks),
                                     selected_text_changed=sum(not r["selected_text_equal"]for r in repeat_checks)),
        slowest_baseline_pages=sorted([r for r in all_primary if r["case"]=="baseline"],key=lambda r:r["wall_seconds"],reverse=True)[:15],
        slowest_candidate_pages=sorted([r for r in all_primary if r["case"]=="E01_virtual32"],key=lambda r:r["wall_seconds"],reverse=True)[:15],
        independent_GT_accuracy="NOT_EVALUATED",product_promotion="HOLD",harness_snapshots={k:list(v)[0] for k,v in snapshots.items()},
        run_selection=review,selected_resource_continuity=continuity,quarantined_observations=len(quarantined),
        experiment_wall_budget_seconds={
          "original_controller":{"wall":controller["finished_unix"]-controller["started_unix"],
             "cold_boot_to_ready_including_validation":original_cold,"excluded_warmups":original_warmup,
             "all_240_raw_observations_including_interruption":sum(r["wall_seconds"]for r in original_rows),
             "unattributed_remainder_startup_teardown_serialization_and_other_gaps":controller["finished_unix"]-controller["started_unix"]-original_cold-original_warmup-sum(r["wall_seconds"]for r in original_rows)},
          "selected_dataset":{"cold_boot_to_ready_including_validation":cold_boot_total,"excluded_warmups":warmup_total,
             "all_240_observations_including_failed_attempts":sum(r["wall_seconds"]for r in rows),
             "r0_200_attempts":sum(r["wall_seconds"]for r in all_primary),
             "sentinel_repeat_observations":sum(r["wall_seconds"]for r in rows if r["repetition"]>0)},
          "replacement_controller":read(evidence/"rerun_controller.json") if (evidence/"rerun_controller.json").exists() else None,
          "total_executed_timed_observations":len(rows)+len(quarantined)},
        caveats=["100 distinct pages are diagnostic workload, not independent acceptance GT; one paired observation per page.",
                 "Ten preselected sentinels have three pairs each; repetitions excluded from pooled primary sample.",
                 "Physical batch changes confidence/numerics; speed alone never promotes the candidate.",
                 "All r0 page orders balance AB/BA within each PDF. Actual sentinel order is BA/BA/AB; frozen plan prose overstates reversal on each repeat.",
                 "One baseline whole-page warmup per PDF; candidate shapes/allocator may have first-use costs. No OS cold-cache control.",
                 "Built-in stage timers are rounded and may overlap; resource samples are non-exclusive device/process windows.",
                 "Resource continuity is not proof of exclusive GPU use. User reports sleep/lid close during original SGN gap; raw interrupted run retained, OS transition not independently confirmed. No synthetic gap subtraction.",
                 "All attempted pages and OCR errors are retained. Successful paired timing excludes any pair with an OCR error, with counts and raw failed timings reported separately.",
                 "All retries/DPI/horizon/weights and original placement hooks retained; no profiler instrumentation in latency."])
    diagnostic_summaries=[];diagnostic_comparisons=[]
    if args.diagnostics:
        for timing_file in sorted(args.diagnostics.glob("*/diagnostic/timings.json")):
            directory=timing_file.parent.parent
            manifest=read(directory/"manifest.json")
            request=read(manifest["request"])
            document=Path(request["pdf"]).stem
            case=manifest.get("experiment","baseline")
            by_name=defaultdict(list)
            phase_components=defaultdict(lambda:defaultdict(list))
            for item in read(timing_file):
                by_name[item["name"]].append(item)
                stack=item.get("details",{}).get("stack_before",[])
                phase="supplementary_region" if any(n in stack for n in ("retry.diacritic","retry.short_token")) else "regional_reading" if "retry.regional"in stack else "initial_full_image"
                phase_components[phase][item["name"]].append(item)
            original_config=read(evidence/"requests"/(document+".json"))["config"]
            changes={key:dict(benchmark=value,diagnostic=request["config"].get(key))for key,value in original_config.items()
                     if request["config"].get(key)!=value}
            info=dict(run=directory.name,document=document,case=case,manifest_status=manifest.get("status","INCOMPLETE"),
                      request_config_differences_from_benchmark=changes,components={})
            for diagnostic_page_path in sorted((directory/"diagnostic").glob("page-*.json")):
                actual=read(diagnostic_page_path)
                references=[r for r in all_primary if r["document"]==document and r["case"]==case and r["page"]==actual["page_num"]]
                if len(references)!=1:raise ValueError("Diagnostic lacks a unique selected r0 reference")
                reference=references[0];expected=read(reference["output"])
                delta=list(differences(projection(expected),projection(actual)))
                comparison=dict(run=directory.name,page=actual["page_num"],case=case,
                    reference=reference["output"],reference_sha256=reference["output_sha256"],diagnostic=str(diagnostic_page_path),diagnostic_sha256=sha(diagnostic_page_path),
                    main_processing_errors=expected["quality"]["errors"],diagnostic_processing_errors=actual["quality"]["errors"],
                    selected_text_equal=selected_content(expected)==selected_content(actual),strict_semantic_equal=not delta,difference_count=len(delta),differences=delta)
                diagnostic_comparisons.append(comparison)
                info["paired_output_check"]={k:v for k,v in comparison.items()if k!="differences"}
                info["instrumentation_changed_error_status"]=comparison["main_processing_errors"]!=comparison["diagnostic_processing_errors"]
            info["phase_components_inclusive"]={phase:{name:dict(calls=len(items),wall_seconds=sum(x["wall_seconds"]for x in items))
                for name,items in components.items()}for phase,components in phase_components.items()}
            for phase,components in phase_components.items():
                for name,items in components.items():
                    if name in ("decoder","cnn","transformer_encoder","detector.session_run","detector.prepare_cpu","detector.decode_cpu"):
                        profile.append(dict(document=document,page=items[0]["page"],case=case,repetition="diagnostic",
                            component=phase+"."+name,value=sum(x["wall_seconds"]for x in items),unit="seconds",samples=len(items),
                            scope="inclusive_instrumented_excluded_from_benchmark",source=str(timing_file)))
            crop_file=directory/"diagnostic/fixed_crops.json"
            if crop_file.exists():
                crop_data=read(crop_file)
                category_work=defaultdict(lambda:dict(calls=0,crop_observations=0))
                for call in crop_data["calls"]:
                    category_work[call["category"]]["calls"]+=1
                    category_work[call["category"]]["crop_observations"]+=len(call["ids"])
                observations=sum(len(call["ids"])for call in crop_data["calls"])
                info["recognition_work"]=dict(recognize_crops_calls=len(crop_data["calls"]),crop_observations=observations,
                    unique_pixel_crops=len(crop_data["crops"]),repeated_pixel_observations=observations-len(crop_data["crops"]),
                    by_category=dict(category_work),caveat="Identical crop pixels alone do not justify reusing confidence across different logical batch lifetimes")
            decode_file=directory/"diagnostic/decode_calls.json"
            if decode_file.exists():
                decode_data=read(decode_file)
                info["decoding_work"]=dict(translation_packs=len(decode_data["buckets"]),decoder_forward_calls=len(decode_data["decoder_calls"]),
                    token_row_updates=sum(x["batch"]for x in decode_data["decoder_calls"]),
                    prefix_row_positions=sum(x["batch"]*x["prefix"]for x in decode_data["decoder_calls"]),
                    maximum_prefix=max((x["prefix"]for x in decode_data["decoder_calls"]),default=None),
                    sequences_without_eos=sum(pos is None for x in decode_data["buckets"]for pos in x["first_eos_positions"]))
            for name,items in by_name.items():
                wall=sum(x["wall_seconds"] for x in items)
                profile.append(dict(document=document,page=items[0]["page"],case=case,repetition="diagnostic",
                    component=name,value=wall,unit="seconds",samples=len(items),scope="inclusive_instrumented_excluded_from_benchmark",source=str(timing_file)))
                info["components"][name]=dict(calls=len(items),wall_seconds=wall)
                cuda=[x["cuda_stream_elapsed_ms"] for x in items if x["cuda_stream_elapsed_ms"] is not None]
                if cuda:profile.append(dict(document=document,page=items[0]["page"],case=case,repetition="diagnostic",
                    component=name+".cuda_stream_interval",value=sum(cuda)/1000,unit="seconds",samples=len(cuda),
                    scope="stream_elapsed_includes_host_gaps_not_kernel_active_excluded",source=str(timing_file)))
            group_file=directory/"logical_group_work.json"
            if group_file.exists():
                group=read(group_file)
                info["logical_group_work"]={k:v for k,v in group.items() if k in ("physical_packs","logical_group_count","totals")}
                for key,value in group["totals"].items():
                    if group["physical_packs"]:
                        profile.append(dict(document=document,page="",case=case,repetition="diagnostic",component=key,value=value,
                            unit="prefix_row_positions" if "prefix"in key else "token_row_updates",samples=group["physical_packs"],
                            scope="count_only_instrumented_excluded",source=str(group_file)))
            native_file=directory/"diagnostic/ort_region_torch_profiler.json"
            if native_file.exists():
                native=read(native_file)
                info["native_ort_trace"]=str(native_file)
                for item in native["events"]:
                    if any(k in item["name"] for k in ("cudaMalloc","cudaFree","cudaStreamSynchronize","cudaDeviceSynchronize","cudaMemcpy")):
                        profile.append(dict(document=document,page="",case=case,repetition="diagnostic",component=item["name"],
                            value=item["self_cpu_us"]/1e6,unit="seconds",samples=item["count"],
                            scope="native_ort_profiler_self_cpu_excluded_not_page_latency",source=str(native_file)))
            diagnostic_summaries.append(info)
    summary["diagnostics_excluded"]=diagnostic_summaries
    summary["diagnostic_controller"]=diagnostic_controller
    summary["supplementary_diagnostic_controller"]=supplemental
    save(out/"summary.json",summary)
    save(out/"diagnostic_output_regression.json",dict(scope="Instrumented runs versus selected same-case r0; not GT accuracy",comparisons=diagnostic_comparisons))
    save(out/"repeat_determinism.json",dict(protocol="same-case-sentinel-repeat-v1",comparisons=repeat_checks,
                                          caveat="Same scope/projection as paired regression; timing fields excluded only by named original rules."))
    save(out/"strict_paired_regression.json",dict(protocol="exact-semantic-parity-v1",comparisons=pairs,
         caveat="No confidence/evidence discarded; timings excluded only by original named-key projection. Not independent GT accuracy."))
    fields=["document","page","repetition","case","wall_seconds","mode","warm_state","stage_cache","peak_allocated_bytes","peak_reserved_bytes",
            "errors","recognized_lines","review_required_count","module_forward_calls_delta","ocr_engine_calls","page_type","regional_views","superseded_primary_hypotheses","diacritic_attempts","short_token_attempts",
            "page_raw_text_characters","selected_content_characters","phase_a_table_count","started_unix","finished_unix",*('stage_'+n for n in STAGES),
            "source_fingerprint","manifest","output","output_sha256"]
    csv_write(out/"BENCHMARK_RESULTS.csv",rows,fields)
    if quarantined:csv_write(out/"QUARANTINED_OBSERVATIONS.csv",quarantined,list(quarantined[0]))
    csv_write(out/"PROFILING_RESULTS.csv",profile,["document","page","case","repetition","component","value","unit","samples","scope","source"])
    csv_write(out/"PAIRED_PAGE_RESULTS.csv",[{k:v for k,v in r.items() if k!="differences"} for r in pairs],
              [k for k in pairs[0] if k!="differences"])
    save(out/"analysis_identity.json",dict(script_sha256=sha(__file__),plan_sha256=sha(evidence/"plan.json"),
                                          run_selection_sha256=sha(evidence/"run_selection.json") if (evidence/"run_selection.json").exists() else None,
                                          source_evidence=str(evidence),csv_row_counts={"benchmark":len(rows),"profiling":len(profile),"paired":len(pairs)}))
    emit({k:v for k,v in summary.items() if k not in ("documents","sentinel_repeats","slowest_baseline_pages","slowest_candidate_pages","caveats")})
    for document in documents:emit(document)


if __name__=="__main__":
    main()
