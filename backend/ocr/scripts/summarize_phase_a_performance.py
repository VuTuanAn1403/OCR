"""Export measured audit records to CSV, with explicit scope/units/overlap.

CSV files are machine-readable benchmark logs, not styled workbooks.
Missing/unmeasured fields stay blank. No fabricated baseline or acceptance.
"""
import csv
import json
from pathlib import Path
import statistics
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'scratch/phase_a_perf_20261211'
OUT=ROOT/'docs/performance/phase_a_20261211'


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def write_csv(path,rows,fields):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='raise')
        writer.writeheader()
        writer.writerows(rows)
    with path.open(encoding='utf-8-sig',newline='') as stream:
        check=list(csv.DictReader(stream))
    assert len(check)==len(rows) and list(check[0])==fields


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base=EVIDENCE/'baseline123_001'
    profile=[]
    def add(scope,component,n,wall=None,cuda=None,unit='seconds',note='',source=''):
        profile.append(dict(scope=scope,component=component,count=n,wall_seconds=wall,
                            cuda_stream_seconds=cuda,value=None,unit=unit,note=note,source=source))
    for row in read(base/'initialization.json'):
        add('cold_process',row['name'],1,row['wall_seconds'],note='Nested init timings; not cold OS file cache',source=str(base/'initialization.json'))
    for run in ('baseline123_001','e03_page123_001','virtual32_page123_001'):
        for page_file in sorted((EVIDENCE/run/'pages').glob('*.json')):
            data=read(page_file)
            for name,seconds in data['quality']['stage_seconds'].items():
                add('builtin_page_timing_'+run+'_'+page_file.stem,name,1,seconds,
                    note='Existing product timing, rounded to milliseconds; inclusive/nested spans. First cap32 sample has background CPU test contamination.',
                    source=str(page_file))
    aggregate=defaultdict(lambda:dict(count=0,wall=0.,cuda=0.,has_cuda=False))
    for row in read(base/'diagnostic/timings.json'):
        item=aggregate[row['name']]
        item['count']+=1;item['wall']+=row['wall_seconds']
        if row['cuda_stream_elapsed_ms'] is not None:
            item['cuda']+=row['cuda_stream_elapsed_ms']/1000;item['has_cuda']=True
    for name,item in aggregate.items():
        add('diagnostic_page123_excluded',name,item['count'],item['wall'],item['cuda'] if item['has_cuda'] else None,
            note='Inclusive, overlapping; CUDA stream elapsed includes host gaps. Capture inside retry spans. Not main latency.',source=str(base/'diagnostic/timings.json'))
    for row in read(base/'diagnostic/fixed_crops.json')['calls']:
        add('diagnostic_page123_recognition_group',row['category'],len(row['ids']),row['wall_seconds'],
            note='PNG capture/hash outside this recognition span. Groups disjoint; same decoder underneath.',source=str(base/'diagnostic/fixed_crops.json'))
    lineage_file=EVIDENCE/'retry_lineage.json'
    if lineage_file.exists():
        lineage=read(lineage_file)
        for key in ('original_lines','lines_with_retry','lines_without_retry','extra_crop_count'):
            add('diagnostic_page123_retry_lineage',key,lineage[key],unit='count',
                note='Original-line identity reconstructed from recorded proposals; pixel hashes/order verified',source=str(lineage_file))
    if (EVIDENCE/'cpu_replay.json').exists():
        data=read(EVIDENCE/'cpu_replay.json')
        for key,value in data['traced_segments_seconds'].items():
            add('cpu_replay_recorded_responses',key,1,value,note=data['caveat'],source=str(EVIDENCE/'cpu_replay.json'))
    if (EVIDENCE/'placement_cpu_profile.json').exists():
        data=read(EVIDENCE/'placement_cpu_profile.json')
        for item in data['functions']:
            add('cprofile_fixed_bucket_excluded',item['function'],item['calls'],item['self_cpu_seconds'],
                note='cProfile self CPU time; instrumentation overhead excluded from benchmarks',source=str(EVIDENCE/'placement_cpu_profile.json'))
    prof=read(base/'torch_profiler.json')
    for item in prof['events']:
        if item['name'] in ('cudaLaunchKernel','cudaMemcpyAsync','cudaStreamSynchronize','aten::topk','aten::softmax','aten::copy_'):
            add('torch_profiler_4crop_w512_excluded',item['name'],item['count'],item['self_cpu_us']/1e6,
                note='Self CPU from CUPTI/Profiler; CUDA column intentionally blank, device active time is a different metric',source=str(base/'torch_profiler.json'))
    for directory in sorted(EVIDENCE.iterdir()):
        resource_file=directory/'resources.jsonl' if directory.is_dir() else None
        if resource_file is None or not resource_file.exists():continue
        samples=[json.loads(line) for line in resource_file.read_text().splitlines()]
        for metric,unit,field,operation in [
            ('process_cpu_mean_one_core_scale','percent','cpu_percent_one_core_scale',statistics.mean),
            ('process_rss_peak','bytes','process_rss_bytes',max),
            ('system_ram_used_peak','bytes','system_ram_used_bytes',max),
            ('system_cpu_mean','percent','system_cpu_percent',statistics.mean)]:
            values=[r[field] for r in samples]
            profile.append(dict(scope='whole_audit_process_'+directory.name,component=metric,count=len(values),
                wall_seconds=None,cuda_stream_seconds=None,value=operation(values),unit=unit,
                note='Whole process scope, includes warmup and profiling if present; not a per-case benchmark statistic',source=str(resource_file)))
        gpu=[r['gpu'].split(',') for r in samples if 'gpu'in r]
        for metric,unit,index,operation in [('device_gpu_util_mean','percent',0,statistics.mean),('device_vram_peak','MiB',1,max)]:
            values=[float(r[index]) for r in gpu]
            if values:profile.append(dict(scope='whole_audit_process_'+directory.name,component=metric,count=len(values),
                wall_seconds=None,cuda_stream_seconds=None,value=operation(values),unit=unit,
                note='nvidia-smi whole device 5-second samples; may include desktop/background and profiler',source=str(resource_file)))
    write_csv(OUT/'PROFILING_RESULTS.csv',profile,['scope','component','count','wall_seconds','cuda_stream_seconds','value','unit','note','source'])
    rows=[]
    for directory in sorted(EVIDENCE.iterdir()):
        if not directory.is_dir():continue
        file=directory/'benchmarks.json'
        if file.exists():
            manifest=read(directory/'manifest.json')
            for row in read(file):
                contaminated=directory.name=='virtual32_page123_001' and row['repetition']==0
                parity={'baseline123_001':'BASELINE_REPEAT_PARITY','e03_page123_001':'EXACT_SEMANTIC_PARITY',
                        'virtual32_page123_001':'DIFFERENT_EVIDENCE'}.get(directory.name,'NOT_EVALUATED')
                note='Uninstrumented; original placement audit; output serialization excluded. Development measurement, not corpus acceptance.'
                if contaminated:
                    note+=' Background metadata pytest overlapped the first-page sample; exclude from clean latency comparisons.'
                rows.append(dict(kind='page',run=directory.name,case=manifest.get('experiment','baseline'),
                    repetition=row['repetition'],page=row['page'],scope='full_phase_a_page',crop_count='',
                    warm_state=row['warm_state'],cache_state=row['stage_cache'],wall_seconds=row['wall_seconds'],
                    peak_allocated_bytes=row['peak_allocated_bytes'],peak_reserved_bytes=row['peak_reserved_bytes'],
                    text_mismatches='',max_probability_delta='',threshold_crossings='',status='MEASURED',
                    measurement_validity='CONTAMINATED_BACKGROUND_CPU_TEST' if contaminated else 'UNPROFILED_DEVELOPMENT_MEASUREMENT',
                    semantic_parity=parity,manifest=str(directory/'manifest.json'),source_fingerprint=manifest['source_fingerprint'],
                    source=str(file),notes=note))
        file=directory/'results.json'
        if file.exists():
            manifest=read(directory/'manifest.json')
            for row in read(file):
                comp=row.get('comparison',{})
                rows.append(dict(kind='fixed_crop',run=directory.name,case=row['case'],repetition=row.get('repetition',''),
                    page=123,scope=row.get('scope','first'),crop_count=row.get('crop_count',''),warm_state='warm_after_whole_set_warmup',
                    cache_state=row.get('cache_state',''),wall_seconds=row.get('wall_seconds',''),
                    peak_allocated_bytes=row.get('peak_allocated_bytes',''),peak_reserved_bytes=row.get('peak_reserved_bytes',''),
                    text_mismatches=comp.get('text_mismatches',''),max_probability_delta=comp.get('max_abs_probability_delta',''),
                    threshold_crossings=json.dumps(comp['threshold_crossings'],sort_keys=True) if 'threshold_crossings'in comp else '',
                    status=row['status'],measurement_validity='FAILED' if row['status']=='FAILED' else 'UNPROFILED_DEVELOPMENT_MEASUREMENT',
                    semantic_parity='CROP_COMPARISON_ONLY',manifest=str(directory/'manifest.json'),source_fingerprint=manifest['source_fingerprint'],
                    source=str(file),notes=row.get('error','Not end-to-end; no GT; case blocks not randomized/interleaved; allocator may retain earlier-case reserved blocks')))
    if (EVIDENCE/'stage_cache_probe.json').exists():
        data=read(EVIDENCE/'stage_cache_probe.json')
        for item in data['measurements']:
            rows.append(dict(kind='stage_validation',run='stage_cache_probe',case=item['case'],repetition=item['repetition'],
                             page='',scope='151_page_text_stage_validation',crop_count='',warm_state='warm_file_cache',cache_state=item['case'],
                             wall_seconds=item['wall_seconds'],peak_allocated_bytes='',peak_reserved_bytes='',text_mismatches='',
                             max_probability_delta='',threshold_crossings='',status='VALID' if item['valid'] else 'MISS',
                             measurement_validity='READ_ONLY_VALIDATION',semantic_parity='NOT_EVALUATED',
                             source=str(EVIDENCE/'stage_cache_probe.json'),notes='Read-only cache check; not inference, not cold miss recomputation'))
    gates_file=EVIDENCE/'gates.json'
    if gates_file.exists():
        for gate in read(gates_file)['expansion_gates']:
            rows.append(dict(kind='gate',run='phase_a_audit',case=gate['name'],status=gate['status'],
                             measurement_validity='NOT_MEASURED',semantic_parity='NOT_EVALUATED',
                             source=str(gates_file),notes=gate['reason']))
    fields=['kind','run','case','repetition','page','scope','crop_count','warm_state','cache_state','wall_seconds',
            'peak_allocated_bytes','peak_reserved_bytes','text_mismatches','max_probability_delta','threshold_crossings','status',
            'measurement_validity','semantic_parity','manifest','source_fingerprint','source','notes']
    write_csv(OUT/'BENCHMARK_RESULTS.csv',rows,fields)
    summary=defaultdict(list)
    for row in rows:
        if row['kind']=='fixed_crop' and row['status']=='MEASURED':summary[(row['run'],row['case'])].append(row['wall_seconds'])
    print(json.dumps(dict(profiling_rows=len(profile),benchmark_rows=len(rows),
        crop_summary=[dict(run=run,case=case,n=len(v),mean=statistics.mean(v),median=statistics.median(v),
                           stdev=statistics.stdev(v) if len(v)>1 else None) for (run,case),v in summary.items()]),indent=2))


if __name__=='__main__':main()
