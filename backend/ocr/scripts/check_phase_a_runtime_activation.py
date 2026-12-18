"""Exercise the actual resolved canonical config in a fresh text-worker process."""
import argparse
import copy
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"scripts")]
from benchmark_phase_a_safe_runtime import read,sha,save


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--request",type=Path,required=True)
    parser.add_argument("--pdf",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--previous-profile",action="store_true",help="Verify the pre-decoder profile explicitly")
    mode.add_argument("--before-split",action="store_true",help="Verify K/V and the wide graph only")
    mode.add_argument("--before-context",action="store_true",help="Verify the original split-graph profile")
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    request=read(args.request);config=copy.deepcopy(request["config"])
    previous=dict(causal_mask_cache=False,gpu_token_selection=True)
    wide=dict(previous,cross_attention_cache=True,cuda_graph=True)
    expected=previous if args.previous_profile else dict(wide,split_cuda_graph=not args.before_split)
    if args.before_split and "split_cuda_graph" not in config["vietocr_inference"]:
        expected=wide
    if not (args.previous_profile or args.before_split or args.before_context):
        expected.update(context_prefetch=True,context_gpu_prefix=True,context_graph_extension=True)
    assert config["vietocr_inference"]==expected
    config["docling"]["enabled"]=False
    import torch
    from ocr_pdf_io.document_view import processing_pdf
    from ocr_workers.text_page import TextPageExtractor
    from ocr_recognition.route_page import RoutePageUseCase
    from ocr_recognition.routing_policy import RoutingPolicy
    from ocr_recognition.vietocr_runtime import OptimizedVietOCRPredictor
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from ocr_runtime.fingerprint import extraction_fingerprint
    pdf_sha=sha(args.pdf)
    with processing_pdf(args.pdf,config["pdf_render_policy"],expected_sha256=pdf_sha)as(pdf,view):
        extractor=TextPageExtractor(pdf,config,pdf_sha[:16])
        audit=TorchPlacementAudit("cuda")
        audit.attach(extractor.ocr_engine._recognizer.model,"vietocr")
        try:
            predictor=extractor.ocr_engine._recognizer
            assert isinstance(predictor,OptimizedVietOCRPredictor)
            page=extractor.execute(1,len(pdf),RoutePageUseCase(RoutingPolicy(**config["native_quality"])))
            assert page.quality.errors==0
            runtime=predictor.report()
            assert runtime["supported"] and runtime["gpu_token_steps"]>0 and not runtime["causal_mask_cache"]
            if not args.previous_profile:
                assert runtime["requested"]==expected
                assert runtime["decoder"]["projected_buckets"]>0 and not runtime["decoder"]["disabled_reason"]
                assert ("split" in runtime["decoder"]) == bool(expected.get("split_cuda_graph"))
                # A short page may not reach graph warmup. Report the actual
                # replay count, which is checked on the full document receipt.
            save(args.output/"page-0001.json",page.model_dump(mode="json"))
            result=dict(status="VERIFIED_ACTUAL_INFERENCE",source_fingerprint=extraction_fingerprint(),
                        resolved_request_sha256=sha(args.request),pdf_sha256=pdf_sha,config_options=config["vietocr_inference"],
                        runtime=runtime,placement=audit.report(require_inference=True),
                        output_sha256=sha(args.output/"page-0001.json"),accuracy="NOT_EVALUATED")
            save(args.output/"activation.json",result)
            print(json.dumps(result))
        finally:
            for handle in audit.handles:handle.remove()
            extractor.close()


if __name__=="__main__":main()
