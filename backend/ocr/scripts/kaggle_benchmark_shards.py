"""Checkpoint, seal and merge reserved Kaggle inference shards; never reads GT."""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, os, subprocess, sys, time, zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parents[1]
for p in (ROOT,ROOT/'src'):sys.path.insert(0,str(p))
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(p)
def safe_path(root,name):
    if not name or '\\' in name or ':' in name or PurePosixPath(name).is_absolute() or any(x in {'','.','..'} for x in name.split('/')):raise ValueError('Unsafe member: '+name)
    p=(Path(root)/name).resolve()
    if not p.is_relative_to(Path(root).resolve()):raise ValueError('Member escapes root')
    return p
def freeze(p,value):
    if Path(p).exists():
        if read(p)!=value:raise ValueError('Runtime or cohort changed; choose a new RESULTS_DIR')
    else:write(p,value)
def module(name):
    p=ROOT/'research/external_gt/adapters_kaggle'/name;spec=importlib.util.spec_from_file_location('shard_'+p.stem,p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def pred_name(sample):return sample['sample_id'][:-4]+'.md' if sample['benchmark_id']=='EXT-01' else Path(sample['sample_id']).stem+'.md'
def prepare(plan,job_id,out):
    job=plan['jobs'][job_id];cohort=plan['cohorts'][job['cohort']]
    for s in cohort:
        if digest(safe_path(ROOT,s['local_image_rel']))!=s['image_sha256']:raise ValueError('Input image changed')
    full=module('prepare_image_pdfs.py').build_pdf_set(cohort,job['prefix'],ROOT/'scratch/shard_inputs'/job['cohort'],out/'full_input_map.json')
    wanted=set(job['sample_ids']);selected=[s for s in full['items'] if s['sample_id'] in wanted]
    if len(selected)!=len(wanted):raise ValueError('Prepared cohort differs')
    write(out/'pdf_map.json',{**full,'items':selected,'count':len(selected)})
    freeze(out/'assignment.json',{'plan_id':plan['plan_id'],'job_id':job_id,'assignment':job})
ENV_PACKAGES={'docling':['docling-slim','pydantic'],'text':['pymupdf','pydantic']}
def probe(python,environment):
    if environment not in ENV_PACKAGES:raise ValueError('Unknown env: '+str(environment))
    packages=ENV_PACKAGES[environment]
    code="import json,platform,sys,torch,importlib.metadata as m;packages="+repr(packages)+";print(json.dumps({'python':sys.version.split()[0],'platform':platform.platform(),'torch':torch.__version__,'cuda':torch.cuda.is_available(),'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,'packages':{n:m.version(n) for n in packages}}))"
    return json.loads(subprocess.check_output([str(python),'-c',code],text=True))
def stream(command,log,env):
    log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('w',encoding='utf-8') as h:
        p=subprocess.Popen([str(x) for x in command],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        for line in p.stdout:h.write(line);h.flush();print(line,end='',flush=True)
        return p.wait()
def request_identity(plan,job_id,out,gpu_env,source_id):
    job=plan['jobs'][job_id];runtime={'docling':probe(gpu_env/'docling/bin/python','docling')}
    if job['kind']=='v8':runtime['text']=probe(gpu_env/'text/bin/python','text')
    if any(not p['cuda'] or 'T4' not in p['gpu'] for p in runtime.values()):raise RuntimeError('Select T4 GPU; paired ablations require the same GPU class')
    if job['kind']=='docling':
        exe=ROOT/'models/v8/tesseract-5.5.3/Library/bin/tesseract.exe';v=subprocess.check_output([str(exe),'--version'],text=True,stderr=subprocess.STDOUT).splitlines()[0]
        if v.strip()!='tesseract 5.5.3':raise RuntimeError('Tesseract version differs: '+v)
        runtime['tesseract']=v
    hashes={p.relative_to(ROOT).as_posix():digest(p) for p in sorted((ROOT/'models').rglob('*')) if p.is_file() and p.suffix in {'.onnx','.pth','.safetensors'}}
    identity={'plan_id':plan['plan_id'],'job_id':job_id,'source_manifest_sha256':source_id,'assignment':job,'pdf_map_sha256':digest(out/'pdf_map.json'),'runtime':runtime,'model_hashes':hashes}
    freeze(out/'request.json',identity);return hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
def checkpoint(run,sample,identity):
    key=hashlib.sha256(sample['sample_id'].encode()).hexdigest();p=run/'page-checkpoints'/(key+'.json')
    if not p.is_file():return None
    data=read(p);row=data['prediction']
    if data['identity']!=identity or row['sample_id']!=sample['sample_id'] or row['pred_file']!=pred_name(sample):raise ValueError('Checkpoint identity differs')
    target=safe_path(run/'predictions',row['pred_file'])
    if not target.is_file() or digest(target)!=row['pred_sha256']:raise ValueError('Checkpoint prediction changed')
    return data
def collect_docling(out,samples,identity,code):
    run=out/'run';(run/'predictions').mkdir(parents=True,exist_ok=True);rows=[];tele=[];failures=[]
    for s in samples:
        saved=checkpoint(run,s,identity)
        if saved:row,tel=saved['prediction'],saved['telemetry']
        else:
            target=safe_path(run/'predictions',pred_name(s));target.write_text('',encoding='utf-8')
            row={'doc_id':s['doc_id'],'sample_id':s['sample_id'],'benchmark_id':s['benchmark_id'],'pred_file':target.name,'pred_sha256':digest(target),'status':'FAILED'}
            tel={'sample_id':s['sample_id'],'status':'FAILED','error':'No verified per-page checkpoint; child exit '+str(code)}
        rows.append(row);tele.append(tel)
        if row['status']!='OK':failures.append({'sample_id':row['sample_id'],'reason':tel.get('error')})
    okay=sum(r['status']=='OK' for r in rows)
    write(run/'predictions_manifest.json',{'schema_version':'ocr-extgt-predictions-manifest-v1','system':'Docling_Default_Tesseract_fast','total_samples':len(rows),'succeeded_samples':okay,'failed_samples':len(rows)-okay,'coverage':okay/len(rows),'files':rows})
    for name,data in [('telemetry.jsonl',tele),('failures.jsonl',failures)]:
        (run/name).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in data),encoding='utf-8')
def audit_rows(job,manifest,hash_reader):
    rows=manifest['files'];expected=set(job['sample_ids'])
    if len(rows)!=len(expected) or {r['sample_id'] for r in rows}!=expected:raise ValueError('Shard cohort or unique IDs differ')
    for row in rows:
        name='run/predictions/'+row['pred_file'];safe_path(Path.cwd(),name)
        if row['pred_file']!=Path(row['sample_id']).stem+'.md':raise ValueError('Prediction filename differs from sample')
        if hash_reader(name)!=row['pred_sha256']:raise ValueError('Prediction checksum mismatch')
    okay=sum(r['status']=='OK' for r in rows)
    if manifest.get('succeeded_samples')!=okay or manifest.get('failed_samples')!=len(rows)-okay or manifest.get('total_samples')!=len(rows):raise ValueError('Prediction counters differ')
    return {'samples':len(rows),'succeeded':okay,'failed':len(rows)-okay,'complete':okay==len(rows),'quality_acceptance':'NOT_EVALUATED'}
def audit_output(out,job):
    manifest=read(out/'run/predictions_manifest.json');a=audit_rows(job,manifest,lambda n:digest(safe_path(out,n)))
    if job['kind']=='v8':
        from ocr_artifacts.completion import verify_completed
        for row in manifest['files']:
            if row['status']=='OK' and not verify_completed(out/'documents'/row['doc_id']):raise ValueError('Canonical completion changed')
    return a
def run_job(plan,job_id,out,gpu_env,source_id):
    job=plan['jobs'][job_id];identity=request_identity(plan,job_id,out,gpu_env,source_id);mapping=read(out/'pdf_map.json')
    env=os.environ.copy();env.update(PYTHONPATH=os.pathsep.join([str(ROOT),str(ROOT/'src')]),PYTHONUNBUFFERED='1',OCR_SHARD_IDENTITY=identity);stamp=str(time.time_ns());code=None
    if job['kind']=='docling':
        pending=[s for s in mapping['items'] if (checkpoint(out/'run',s,identity) or {}).get('prediction',{}).get('status')!='OK']
        try:
            if pending:
                pending_map=out/('pending-'+stamp+'.json');write(pending_map,{**mapping,'items':pending,'count':len(pending)})
                code=stream([gpu_env/'docling/bin/python',ROOT/'research/external_gt/adapters_kaggle/run_docling_default_baseline.py','--pdf-map',pending_map,'--export-dir',out/'run','--ocr-lang','eng+chi_sim','--table-mode','fast'],out/'logs'/('inference-'+stamp+'.log'),env)
        finally:collect_docling(out,mapping['items'],identity,code)
    else:
        import shutil
        inputs=ROOT/'scratch/shard_inputs'/job_id;inputs.mkdir(parents=True,exist_ok=True)
        for s in mapping['items']:
            source=ROOT/s['pdf_rel'];target=inputs/source.name
            if target.exists() and digest(target)!=s['pdf_sha256']:raise ValueError('Staged PDF changed')
            if not target.exists():shutil.copy2(source,target)
        cmd=[sys.executable,ROOT/'run_batch.py','--backend','gpu_two_phase','--input',inputs,'--output',out/'documents','--env-root',gpu_env,'--config',ROOT/job['config'],'--profile','unified_gpu_full_ocr','--device','cuda','--workers','1','--assets','none','--output-mode','compact','--keywords-file',ROOT/'config/keywords.txt','--keyword-set-version','v1','--alias-rules',ROOT/'config/alias_rules.json','--max-attempts','2','--resume','--retry-failed']
        code=stream(cmd,out/'logs'/('inference-'+stamp+'.log'),env)
        module('export_v8_to_markdown.py').export_run(out/'pdf_map.json',out/'documents',out/'run')
    a=audit_output(out,job);write(out/'inference_status.json',{'child_exit_code':code,**a});return 0 if a['complete'] else 1
def seal(plan,job_id,out,archive,source_id):
    job=plan['jobs'][job_id]
    try:a=audit_output(out,job)
    except FileNotFoundError:a={'samples':len(job['sample_ids']),'succeeded':0,'complete':False}
    meta={'schema_version':'ocr-extgt-shard-results-v1','plan_id':plan['plan_id'],'job_id':job_id,'source_manifest_sha256':source_id,'status':'PREDICTIONS_COMPLETE' if a['complete'] else 'PARTIAL','quality_acceptance':'NOT_EVALUATED','audit':a}
    if archive.resolve().is_relative_to(out.resolve()):raise ValueError('ZIP must be outside RESULTS_DIR')
    files={p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='results-manifest.json' and not p.name.endswith(('.tmp','.sqlite-wal','.sqlite-shm')) and 'seal-console' not in p.name}
    write(out/'results-manifest.json',{**meta,'files':files});tmp=archive.with_suffix('.zip.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for n in [*files,'results-manifest.json']:z.write(safe_path(out,n),n)
    tmp.replace(archive);print(json.dumps(meta),flush=True);return meta
def verify_archive(path,plan,source_id):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('Duplicate ZIP entry')
        meta=json.loads(z.read('results-manifest.json'))
        if meta.get('schema_version')!='ocr-extgt-shard-results-v1' or meta.get('plan_id')!=plan['plan_id']:raise ValueError('Wrong shard schema or plan')
        if meta.get('source_manifest_sha256')!=source_id:raise ValueError('Wrong source package')
        job=plan['jobs'][meta['job_id']]
        if set(names)!=set(meta['files'])|{'results-manifest.json'}:raise ValueError('ZIP member set differs')
        for n,h in meta['files'].items():
            safe_path(Path.cwd(),n)
            if (z.getinfo(n).external_attr>>16)&0o170000==0o120000:raise ValueError('ZIP symlink forbidden')
            if hashlib.sha256(z.read(n)).hexdigest()!=h:raise ValueError('ZIP checksum mismatch')
        m=json.loads(z.read('run/predictions_manifest.json'));a=audit_rows(job,m,lambda n:meta['files'][n])
        if meta['status']=='PREDICTIONS_COMPLETE' and not a['complete']:raise ValueError('False complete shard')
        return meta,m
def merge(paths,plan,source_id,out):
    if out.exists():raise FileExistsError('Use a new merge output directory')
    collected={}
    for p in paths:
        meta,m=verify_archive(p,plan,source_id);key=meta['job_id']
        if key in collected:raise ValueError('Duplicate shard job')
        collected[key]=(Path(p),m)
    out.mkdir(parents=True);groups={}
    for key,(archive,m) in collected.items():
        job=plan['jobs'][key];rows=groups.setdefault(job['group'],{})
        with zipfile.ZipFile(archive) as z:
            for row in m['files']:
                if row['sample_id'] in rows:raise ValueError('Overlapping samples in variant')
                target=safe_path(out/job['group']/'predictions',row['pred_file']);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read('run/predictions/'+row['pred_file']));rows[row['sample_id']]=row
    report={}
    for group,rows in groups.items():
        jobs=[j for j in plan['jobs'].values() if j['group']==group];expected={s for j in jobs for s in j['sample_ids']};cohort=plan['cohorts'][jobs[0]['cohort']]
        missing=sorted(expected-set(rows))
        for sample in cohort:
            if sample['sample_id'] not in missing:continue
            target=safe_path(out/group/'predictions',pred_name(sample));target.write_text('',encoding='utf-8')
            rows[sample['sample_id']]={'doc_id':sample.get('doc_id'),'sample_id':sample['sample_id'],'benchmark_id':sample['benchmark_id'],'pred_file':target.name,'pred_sha256':digest(target),'status':'MISSING_OUTPUT'}
        okay=sum(r['status']=='OK' for r in rows.values())
        report[group]={'expected':len(expected),'received':len(expected)-len(missing),'succeeded':okay,'missing_sample_ids':missing,'quality_acceptance':'NOT_EVALUATED'}
        write(out/group/'predictions_manifest.json',{'schema_version':'ocr-extgt-predictions-manifest-v1','system':group,'total_samples':len(expected),'succeeded_samples':okay,'failed_samples':len(expected)-okay,'coverage':okay/len(expected),'files':list(rows.values()),**report[group]})
    write(out/'merge_receipt.json',{'groups':report,'source_manifest_sha256':source_id,'archives':{str(p):digest(p) for p in paths},'missing_jobs':sorted(set(plan['jobs'])-set(collected))});return report
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','run','seal','merge']);p.add_argument('--plan',type=Path,default=ROOT/'kaggle_gt/shards.json');p.add_argument('--job');p.add_argument('--output',type=Path,required=True);p.add_argument('--gpu-env',type=Path);p.add_argument('--archive',type=Path);p.add_argument('--source-id',required=True);p.add_argument('--results',type=Path,nargs='+');a=p.parse_args();plan=read(a.plan)
    if a.action=='prepare':prepare(plan,a.job,a.output);return 0
    if a.action=='run':return run_job(plan,a.job,a.output,a.gpu_env,a.source_id)
    if a.action=='seal':seal(plan,a.job,a.output,a.archive,a.source_id);return 0
    print(json.dumps(merge(a.results,plan,a.source_id,a.output)));return 0
if __name__=='__main__':raise SystemExit(main())
