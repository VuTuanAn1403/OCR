"""Bounded Python call-cost probe, separate from official benchmark latency."""
import cProfile
import json
from pathlib import Path
import pstats
import sys
import time
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def main():
    import torch
    from PIL import Image
    from vietocr.tool.translate import resize
    from ocr_recognition.vietnamese_seq2seq_engine import VietnameseSeq2SeqEngine
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from profile_phase_a import save,sha
    root=ROOT/'scratch/phase_a_perf_20261211'
    data=json.loads((root/'baseline123_001/diagnostic/fixed_crops.json').read_text(encoding='utf-8'))
    items={r['id']:r for r in data['crops']}
    initial=next(r for r in data['calls'] if r['category']=='first_pass')
    engine=VietnameseSeq2SeqEngine(device='cuda',num_threads=2,detector=object(),variant='vgg_transformer')
    torch.set_num_threads(2)
    predictor=engine._recognizer
    ds=predictor.config['dataset']
    buckets=defaultdict(list)
    for key in initial['ids']:
        im=Image.open(items[key]['path']).convert('RGB')
        w,_=resize(*im.size,ds['image_height'],ds['image_min_width'],ds['image_max_width'])
        buckets[w].append(im)
    width,selected=max(buckets.items(),key=lambda item:(min(4,len(item[1])),item[0]))
    selected=selected[:4]
    placement=TorchPlacementAudit('cuda')
    placement.attach(predictor.model,'vietocr')
    predictor.predict_batch(selected,return_prob=True)
    torch.cuda.synchronize()
    profiler=cProfile.Profile()
    started=time.perf_counter()
    profiler.enable()
    result=predictor.predict_batch(selected,return_prob=True)
    torch.cuda.synchronize()
    profiler.disable()
    elapsed=time.perf_counter()-started
    path=root/'placement_cpu_profile.pstats'
    profiler.dump_stats(str(path))
    rows=[]
    stats=pstats.Stats(profiler)
    for (filename,line,name),(primitive,calls,self_time,cumulative,callers) in stats.stats.items():
        rows.append(dict(function=filename+':'+str(line)+':'+name,calls=calls,
                         self_cpu_seconds=self_time,cumulative_seconds=cumulative))
    rows.sort(key=lambda r:r['self_cpu_seconds'],reverse=True)
    selected_rows=rows[:30]+[r for r in rows[30:] if 'torch_placement.py' in r['function']]
    save(root/'placement_cpu_profile.json',dict(mode='CPROFILE_DIAGNOSTIC_EXCLUDED',batch=len(selected),width=width,
        script_sha256=sha(__file__),wall_seconds=elapsed,functions=selected_rows,total_function_calls=stats.total_calls,
        caveat='Self/cumulative CPU timings contain cProfile overhead; no extrapolation to full-page or unprofiled latency. Original placement hooks retained.'))
    print(json.dumps(dict(batch=len(selected),width=width,wall_seconds=elapsed,
                          hooks=[r for r in selected_rows if 'torch_placement.py' in r['function']])))
    for handle in placement.handles:handle.remove()


if __name__=='__main__':main()
