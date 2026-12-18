"""Verify shard allocation, checkpoint integrity, partial archives, and cohort merges."""
import ast,json,hashlib,subprocess,sys,contextlib,io,types
from pathlib import Path
import pytest
from scripts import build_kaggle_benchmark_shards as builder
from scripts import kaggle_benchmark_shards as runner
ROOT=Path(__file__).resolve().parents[2]
def fixture_plan():
    samples=[{'sample_id':n+'.png','benchmark_id':'EXT-01','doc_id':n} for n in ['a','b']]
    return {'plan_id':'test','cohorts':{'x':samples},'jobs':{'one':{'kind':'docling','group':'G','cohort':'x','sample_ids':['a.png']},'two':{'kind':'docling','group':'G','cohort':'x','sample_ids':['b.png']}}}
def output(tmp_path,name,status='OK'):
    out=tmp_path/name;(out/'run/predictions').mkdir(parents=True);p=out/'run/predictions/a.md';p.write_text('hello' if status=='OK' else '',encoding='utf-8')
    manifest={'files':[{'sample_id':'a.png','benchmark_id':'EXT-01','doc_id':'a','pred_file':'a.md','pred_sha256':runner.digest(p),'status':status}],'total_samples':1,'succeeded_samples':int(status=='OK'),'failed_samples':int(status!='OK')}
    runner.write(out/'run/predictions_manifest.json',manifest);return out

def test_allocation_is_disjoint_with_paired_balance_and_no_pp_task():
    p=builder.make_plan();assert len(p['jobs'])==12
    for g,count in [('EXT01_DOCLING_DEFAULT_100',100),('ABL00_FULL',30),('ABL03_NO_RETRY',30),('ABL04_TABLE_ACCURATE',30),('ABL05_VGG_SEQ2SEQ',30)]:
        rows=[s for j in p['jobs'].values() if j['group']==g for s in j['sample_ids']];assert len(rows)==len(set(rows))==count
    assert sum(len(j['sample_ids']) for j in p['jobs'].values())==220
    for key,j in p['jobs'].items():
        assert j['kind']!='ppstructure'
        if j['kind']=='v8':assert sum(s.startswith('vi_') for s in j['sample_ids'])==10
    for cohort in p['cohorts'].values():
        for row in cohort:assert set(row)<=set(builder.base.inference_manifest({'benchmark_id':'EXT-01','dataset_repo':'x','dataset_revision':'r','samples':[row]})['samples'][0])|{'image_path','doc_id','benchmark_id'}

def test_notebooks_compile_and_always_seal_on_run_error():
    p=builder.make_plan()
    for key,job in p['jobs'].items():
        b=builder.make_notebook(key,job,'a'*64,'b'*64)
        for c in b['cells']:
            if c['cell_type']=='code':ast.parse(''.join(c['source']))
        run=next(c for c in b['cells'] if c['id']=='run');tree=ast.parse(''.join(run['source']));assert isinstance(tree.body[0],ast.Try);assert tree.body[0].finalbody
        setup=''.join(next(c for c in b['cells'] if c['id']=='setup')['source']);assert 'assignment_plan =' not in setup

def test_rq3_four_jobs_preserve_each_original_paired_cohort():
    old=builder.make_plan();new=builder.make_plan(rq3_only=True)
    assert new['plan_id']!=old['plan_id']
    assert list(new['jobs'])==['ab00','ab03','ab04','ab05']
    assert set(new['cohorts'])=={'ablation'}
    assert new['variants']==old['variants']
    for key,job in new['jobs'].items():
        previous=[s for j in old['jobs'].values() if j.get('variant')==key for s in j['sample_ids']]
        assert len(job['sample_ids'])==len(set(job['sample_ids']))==30
        assert set(job['sample_ids'])==set(previous)
        assert sum(s.startswith('vi_') for s in job['sample_ids'])==20
        assert job['kind']=='v8'
    assert sum(len(j['sample_ids']) for j in new['jobs'].values())==120

def test_rq3_baseline_is_independent_of_live_production_profile(monkeypatch):
    original_read=Path.read_text
    live=(ROOT/'config/profiles.yaml').resolve()
    def reject_live_profile(path,*args,**kwargs):
        if path.resolve()==live:raise AssertionError('Historical RQ3 must not read the live profile')
        return original_read(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',reject_live_profile)
    plan=builder.make_plan(rq3_only=True)
    assert plan['variants']['ab00']['sha256']==builder.FROZEN_BASELINE_SHA256
    assert plan['variants']['ab00']['source_config']=='benchmark/baselines/rq3-20261202.yaml'
    assert plan['variants']['ab00']['changed_fields']==[]
    assert plan['variants']['ab03']['changed_fields']==['diacritic_retry.enabled','horizontal_180_retry_threshold','numeric_retry_threshold','short_token_retry.enabled']

def test_rq3_rejects_modified_historical_baseline(monkeypatch):
    original_read=Path.read_bytes
    frozen=(ROOT/builder.VARIANTS['ab00'][1]).resolve()
    def corrupt_copy(path):
        data=original_read(path)
        return data+b'\n' if path.resolve()==frozen else data
    monkeypatch.setattr(Path,'read_bytes',corrupt_copy)
    with pytest.raises(ValueError,match='Frozen RQ3 baseline config changed'):
        builder.make_plan()

def test_rq3_notebooks_run_full_cohort_and_seal_even_after_failure():
    for key,job in builder.make_plan(rq3_only=True)['jobs'].items():
        b=builder.make_notebook(key,job,'a'*64,'b'*64)
        cells={c['id']:''.join(c['source']) for c in b['cells']}
        for cell in b['cells']:
            if cell['cell_type']=='code':compile(''.join(cell['source']),cell['id'],'exec')
        assert b['metadata']['ocr_extgt']['sample_count']==30
        assert b['metadata']['ocr_extgt']['source_manifest_sha256']=='b'*64
        assignments={n.targets[0].id:n.value for n in ast.parse(cells['parameters']).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
        assert ast.literal_eval(assignments['JOB_ID'])==key
        assert ast.literal_eval(assignments['SHARD_KIND'])=='v8'
        assert isinstance(ast.parse(cells['run']).body[0],ast.Try)
        assert '"seal"' in cells['run'] and 'finally:' in cells['run']

@pytest.fixture
def isolated_probe_python(tmp_path,monkeypatch):
    # Execute the generated probe with isolated dependency metadata and a CUDA test double.
    import importlib.metadata as metadata
    import platform
    installed={}
    monkeypatch.setattr(platform,'platform',lambda:'Test OS')
    def version(name):
        if name not in installed:raise metadata.PackageNotFoundError(name)
        return installed[name]
    monkeypatch.setattr(metadata,'version',version)
    monkeypatch.setitem(sys.modules,'torch',types.SimpleNamespace(__version__='test',cuda=types.SimpleNamespace(is_available=lambda:True,get_device_name=lambda i:'Tesla T4')))
    real_check_output=subprocess.check_output
    def child_output(command,**kwargs):
        if not (isinstance(command,(list,tuple)) and len(command)>=3 and command[-2]=='-c'):
            return real_check_output(command,**kwargs)
        stream=io.StringIO()
        try:
            with contextlib.redirect_stdout(stream):exec(command[-1],{})
        except metadata.PackageNotFoundError as error:
            raise subprocess.CalledProcessError(1,command) from error
        return stream.getvalue()
    monkeypatch.setattr(runner.subprocess,'check_output',child_output)
    def install_metadata(names):
        installed.update(dict.fromkeys(names,'1.0'))
        return Path(sys.executable)
    return install_metadata

@pytest.mark.parametrize('environment,packages',[('docling',['docling-slim','pydantic']),('text',['pymupdf','pydantic'])])
def test_probe_uses_only_its_environment_dependencies(isolated_probe_python,environment,packages):
    python=isolated_probe_python(packages)
    result=runner.probe(python,environment)
    assert result['packages']==dict.fromkeys(packages,'1.0')
    assert result['cuda'] is True and result['gpu']=='Tesla T4'

@pytest.mark.parametrize('environment,packages',[('docling',['pydantic']),('docling',['docling-slim']),('text',['pydantic'])])
def test_probe_does_not_hide_missing_required_dependency(isolated_probe_python,environment,packages):
    with pytest.raises(subprocess.CalledProcessError):runner.probe(isolated_probe_python(packages),environment)

def test_v8_identity_probes_both_separate_environments(tmp_path,monkeypatch):
    monkeypatch.setattr(runner,'ROOT',tmp_path)
    calls=[]
    def probe(python,environment):
        calls.append((python,environment))
        return {'cuda':True,'gpu':'Tesla T4','packages':{environment:'test'}}
    monkeypatch.setattr(runner,'probe',probe)
    runner.write(tmp_path/'pdf_map.json',{'items':[]})
    runner.request_identity({'plan_id':'test','jobs':{'ab00':{'kind':'v8'}}},'ab00',tmp_path,tmp_path/'env','source')
    assert calls==[(tmp_path/'env/docling/bin/python','docling'),(tmp_path/'env/text/bin/python','text')]
    assert set(runner.read(tmp_path/'request.json')['runtime'])=={'docling','text'}

def test_docling_inference_converter_is_unchanged():
    original=(ROOT/'research/external_gt/adapters/run_docling_default_baseline.py').read_bytes();portable=builder.portable_docling(original)
    def converter(data):
        m=next(n for n in ast.parse(data).body if isinstance(n,ast.FunctionDef) and n.name=='main')
        return ast.dump(next(n for n in m.body if isinstance(n,ast.FunctionDef) and n.name=='get_converter'),include_attributes=False)
    assert converter(original)==converter(portable);assert b'page-checkpoints' in portable

@pytest.mark.parametrize('name',['../escape','/absolute','C:/bad','a\\b','a//b'])
def test_path_guard(tmp_path,name):
    with pytest.raises(ValueError):runner.safe_path(tmp_path,name)

def test_failed_rows_are_partial_even_with_success_exit(tmp_path):
    p=fixture_plan();out=output(tmp_path,'out','FAILED');z=tmp_path/'results.zip'
    meta=runner.seal(p,'one',out,z,'source');assert meta['status']=='PARTIAL'
    checked,m=runner.verify_archive(z,p,'source');assert checked['audit']['complete'] is False

def test_changed_prediction_cannot_be_sealed_complete(tmp_path):
    out=output(tmp_path,'out');(out/'run/predictions/a.md').write_text('changed')
    with pytest.raises(ValueError,match='checksum'):runner.seal(fixture_plan(),'one',out,tmp_path/'z.zip','source')

def test_merge_materializes_missing_members_without_dropping_denominator(tmp_path):
    p=fixture_plan();out=output(tmp_path,'out');z=tmp_path/'z.zip';runner.seal(p,'one',out,z,'source')
    dest=tmp_path/'merged';report=runner.merge([z],p,'source',dest)
    assert report['G']['expected']==2 and report['G']['received']==1
    manifest=runner.read(dest/'G/predictions_manifest.json');assert len(manifest['files'])==2 and manifest['failed_samples']==1
    assert (dest/'G/predictions/b.md').read_bytes()==b''
    with pytest.raises(ValueError,match='Duplicate shard'):runner.merge([z,z],p,'source',tmp_path/'dup')

def test_checkpoint_needs_same_identity_and_hash(tmp_path):
    run=tmp_path/'run';(run/'predictions').mkdir(parents=True);p=run/'predictions/a.md';p.write_text('ok')
    sample={'sample_id':'a.png','benchmark_id':'EXT-01'};key=hashlib.sha256(b'a.png').hexdigest()
    runner.write(run/'page-checkpoints'/(key+'.json'),{'identity':'one','prediction':{**sample,'pred_file':'a.md','pred_sha256':runner.digest(p),'status':'OK'},'telemetry':{}})
    assert runner.checkpoint(run,sample,'one')
    with pytest.raises(ValueError,match='identity'):runner.checkpoint(run,sample,'two')
    p.write_text('tampered')
    with pytest.raises(ValueError,match='changed'):runner.checkpoint(run,sample,'one')

def test_probe_packages_are_env_specific_and_fail_on_missing_required(tmp_path,monkeypatch):
    import subprocess
    original_probe=runner.probe
    assert runner.ENV_PACKAGES['docling']==['docling-slim','pydantic']
    assert runner.ENV_PACKAGES['text']==['pymupdf','pydantic']
    seen_calls=[]
    def fake_probe(py,environment):
        seen_calls.append((Path(py).as_posix(),environment))
        return {'python':'3.11.0','platform':'Linux','torch':'2.12','cuda':True,'gpu':'Tesla T4','packages':{k:'1.0' for k in runner.ENV_PACKAGES[environment]}}
    monkeypatch.setattr(runner,'probe',fake_probe)
    monkeypatch.setattr(runner.subprocess,'check_output',lambda *a,**kw:'tesseract 5.5.3\n')
    pdf_map=tmp_path/'out/pdf_map.json';pdf_map.parent.mkdir(parents=True);pdf_map.write_text('{}',encoding='utf-8')
    plan={'plan_id':'test','jobs':{'doc_j':{'kind':'docling'},'v8_j':{'kind':'v8'}}}
    runner.request_identity(plan,'doc_j',tmp_path/'out',tmp_path/'env','src')
    assert seen_calls==[((tmp_path/'env/docling/bin/python').as_posix(),'docling')]
    seen_calls.clear();(tmp_path/'out/request.json').unlink()
    runner.request_identity(plan,'v8_j',tmp_path/'out',tmp_path/'env','src')
    assert seen_calls==[((tmp_path/'env/docling/bin/python').as_posix(),'docling'),((tmp_path/'env/text/bin/python').as_posix(),'text')]
    with pytest.raises(ValueError,match='Unknown env'):original_probe(tmp_path/'py','other')

    monkeypatch.undo()
    docling_py=ROOT/'.venv-v62/docling/Scripts/python.exe'
    text_py=ROOT/'.venv-v62/text/Scripts/python.exe'
    if docling_py.is_file() and text_py.is_file():
        d_res=runner.probe(docling_py,'docling')
        assert d_res['packages']['docling-slim']=='2.137.0'
        assert 'pydantic' in d_res['packages'] and 'pymupdf' not in d_res['packages']
        t_res=runner.probe(text_py,'text')
        assert 'pymupdf' in t_res['packages'] and 'pydantic' in t_res['packages']
        with pytest.raises(subprocess.CalledProcessError):runner.probe(docling_py,'text')
        with pytest.raises(subprocess.CalledProcessError):runner.probe(text_py,'docling')
