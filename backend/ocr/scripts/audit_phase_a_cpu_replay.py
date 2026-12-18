"""Measure crop/selection CPU code using recorded model responses, never GT.

This is explicitly CPU_REPLAY, not new OCR, not a latency improvement claim.
Every proposed crop must match the fixed-pixel manifest in order.
"""
import hashlib
import inspect
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT/"scripts")]


def main():
    from PIL import Image
    import cv2
    from ocr_pdf_io.document_view import processing_pdf
    from ocr_pdf_io.pdf_renderer import PDFRenderer
    from ocr_recognition.detection_evidence import input_image_identity
    from ocr_recognition.vietnamese_seq2seq_engine import VietnameseSeq2SeqEngine
    from phase_a_perf_lab import pixel_key
    from profile_phase_a import save, sha
    root=ROOT/"scratch/phase_a_perf_20261211"
    baseline=root/"baseline123_001"
    request=json.loads((ROOT/".cache/v62-jobs/7f906e0d402b5b72a87d6cc45efceb76943eabea2f62f2eee828035e81a88ec8/request.json").read_text(encoding="utf-8"))
    page=json.loads((baseline/"diagnostic/page-0123.json").read_text(encoding="utf-8"))
    crops=json.loads((baseline/"diagnostic/fixed_crops.json").read_text(encoding="utf-8"))
    snapshot=page['metadata']['primary_text_detection']
    calls=[c for c in crops['calls'] if c['category']!='retry.diacritic']
    cv2.setNumThreads(2)
    with processing_pdf(request['pdf'],request['config']['pdf_render_policy'],expected_sha256=request['identity']['pdf']) as (doc,_):
        image=PDFRenderer(doc).render_page(123,dpi=180)
    assert input_image_identity(image)==snapshot['input_image']
    class Detector:
        def __call__(self,*a,**kw):
            assert kw==dict(use_cls=False,use_rec=False)
            return [d['polygon'] for d in snapshot['detections']],None
    engine=object.__new__(VietnameseSeq2SeqEngine)
    engine._detector=Detector()
    engine.recognition_context=True
    engine.horizontal_180_retry_threshold=.9
    geometry=page['metadata']['orientation_geometry']
    engine.frame_orientation_hint={'clockwise_degrees':0} if geometry['upright'] else None
    current=[0]
    callback_cost=[0.]
    def replay(images):
        t=time.perf_counter()
        call=calls[current[0]]
        assert [pixel_key(i) for i in images]==call['ids'],f"Crop mismatch at group {current[0]}"
        current[0]+=1
        callback_cost[0]+=time.perf_counter()-t
        return list(call['texts']),list(call['probabilities'])
    engine._recognize_crops=replay
    rows=[]
    for rep in range(3):
        current[0],callback_cost[0]=0,0.
        started=time.perf_counter()
        result=engine.predict_image(image)
        elapsed=time.perf_counter()-started
        assert current[0]==len(calls)
        rows.append(dict(repetition=rep,wall_seconds=elapsed,verification_callback_seconds=callback_cost[0],
                         cpu_algorithm_seconds=elapsed-callback_cost[0],lines=len(result)))
    fn=VietnameseSeq2SeqEngine.predict_image
    source,start=inspect.getsourcelines(fn)
    crop_begin=start+next(i for i,l in enumerate(source) if l.strip()=='boxes_and_crops = []')
    crop_end=start+next(i for i,l in enumerate(source) if 'recognized_texts, recognized_probs = self._recognize_crops(pil_crops)' in l)
    format_begin=start+next(i for i,l in enumerate(source) if l.strip()=='results = []')
    segments={'crop_assembly':0.,'format_postprocess':0.,'recognition_and_retry_orchestration':0.,'detect_setup':0.}
    previous=[None,None]
    def category(line):
        if crop_begin<=line<crop_end:return 'crop_assembly'
        if line>=format_begin:return 'format_postprocess'
        if line>=crop_end:return 'recognition_and_retry_orchestration'
        return 'detect_setup'
    def local(frame,event,arg):
        now=time.perf_counter()
        if event in ('line','return'):
            if previous[0] is not None:segments[category(previous[0])]+=now-previous[1]
            previous[:]=[frame.f_lineno,now]
        return local
    def trace(frame,event,arg):
        return local if frame.f_code is fn.__code__ else None
    current[0],callback_cost[0]=0,0.
    sys.settrace(trace)
    try:result=engine.predict_image(image)
    finally:sys.settrace(None)
    segments['recognition_and_retry_orchestration']-=callback_cost[0]
    output=root/'cpu_replay.json'
    save(output,dict(mode='CPU_REPLAY_FIXED_MODEL_RESPONSES',script_sha256=sha(__file__),
                     source_sha256=sha(inspect.getsourcefile(fn)),fixed_crops_sha256=sha(baseline/'diagnostic/fixed_crops.json'),
                     repetitions=rows,traced_segments_seconds=segments,
                     traced_verification_callback_seconds=callback_cost[0],
                     caveat='Includes tracing overhead in segment timings. No GPU inference; recorded responses only. Not a main benchmark.'))
    print(output)
    print(json.dumps(dict(rows=rows,segments=segments)))


if __name__=='__main__':main()
