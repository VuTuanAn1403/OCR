"""Write the three narrative annexes from measured, reviewable evidence."""
import argparse
import csv
import json
import re
from pathlib import Path


def read(path):return json.loads(Path(path).read_text(encoding="utf-8"))


def number(value,places=2):
    return "NOT_EVALUATED" if value is None else f"{value:.{places}f}".replace(".",",")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args();root=args.report.resolve()
    summary=read(root/"summary.json")
    identity=read(root/"analysis_identity.json")
    evidence=Path(identity["source_evidence"])
    runtime=read(Path(summary["documents"][0]["selected_run_directory"])/"manifest.json")
    pairs=read(root/"strict_paired_regression.json")["comparisons"]
    main_pairs=[r for r in pairs if r["repetition"]==0]
    good=[r for r in main_pairs if r["successful_pair"]]
    content_changes=dict(scope="Selected current blocks/cells only, all strict paths retained separately",
        changes=[dict(document=row["document"],page=row["page"],fields=[item for item in row["differences"]
            if re.fullmatch(r"/blocks/\d+/(?:text|text_raw)|/tables/\d+/cells/\d+/text",item["path"])])
            for row in good if not row["selected_text_equal"]])
    content_path=root/"SELECTED_CONTENT_CHANGES.json"
    if content_path.exists():assert read(content_path)==content_changes
    else:content_path.write_text(json.dumps(content_changes,ensure_ascii=False,indent=2),encoding="utf-8")
    valid={(r["document"],r["page"])for r in good}
    with (root/"PROFILING_RESULTS.csv").open(encoding="utf-8-sig",newline="")as stream:profile=list(csv.DictReader(stream))
    base=summary["aggregate"]["baseline"];candidate=summary["aggregate"]["E01_virtual32"]
    n=len(good)
    failure_lines=[]
    for item in summary["failed_page_observations"]:
        failure_lines.append(f"- {item['document'].split('_')[0]} trang{item['page']}, {item['case']}, r{item['repetition']}: {number(item['wall_seconds'])}s; errors={item['errors']}, recognized_lines={item['recognized_lines']}. Output/SHA giữ trong CSV.")
    file_lines=[]
    for doc in summary["documents"]:
        file_lines.append(f"- **{doc['id'].split('_')[0]}**: {doc['successful_paired_distinct_pages']}/10 cặp hoàn tất; mean {number(doc['baseline']['mean'])}→{number(doc['candidate']['mean'])}s/trang; p95 {number(doc['baseline']['p95'])}→{number(doc['candidate']['p95'])}s; giảm quan sát {number(100*doc['observed_reduction_fraction'])}%; errors r0={doc['errors']}.")
    stage_lines=[]
    workload_lines=[]
    for case in ("baseline","E01_virtual32"):
        stages=summary["stage_totals_seconds"][case];wall=summary["aggregate"][case]["total"]
        stage_lines.append(f"- {case}: primary_ocr mean {number(stages['primary_ocr']/n)}s ({number(100*stages['primary_ocr']/wall)}% wall), fallback mean {number(stages['fallback']/n)}s ({number(100*stages['fallback']/wall)}%); tổng hai khâu {number(100*(stages['primary_ocr']+stages['fallback'])/wall)}%.")
        work=summary["workload"][case]
        workload_lines.append(f"- {case}: image-level OCR calls={work['ocr_engine_calls']}, regional views={work['regional_views']}, primary hypotheses bị regional thay thế={work['superseded_primary_hypotheses']}, diacritic attempts={work['diacritic_attempts']}, short-token attempts={work['short_token_attempts']}, module hook observations={work['module_forward_calls_delta']}.")
    resource_lines=[]
    for case in ("baseline","E01_virtual32"):
        selected=[r for r in profile if r["case"]==case and r["repetition"]=="0" and (r["document"],int(r["page"]))in valid]
        def values(component):return [r for r in selected if r["component"]==component]
        def weighted(component):
            rows=values(component);total=sum(int(r["samples"])for r in rows)
            return sum(float(r["value"])*int(r["samples"])for r in rows)/total if total else None
        def maximum(component,scale=1):
            rows=values(component)
            return max(float(r["value"])/scale for r in rows)if rows else None
        gpu_samples=sum(int(r["samples"])for r in values("gpu_device_util_mean"))
        resource_lines.append(f"- {case}: CPU process mean theo mẫu {number(weighted('cpu_process_mean'))}% (100%=một logical core); GPU device utilization {number(weighted('gpu_device_util_mean'))}%/{gpu_samples} mẫu; device VRAM peak {number(maximum('device_vram_peak_sampled'))}MiB; RSS peak {number(maximum('rss_peak_sampled',1024**3))}GiB, RAM hệ thống peak {number(maximum('system_ram_peak_sampled',1024**3))}GiB; nhiệt độ peak {number(maximum('temperature_peak'))}°C, power mean {number(weighted('power_mean'))}W.")
    # Torch peaks must cover the entire paired set rather than the slow-page subset.
    with (root/"BENCHMARK_RESULTS.csv").open(encoding="utf-8-sig",newline="")as stream:benchmark=list(csv.DictReader(stream))
    torch_lines=[]
    for case in ("baseline","E01_virtual32"):
        rows=[r for r in benchmark if r["case"]==case and r["repetition"]=="0" and (r["document"],int(r["page"]))in valid]
        torch_lines.append(f"- {case}: Torch peak allocated {number(max(int(r['peak_allocated_bytes'])for r in rows)/1024**2)}MiB, peak reserved {number(max(int(r['peak_reserved_bytes'])for r in rows)/1024**2)}MiB. Không cộng hai số này với VRAM device.")
    diagnostic_lines=[]; native_lines=[]
    for item in summary["diagnostics_excluded"]:
        components=item["components"]
        wall=lambda name:components.get(name,{}).get("wall_seconds")
        work=item.get("recognition_work",{});decode=item.get("decoding_work",{})
        text=f"- **{item['run']}**: {work.get('crop_observations','NE')} crop observations/{work.get('unique_pixel_crops','NE')} pixel crops riêng biệt; {work.get('recognize_crops_calls','NE')} lần _recognize_crops; {decode.get('translation_packs','NE')} translation packs, {decode.get('decoder_forward_calls','NE')} decoder forwards, prefix tối đa {decode.get('maximum_prefix','NE')}. Decoder wall cộng các span={number(wall('decoder'))}s, CNN={number(wall('cnn'))}s, Transformer encoder={number(wall('transformer_encoder'))}s; detector session={number(wall('detector.session_run'))}s, prepare={number(wall('detector.prepare_cpu'))}s, decode={number(wall('detector.decode_cpu'))}s."
        phases=item.get("phase_components_inclusive",{})
        text+=" Decoder theo nơi gọi: "+"; ".join(f"{name}={number(components.get('decoder',{}).get('wall_seconds'))}s"for name,components in phases.items())+"."
        logical=item.get("logical_group_work",{})
        if logical.get("physical_packs"):
            totals=logical["totals"];fraction=totals["updates_after_logical_stop"]/totals["physical_token_row_updates"]
            text+=f" Work sau logical stop: {totals['updates_after_logical_stop']}/{totals['physical_token_row_updates']} token-row updates ({number(100*fraction)}%); không phải phần trăm kernel time."
        check=item.get("paired_output_check",{})
        text+=f" So cùng case r0: text_equal={check.get('selected_text_equal')}, error_status_changed={item.get('instrumentation_changed_error_status')}; mọi diff ở diagnostic_output_regression.json."
        if item.get("instrumentation_changed_error_status"):
            text+=" **Probe bị timeout do instrumentation; không đủ đường regional/DIA, không so tổng work của probe này với candidate đầy đủ.**"
        if item.get("request_config_differences_from_benchmark"):
            text+=f" Thay đổi chỉ trong diagnostic request: {item['request_config_differences_from_benchmark']}; không đưa latency vào benchmark."
        diagnostic_lines.append(text)
        if item.get("native_ort_trace"):
            native=read(item["native_ort_trace"])
            entries=[event for event in native["events"]if any(name in event["name"]for name in ("cudaMalloc","cudaFree","cudaMemcpyAsync","cudaStreamSynchronize"))]
            native_lines.append("- "+item["run"]+": "+"; ".join(f"{event['name']} ×{event['count']}, self CPU {number(event['self_cpu_us']/1000,3)}ms"for event in entries)+".")
    repeats=summary["sentinel_repeats"]
    repeat_lines=[f"- {r['document'].split('_')[0]} trang{r['page']} {r['case']}: n={r['n']}, mean={number(r['mean'])}s, stdev={number(r['stdev'])}s, min/max đọc ở CSV (max={number(r['maximum'])}s)."for r in repeats]
    original=summary["experiment_wall_budget_seconds"]["original_controller"]
    selected=summary["experiment_wall_budget_seconds"]["selected_dataset"]
    all_attempted=summary["all_attempted_aggregate"]
    evidence_link="../../../scratch/phase_a_crosspdf_20261211_001"
    audit=f"""# Kiểm tra hiệu năng pha A trên 100 trang / 10 PDF

Đợt đo bắt đầu 11/12/2026, Asia/Bangkok. **Đã thử đúng 100 trang riêng biệt, 10 trang/PDF**, từ bộ 10 PDF/1172 trang. Baseline và E01_virtual32 là hai case lab dùng cùng weights/config; không có bản tối ưu được triển khai vào `src`. Đây là phụ lục mở rộng [audit trang 123](../phase_a_20261211/PERFORMANCE_AUDIT.md), không ghi đè báo cáo hoặc output V8.0 trước.

Runtime: {runtime['gpu']}, Torch {runtime['torch']}, CUDA {runtime['cuda']}, packages={runtime['packages']}; cudnn_benchmark={runtime['cudnn_benchmark']}, matmul_allow_tf32={runtime['matmul_allow_tf32']}. Weights FP32; upstream greedy decoding (beam search tắt); logical batch4/width gốc giữ nguyên, candidate chỉ pack physical cap32. Không giảm horizon129 hoặc stop logic của nhóm gốc.

## Kết quả và giới hạn kết luận

 Có **{n}/100 cặp r0 hoàn tất không lỗi ở cả hai case**. Trên cùng{n} trang này, mean **{number(base['mean'])}→{number(candidate['mean'])}s/trang**, median {number(base['median'])}→{number(candidate['median'])}s; p95 {number(base['p95'])}→{number(candidate['p95'])}s; giảm thời gian quan sát **{number(100*summary['observed_reduction_fraction'])}%**. Đây là tỷ lệ tổng thời gian trên cùng mẫu, không trung bình tùy ý các phần trăm, không phải tốc độ toàn1172 trang hay toàn pipeline.

**Ứng viên vẫn HOLD:** trong {n} cặp hoàn tất, selected text thay đổi trên {summary['strict_regression_summary']['successful_r0_pairs']['selected_text_changed']} trang, gồm {summary['strict_regression_summary']['successful_r0_pairs']['numeric_literal_sequence_changed']} trang đổi chuỗi số. SMC45 đổi `327:812:097` thành `327:912:097`; chưa có GT độc lập để kết luận chuỗi nào đúng. Không triển khai batch32 chỉ từ mức tăng tốc. [Chi tiết hồi quy](ACCURACY_REGRESSION_REPORT.md).

Tất cả100 attempts r0 vẫn giữ trong CSV: mean wall baseline {number(all_attempted['baseline']['mean'])}s, candidate {number(all_attempted['E01_virtual32']['mean'])}s; số lỗi={summary['errors']}. Mean attempts có cả lượt không tạo đủ OCR, **không dùng làm completed-page speedup**. Ngưỡng30/60s chỉ mô tả long tail, không phải SLA đã duyệt: {summary['latency_counts']}.

### Các lượt lỗi, không được che hoặc chạy lại đến khi pass

{chr(10).join(failure_lines) or '- Không ghi nhận processing error.'}

`inference.py::predict_image_counted` đặt soft timeout theo từng lời gọi với duration180s, ghi lỗi rồi **đợi future hoàn tất** để tránh đụng shared model. Sau đó trả danh sách rỗng. Vì vậy180s không phải hard deadline cả trang, và công việc đã chạy có thể mất khỏi selected OCR. Giữ nguyên behavior này trong cả hai case. Lỗi timeout là điểm yếu vận hành cần xử lý riêng; tăng timeout không được coi là tối ưu tốc độ.

### Theo từng PDF

{chr(10).join(file_lines)}

![Thời gian từng PDF](TIME_BY_PDF.png)

## Khâu chậm

{chr(10).join(stage_lines)}

`primary_ocr` gồm lần predict_image đầu, retry nội bộ engine **và retry_reading_regions**, không phải chỉ first pass. `fallback` là GPU OCR bổ sung diacritic/short-token, không phải CPU fallback. Timer làm tròn ms; các span diagnostic lồng nhau không được cộng như stage độc lập.

SMC35 là phản ví dụ cho việc chỉ tăng batch là đủ: baseline319,330s→candidate178,894s. Metadata đã hash cho thấy10 image-level OCR calls,1 regional view270°,117/117 giả thuyết ban đầu bị SUPERSEDED_BY_REGIONAL_GPU_INFERENCE,4 diacritic attempts ở cả hai case. Hệ thống tiêu tốn nhận dạng theo nhiều hướng/context trước khi thay kết quả bằng regional OCR. Điều này chỉ ra chỗ nghiên cứu việc batch/sắp lịch retry; không cho phép bỏ các giả thuyết hoặc guard chất lượng. [Trích metadata]({evidence_link}/metadata_findings_SMC35.json).

Số image-level calls/crop/module hooks là các đơn vị khác nhau:

{chr(10).join(workload_lines)}

Metadata đủ100 trang chỉ cho image-level calls/retry-region counters; internal crop/decoder counts chi tiết chỉ có ở diagnostic, không ngoại suy cho tất cả100 trang. `quality.recognized_lines` được tính sau regional reading, không phải số crop nhận dạng lần đầu. Diacritic attempts không đồng nghĩa số high-DPI inference calls. Module forward hooks giữ nguyên như production `phase_text.py`, không phải số lần gọi VietOCR. Model chỉ khởi tạo một lần/PDF process, dùng chung giữa hai case và các trang. Khởi tạo, crop/preprocess và I/O cần tối ưu theo số đo, không quy mọi độ chậm cho load model.

![Thời gian theo khâu](TIME_BY_STAGE.png)

## Profiling riêng, tuyệt đối không dùng làm benchmark latency

Sau khi mọi timed worker đã thoát, chọn trang có candidate fallback lớn nhất, rồi trang có candidate primary lớn nhất ở PDF khác. Chạy baseline/candidate độc lập, CUDA Events/wall timers/PyTorch Profiler chỉ ở diagnostic. Native ORT trace chỉ lấy detector call2; export trace nằm trong các parent spans nên làm tăng parent inclusive time. CUDA Events là stream interval có host gaps, không phải kernel-active time/occupancy. Counts của logical lifetime chỉ là work counts.

{chr(10).join(diagnostic_lines)}

Native ORT detector call2 cho thấy các chi phí sau, không phải decoder hoặc toàn trang:

{chr(10).join(native_lines)}

Allocation/free quan sát ở probe này ở thang mili giây; chưa có bằng chứng nó giải thích long tail hàng trăm giây. `cudaMemcpyAsync` self CPU có thể bao gồm chờ, không phải phép đo bandwidth. Call2 trên hai trang này là regional reading sau retry vùng, không phải luôn là high-DPI diacritic. Không bỏ memory guard/arena shrinkage chỉ từ việc thấy allocation, không gọi CUDA stream interval là kernel busy.

SMC35 candidate có349 crop observations ở lời gọi nhận dạng đầu (đã gồm các hướng crop), không phải349 dòng đầu ra. Line-context tạo1419 crop observations qua10 lần gọi; còn regional, long-line và diacritic. SGN113 có250 crop observations đầu và823 line-context observations. Cả hai probe không thấy pixel crop trùng hoàn toàn, nên hash-dedup đơn thuần chưa có gain được chứng minh; cùng vùng với góc/padding/DPI khác là phép thử khác. Prefix vẫn có thể tới129, và physical pack phải chờ nhóm dài hơn: ưu tiên scheduler retry và decoder, không giảm horizon/retry để tăng tốc.

Chi tiết theo initial_full_image/regional_reading/supplementary_region, preprocessing, CNN, encoder, decoder, detector và retry nằm ở [PROFILING_RESULTS.csv](PROFILING_RESULTS.csv), [summary](summary.json). Kiểm text/evidence/error status của diagnostic với chính case r0 ở [diagnostic_output_regression.json](diagnostic_output_regression.json). SMC35 baseline ở timeout180 bị instrumentation đổi control flow; giữ probe đó và bổ sung request riêng timeout1800 để quan sát đủ đường chạy. Chỉ request chẩn đoán này đổi thời hạn, benchmark100 trang giữ180s. Không dùng tổng work của probe không hoàn tất để suy số crop baseline đầy đủ.

## Tài nguyên và cold/warm

Mẫu CPU/RAM mỗi1s, GPU device mỗi5s, lọc theo wall window của cùng{n} cặp r0. Mean dưới đây có trọng số theo số mẫu; GPU là toàn device, có thể có desktop, không chứng minh GPU độc quyền hoặc CPU bottleneck. Trang rất nhanh có thể không trúng mẫuGPU; thiếu mẫu không thay bằng0.

{chr(10).join(resource_lines)}

{chr(10).join(torch_lines)}

Cold start được giữ riêng trong CSV/initialization.json, không trộn vào mean r0. Một whole-page baseline warmup/PDF loại khỏi benchmark. Candidate shapes/allocator vẫn có first-use cost; không kiểm soát OS cold cache. Tất cả stage-cache miss. Original controller wall {number(original['wall'])}s gồm cold/init {number(original['cold_boot_to_ready_including_validation'])}s, warmup {number(original['excluded_warmups'])}s và240 raw observations {number(original['all_240_raw_observations_including_interruption'])}s; remainder chưa quy nguyên nhân {number(original['unattributed_remainder_startup_teardown_serialization_and_other_gaps'])}s. Không gọi toàn remainder là I/O.

Dataset đã review continuity giữ240 observations, gồm200 r0 attempts và40 sentinel repeats; tổng wall selected observations {number(selected['all_240_observations_including_failed_attempts'])}s. Tổng thực chạy timed observations={summary['experiment_wall_budget_seconds']['total_executed_timed_observations']}, vì còn24 SGN original đã quarantine. Queue-wait của controller rerun chồng thời gian main nên không cộng hai lần.

## Khoảng gián đoạn SGN và phép đo lại

Original SGN113 baseline raw wall5414,302s chứa gap sampler5276,157s từ18:05:51 đến19:33:47. Người dùng xác nhận **có ngủ hoặc đóng nắp** trong khoảng này; mẫu CPU process đầu trở lại0,0%. Windows power events được hỏi chưa xác minh độc lập OS transition. Không coi gap là OCR compute liên tục; không tự trừ88phút để dựng latency đã sửa.

Giữ toàn24 observations original trong [QUARANTINED_OBSERVATIONS.csv](QUARANTINED_OBSERVATIONS.csv) và raw evidence. Đo lại toàn phiên10 trang SGN bằng nguyên worker/plan/warmup/order/repeats trong thư mục mới; chọn replacement theo [run_selection.json]({evidence_link}/run_selection.json). Mọi selected session phải có maximum resource gap≤30s. Request giữ máy thức chỉ tạm thời trong đợt đo, không sửa power plan; trạng thái release ghi ở keep_awake_state.json. Thời gian thực tế người dùng chờ vẫn được ghi nhận, không xóa dấu khoảng gián đoạn.

## Độ ổn định và tái lập

100 trang được chọn uniform không hoàn lại, seed từ SHA256 của PDF và salt cố định trước OCR. Nguồn/config/model/runtime/harness được hash trong manifest. R0 thứ tự AB/BA cân bằng5/5 mỗi PDF; sentinel là mục giữa danh sách đã sort. Sai mô tả trong frozen plan: code sentinel thực tế BA/BA/AB, không reverse mỗi lượt; giữ plan/hash và ghi erratum này.

{chr(10).join(repeat_lines)}

Chỉ10 sentinels có3 cặp; không nói cả100 trang đã được đo lặp3 lần hoặc suy nghiệm thu thống kê từ n=3. P95 là nearest-rank trên mẫu mô tả, không phải confidence interval. Same-case output stability giữ ở [repeat_determinism.json](repeat_determinism.json).

## Bằng chứng và kiểm chứng

[Plan/evidence]({evidence_link}/plan.json), [BENCHMARK_RESULTS.csv](BENCHMARK_RESULTS.csv), [PAIRED_PAGE_RESULTS.csv](PAIRED_PAGE_RESULTS.csv), [hồi quy](ACCURACY_REGRESSION_REPORT.md), [kế hoạch tối ưu](OPTIMIZATION_PLAN.md). Source fingerprint `{summary['source_fingerprint']}`; không đổi `src`, model/lock, DPI180/retry300–400, horizon129, GT hoặc output lịch sử. PhaseB Docling/export không chạy trong phép đo này. Artifact/coverage/frozen-hash check riêng: [final_verification.json]({evidence_link}/final_verification.json); kết quả test metadata và final source snapshot ở nhật ký phiên. PASS artifact không chứng minh CER/WER/DSER/accuracy.
"""
    strict=summary["strict_regression_summary"]
    changed=[r for r in good if not r["selected_text_equal"]]
    changed_lines=[f"- {r['document'].split('_')[0]} trang{r['page']}: text_equal={r['selected_text_equal']}, numeric_literal_sequence_equal={r['numeric_literal_sequence_equal']}, strict differences={r['strict_difference_count']}; xem output và SHA trong strict_paired_regression.json."for r in changed]
    regression=f"""# Hồi quy chính xác — phụ lục100 trang

Đợt đo11/12/2026. **Promotion=HOLD; independent GT accuracy=NOT_EVALUATED**. Đây là so sánh paired artifacts cùng input/config/model/source, không dùng GT sửa đầu ra và không biến confidence thành accuracy. Không thay trạng thái khoa học trong registry.

## Phạm vi

100 attempted pairs r0, {n} successful pairs;120 comparisons gồm20 sentinel repeat pairs;240 selected observations. Giữ các failed attempts và24 interrupted SGN observations riêng. {summary['errors']} là processing errors r0, không phải CER hoặc số ký tự sai. So sánh tốc độ của pair có errors bị đặt null; không che lỗi bằng bỏ CSV.

## So sánh nghiêm ngặt

Projection gốc giữ text_raw/selected text, hypotheses, confidence, bbox/order, tables/evidence/review/provenance. Chỉ loại các duration keys có tên đã định trong compare_phase_a_performance_outputs.py. Không nới tolerance, normalize chữ/số hoặc bỏ confidence sau khi xem kết quả.

`page.raw_text` chưa được điền ở pha A; bằng nhau ở trường rỗng này không chứng minh text parity. `selected_text_equal` so chính xác chuỗi `text`/`text_raw` của các blocks đã chọn và caption/text của cells trong tables theo thứ tự artifact; Markdown và toàn bộ projection được so riêng. Phân tích nháp dùng page.raw_text được giữ trong evidence/drafts, đã thay bằng phép so có nội dung mà không chạy lại/sửa OCR. CSV ghi riêng page_raw_text_characters và selected_content_characters.

{chr(10).join(f"- **{name}**: {value['pairs']} cặp; {value['strict_changed_pairs']} cặp có strict differences; selected text khác trên {value['selected_text_changed']} cặp, Markdown {value['markdown_changed']}, tables {value['tables_changed']}, chuỗi numeric literal {value['numeric_literal_sequence_changed']}. Tổng {value['difference_count']} field differences; {value['confidence_probability_difference_count']} probability-confidence fields, độ lệch tuyệt đối lớn nhất {number(value['maximum_confidence_probability_abs_delta'],6)}."for name,value in strict.items())}

Số strict differences là số field paths khác nhau, có thể lặp cùng hypothesis qua evidence copies; không phải số dòng/ký tự sai. Một sai khác FP32/confidence hoặc hypothesis dự phòng chưa tự chứng minh CER/WER giảm, nhưng cần đánh giá ảnh hưởng tới tuyến retry/ngưỡng/review. Exact parity là diagnostic gate; không tự thay biên non-inferiority chất lượng được duyệt.

### Selected text thay đổi trong các cặp không lỗi

{chr(10).join(changed_lines)or '- Không ghi nhận selected raw text thay đổi trong các successful pairs.'}

Ví dụ từ [SELECTED_CONTENT_CHANGES.json](SELECTED_CONTENT_CHANGES.json): ASM114 đổi khoảng trắng `III.`→`III .`; GEG13 đổi cell text `CVnày`→`CV này`; SMC45 đổi block48 `327:812:097`→`327:912:097` và một chuỗi chữ ở block140. Đây là thay đổi nội dung được giữ nguyên để review; chưa có GT độc lập xác định số nào đúng. SMC45 là sentinel: các lần lặp cùng case giữ exact projection, nên thay đổi giữa hai case cũng xuất hiện ở các lượt lặp.

Các failed baseline/candidate có selected text khác do không hoàn tất được báo riêng trong PERFORMANCE_AUDIT.md, không gán chúng thành tác động thuần của physical batching lên nhận dạng đúng/sai. Confidence probability chỉ gồm field confidence hoặc hậu tố _confidence có hai giá trị trong[0,1]; các confidence sample/count fields vẫn giữ trong strict differences nhưng không gọi chênh lệch155 mẫu là chênh lệch xác suất.

Numeric literal sequence dùng protected_numeric_fragments trên từng block text_raw (fallback text), rồi caption/cell text của tables theo thứ tự artifact; giữ nguyên literal, không normalize hoặc suy reading order toàn trang giữa block và table. Đây là kiểm bảo toàn chuỗi số, không thay numeric accuracy theo ô/ngữ cảnh hoặc numeric guard đầy đủ. Tables ở đây chỉ là artifacts pha A, không phải kết quả bảng pha B. Retry input targets DIA/short khác trên {summary['supplementary_retry_input_targets_changed_pages']} trang r0; tất cả hypotheses/regions vẫn được kiểm trong strict projection.

## Lặp cùng case và tác động instrumentation

Same-case sentinel checks: {summary['repeat_output_stability']}. Đọc [repeat_determinism.json](repeat_determinism.json) trước khi quy mọi sai khác cho thay đổi batch. Diagnostics được đối chiếu với chính case r0 ở [diagnostic_output_regression.json](diagnostic_output_regression.json); serialization nonfinite tagged chỉ dùng ghi quan sát, không sửa tensor/confidence suy luận.

## Chưa nghiệm thu

CER, WER, DSER_strict, độ chính xác số liệu theo ô, cấu trúc bảng cuối và content recall: **NOT_EVALUATED cho identity/ứng viên này trên GT độc lập**. Chưa có hồ sơ threshold/non-inferiority được duyệt tương ứng; không nâng nhãn AI_DRAFT thành gold. Không dùng text parity để tuyên bố đạt các chỉ số đó. Baseline tự có processing timeout là điểm yếu cần xử lý và không được dùng làm chuẩn chất lượng hoàn hảo.

Giữ5 báo cáo audit trước, output V8.0/GT/weights/locks và source sản phẩm nguyên vẹn. Trạng thái toàn151 ASM/1172 trang không được suy từ mẫu100. [Verifier cuối]({evidence_link}/final_verification.json) chỉ chứng nhận coverage, identity, hashes/CUDA observations và việc giữ lỗi; không phải biên bản promote. Test metadata/JUnit/source snapshot xem [nhật ký phiên](../../../scratch/dev_sessions/20261211-phase-a-crosspdf/session.md).
"""
    plan=f"""# Kế hoạch tối ưu sau phép đo100 trang

Đợt11/12/2026. Căn cứ: [audit](PERFORMANCE_AUDIT.md), [số đo](BENCHMARK_RESULTS.csv), [profiling](PROFILING_RESULTS.csv), [hồi quy](ACCURACY_REGRESSION_REPORT.md). Chưa sửa kiến trúc chính, source/weights/môi trường sản phẩm. Phần nghiên cứu mã nguồn mở, phiên bản/commit/hash/giấy phép và ma trận E01–E07 trước được giữ ở [audit upstream](../phase_a_20261211/PERFORMANCE_AUDIT.md) và [kế hoạch gốc](../phase_a_20261211/OPTIMIZATION_PLAN.md); không gọi các nhánh chưa đo trên100 trang là đã chứng minh tăng tốc.

## Ưu tiên từ bằng chứng

1. **E05 — batch retry theo vòng và khung nguồn.** Với trang có regional orientation, đo riêng initial/full-image, regional và DIA/short. SMC35 có117 hypotheses đầu bị thay bởi vùng270°; nghiên cứu gom các crop cùng stage/width từ nhiều ROI rồi trả kết quả về đúng bbox/DPI/source IDs/logical group. Giữ mọi góc, context padding, numeric/diacritic guards, hypotheses và cơ chế review. Không đơn giản tắt retry hoặc bỏ toàn first-pass khi chưa có bằng chứng chất lượng. Detector input batch/shape phải theo metadata ONNX thực tế; batch recognition không đồng nghĩa model detector hỗ trợ batchN.
2. **E04 — decoder KV cache, đo với physical batch phù hợp.** Tái dùng helper MinerU-VietOCR đã pin theo giấy phép đã kiểm; baseline đã chạy fused SDPA, helper attention thủ công có thể mất lợi thế kernel. Giữ weights/model, horizon129, logical lifetime và công thức confidence kể cả token sau EOS. Ưu tiên thử KV với SDPA ở batch4/16/32 trên cùng crops của các trang chậm; tách CNN/encoder/decoder/launch/copy. Kết quả KV batch4 cũ chưa nhanh hơn; chưa hứa speedup trên RTX2050 hay suy từ GPU khác.
3. **E01/E02 — physical batching và width packing.** E01_virtual32 giảm quan sát {number(100*summary['observed_reduction_fraction'])}% trên{n} successful pairs nhưng vẫn có long tail/quality hold. Giữ group batch4/width/stop gốc, chỉ ghép physical packs; kiểm số work sau logical stop trước thử compaction. Batch8/16/32/64 và width bucketing phải là cờ độc lập; đo peak VRAM/OOM. Không gọi test53 crop là đã thử physical batch64 thật. Compaction đổi batch shape có thể đổi số FP32, phải paired regression/GT; không bỏ probability evidence.
4. **E03 — giảm CPU↔GPU sync/copy trong hot loop.** Prior probe cho thấy tạo/copy causal mask và auto-causal scalar sync mỗi prefix, nhưng chi phí probe nhỏ hơn decoder tổng. Baseline đã dùng fused attention. Cache mask theo device/dtype/size và explicit causal hint chỉ sau kiểm semantics/API tại runtime đã pin. E03 copy-last-logit cũ parity đạt nhưng chưa tăng tốc cả trang ở batch4; có thể thử độc lập ở physical batch lớn, không công bố gain chưa đo. Không đổi CPU/GPU top-k/tie-breaking chung với thay đổi khác.
5. **E07 — cache/checkpoint đúng identity.** Crop pixel trùng không đủ làm recognition-cache key: còn logical membership/stop/model/config/preprocess và lựa chọn FP32. Reuse cả lời gọi hoàn toàn giống sau paired evidence; không coi padding/góc/DPI khác là trùng. Preprocess cache cũ chưa có lợi ích vượt dao động. Checkpoint/resume mới phải atomic, có page ordinal/checksum và source/model/config/runtime/PDF/experiment identity, crash/cancel tests; không dùng partial chưa seal làm output hoàn chỉnh.
6. **E06 — giữ FP32.** FP16/BF16 cũ có phản ví dụ chữ và chậm hơn trên hardware này. Không thử triển khai diện rộng chỉ vì GPU hỗ trợ; không giảm DPI/token/retry để tạo số đẹp.
7. **Vận hành — deadline, sleep và quan sát tiến độ.** Giữ sự thật về soft timeout/drain/empty OCR và số failure trên100 trang. Thí nghiệm xử lý timeout cần tách khỏi tối ưu model; kiểm không có inference chồng trên shared model, không mất text âm thầm, checkpoint/pid cleanup đúng. Phát hiện sampler discontinuity và báo trạng thái tạm dừng; user đã xác nhận sleep/lid close ở SGN, không gán88phút này cho decoder. Request keep-awake chỉ trong job, trả lại khi kết thúc, không thay power plan.

## ONNX Runtime / TensorRT và chi phí tích hợp

Detector đã dùng ORT CUDA với memory guard/arena shrinkage. Native diagnostic tách prepare/session/decode và trace allocation/sync; chỉ cân nhắc tuning khi trace chứng minh chi phí, đồng thời giữ VRAM headroom khi VietOCR/layout resident. Không tự bỏ shrinkage/memory cap hoặc bật CPU fallback. Metadata providers/input shapes nằm trong detector_runtime.json của diagnostic.

Xuất decoder KV/greedy sang ONNX hoặc TensorRT là nhánh sau PyTorch parity, không chỉ xuất CNN ít thời gian. Cần dynamic shapes/token state, IO binding, engine/cache key theo GPU/runtime/weights, kiểm Unicode/số/confidence và ngưỡng; chi phí tích hợp/bảo trì cao hơn thay đổi nhỏ trong hot loop. VietOCR Apache2, ORT MIT, MinerU/fork và TensorRT binary có điều kiện riêng theo hồ sơ đã pin; không suy giấy phép fork từ tên upstream. Không tải weights, chạy installer/remote code hoặc sửa worker lock trong phiên này.

## Giao thức mỗi experiment và rollback

- Bật đúng một cờ mặc định tắt, giữ nguyên model weights/DPI/horizon/retry/two-phase; output thư mục mới, hash trước/sau, nguồn lab snapshot. Context manager khôi phục hàm/batch khi thoát kể cả exception; `src` không import experiment.
- Cố định page/crops, baseline/candidate warm state rõ ràng, AB/BA, tối thiểu3 lượt khi đánh giá ổn định; cold start, cache miss/hit tách riêng. Không chạy tests/profiler/GPU jobs khác cùng timed worker. Detailed profiler/CUDA Events/capture ở run riêng.
- Kiểm regression toàn selected/unselected evidence, numeric guard, retry/review và CER/WER/DSER/numeric/table/content recall theo GT độc lập và biên được duyệt. Strict field differences không tự bằng lỗi nhận dạng, cũng không bị xóa để ép pass.
- Yêu cầu mới của người dùng cho phép **100 trang diagnostic**, không promote candidate còn hold và không vượt cổng chất lượng để chạy full ASM151. Panel3/10/30/151 trong hồ sơ gốc vẫn chưa là nghiệm thu ứng viên. Chỉ mở full151 khi đủ cổng sơ bộ/chất lượng; không nhân time mẫu thành tuyên bố đã đo toàn corpus.
- Rollback hiện tại là thoát harness/cờ mặc định tắt. Không có patch kiến trúc chính hoặc deployment cần khôi phục; không ghi đè output/báo cáo V8.0 cũ. Đề xuất thay đổi main phải có diff cụ thể, benchmark mới và hồ sơ hồi quy trước khi duyệt.
"""
    for name,content in [("PERFORMANCE_AUDIT.md",audit),("OPTIMIZATION_PLAN.md",plan),("ACCURACY_REGRESSION_REPORT.md",regression)]:
        # Keep prose spacing readable without altering code identifiers or evidence.
        for before,after in [("phụ lục100","phụ lục 100"),("phép đo100","phép đo 100"),("Đợt đo11","Đợt đo 11"),
                             ("trang123","trang 123"),("trang{","trang {"),("cùng97","cùng 97"),
                             ("toàn1172","toàn 1172"),("toàn151","toàn 151"),("tất cả100","tất cả 100"),
                             ("Tất cả100","Tất cả 100"),("và24","và 24"),("gồm200","gồm 200"),("và40","và 40"),
                             ("Giữ5","Giữ 5"),("Chỉ10","Chỉ 10"),("trên100","trên 100"),("trên97","trên 97"),
                             ("mẫu100","mẫu 100"),("benchmark100","benchmark 100")]:
            content=content.replace(before,after)
        path=root/name
        if path.exists():raise ValueError("Narrative already exists; review changes explicitly: "+str(path))
        path.write_text(content,encoding="utf-8")
    print(json.dumps(dict(report=str(root),narratives=3,successful_pairs=n),ensure_ascii=False))


if __name__=="__main__":main()
