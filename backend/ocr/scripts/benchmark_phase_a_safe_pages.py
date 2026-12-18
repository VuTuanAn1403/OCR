"""Staged 3/10/30-page paired benchmark of conservative production execution."""
import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from benchmark_phase_a_safe_runtime import read, sha, save


def prepare(parent, output, options):
    from ocr_runtime.fingerprint import extraction_fingerprint
    source = read(parent)
    output.mkdir(parents=True, exist_ok=False)
    # First/middle/last spread, plus the known numeric and orientation probes.
    pages = dict(ASM=[10,70,123], CLL=[5,80,116], COM=[5,56,102], EVF=[10,24,77], GEG=[10,35,70],
                 HDC=[5,89,154], LEC=[4,38,106], SGN=[9,103,113], SMC=[35,45,72], VIX=[5,65,109])
    first = dict(ASM=123, SGN=113, SMC=45)
    middle = dict(ASM=123, CLL=80, COM=56, EVF=24, GEG=35, HDC=89, LEC=38, SGN=113, SMC=45, VIX=65)
    documents = []
    for index, item in enumerate(source["documents"]):
        name = item["id"].split("_")[0]
        documents.append(dict(id=item["id"], index=index, pdf=item["pdf"], pdf_sha256=item["pdf_sha256"],
                              request=item["request"], request_sha256=sha(item["request"]), pages=pages[name],
                              gate3=[first[name]] if name in first else [],
                              gate10=[middle[name]] if name not in first else [],
                              gate30=[p for p in pages[name] if p != middle[name]],
                              repeat_page=65 if name=="VIX" else None))
    plan = dict(schema="safe-runtime-paired-pages-v1", parent_plan=str(parent.resolve()), parent_plan_sha256=sha(parent),
                source_fingerprint=extraction_fingerprint(), options=options, documents=documents,
                gates=[3,10,30], cases=["baseline","candidate"], baseline_audit_source="baseline_source.zip",
                protocol="One r0 pair/page, 30 distinct pages; VIX65 has two extra pairs. Each process one excluded baseline warmup, old first sampled page. AB/BA balanced within each two-page gate30 block. Full strict projection parity required at every gate; not independent GT acceptance.")
    save(output / "plan.json",plan)
    print(json.dumps(dict(plan=str(output/"plan.json"), pages=30, options=options)))


def worker(plan_path, document_id, gate, output):
    from ocr_runtime.fingerprint import extraction_fingerprint, source_files
    plan = read(plan_path)
    assert plan["source_fingerprint"] == extraction_fingerprint()
    document = next(d for d in plan["documents"] if d["id"]==document_id)
    pages = document["gate"+str(gate)]
    assert pages
    output.mkdir(parents=True, exist_ok=False)
    request = read(document["request"])
    assert sha(document["request"])==document["request_sha256"]
    assert sha(document["pdf"])==document["pdf_sha256"]
    assets = {name:value for name,value in request["model_hashes"].items()
              if "vietocr" in name.lower() or "inference.onnx" in name or name.endswith("runtime-models.json")}
    assets.update(request["lock_hashes"])
    for name,value in assets.items(): assert sha(name)==value, name
    sealed = ROOT / "scratch/phase_a_safe_runtime_20261211_001/baseline_source.zip"
    namespace = {"__name__":"sealed_original_placement"}
    with zipfile.ZipFile(sealed) as archive:
        exec(compile(archive.read("src/ocr_runtime/torch_placement.py"),str(sealed),"exec"),namespace)
    with zipfile.ZipFile(output/"source_snapshot.zip","x",zipfile.ZIP_DEFLATED) as archive:
        for path in [*source_files(), ROOT/"config/profiles.yaml", Path(__file__)]:
            archive.write(path,path.relative_to(ROOT).as_posix())
    import torch
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from ocr_recognition.vietocr_runtime import configure_predictor, OptimizedVietOCRPredictor
    from ocr_pdf_io.document_view import processing_pdf
    from ocr_workers.text_page import TextPageExtractor
    from ocr_recognition.route_page import RoutePageUseCase
    from ocr_recognition.routing_policy import RoutingPolicy
    from benchmark_phase_a_crosspdf import Resources
    from compare_phase_a_performance_outputs import projection, differences
    config = copy.deepcopy(request["config"])
    config["docling"]["enabled"] = False
    config.pop("vietocr_inference",None)
    save(output/"config.json",config)
    manifest = dict(status="RUNNING", pid=os.getpid(), started_unix=time.time(), document=document_id, gate=gate,
                    plan_sha256=sha(plan_path), source_fingerprint=extraction_fingerprint(), options=plan["options"],
                    files=assets, source_snapshot_sha256=sha(output/"source_snapshot.zip"),
                    baseline_source_sha256=sha(sealed), torch=torch.__version__, gpu=torch.cuda.get_device_name(),
                    timing="Unprofiled synchronized wall; original FP32, batch4, horizon/retries/DPI. I/O and model load excluded. Old hooks baseline, new hooks candidate.")
    save(output/"manifest.json",manifest)
    rows = []; comparisons = []
    parent_doc = next(d for d in read(Path(plan["parent_plan"]))["documents"]if d["id"]==document_id)
    with Resources(output/"resources.jsonl"):
        started = time.perf_counter()
        with processing_pdf(document["pdf"],config["pdf_render_policy"],expected_sha256=document["pdf_sha256"]) as (pdf, view):
            extractor = TextPageExtractor(pdf,config,document["pdf_sha256"][:16])
            router = RoutePageUseCase(RoutingPolicy(**config["native_quality"]))
            save(output/"initialization.json",dict(seconds=time.perf_counter()-started))
            def execute(page_num, repetition, case, excluded=False):
                extractor.ocr_engine._recognizer = configure_predictor(extractor.ocr_engine._recognizer,plan["options"]if case=="candidate"else {})
                audit = (TorchPlacementAudit if case=="candidate"else namespace["TorchPlacementAudit"])("cuda")
                audit.attach(extractor.ocr_engine._recognizer.model,"vietocr")
                try:
                    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
                    began = time.time(); tick = time.perf_counter()
                    page = extractor.execute(page_num,len(pdf),router)
                    torch.cuda.synchronize(); elapsed = time.perf_counter()-tick
                    result = page.model_dump(mode="json")
                    name = f"{case}_r{repetition}_p{page_num:04d}.json"
                    save(output/name,result)
                    recognizer = extractor.ocr_engine._recognizer
                    row = dict(document=document_id,page=page_num,repetition=repetition,case=case,excluded=excluded,
                               seconds=elapsed,started_unix=began,finished_unix=time.time(),errors=page.quality.errors,
                               recognized_lines=page.quality.recognized_lines,stage_seconds=page.quality.stage_seconds,
                               placement=audit.report(require_inference=bool(page.quality.recognized_lines)),
                               runtime=recognizer.report()if isinstance(recognizer,OptimizedVietOCRPredictor)else {"active":"upstream"},
                               peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                               output=str((output/name).resolve()),output_sha256=sha(output/name))
                    rows.append(row); save(output/"benchmarks.json",rows)
                    print(json.dumps({k:row[k]for k in ("document","page","case","repetition","seconds","errors","excluded")}),flush=True)
                    return result
                finally:
                    for handle in audit.handles: handle.remove()
            try:
                execute(parent_doc["pages"][0],-1,"baseline",True)
                tasks = [(p,0)for p in pages]
                if document["repeat_page"]in pages: tasks.extend((document["repeat_page"],r)for r in (1,2))
                for index,(page_num,repetition) in enumerate(tasks):
                    values = {}
                    order = ["baseline","candidate"]if (document["index"]+index)%2==0 else ["candidate","baseline"]
                    for case in order: values[case]=execute(page_num,repetition,case)
                    delta = list(differences(projection(values["baseline"]),projection(values["candidate"])))
                    comparison = dict(document=document_id,page=page_num,repetition=repetition,
                                      errors={c:values[c]["quality"]["errors"]for c in order},strict_equal=not delta,
                                      differences=delta)
                    comparisons.append(comparison); save(output/"comparisons.json",comparisons)
                    if delta or any(comparison["errors"].values()):
                        manifest["quality_gate"]="FAILED_OR_INCOMPLETE"; break
            finally:
                extractor.ocr_engine._recognizer = configure_predictor(extractor.ocr_engine._recognizer)
                extractor.close()
    manifest.update(status="COMPLETED",finished_unix=time.time(),final_source_fingerprint=extraction_fingerprint(),
                    quality_gate=manifest.get("quality_gate","EXACT_PARITY"))
    from phase_a_crosspdf_selection import resource_continuity
    manifest["resource_continuity"] = resource_continuity(output)
    if not manifest["resource_continuity"]["uninterrupted_at_30_second_threshold"]:
        manifest["quality_gate"]="INTERRUPTED_SESSION"
    assert manifest["source_fingerprint"]==manifest["final_source_fingerprint"]
    save(output/"manifest.json",manifest)


def run(plan_path):
    plan = read(plan_path); root = plan_path.parent
    state = dict(state="RUNNING",started_unix=time.time(),workers=[],completed_pairs=0)
    save(root/"controller.json",state)
    active_process = None
    def terminate_owned(process):
        import psutil
        try: owned = psutil.Process(process.pid).children(recursive=True)
        except psutil.NoSuchProcess: owned = []
        for child in reversed(owned):
            try: child.terminate()
            except psutil.NoSuchProcess: pass
        if process.poll() is None: process.terminate()
        _, remaining = psutil.wait_procs(owned, timeout=10)
        for child in remaining:
            try: child.kill()
            except psutil.NoSuchProcess: pass
        psutil.wait_procs(remaining, timeout=10)
        try: process.wait(timeout=10)
        except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=10)
    if os.name=="nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        for gate in plan["gates"]:
            for document in plan["documents"]:
                if not document["gate"+str(gate)]: continue
                if (root/"STOP_REQUESTED").exists(): raise RuntimeError("STOP_REQUESTED")
                output = root/f"gate{gate}"/document["id"]
                command = [str(ROOT/".venv-v62/text/Scripts/python.exe"),"-X","utf8","-B",str(Path(__file__).resolve()),
                           "--worker",document["id"],"--gate",str(gate),"--plan",str(plan_path.resolve()),"--output",str(output.resolve())]
                log_path = root/f"gate{gate}_{document['id']}.log"
                with log_path.open("w",encoding="utf-8") as log:
                    process = subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
                    active_process = process
                    state.update(active_document=document["id"],gate=gate,pid=process.pid)
                    save(root/"controller.json",state)
                    deadline=time.monotonic()+7200
                    while process.poll() is None:
                        if (root/"STOP_REQUESTED").exists() or time.monotonic()>deadline:
                            terminate_owned(process)
                            raise RuntimeError("STOP_REQUESTED or worker deadline")
                        time.sleep(1)
                    code = process.returncode
                    active_process = None
                state["workers"].append(dict(gate=gate,document=document["id"],exit_code=code,output=str(output.resolve())))
                if code: raise RuntimeError("Worker failed: "+document["id"])
                manifest = read(output/"manifest.json")
                if manifest["quality_gate"]!="EXACT_PARITY": raise RuntimeError("Quality gate held at "+document["id"])
                state["completed_pairs"] += len(read(output/"comparisons.json"))
                save(root/"controller.json",state)
            print(json.dumps(dict(gate=gate,status="EXACT_PARITY",completed_pairs=state["completed_pairs"])),flush=True)
        state["state"]="COMPLETED"
    except BaseException as exc:
        if active_process is not None and active_process.poll() is None: terminate_owned(active_process)
        state.update(state="HELD_OR_FAILED",reason=str(exc))
        raise
    finally:
        if os.name=="nt": ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        state.update(finished_unix=time.time(),temporary_awake_request="RELEASED",active_document=None)
        save(root/"controller.json",state)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare",action="store_true"); parser.add_argument("--run",action="store_true")
    parser.add_argument("--parent",type=Path); parser.add_argument("--plan",type=Path); parser.add_argument("--output",type=Path)
    parser.add_argument("--worker"); parser.add_argument("--gate",type=int)
    parser.add_argument("--gpu-token-selection",action="store_true"); parser.add_argument("--causal-mask-cache",action="store_true")
    args=parser.parse_args()
    if args.prepare: prepare(args.parent,args.output,dict(causal_mask_cache=args.causal_mask_cache,gpu_token_selection=args.gpu_token_selection))
    elif args.run: run(args.plan)
    elif args.worker: worker(args.plan,args.worker,args.gate,args.output)
    else: parser.error("choose --prepare, --run, or --worker")


if __name__=="__main__": main()
