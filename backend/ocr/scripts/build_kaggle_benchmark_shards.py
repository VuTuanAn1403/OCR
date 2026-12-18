"""Package reserved Docling and RQ3 shards; keep active K2 and GT outside."""
from __future__ import annotations
import argparse,hashlib,json,sys,zipfile
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import build_kaggle_gt_suite as base
# RQ3 is a historical experiment, independent of the live production profile.
FROZEN_BASELINE_SHA256='6a925c3109284e2abe11e3b190982ed43d73fb76142ddae9adff180326b422ef'
VARIANTS = {
    'ab00': ('ABL00_FULL', 'benchmark/baselines/rq3-20261202.yaml'),
    'ab03': ('ABL03_NO_RETRY', 'benchmark/baselines/abl03_no_retry.yaml'),
    'ab04': ('ABL04_TABLE_ACCURATE', 'benchmark/baselines/abl04_table_accurate.yaml'),
    'ab05': ('ABL05_VGG_SEQ2SEQ', 'benchmark/baselines/abl05_vgg_seq2seq.yaml'),
}
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(v):return (json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode()
def leaves(o,p=''):
    result={}
    for k,v in o.items():
        key=p+'.'+k if p else k
        if isinstance(v,dict):result.update(leaves(v,key))
        else:result[key]=v
    return result
def make_plan(*,rq3_only=False):
    load=lambda n:json.loads((ROOT/'research/external_gt/manifests'/n).read_text(encoding='utf-8'))
    ext=load('ext01_omnidocbench_v16_strat100.json');paired=load('ablation_paired_30p.json')
    maps={n:{s['sample_id']:s['doc_id'] for s in load(n+'_pdf_map.json')['items']} for n in ['ext01','ablation']}
    fields=['sample_id','image_path','local_image_rel','image_sha256','bytes','width','height']
    clean=lambda s,b,c:{**{k:s[k] for k in fields if k in s},'benchmark_id':b,'doc_id':maps[c][s['sample_id']]}
    cohorts={'ext01':[clean(s,'EXT-01','ext01') for s in ext['samples']],'ablation':[clean(s,b,'ablation') for key,b in [('mdpbench_vi_samples','EXT-02'),('omnidocbench_en_samples','EXT-01')] for s in paired[key]]}
    assert len(cohorts['ext01'])==100 and len(cohorts['ablation'])==30
    frozen=(ROOT/VARIANTS['ab00'][1]).read_bytes()
    if sha(frozen)!=FROZEN_BASELINE_SHA256:raise ValueError('Frozen RQ3 baseline config changed')
    original=leaves(yaml.safe_load(frozen)['profiles']['unified_gpu_full_ocr'])
    expected={'ab03':{'diacritic_retry.enabled','short_token_retry.enabled','numeric_retry_threshold','horizontal_180_retry_threshold'},'ab04':{'docling.table_mode'},'ab05':{'vietocr_variant'}};variants={}
    for k,(group,config) in VARIANTS.items():
        raw=(ROOT/config).read_bytes();profile=leaves(yaml.safe_load(raw)['profiles']['unified_gpu_full_ocr']);diff={n for n in set(profile)|set(original) if profile.get(n)!=original.get(n)}
        if diff!=expected.get(k,set()):raise ValueError('Unexpected ablation fields: '+k+str(diff))
        variants[k]={'group':group,'source_config':config,'sha256':sha(raw),'changed_fields':sorted(diff)}
    jobs={}
    if not rq3_only:
        for i in range(4):jobs['docling_'+str(i+1).zfill(2)]={'kind':'docling','group':'EXT01_DOCLING_DEFAULT_100','cohort':'ext01','prefix':'ext01','sample_ids':[s['sample_id'] for s in cohorts['ext01'][i::4]],'title':'Docling Default '+str(i+1)+'/4 (25 pages)'}
    for v,info in variants.items():
        parts=1 if rq3_only else 2
        for i in range(parts):
            key=v if rq3_only else v+'_'+str(i+1).zfill(2)
            jobs[key]={'kind':'v8','group':info['group'],'cohort':'ablation','prefix':'abl','variant':v,'config':'kaggle_gt/configs/'+v+'.yaml','sample_ids':[s['sample_id'] for s in cohorts['ablation'][i::parts]],'title':info['group']+(' (30 pages)' if rq3_only else ' '+str(i+1)+'/2 (15 pages)')}
    for group in {j['group'] for j in jobs.values()}:
        ids=[s for j in jobs.values() if j['group']==group for s in j['sample_ids']];assert len(ids)==len(set(ids))
    if rq3_only:cohorts.pop('ext01')
    return {'schema_version':'ocr-extgt-shard-plan-v1','plan_id':'EXTGT-RQ3-20261202-002' if rq3_only else 'EXTGT-SHARDS-20261202-001','cohorts':cohorts,'jobs':jobs,'variants':variants,'local_only':(['EXT01 Docling 100 pages assigned to Anti on local GPU'] if rq3_only else [])+['EXT02 and K1 GT scoring','ABL01 reuse','ABL02 phase-A export','ABL06 heuristic audit','final reporting'],'existing_k2':'Keep current PPStructure 100-page notebook running; no PP task included.'}
def portable_docling(raw):
    result=base.portable_adapter('run_docling_default_baseline.py',raw.decode()).decode();needle='        if idx % 10 == 0 or idx == len(items):'
    insertion='''        # Checkpoint IO only; inference and pipeline options above are unchanged.
        checkpoint_dir = args.export_dir / "page-checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_path = checkpoint_dir / (hashlib.sha256(it["sample_id"].encode()).hexdigest() + ".json")
        checkpoint_tmp = checkpoint_path.with_suffix(".json.tmp")
        checkpoint_tmp.write_text(json.dumps({"identity": os.environ["OCR_SHARD_IDENTITY"], "prediction": manifest_rows[-1], "telemetry": telemetry[-1]}, ensure_ascii=False), encoding="utf-8")
        checkpoint_tmp.replace(checkpoint_path)
        if True:'''
    if result.count(needle)!=1:raise ValueError('Docling checkpoint anchor changed')
    result=result.replace(needle,insertion);compile(result,'docling_shard','exec');return result.encode()
TESS_SETUP='''
if SHARD_KIND == "docling":
    micro = REPO_DIR / "kaggle_gt/tools/micromamba"
    micro.chmod(0o755)
    tess_env = RUNTIME_ROOT / "tesseract-5.5.3"
    tess_bin = tess_env / "bin/tesseract"
    if not tess_bin.is_file():
        run_logged([micro, "--no-rc", "--root-prefix", RUNTIME_ROOT / "mamba-root", "create", "--yes", "--prefix", tess_env, "--channel", "conda-forge", "--strict-channel-priority", "tesseract=5.5.3=h7618cdf_0"], LOG_DIR / "setup-tesseract.log", env=RUNTIME_ENV, echo=False)
    wrapper = REPO_DIR / "models/v8/tesseract-5.5.3/Library/bin/tesseract.exe"
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    wrapper.write_text('#!/bin/sh\\nexport LD_LIBRARY_PATH="' + str(tess_env / "lib") + '"\\nexec "' + str(tess_bin) + '" "$@"\\n', encoding="utf-8")
    wrapper.chmod(0o755)
    run_logged([wrapper, "--version"], LOG_DIR / "tesseract-version.log", env=RUNTIME_ENV)
run_logged([uv, "pip", "install", "--python", SUPERVISOR_PYTHON, "beautifulsoup4==4.15.0", "apted==1.0.3", "lxml==6.2.1", "numpy==1.24.4", "scipy==1.10.1"], LOG_DIR / "export-deps.log", env=RUNTIME_ENV, echo=False)
run_logged([uv, "pip", "freeze", "--python", SUPERVISOR_PYTHON], LOG_DIR / "supervisor-final-freeze.txt", env=RUNTIME_ENV)
'''
def make_notebook(job_id,job,archive_sha,manifest_sha):
    original=json.loads((ROOT/'kaggle/ocr_pdf_kaggle.ipynb').read_text(encoding='utf-8'));book=base.notebook('k3',original,archive_sha,manifest_sha);cells={c['id']:c for c in book['cells']}
    cells['intro']['source']=['# '+job['title']+'\n\nAdd NEW shared ocr_extgt_source.zip as Input; GPU T4; Internet On; Run All. Keep Private. Only '+str(len(job['sample_ids']))+' assigned pages run here. Keep notebook 02 running separately. Same-session resume skips verified completed pages. A partial run still saves ZIP. Local structure checks are not full Kaggle execution or accuracy evaluation.\n']
    params=''.join(cells['parameters']['source'])+'\nJOB_ID = '+repr(job_id)+'\nSHARD_KIND = '+repr(job['kind'])+'\nGPU_REQUIRED = True\nRUNTIME_ROOT = Path("/tmp/ocr_extgt_" + JOB_ID)\nRESULTS_DIR = Path("/kaggle/working/" + JOB_ID)\nLOG_DIR = RESULTS_DIR / "logs"\nBATCH_DIR = RESULTS_DIR / "documents"\nARCHIVE_PATH = Path("/kaggle/working/RESULT_" + JOB_ID.upper() + ".zip")\nINPUT_MAPPING = [None] * '+str(len(job['sample_ids']))+'\n'
    cells['parameters']['source']=params.splitlines(keepends=True)
    setup=''.join(cells['setup']['source']);start=setup.index('GT_RUNNER = ');stop=setup.index('uv = shutil.which("uv")',start);setup=setup[:start]+'SHARD_RUNNER = REPO_DIR / "scripts/kaggle_benchmark_shards.py"\n'+setup[stop:]
    setup=setup.replace('("gpu_two_phase" if JOB_ID == "k1" else "ppstructure_cpu" if JOB_ID == "k2" else "module_gpu")','("gpu_two_phase" if SHARD_KIND == "v8" else "docling_default_gpu")')
    cells['setup']['source']=(setup+TESS_SETUP).splitlines(keepends=True)
    cells['prepare']['source']=['SHARD_RUNNER = REPO_DIR / "scripts/kaggle_benchmark_shards.py"\nrun_logged([SUPERVISOR_PYTHON, SHARD_RUNNER, "prepare", "--job", JOB_ID, "--output", RESULTS_DIR, "--source-id", EXPECTED_SOURCE_MANIFEST_SHA256], LOG_DIR / "prepare-shard.log", cwd=REPO_DIR, env=RUNTIME_ENV)\n']
    run='''try:
    run_logged([SUPERVISOR_PYTHON, SHARD_RUNNER, "run", "--job", JOB_ID, "--output", RESULTS_DIR, "--gpu-env", GPU_ENV_ROOT, "--source-id", EXPECTED_SOURCE_MANIFEST_SHA256], LOG_DIR / "run-console.log", cwd=REPO_DIR, env=RUNTIME_ENV)
finally:
    try:
        collect_diagnostics()
    finally:
        run_logged([SUPERVISOR_PYTHON, SHARD_RUNNER, "seal", "--job", JOB_ID, "--output", RESULTS_DIR, "--archive", ARCHIVE_PATH, "--source-id", EXPECTED_SOURCE_MANIFEST_SHA256], LOG_DIR / "seal-console.log", cwd=REPO_DIR, env=RUNTIME_ENV)
        from IPython.display import FileLink, display
        display(FileLink(str(ARCHIVE_PATH.relative_to(Path("/kaggle/working")))))
'''
    cells['run']['source']=run.splitlines(keepends=True)
    cells['download']['source']=['run_logged([SUPERVISOR_PYTHON, SHARD_RUNNER, "seal", "--job", JOB_ID, "--output", RESULTS_DIR, "--archive", ARCHIVE_PATH, "--source-id", EXPECTED_SOURCE_MANIFEST_SHA256], LOG_DIR / "seal-console.log", cwd=REPO_DIR, env=RUNTIME_ENV)\nfrom IPython.display import FileLink, display\ndisplay(FileLink(str(ARCHIVE_PATH.relative_to(Path("/kaggle/working")))))\n']
    book['metadata']['ocr_extgt']={'job':job_id,'group':job['group'],'sample_count':len(job['sample_ids']),'source_zip_sha256':archive_sha,'source_manifest_sha256':manifest_sha}
    for c in book['cells']:
        if c['cell_type']=='code':compile(''.join(c['source']),c['id'],'exec')
    return book

def build(output,runtime_sources=None,*,rq3_only=False):
    if not rq3_only and runtime_sources is None:raise ValueError('runtime_sources is required for Docling shards')
    output=Path(output).resolve();output.mkdir(exist_ok=False,parents=True);plan=make_plan(rq3_only=rq3_only);original=ROOT/'scratch/kaggle_gt_3_accounts_20261202_002/ocr_extgt_source.zip'
    with zipfile.ZipFile(original) as z:
        metadata=json.loads(z.read('kaggle-source-manifest.json'));files={n:z.read(n) for n in z.namelist() if n!='kaggle-source-manifest.json' and not n.startswith(('research/','kaggle_gt/','scratch/'))}
    for name in ['prepare_image_pdfs.py','export_v8_to_markdown.py']:files['research/external_gt/adapters_kaggle/'+name]=base.portable_adapter(name,(ROOT/'research/external_gt/adapters'/name).read_text(encoding='utf-8'))
    if not rq3_only:files['research/external_gt/adapters_kaggle/run_docling_default_baseline.py']=portable_docling((ROOT/'research/external_gt/adapters/run_docling_default_baseline.py').read_bytes())
    files['scripts/kaggle_benchmark_shards.py']=(ROOT/'scripts/kaggle_benchmark_shards.py').read_bytes();files['kaggle_gt/shards.json']=dump(plan)
    if not rq3_only:
        runtime_sources=Path(runtime_sources);runtime=json.loads((runtime_sources/'linux_runtime_sources.json').read_text());binary=(runtime_sources/'micromamba-linux-64').read_bytes();assert sha(binary)==runtime['micromamba']['binary_sha256'];files['kaggle_gt/tools/micromamba']=binary;files['kaggle_gt/linux_runtime_sources.json']=dump(runtime)
    for k,v in plan['variants'].items():files['kaggle_gt/configs/'+k+'.yaml']=(ROOT/v['source_config']).read_bytes()
    for cohort in plan['cohorts'].values():
        for s in cohort:
            raw=(ROOT/s['local_image_rel']).read_bytes()
            if sha(raw)!=s['image_sha256']:raise ValueError('Image changed')
            files[s['local_image_rel']]=raw
    if not rq3_only:
        for f in (ROOT/'scratch/external_gt_data/tessdata_eng_chi').rglob('*'):
            if f.is_file():files[f.relative_to(ROOT).as_posix()]=f.read_bytes()
    for n in ['models/vietocr/vgg-seq2seq.yml','models/vietocr/vgg_seq2seq.pth']:files[n]=(ROOT/n).read_bytes()
    metadata['excludes']=['GT text/annotations/XML/COCO JSON','user PDFs','outputs','credentials','virtual environments','weights other than the explicitly included Tesseract and vgg_seq2seq assets']
    metadata.update(parent_source_zip_sha256=sha(original.read_bytes()),files={n:sha(b) for n,b in sorted(files.items())},gt_annotations_in_input=False,included_inputs='100 OmniDocBench + 20 MDPBench images; inference fields only; Tesseract and seq2seq runtime assets',docling_adapter_original_sha256=sha((ROOT/'research/external_gt/adapters/run_docling_default_baseline.py').read_bytes()),docling_adapter_changes='Portable ROOT and checkpoint/progress IO; inference options unchanged')
    if rq3_only:
        metadata.update(included_inputs='30 paired images (20 MDPBench VI + 10 OmniDocBench EN); inference fields only; seq2seq runtime assets',excludes=['GT text/annotations/XML/COCO JSON','user PDFs','outputs','credentials','virtual environments','weights other than the explicitly included vgg_seq2seq assets'])
        for key in ['docling_adapter_original_sha256','docling_adapter_changes']:metadata.pop(key,None)
    manifest=dump(metadata);source=output/'ocr_extgt_source.zip'
    with zipfile.ZipFile(source,'x',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for n,b in sorted(files.items()):z.writestr(n,b)
        z.writestr('kaggle-source-manifest.json',manifest)
    source_sha=sha(source.read_bytes());manifest_sha=sha(manifest);books={}
    for idx,(key,job) in enumerate(plan['jobs'].items(),8 if rq3_only else 4):
        name=str(idx).zfill(2)+'_'+key.upper()+'.ipynb';raw=dump(make_notebook(key,job,source_sha,manifest_sha));(output/name).write_bytes(raw);books[name]=sha(raw)
    (output/'shards.json').write_bytes(dump(plan));(output/'checksums.json').write_bytes(dump({'source_zip_sha256':source_sha,'source_manifest_sha256':manifest_sha,'notebooks':books}))
    guide='# Các gói Kaggle bổ sung — 02/12/2026\n\nGiữ notebook 02 đang chạy. Gói mới không chứa task PP-Structure.\n\n1. Giải nén gói giao; tạo Input Private từ ocr_extgt_source.zip mới, dùng chung cho các notebook mới.\n2. Import từng notebook vào notebook Kaggle mới, chỉ gắn Input mới; GPU T4, Internet On, Run All.\n3. Chạy khi có GPU trống. Mỗi notebook chỉ dùng cuda:0. Không đổi source/config/sample list giữa chừng.\n4. Tải RESULT_<JOB>.zip sau mỗi gói, kể cả PARTIAL, gửi Codex/Anti. Trong cùng kernel, chạy lại cell run để tiếp tục và bỏ qua trang OK. Chưa hỗ trợ tự phục hồi ZIP sang kernel mới.\n\n| Notebook | Phần việc | Trang |\n| --- | --- | ---: |\n'
    for name,job in zip(books,plan['jobs'].values()):guide+='| '+name+' | '+job['title']+' | '+str(len(job['sample_ids']))+' |\n'
    guide+='\nDocling: 4 × 25, chia xen kẽ để phân bố trang nặng. RQ3: full / no-retry / accurate / seq2seq, mỗi biến thể 2 × 15 (10 VI + 5 EN). Tổng 220 lượt inference; không trùng mẫu trong cùng biến thể. ABL01/02/06 do Anti tái dùng/export/audit, không cần GPU mới. RQ3 chạy full baseline lại trên T4 để so cùng phần cứng.\n\nDocling dùng Tesseract 5.5.3 và language data gốc. Setup cài theo lock; thời gian setup/inference chưa đo trên Kaggle. Đã kiểm cấu trúc/cú pháp/logic local, chưa chạy trọn Kaggle. GT và chấm điểm ở Anti; checkpoint hay SUCCEEDED không chứng minh accuracy.\n\nNguồn runtime: https://anaconda.org/conda-forge/tesseract và https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.3 . URL/checksum cụ thể trong source tại kaggle_gt/linux_runtime_sources.json.\n'
    if rq3_only:
        guide='# RQ3 — 4 notebook thay cho file 08–15 cũ\n\nMỗi notebook chạy đủ cùng 30 trang paired (20 tiếng Việt + 10 tiếng Anh), tổng 120 lượt. Docling EXT01 đã giao Anti chạy local; K2 giữ nguyên.\n\n1. Giải nén gói giao. Tạo Input Private MỚI từ ocr_extgt_source.zip trong gói này; dùng chung Input đó cho cả bốn notebook. Source cũ _002 chưa có bản sửa, không dùng lại.\n2. Import bốn notebook 08_AB00, 09_AB03, 10_AB04, 11_AB05. Chỉ gắn Input mới; GPU T4, Internet On, Run All. Mỗi notebook dùng cuda:0, xử lý tuần tự.\n3. Tải RESULT_AB00.zip / RESULT_AB03.zip / RESULT_AB04.zip / RESULT_AB05.zip, kể cả PARTIAL. Trong cùng kernel, chạy lại cell run để tiếp tục và bỏ qua output đã xác minh. Phục hồi từ ZIP sang kernel mới chưa được hỗ trợ.\n\n| Notebook | Biến thể | Trang | Kết quả |\n| --- | --- | ---: | --- |\n'
        for name,(key,job) in zip(books,plan['jobs'].items()):guide+='| '+name+' | '+job['group']+' | 30 | RESULT_'+key.upper()+'.zip |\n'
        guide+='\nĐã sửa lỗi bước ghi runtime identity: môi trường Docling kiểm docling-slim/pydantic; môi trường text kiểm pymupdf/pydantic. Thiếu dependency bắt buộc vẫn báo lỗi. Hai ZIP cũ AB00_01/AB03_01 dừng trước inference, 0/15 mỗi lô; giữ làm bằng chứng. Plan/source ID mới không ghép lẫn kết quả cũ.\n\nGiữ nguyên profile, model, cohort và delta cấu hình đã khóa (AB03: 4 trường; AB04: table accurate; AB05: vgg_seq2seq). Full và các biến thể cùng chạy T4; ABL01/02/06 và chấm GT ở local. Gói không chứa GT annotation. Đã kiểm phần mềm/cấu trúc local; chưa chạy trọn Kaggle. Thời gian và accuracy chưa được đánh giá.\n'
    (output/'HUONG_DAN.md').write_text(guide,encoding='utf-8');delivery=output/('KAGGLE_RQ3_4_NOTEBOOKS.zip' if rq3_only else 'KAGGLE_CHIA_NHO_12_GOI.zip')
    with zipfile.ZipFile(delivery,'x',zipfile.ZIP_STORED) as z:
        for p in sorted(output.iterdir()):
            if p.is_file() and p!=delivery:z.write(p,p.name)
    return {'output':str(output),'delivery':str(delivery),'notebooks':len(books),'source_sha256':source_sha,'source_manifest_sha256':manifest_sha,'source_mib':round(source.stat().st_size/2**20,2),'inference_calls':sum(len(j['sample_ids']) for j in plan['jobs'].values())}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--runtime-sources',type=Path);p.add_argument('--rq3-only',action='store_true');a=p.parse_args();print(json.dumps(build(a.output,a.runtime_sources,rq3_only=a.rq3_only)))
