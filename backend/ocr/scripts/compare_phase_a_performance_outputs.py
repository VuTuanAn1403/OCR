"""Strict paired artifact parity, excluding only named runtime duration keys."""
import argparse
import hashlib
import json
from pathlib import Path


SEMANTIC_FIELDS=("page_num","width","height","page_type","rendered_dpi","blocks","tables",
                 "formulas","diagrams","regions","evidence_blocks","raw_text","markdown_content")
METADATA_FIELDS=("primary_text_detection","orientation_geometry","text_evidence","rejected_ocr_lines",
                 "table_ocr_evidence","diacritic_retry","short_token_retry","docling_structure",
                 "reading_order","regional_ocr","layout_model","logical_page_id")


def clean(value,path=()):
    if isinstance(value,dict):
        return {k:clean(v,path+(k,)) for k,v in value.items()
                if not (k=="seconds" and any(p in path for p in
                            ("diacritic_retry","short_token_retry","layout_model","regional_ocr","docling_structure")))}
    if isinstance(value,list):return [clean(v,path+(str(i),)) for i,v in enumerate(value)]
    return value


def projection(page):
    result={k:page[k] for k in SEMANTIC_FIELDS}
    result['metadata']={k:page['metadata'][k] for k in METADATA_FIELDS if k in page['metadata']}
    result['quality']={k:v for k,v in page['quality'].items() if k not in ('time_taken_seconds','stage_seconds')}
    return clean(result)


def differences(left,right,path=''):
    if isinstance(left,dict) and isinstance(right,dict):
        for k in sorted(set(left)|set(right)):
            if k not in left or k not in right:yield dict(path=path+'/'+str(k),kind='missing_key')
            else:yield from differences(left[k],right[k],path+'/'+str(k))
    elif isinstance(left,list) and isinstance(right,list):
        if len(left)!=len(right):yield dict(path=path,kind='length',baseline=len(left),candidate=len(right))
        for i,(a,b) in enumerate(zip(left,right)):yield from differences(a,b,path+'/'+str(i))
    elif left!=right:
        row=dict(path=path,kind='value',baseline=left,candidate=right)
        if isinstance(left,(int,float)) and isinstance(right,(int,float)):
            row['abs_delta']=abs(left-right)
        yield row


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    baseline=sorted(args.baseline.glob('*.json'))
    by_page={}
    for path in baseline:
        data=json.loads(path.read_text(encoding='utf-8'))
        if 'page_num'in data:by_page.setdefault(data['page_num'],[]).append((path,data))
    rows=[]
    for path in sorted(args.candidate.glob('*.json')):
        data=json.loads(path.read_text(encoding='utf-8'))
        if 'page_num' not in data:continue
        refs=by_page.get(data['page_num'],[])
        if not refs:raise ValueError('No paired baseline for page '+str(data['page_num']))
        reference,expected=refs[0]
        expected_projection,actual_projection=projection(expected),projection(data)
        diffs=list(differences(expected_projection,actual_projection))
        rows.append(dict(page=data['page_num'],baseline=str(reference),candidate=str(path),
                         baseline_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
                         candidate_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         status='EXACT_SEMANTIC_PARITY' if not diffs else 'DIFFERENT',
                         text_equal=expected['raw_text']==data['raw_text'],markdown_equal=expected['markdown_content']==data['markdown_content'],
                         tables_equal=expected['tables']==data['tables'],evidence_equal=expected['evidence_blocks']==data['evidence_blocks'],
                         difference_count=len(diffs),differences=diffs))
    if not rows:raise ValueError('No candidate page artifacts')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(dict(protocol='exact-semantic-parity-v1',
        caveat='Not independent GT accuracy. Excludes only explicitly named runtime durations, retains confidences, candidates and review decisions.',
        comparisons=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps([dict(page=r['page'],candidate=r['candidate'],status=r['status'],differences=r['difference_count'],
                           text_equal=r['text_equal'],tables_equal=r['tables_equal']) for r in rows],ensure_ascii=True))


if __name__=='__main__':main()
