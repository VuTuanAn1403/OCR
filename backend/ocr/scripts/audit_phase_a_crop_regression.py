"""Output-to-output regression metrics. Baseline predictions are NOT GT."""
import importlib.util
import json
from collections import Counter
from pathlib import Path
import sys
import unicodedata

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]


def distance(left,right):
    previous=list(range(len(right)+1))
    for i,a in enumerate(left,1):
        current=[i]
        for j,b in enumerate(right,1):
            current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(a!=b)))
        previous=current
    return previous[-1]


def main():
    from benchmark.scientific_evaluation.ocr_metric import compute_dser_strict_detailed
    from ocr_text.numeric_guard import preserves_numeric_evidence
    evidence=ROOT/'scratch/phase_a_perf_20261211'
    crops=json.loads((evidence/'baseline123_001/diagnostic/fixed_crops.json').read_text(encoding='utf-8'))
    initial=next(r for r in crops['calls'] if r['category']=='first_pass')
    rows=[]
    for directory in sorted(evidence.iterdir()):
        if not directory.is_dir() or not (directory/'results.json').exists():continue
        manifest=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
        expected=initial['texts'] if manifest['scope']=='first' else [t for r in crops['calls'] for t in r['texts']]
        for path in sorted(directory.glob('*-r0.json')):
            data=json.loads(path.read_text(encoding='utf-8'))
            texts=data['texts']
            edits=word_edits=characters=words=slots=slot_errors=0
            numeric_failures=[]
            for i,(ref,pred) in enumerate(zip(expected,texts)):
                ref,pred=unicodedata.normalize('NFC',ref),unicodedata.normalize('NFC',pred)
                characters+=len(ref);words+=len(ref.split())
                if ref!=pred:
                    edits+=distance(ref,pred);word_edits+=distance(ref.split(),pred.split())
                metrics=compute_dser_strict_detailed(ref,pred)
                # Store full per-crop results instead of guessing field meaning.
                slots+=metrics['ref_slots'];slot_errors+=metrics['dser_errors']
                if not preserves_numeric_evidence(ref,pred):numeric_failures.append(i)
            rows.append(dict(run=directory.name,case=data['row']['case'],scope=manifest['scope'],crop_count=len(texts),
                baseline_output_reference_characters=characters,baseline_output_character_edits=edits,
                baseline_output_cer=edits/characters if characters else None,
                baseline_output_reference_words=words,baseline_output_word_edits=word_edits,
                baseline_output_wer=word_edits/words if words else None,
                baseline_output_dser_errors=slot_errors,baseline_output_ref_slots=slots,
                baseline_output_dser=slot_errors/slots if slots else None,
                numeric_guard_disagreement_count=len(numeric_failures),numeric_guard_disagreement_indices=numeric_failures,
                raw_artifact=str(path),raw_output_comparison=data['row']['comparison']))
    out=evidence/'crop_regression_metrics.json'
    out.write_text(json.dumps(dict(protocol='baseline-output-regression-v1',
        independent_GT_accuracy='NOT_EVALUATED',
        caveat='Baseline output is reference for change detection only. Metrics do not certify OCR accuracy, table placement or content recall to PDF.',
        results=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    print(out)
    for row in rows:print(row['run'],row['case'],row['baseline_output_character_edits'],row['baseline_output_word_edits'],
                           row['baseline_output_dser_errors'],row['numeric_guard_disagreement_count'])


if __name__=='__main__':main()
