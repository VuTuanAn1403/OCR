"""Verify and report the conservative runtime integration; no OCR or GT edits."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import statistics
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"scripts")]
from benchmark_phase_a_safe_runtime import read,sha,save
from compare_phase_a_performance_outputs import projection,differences


def stats(values):
    values=sorted(values)
    return dict(n=len(values),mean=statistics.mean(values),median=statistics.median(values),
                p95=values[math.ceil(.95*len(values))-1],total=sum(values),minimum=min(values),maximum=max(values))


def write_csv(path,rows):
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w",encoding="utf-8-sig",newline="")as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    with path.open(encoding="utf-8-sig",newline="")as stream: assert len(list(csv.DictReader(stream)))==len(rows)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--evidence",type=Path,required=True);parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();evidence=args.evidence.resolve();out=args.output.resolve()
    pages=evidence/"pages_001";plan=read(pages/"plan.json");controller=read(pages/"controller.json")
    assert controller["state"]=="COMPLETED" and controller["temporary_awake_request"]=="RELEASED"
    if out.exists(): raise ValueError("New report directory required")
    out.mkdir(parents=True)
    from ocr_runtime.fingerprint import extraction_fingerprint,closure_entries
    assert extraction_fingerprint()==plan["source_fingerprint"]
    benchmarks=[];profile=[];checks=[];original_checks=[];assets={};snapshot_files=defaultdict(set)
    parent=read(Path(plan["parent_plan"]))
    # Use the continuity-reviewed original SGN replacement, never its sleeping run.
    from phase_a_crosspdf_selection import selection,directory_for
    parent_root=Path(plan["parent_plan"]).parent
    selected=selection(parent_root)
    historical={}
    for doc in parent["documents"]:
        directory=directory_for(parent_root,doc["id"],selected)
        for row in read(directory/"benchmarks.json"):
            if row["case"]=="baseline"and row["repetition"]==0:historical[(doc["id"],row["page"])]=row
    for worker in controller["workers"]:
        assert worker["exit_code"]==0
        directory=Path(worker["output"]);manifest=read(directory/"manifest.json")
        assert manifest["quality_gate"]=="EXACT_PARITY" and manifest["resource_continuity"]["uninterrupted_at_30_second_threshold"]
        assert manifest["source_fingerprint"]==manifest["final_source_fingerprint"]==plan["source_fingerprint"]
        assert manifest["plan_sha256"]==sha(pages/"plan.json")
        assert manifest["source_snapshot_sha256"]==sha(directory/"source_snapshot.zip")
        assets.update(manifest["files"])
        with zipfile.ZipFile(directory/"source_snapshot.zip")as archive:
            for name in archive.namelist():snapshot_files[name].add(__import__('hashlib').sha256(archive.read(name)).hexdigest())
        rows=read(directory/"benchmarks.json")
        sensors=[json.loads(line)for line in (directory/"resources.jsonl").read_text(encoding="utf-8").splitlines()]
        for row in rows:
            assert row["errors"]==0 and sha(row["output"])==row["output_sha256"]
            if row["excluded"]:continue
            if row["case"]=="candidate" and row["recognized_lines"]:
                assert row["runtime"]["supported"] and row["runtime"]["gpu_token_steps"]>0
            flat={key:row[key]for key in ("document","page","repetition","case","seconds","errors","recognized_lines","peak_allocated_bytes","peak_reserved_bytes","output","output_sha256")}
            flat.update(gate=worker["gate"],source_fingerprint=manifest["source_fingerprint"])
            flat.update({"stage_"+key:value for key,value in row["stage_seconds"].items()})
            benchmarks.append(flat)
            for component,value in row["stage_seconds"].items():
                profile.append(dict(document=row["document"],page=row["page"],case=row["case"],repetition=row["repetition"],component=component,
                                    value=value,unit="seconds",scope="existing_product_stage_timer_ms_rounded",source=row["output"]))
            window=[sample for sample in sensors if row["started_unix"]<=sample["time_unix"]<=row["finished_unix"]]
            def metric(component,value,unit,count,scope):
                profile.append(dict(document=row["document"],page=row["page"],case=row["case"],repetition=row["repetition"],component=component,
                                    value=value,unit=unit,samples=count,scope=scope,source=str(directory/"resources.jsonl")))
            if window:
                metric("cpu_process_mean",statistics.mean(x["cpu_percent_one_core_scale"]for x in window),"percent_one_core_scale",len(window),"sampled_wall_window_not_kernel_active")
                metric("rss_peak",max(x["process_rss_bytes"]for x in window),"bytes",len(window),"sampled_wall_window")
                metric("system_ram_peak",max(x["system_ram_used_bytes"]for x in window),"bytes",len(window),"sampled_wall_window")
            gpu=[sample["gpu"].split(",")for sample in window if "gpu"in sample]
            for component,index,operation,unit in [("gpu_utilization_mean",0,statistics.mean,"percent"),("device_vram_peak",1,max,"MiB"),
                                                  ("gpu_temperature_peak",3,max,"celsius"),("gpu_power_mean",4,statistics.mean,"watts")]:
                values=[]
                for sample in gpu:
                    try:value=float(sample[index])
                    except(ValueError,IndexError):continue
                    if math.isfinite(value):values.append(value)
                if values:metric(component,operation(values),unit,len(values),"sampled_whole_device_not_exclusive")
            if row["case"]=="baseline"and row["repetition"]==0:
                old=historical.get((row["document"],row["page"]))
                if old and old["errors"]==0:
                    assert sha(old["output"])==old["output_sha256"]
                    delta=list(differences(projection(read(old["output"])),projection(read(row["output"]))))
                    original_checks.append(dict(document=row["document"],page=row["page"],reference=old["output"],reference_sha256=old["output_sha256"],
                                                observed=row["output"],observed_sha256=row["output_sha256"],strict_equal=not delta,differences=delta))
        for comparison in read(directory/"comparisons.json"):
            assert comparison["strict_equal"] and not comparison["differences"]
            pair=[row for row in rows if not row["excluded"]and row["page"]==comparison["page"]and row["repetition"]==comparison["repetition"]]
            assert len(pair)==2 and pair[0]["placement"]["forward_calls"]==pair[1]["placement"]["forward_calls"]
            checks.append(comparison)
    assert all(len(values)==1 for values in snapshot_files.values()),"Source/harness changed between workers"
    for path,digest in assets.items():assert sha(path)==digest,path
    primary=[row for row in benchmarks if row["repetition"]==0]
    assert len(primary)==60 and len(benchmarks)==64 and len(checks)==32
    assert len({(row["document"],row["page"])for row in primary})==30
    assert len({row["document"]for row in primary})==10
    aggregate={case:stats([row["seconds"]for row in primary if row["case"]==case])for case in ("baseline","candidate")}
    documents=[]
    for doc in plan["documents"]:
        pair={case:stats([row["seconds"]for row in primary if row["document"]==doc["id"]and row["case"]==case])for case in aggregate}
        documents.append(dict(document=doc["id"],**pair,reduction=1-pair["candidate"]["total"]/pair["baseline"]["total"]))
    summary=dict(source_fingerprint=plan["source_fingerprint"],options=plan["options"],distinct_pages=30,pdf_count=10,
                 paired_comparisons=len(checks),benchmark_observations=len(benchmarks),all_strict_equal=all(c["strict_equal"]for c in checks),
                 historical_baseline_comparisons=len(original_checks),historical_baseline_changed=sum(not r["strict_equal"]for r in original_checks),
                 aggregate=aggregate,reduction=1-aggregate["candidate"]["total"]/aggregate["baseline"]["total"],documents=documents,
                 independent_GT_accuracy="NOT_EVALUATED",absolute_accuracy_claim=False,
                 protocol="30 targeted pages, 3/PDF; VIX65 repetitions excluded from primary mean. Separate 3/10/30 gates. Not the earlier uniform 100-page sample.")
    micro=read(evidence/"crops_paired_002/benchmarks.json")
    summary["micro"]={case:{name:stats([r["seconds"]for r in micro if r["candidate"]==case and r["case"]==name and not r["excluded"]])
                    for name in ("baseline",case)}for case in ("placement","gpu_tokens","combined")}
    assert all(r["text_equal"]and r["probabilities_equal"]for r in micro)
    supplementary_selection=read(evidence/"supplementary_selection.json")if(evidence/"supplementary_selection.json").exists()else None
    known_root=evidence/(supplementary_selection["selected_directory"]if supplementary_selection else"known_regressions_001")
    queue=read(evidence/("known_regressions_recovery.json"if supplementary_selection else"known_regressions_queue.json"))
    assert queue["state"]=="COMPLETED" and queue["exit_code"]==0
    known_controller=read(known_root/"controller.json")
    assert known_controller["state"]=="COMPLETED" and known_controller["temporary_awake_request"]=="RELEASED"
    known_checks=[];known_rows=[]
    for worker in known_controller["workers"]:
        directory=Path(worker["output"]);manifest=read(directory/"manifest.json")
        assert manifest["quality_gate"]=="EXACT_PARITY" and manifest["source_fingerprint"]==plan["source_fingerprint"]
        assert manifest["final_source_fingerprint"]==plan["source_fingerprint"] and manifest["resource_continuity"]["uninterrupted_at_30_second_threshold"]
        for row in read(directory/"benchmarks.json"):
            assert row["errors"]==0 and sha(row["output"])==row["output_sha256"]
            if not row["excluded"]:known_rows.append({key:row[key]for key in ("document","page","case","seconds","errors","output","output_sha256")})
        for check in read(directory/"comparisons.json"):
            assert check["strict_equal"]and not check["differences"]
            known_checks.append(check)
    assert len(known_checks)==2 and len(known_rows)==4
    summary["supplementary_known_regression_pairs"]=len(known_checks)
    summary["total_distinct_pages_with_supplementary"]=32
    summary["supplementary_selection"]=supplementary_selection
    save(out/"known_regressions.json",dict(comparisons=known_checks,scope="ASM114/GEG13, excluded main30 speed statistics; SMC45 already in main"))
    write_csv(out/"KNOWN_REGRESSION_RESULTS.csv",known_rows)
    save(out/"summary.json",summary);save(out/"strict_regression.json",dict(comparisons=checks,historical_baseline=original_checks))
    write_csv(out/"BENCHMARK_RESULTS.csv",benchmarks);write_csv(out/"PROFILING_RESULTS.csv",profile)
    fmt=lambda value:f"{value:.2f}".replace(".",",")
    base=aggregate["baseline"];candidate=aggregate["candidate"]
    bullets="\n".join(f"- {doc['document'].split('_')[0]}: {fmt(doc['baseline']['mean'])}→{fmt(doc['candidate']['mean'])}s/trang; giảm quan sát {fmt(100*doc['reduction'])}%, cùng3 trang."for doc in documents)
    audit=f"""# Tích hợp tối ưu thực thi pha A — 11/12/2026

Theo yêu cầu tăng tốc nhưng giữ chất lượng, thay đổi chỉ đường thực thi VietOCR và hook placement; model/weights, batch4, FP32, DPI180, retry300–400, horizon129, hai pha và mọi numeric/review guard giữ nguyên. Đây là mẫu30 trang có chủ đích/10 PDF, không thay số đo100 trang cũ hoặc suy tốc độ toàn1172 trang.

Trên30 cặp r0: mean **{fmt(base['mean'])}→{fmt(candidate['mean'])}s/trang**, giảm tổng thời gian **{fmt(100*summary['reduction'])}%**; median {fmt(base['median'])}→{fmt(candidate['median'])}s, p95 {fmt(base['p95'])}→{fmt(candidate['p95'])}s. Có64 observations/32 cặp vì VIX65 lặp thêm2 cặp; lượt lặp và warmup không gộp mean chính. Tất cả32 cặp giữ exact projection, gồm chữ, số, confidence, hypotheses, retry/review, bbox/order và bảng phaA. Đây là kiểm hồi quy, không phải CER/WER/DSER với GT độc lập.

Hai cặp hồi quy riêng ASM114/GEG13 cũng exact, cùng SMC45 ở panel chính bao phủ đủ3 ca đổi chữ/số/table của batch32 trước đây. Tổng kiểm32 trang riêng biệt/34 cặp; bốn observations bổ sung không gộp mean30. [Các ca bổ sung](KNOWN_REGRESSION_RESULTS.csv).

## Theo PDF

{bullets}

## Thay đổi

- `TorchPlacementAudit`: đọc parameter hiện hành mỗi forward và thu device trực tiếp; giữ toàn bộ hooks/counter/kiểm tra nested tensors, parameter mới/đổi device và custom parameter iterator. Giảm generator/list trung gian, không thay phép tính tensor.
- GPU token selection: giữ nguyên full-prefix decoder và softmax gốc. Chuyển top2 và index qua một payload nhỏ, chỉ chọn khi maximum hữu hạn và duy nhất. Tie/NaN/Inf dùng CPU topk(5) nguyên gốc, không đặt ngưỡng margin tùy ý. Index chuyển FP32 chỉ trong miền biểu diễn integer chính xác; probabilities không cast. Batch membership, EOS lifetime và confidence sau EOS giữ nguyên.
- Lợi ích đến từ giảm byte truyền về CPU, bỏ CPU topk trên toàn prefix và giảm overhead Python của hook. Vẫn có đồng bộ lấy token ở mỗi bước; không tuyên bố đã loại mọi CPU–GPU synchronization. Các lượt fallback có thêm payload probe, được giữ trong telemetry thay vì che chi phí.
- Mask cache có cờ độc lập và kiểm API/runtime, nhưng mặc định tắt: micro paired không cho lợi ích thêm rõ so với token selection. Batch32 và FP16/BF16 tiếp tục giữ tắt do bằng chứng đổi nội dung trước đây.

## Bằng chứng và giới hạn

Source `{plan['source_fingerprint']}`, plan/hash/source ZIP/model/lock/PDF giữ trong `{evidence.as_posix()}`. Baseline là đường VietOCR gốc + hook gốc đọc từ ZIP trước sửa; code ngoài hot path hiện tại không đổi phép nhận dạng. So baseline mới với output lịch sử: {len(original_checks)} trang, {summary['historical_baseline_changed']} khác exact projection; mọi khác biệt được giữ trong strict_regression.json.

Main timing không gắn Profiler/CUDA Events; dùng đồng bộ CUDA ở biên và timer sản phẩm sẵn có. Resource sampler1s/GPU5s kiểm gap≤30s. Cold model/warmup/output I/O tách ngoài mean. Các candidate micro đoAB/BA3 cặp; pilot case blocks giữ riêng và không dùng để chọn mức gain chính thức. Các chỉ số GT độc lập và chất lượng tuyệt đối vẫn NOT_EVALUATED, không lấy baseline parity làm xác nhận mọi số OCR đúng.

[Số đo](BENCHMARK_RESULTS.csv), [stage timing](PROFILING_RESULTS.csv), [hồi quy](ACCURACY_REGRESSION_REPORT.md), [rollback/quyết định](OPTIMIZATION_PLAN.md). Trạng thái bật profile, kiểm thử và nguồn cuối ghi ở deployment_verification.json sau bước tích hợp cấu hình.
"""
    regression=f"""# Hồi quy chất lượng tối ưu pha A

**{len(checks)}/{len(checks)} cặp exact projection; processing errors=0.**30 trang riêng biệt,10 PDF. Giữ cả evidence chưa chọn và confidence; chỉ loại duration keys đã định từ trước. GPU forward counters của baseline/candidate khớp trên từng cặp. SMC45 được chọn trước để kiểm phản ví dụ đổi số của batch32; thay đổi mới giữ batch4 và nguyên giá trị baseline.

Hai ca bổ sung ASM114/GEG13 cũng exact; tổng32 distinct pages/34 pairs, gồm VIX65 lặp. [known_regressions.json](known_regressions.json) và [CSV](KNOWN_REGRESSION_RESULTS.csv). Không lấy bốn lượt bổ sung làm mẫu tốc độ chính. Không sửa các chuỗi theo GT để đạt parity.

Crop benchmarkAB/BA: tất cả chữ và probability bitwise-equivalent, không nới tolerance. Unit CUDA có tie/NaN/Inf fallback; unit decoder kiểm EOS khác thời điểm, confidence sau EOS và đủ129 bước, ownership/rollback và mask không làm giới hạn token. Test double chỉ kiểm hợp đồng; OCR thật nằm trong outputs đã hash.

Baseline lịch sử: {len(original_checks)} comparisons, {summary['historical_baseline_changed']} khác. Xem strict_regression.json. Chỉ tuyên bố giữ chất lượng baseline trên tập đã kiểm; CER/WER/DSER_strict, numeric accuracy theo GT, cấu trúc bảng phaB và content recall trên GT độc lập: **NOT_EVALUATED cho identity này**. Không sửa GT, không dùng GT sửa OCR hoặc coi các chuỗi baseline là số đã được xác minh.

Các output/báo cáo V8.0 trước giữ nguyên. Đổi source/config làm identity mới, không ghi đè receipt hoặc tái dùng stage sai hash. Không chạy toànASM151 hoặc toàn1172 trang trong lần tích hợp này. Model/kiến trúc hai pha không đổi.
"""
    optimization="""# Cấu hình và rollback tối ưu thực thi pha A

Chỉ bật `vietocr_inference.gpu_token_selection: true` sau khi32 cặp exact projection và benchmark30 trang tăng tốc. `causal_mask_cache: false`, batch4, FP32, horizon/retry/DPI giữ nguyên. Cờ token=false dùng đường VietOCR gốc; API/runtime không được hỗ trợ tự dùng upstream và telemetry ghi supported=false. Không tự chuyển CPU OCR.

Hook placement là tối ưu Python độc lập, vẫn đọc parameter live và kiểm device mỗi forward. Rollback toàn bộ thay đổi code dùng ZIP baseline_source.zip + SHA manifest trước sửa; chỉ khôi phục các file của bản tối ưu sau khi worker đã thoát, kiểm hash hiện tại để tránh đè chỉnh sửa mới của người dùng. Không khôi phục toàn bộ dirty tree hoặc ghi đè output nghiên cứu. Cấu hình/tài liệu/kết quả kích hoạt cuối ở deployment_verification.json.

Đã loại khỏi hướng mặc định: batch32/64 và mixed precision có thay đổi chữ/số; KV cache thử trước chưa tăng tốc batch4 và có khác confidence; hash-dedup không giúp khi crops khác padding/góc/DPI. Không giảm DPI, token hoặc retry để đổi lấy tốc độ. E05 scheduler retry và E04 KV+SDPA chỉ tiếp tục như experiment riêng khi có proof/parity; không ghép vào bản hiện tại.

Giới hạn còn lại: full-prefix decoder và nhiều retry/orientation vẫn tạo long tail. Tối ưu hiện tại giảm overhead thực thi, không tuyên bố đã khắc phục mọi timeout hoặc đạt độ chính xác tuyệt đối. Theo dõi lỗi/VRAM và kiểm GT độc lập theo giao thức được duyệt trước nghiệm thu khoa học.
"""
    for name,text in [("PERFORMANCE_AUDIT.md",audit),("ACCURACY_REGRESSION_REPORT.md",regression),("OPTIMIZATION_PLAN.md",optimization)]:
        (out/name).write_text(text,encoding="utf-8")
    save(out/"analysis_identity.json",dict(script_sha256=sha(__file__),plan_sha256=sha(pages/"plan.json"),source_fingerprint=extraction_fingerprint(),
        source_evidence=str(evidence),snapshot_files={name:next(iter(values))for name,values in snapshot_files.items()},verified_assets=assets))
    print(json.dumps({key:summary[key]for key in ("distinct_pages","paired_comparisons","aggregate","reduction","historical_baseline_changed")},ensure_ascii=False))


if __name__=="__main__": main()
