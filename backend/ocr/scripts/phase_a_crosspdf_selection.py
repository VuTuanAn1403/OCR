"""Select continuity-reviewed sessions without changing raw measurements."""
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def selection(evidence):
    path=evidence/"run_selection.json"
    return read(path) if path.exists() else {"replacements":{}}


def directory_for(evidence,document,review=None):
    review=review if review is not None else selection(evidence)
    replacement=review.get("replacements",{}).get(document)
    directory=(evidence/(replacement["replacement_directory"] if replacement else "runs/"+document)).resolve()
    directory.relative_to(evidence.resolve())
    return directory


def resource_continuity(directory):
    values=[json.loads(line)["time_unix"] for line in (directory/"resources.jsonl").read_text(encoding="utf-8").splitlines()]
    gaps=[b-a for a,b in zip(values,values[1:])]
    if len(values)<2 or any(gap<0 for gap in gaps):
        raise ValueError("Insufficient or nonmonotonic resource samples: "+str(directory))
    return dict(samples=len(values),maximum_gap_seconds=max(gaps),uninterrupted_at_30_second_threshold=max(gaps)<=30)
