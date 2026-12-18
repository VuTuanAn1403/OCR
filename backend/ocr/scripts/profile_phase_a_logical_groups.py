"""Excluded diagnostic: measure unused work after logical batch completion.

Reuse the original lab decoder with one CPU-only callback inserted before its
return. No tensor math, weights, sequence horizon or confidence rule changes.
"""
import argparse
import ast
from contextlib import contextmanager
import inspect
import math
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"src"),str(ROOT)]


def json_safe(value,replacements,path=""):
    """Represent nonfinite observations explicitly, without changing inference."""
    if isinstance(value,float) and not math.isfinite(value):
        kind="nan" if math.isnan(value) else "+inf" if value>0 else "-inf"
        replacements.append(dict(path=path,kind=kind))
        return {"__nonfinite_float__":kind}
    if isinstance(value,dict):
        return {key:json_safe(item,replacements,path+"/"+str(key).replace("~","~0").replace("/","~1"))for key,item in value.items()}
    if isinstance(value,(list,tuple)):
        return [json_safe(item,replacements,path+"/"+str(i))for i,item in enumerate(value)]
    return value


def main():
    import phase_a_virtual_batches as virtual
    import profile_phase_a as audit
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--repeat",type=int,required=True)
    parser.add_argument("--diagnostic",action="store_true")
    parser.add_argument("--ort-profiler",action="store_true")
    known,_=parser.parse_known_args()
    if known.repeat!=0 or not known.diagnostic:
        raise ValueError("This extension requires --repeat 0 --diagnostic; never use it for benchmark latency")
    records=[]
    command=list(sys.argv)
    if known.ort_profiler:sys.argv.remove("--ort-profiler")
    current={"instrumentation":None}
    original_install=audit.Instrumentation.install
    original_span=audit.Instrumentation.span
    original_decode=virtual.logical_lifetime_decode
    original_save=audit.save
    nonfinite=[]

    def save_observations(path,value):
        replacements=[]
        result=json_safe(value,replacements)
        if replacements:nonfinite.append(dict(file=str(path),values=replacements))
        return original_save(path,result)

    def record(image,groups,step,stop,sentences):
        import numpy as np
        ends=[step if value is None else value for value in stop]
        logical=sum(len(group)*end for group,end in zip(groups,ends))
        physical=len(image)*step
        logical_prefix=sum(len(group)*end*(end+1)//2 for group,end in zip(groups,ends))
        physical_prefix=len(image)*step*(step+1)//2
        stack=list(current["instrumentation"].stack) if current["instrumentation"] is not None else []
        records.append(dict(image_shape=list(image.shape),logical_group_sizes=[len(group) for group in groups],
                            logical_stop_steps=ends,physical_steps=step,physical_token_row_updates=physical,
                            logical_token_row_updates=logical,updates_after_logical_stop=physical-logical,
                            physical_prefix_row_positions=physical_prefix,logical_prefix_row_positions=logical_prefix,
                            prefix_row_positions_after_logical_stop=physical_prefix-logical_prefix,
                            sequences_without_eos=int((~np.any(sentences==2,axis=1)).sum()),stack=stack))

    source=inspect.getsource(original_decode)
    tree=ast.parse(source)
    returns=[node for node in ast.walk(tree) if isinstance(node,ast.Return)]
    assert len(returns)==1 and isinstance(returns[0].value,ast.Name) and returns[0].value.id=="readings"
    original_return=returns[0]

    class InsertCallback(ast.NodeTransformer):
        def visit_Return(self,node):
            assert node is original_return
            callback=ast.Expr(ast.Call(func=ast.Name(id="_diagnostic_capture_logical_groups",ctx=ast.Load()),
                args=[ast.Name(id=name,ctx=ast.Load()) for name in ["image","groups","step","stop","sentences"]],keywords=[]))
            return [ast.copy_location(callback,node),node]

    tree=ast.fix_missing_locations(InsertCallback().visit(tree))
    namespace=dict(original_decode.__globals__)
    namespace["_diagnostic_capture_logical_groups"]=record
    exec(compile(tree,str(Path(virtual.__file__).resolve()),"exec"),namespace)
    replacement=namespace[original_decode.__name__]

    def instrumented_decode(image,model,groups,**kwargs):
        inst=current["instrumentation"]
        if inst is None:return replacement(image,model,groups,**kwargs)
        old_bucket=inst.active_bucket
        inst.active_bucket=len(inst.bucket_calls)
        bucket=dict(page=inst.page,bucket=inst.active_bucket,shape=list(image.shape),
                    category=next((s for s in reversed(inst.stack) if s.startswith("retry.")),"first_pass"),
                    backend="virtual_logical_lifetime",logical_group_sizes=[len(g)for g in groups])
        inst.bucket_calls.append(bucket)
        try:
            with inst.span("translate.virtual",cuda=True)as entry:
                value=replacement(image,model,groups,**kwargs)
            bucket.update(wall_seconds=entry["wall_seconds"],output_token_lengths=[len(v[0])for v in value],
                          first_eos_positions=[next((i for i,t in enumerate(v[0])if t==2),None)for v in value])
            return value
        finally:inst.active_bucket=old_bucket

    @contextmanager
    def span(self,name,**kwargs):
        details=dict(kwargs.pop("details",None) or {})
        details["stack_before"]=list(self.stack)
        with original_span(self,name,details=details,**kwargs) as entry:
            yield entry

    def install(self):
        current["instrumentation"]=self
        result=original_install(self)
        detector=self.processor.ocr_engine._detector
        audit.save(known.output/"detector_runtime.json",dict(
            providers=detector.session.get_providers(),
            inputs=[dict(name=value.name,shape=value.shape,type=value.type)for value in detector.session.get_inputs()],
            outputs=[dict(name=value.name,shape=value.shape,type=value.type)for value in detector.session.get_outputs()],
            scope="Read existing session metadata only; no graph/model/provider changes"))
        self.wrap(sys.modules["vietocr.tool.translate"],"process_input","preprocess.direct_cpu")
        self.wrap(detector,"prepare","detector.prepare_cpu")
        self.wrap(detector,"decode","detector.decode_cpu")
        original_run=detector.session.run
        calls=[0]
        def run(*args,**kwargs):
            calls[0]+=1
            profiler=None
            # Second detector invocation is a supplementary-region read.
            if known.ort_profiler and calls[0]==2:
                profiler=self.torch.profiler.profile(activities=[self.torch.profiler.ProfilerActivity.CPU,
                    self.torch.profiler.ProfilerActivity.CUDA],record_shapes=False,with_stack=False,profile_memory=False)
                profiler.__enter__()
            try:
                feeds=args[1] if len(args)>1 else kwargs.get("input_feed",{})
                shapes={key:list(value.shape) for key,value in feeds.items()}
                with self.span("detector.session_run",cuda=True,details={"call":calls[0],"tensor_shapes":shapes,
                              "ort_arena_shrinkage":"gpu:0","native_profiler_active":profiler is not None,"stack":list(self.stack)}):
                    return original_run(*args,**kwargs)
            finally:
                if profiler is not None:
                    profiler.__exit__(None,None,None)
                    self.output.mkdir(parents=True,exist_ok=True)
                    trace=self.output/"ort_region_torch_trace.json"
                    profiler.export_chrome_trace(str(trace))
                    events=[dict(name=e.key,count=e.count,self_cpu_us=e.self_cpu_time_total,
                                cpu_total_us=e.cpu_time_total,self_device_us=e.self_device_time_total,
                                device_total_us=e.device_time_total) for e in profiler.key_averages()]
                    audit.save(self.output/"ort_region_torch_profiler.json",dict(
                        scope="EXCLUDED_NATIVE_ORT_REGION_PROFILER",detector_call=2,events=events,
                        chrome_trace_bytes=trace.stat().st_size,
                        caveat="Native ORT call only; CPU/CUDA collector overhead excluded from benchmark. Inspect trace before attributing allocation or compute cost."))
        self.patch(detector.session,"run",run)
        return result

    virtual.logical_lifetime_decode=instrumented_decode
    audit.Instrumentation.install=install
    audit.Instrumentation.span=span
    audit.save=save_observations
    try:
        audit.main()
    finally:
        virtual.logical_lifetime_decode=original_decode
        audit.Instrumentation.install=original_install
        audit.Instrumentation.span=original_span
        audit.save=original_save
        sys.argv[:]=command
    target=known.output/"logical_group_work.json"
    totals={key:sum(r[key] for r in records) for key in ["physical_token_row_updates","logical_token_row_updates", "updates_after_logical_stop",
              "physical_prefix_row_positions","logical_prefix_row_positions","prefix_row_positions_after_logical_stop"]}
    audit.save(target,dict(scope="INSTRUMENTED_DIAGNOSTIC_EXCLUDED_FROM_BENCHMARK",physical_packs=len(records),
        logical_group_count=sum(len(r["logical_group_sizes"]) for r in records),totals=totals,packs=records,
        script_sha256=audit.sha(__file__),original_decoder_source_sha256=audit.sha(virtual.__file__),command=command,
        nonfinite_json_policy="Tagged float objects preserve NaN/inf observations; inference values are never replaced with zero or tags.",
        nonfinite_observations=nonfinite,
        caveat="Counts unused tensor-row work, not kernel-active time. Callback runs on already-CPU arrays; no tensor math changed. Baseline has no virtual logical packs."))
    snapshots=known.output/"diagnostic_extension_snapshots"
    snapshots.mkdir()
    shutil.copyfile(__file__,snapshots/Path(__file__).name)
    shutil.copyfile(virtual.__file__,snapshots/Path(virtual.__file__).name)
    shutil.copyfile(audit.__file__,snapshots/Path(audit.__file__).name)
    shutil.copyfile(ROOT/"scripts/phase_a_perf_lab.py",snapshots/"phase_a_perf_lab.py")
    audit.emit(dict(diagnostic_extension=str(target),**totals))


if __name__=="__main__":
    main()
