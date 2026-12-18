"""Isolated paired Phase A timing on a frozen sample from ten PDFs.

Baseline and the existing E01 lab candidate are measured separately. No product
source/receipt, GT, model, retry policy, token horizon or DPI is changed.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT/"scripts"),str(ROOT)]
from profile_phase_a import Resources, emit, save, sha


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def prepare(output, pdf_root, template_path):
    import pymupdf
    from ocr_runtime.fingerprint import extraction_fingerprint
    if output.exists():
        raise ValueError("A new evidence directory is required")
    output.mkdir(parents=True)
    template = read(template_path)
    source = extraction_fingerprint()
    assert source == template["identity"]["source"]
    documents = []
    for pdf in sorted(pdf_root.glob("*.pdf")):
        digest = sha(pdf)
        with pymupdf.open(pdf) as document:
            count = len(document)
        seed = int(hashlib.sha256(("phase-a-crosspdf-20261211:"+digest).encode()).hexdigest(),16)
        pages = sorted(random.Random(seed).sample(range(1,count+1),10))
        request = {k:copy.deepcopy(template[k]) for k in ("config","model_hashes","lock_hashes")}
        request.update(schema="isolated-phase-a-lab-request-v1",pdf=str(pdf.resolve()),pdf_sha256=digest,
                       identity={"pdf":digest,"source":source},
                       purpose="DIAGNOSTIC_ONLY_NOT_A_PRODUCT_RECEIPT",
                       template_request=str(template_path.resolve()),template_request_sha256=sha(template_path))
        request_path = output/"requests"/(pdf.stem+".json")
        save(request_path,request)
        documents.append(dict(id=pdf.stem,pdf=str(pdf.resolve()),pdf_sha256=digest,total_pages=count,
                              pages=pages,seed=str(seed),request=str(request_path.resolve())))
    assert len(documents)==10 and sum(len(d["pages"]) for d in documents)==100
    plan = dict(schema="phase-a-crosspdf-100-v1",created_utc=datetime.now(timezone.utc).isoformat(),
                latest_user_scope="100 distinct pages, ten arbitrary/random pages per PDF; diagnose slow stages and possible improvements",
                distinct_pages=100,total_pdf_pages=sum(d["total_pages"] for d in documents),
                source_fingerprint=source,documents=documents,
                cases=["baseline","E01_virtual32"],
                policy={"scope":"Phase A only; all original retries/DPI/weights retained; no product promotion",
                        "selection":"Uniform sample without replacement per PDF; seeded from PDF SHA and fixed salt, list frozen before OCR",
                        "latency":"Unprofiled outer wall clock, original CUDA placement audit, stage-cache miss; output I/O excluded",
                        "order":"Alternating AB/BA by page, then reverse for repeated sentinel; one processor/model load per PDF process",
                        "warmup":"One full baseline pass on first selected page, excluded from measurements",
                        "repeats":"All 100 pages have one paired observation; one predetermined sentinel per PDF has three paired observations",
                        "sentinel":"Middle item of the sorted ten-page sample, fixed before timing; not selected by favorable result",
                        "quality":"Keep exact strict differences and raw output. Existing quality hold remains; broader diagnostic request does not promote candidate.",
                        "profiler":"No Profiler/CUDA Events/crop capture in main latency; any diagnostic rerun is separately labeled/excluded",
                        "acceptance":"Development measurements, no independent GT acceptance or new quality margin"})
    save(output/"plan.json",plan)
    emit({"prepared":str(output),"documents":len(documents),"pages":100,"total_pdf_pages":plan["total_pdf_pages"],
          "selection":{d["id"]:d["pages"] for d in documents}})


def worker(plan_path, document_id, output):
    boot = time.perf_counter()
    plan = read(plan_path)
    record = next(d for d in plan["documents"] if d["id"]==document_id)
    request = read(record["request"])
    if output.exists():
        raise ValueError("Worker output must be new")
    output.mkdir(parents=True)
    from ocr_runtime.fingerprint import extraction_fingerprint
    assert extraction_fingerprint()==plan["source_fingerprint"]==request["identity"]["source"]
    files = {p:d for p,d in request["model_hashes"].items()
             if "vietocr" in p.lower() or "inference.onnx" in p or p.endswith("runtime-models.json")}
    files.update(request["lock_hashes"])
    files[record["pdf"]]=record["pdf_sha256"]
    for name,digest in files.items():
        if sha(name)!=digest:raise ValueError("Frozen input changed: "+name)
    snapshots={}
    for name in [Path(__file__).name,"profile_phase_a.py","phase_a_perf_lab.py","phase_a_virtual_batches.py"]:
        source=ROOT/"scripts"/name
        target=output/"snapshots"/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        snapshots[name]=sha(target)
    manifest=dict(status="INITIALIZING",pid=os.getpid(),document=record,source_fingerprint=extraction_fingerprint(),
                  request_sha256=sha(record["request"]),plan_sha256=sha(plan_path),files=files,
                  snapshots=snapshots,python=sys.executable,started_unix=time.time(),command=sys.argv)
    save(output/"manifest.json",manifest)
    import torch
    import vietocr.tool.predictor as predictor_module
    from ocr_pdf_io.document_view import processing_pdf
    from ocr_workers.text_page import TextPageExtractor
    from ocr_recognition.route_page import RoutePageUseCase
    from ocr_recognition.routing_policy import RoutingPolicy
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from phase_a_perf_lab import Experiment
    if not torch.cuda.is_available():raise RuntimeError("CUDA is required")
    manifest.update(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(),
                    packages={k:importlib.metadata.version(k) for k in ("vietocr","onnxruntime-gpu","numpy","Pillow","PyMuPDF")},
                    cudnn_benchmark=torch.backends.cudnn.benchmark,matmul_allow_tf32=torch.backends.cuda.matmul.allow_tf32,
                    installed_vietocr_sources={str(p):sha(p) for p in
                        (Path(predictor_module.__file__),Path(predictor_module.__file__).with_name("translate.py"))})
    config=copy.deepcopy(request["config"])
    config["docling"]["enabled"]=False
    save(output/"config.json",config)
    rows=[]
    with Resources(output/"resources.jsonl"):
        started=time.perf_counter()
        with processing_pdf(record["pdf"],config["pdf_render_policy"],expected_sha256=record["pdf_sha256"]) as (doc,view):
            initialization={"pdf_normalization_seconds":time.perf_counter()-started}
            started=time.perf_counter()
            processor=TextPageExtractor(doc,config,record["pdf_sha256"][:16])
            placement=TorchPlacementAudit("cuda")
            placement.attach(processor.ocr_engine._recognizer.model,"vietocr")
            torch.cuda.synchronize()
            initialization["processor_initialization_seconds"]=time.perf_counter()-started
            initialization["cold_boot_to_ready_seconds_including_validation"]=time.perf_counter()-boot
            save(output/"initialization.json",initialization)
            router=RoutePageUseCase(RoutingPolicy(**config["native_quality"]))
            manifest["status"]="RUNNING"
            save(output/"manifest.json",manifest)
            try:
                started=time.perf_counter()
                warmup=processor.execute(record["pages"][0],len(doc),router)
                torch.cuda.synchronize()
                save(output/"warmup.json",dict(page=record["pages"][0],excluded_from_benchmark=True,
                     wall_seconds=time.perf_counter()-started,errors=warmup.quality.errors))
                del warmup
                sentinel=record["pages"][len(record["pages"])//2]
                tasks=[(page,0,index) for index,page in enumerate(record["pages"])]
                tasks.extend((sentinel,repetition,len(record["pages"])+repetition) for repetition in (1,2))
                for page_num,repetition,index in tasks:
                    cases=plan["cases"] if index%2==0 else list(reversed(plan["cases"]))
                    for case in cases:
                        adapter=None
                        try:
                            if case!="baseline":
                                adapter=Experiment(processor.ocr_engine,batch_size=32,virtual_batches=True,project=ROOT)
                                adapter.__enter__()
                            torch.cuda.reset_peak_memory_stats()
                            torch.cuda.synchronize()
                            before=placement.counts.get("vietocr",0)
                            started_unix=time.time()
                            started=time.perf_counter()
                            page=processor.execute(page_num,len(doc),router)
                            torch.cuda.synchronize()
                            elapsed=time.perf_counter()-started
                            delta=placement.counts.get("vietocr",0)-before
                            observed=placement.report(require_inference=False)
                            if page.quality.recognized_lines and not delta:
                                raise RuntimeError("Recognized text without observed CUDA forward calls")
                            row=dict(document_id=document_id,page=page_num,repetition=repetition,case=case,
                                wall_seconds=elapsed,started_unix=started_unix,finished_unix=time.time(),
                                mode="benchmark_uninstrumented",warm_state="after_full_page_warmup",stage_cache="miss",
                                peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                                placement=observed,module_forward_calls_delta=delta,
                                errors=page.quality.errors,recognized_lines=page.quality.recognized_lines,
                                review_required_count=page.quality.review_required_count,
                                stage_seconds=page.quality.stage_seconds)
                            path=output/"pages"/case/f"r{repetition}-p{page_num:04d}.json"
                            save(path,page.model_dump(mode="json"))
                            row.update(output=str(path.resolve()),output_sha256=sha(path))
                            rows.append(row)
                            save(output/"benchmarks.json",rows)
                            emit({k:v for k,v in row.items() if k not in ("placement","stage_seconds","output")})
                        finally:
                            if adapter is not None:adapter.__exit__()
            finally:
                processor.close()
                for handle in placement.handles:handle.remove()
    manifest.update(status="COMPLETED",finished_unix=time.time(),final_source_fingerprint=extraction_fingerprint())
    assert manifest["final_source_fingerprint"]==plan["source_fingerprint"]
    save(output/"manifest.json",manifest)


def run(plan_path):
    plan=read(plan_path)
    output=plan_path.parent
    if (output/"controller.json").exists():raise ValueError("Controller already exists; do not silently overwrite or resume")
    python=ROOT/".venv-v62/text/Scripts/python.exe"
    status=dict(state="RUNNING",pid=os.getpid(),started_unix=time.time(),completed_documents=[],failed_documents=[])
    save(output/"controller.json",status)
    import psutil
    def terminate_tree(pid):
        try:
            parent=psutil.Process(pid)
            children=parent.children(recursive=True)
            for process in reversed(children):
                try:process.terminate()
                except psutil.NoSuchProcess:pass
            parent.terminate()
            _,alive=psutil.wait_procs(children+[parent],timeout=10)
            for process in alive:
                try:process.kill()
                except psutil.NoSuchProcess:pass
        except psutil.NoSuchProcess:pass
    for record in plan["documents"]:
        if (output/"STOP_REQUESTED").exists():
            status["state"]="CANCELLED";break
        directory=output/"runs"/record["id"]
        log=output/"logs"/(record["id"]+".log")
        log.parent.mkdir(parents=True,exist_ok=True)
        command=[str(python),"-X","utf8","-B",str(Path(__file__).resolve()),"--worker",record["id"],
                 "--plan",str(plan_path.resolve()),"--output",str(directory.resolve())]
        with log.open("w",encoding="utf-8") as stream:
            process=subprocess.Popen(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,env={**os.environ,"PYTHONUNBUFFERED":"1"})
            status.update(active_document=record["id"],active_worker_pid=process.pid,active_started_unix=time.time())
            save(output/"controller.json",status)
            emit({"started_document":record["id"],"pid":process.pid,"pages":record["pages"]})
            try:
                while process.poll() is None:
                    if (output/"STOP_REQUESTED").exists():
                        terminate_tree(process.pid);status["state"]="CANCELLED";break
                    if time.time()-status["active_started_unix"]>7200:
                        terminate_tree(process.pid);status["state"]="FAILED_TIMEOUT";break
                    time.sleep(.5)
                code=process.wait(timeout=15)
            except BaseException:
                terminate_tree(process.pid)
                raise
        status.setdefault("workers",[]).append(dict(document=record["id"],pid=process.pid,exit_code=code,log=str(log.resolve())))
        if code==0:status["completed_documents"].append(record["id"])
        else:status["failed_documents"].append(record["id"])
        save(output/"controller.json",status)
        emit({"finished_document":record["id"],"exit_code":code,"completed_documents":len(status["completed_documents"])})
        if status["state"]!="RUNNING":break
    if status["state"]=="RUNNING":status["state"]="COMPLETED" if not status["failed_documents"] else "COMPLETED_WITH_FAILURES"
    status.update(finished_unix=time.time(),active_document=None,active_worker_pid=None)
    save(output/"controller.json",status)
    emit(status)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepare",action="store_true")
    parser.add_argument("--run",action="store_true")
    parser.add_argument("--worker")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--plan",type=Path)
    parser.add_argument("--pdf-root",type=Path)
    parser.add_argument("--template",type=Path)
    args=parser.parse_args()
    if args.prepare:prepare(args.output,args.pdf_root,args.template)
    elif args.worker:worker(args.plan,args.worker,args.output)
    elif args.run:run(args.plan)
    else:parser.error("Choose --prepare, --worker or --run")


if __name__=="__main__":
    main()
