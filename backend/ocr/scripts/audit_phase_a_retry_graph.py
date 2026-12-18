"""Reconstruct measured retry lineage, validating every image proposal hash.

Read-only replay of recorded model responses; never OCR or GT correction.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps
from phase_a_perf_lab import pixel_key


def main():
    root = Path(__file__).resolve().parents[1]
    evidence = root / "scratch/phase_a_perf_20261211"
    base = evidence / "baseline123_001/diagnostic"
    crops = json.loads((base / "fixed_crops.json").read_text(encoding="utf-8"))
    audits = json.loads((base / "retry_audits.json").read_text(encoding="utf-8"))
    page = json.loads((base / "page-0123.json").read_text(encoding="utf-8"))
    config = json.loads((base.parent / "config.json").read_text(encoding="utf-8"))
    by_id = {x["id"]: x for x in crops["crops"]}
    calls = {x["category"]: x for x in crops["calls"]}
    first = calls["first_pass"]
    detections = page["metadata"]["primary_text_detection"]["detections"]
    assert len(detections) == len(first["ids"]) == 53
    images = [Image.open(by_id[k]["path"]).convert("RGB") for k in first["ids"]]
    assert all(im.height < 1.5 * im.width for im in images), "Vertical variants require another lineage mapping"
    active_images, scores = list(images), list(first["probabilities"])
    graph = [dict(detection_id=d["id"], crop_index=i, original_crop_id=first["ids"][i], retries={})
             for i,d in enumerate(detections)]

    def stage(name):
        return next(x["audit"] for x in audits if x["category"] == name and x["audit"])

    observed = []
    for key, audit in stage("retry.line_context").items():
        i = int(key)
        graph[i]["retries"]["line_context"] = len(audit["candidates"])
        variants = []
        for candidate in audit["candidates"]:
            image = ImageOps.expand(images[i], border=tuple(candidate["padding_pixels"]), fill=(255,255,255))
            variants.append(image)
            observed.append(pixel_key(image))
        if audit["applied"]:
            index = audit["selected_candidate"]
            active_images[i], scores[i] = variants[index], audit["candidates"][index]["confidence"]
    assert observed == calls["retry.line_context"]["ids"]

    observed = []
    for key,audit in stage("retry.long_line").items():
        i = int(key)
        graph[i]["retries"]["long_line"] = len(audit["segments"])
        observed.extend(pixel_key(images[i].crop(segment["crop_box"])) for segment in audit["segments"])
        if audit["applied"]:
            active_images[i] = images[i]
            scores[i] = min(s["confidence"] for s in audit["segments"])
    assert observed == calls["retry.long_line"]["ids"]

    observed = []
    for i,(image,score) in enumerate(zip(active_images,scores)):
        if score >= config["horizontal_180_retry_threshold"]:
            continue
        graph[i]["retries"]["rotation180"] = 1
        observed.append(pixel_key(image.transpose(Image.Transpose.ROTATE_180)))
    assert observed == calls["retry.rotation180"]["ids"]

    transform = page["metadata"]["primary_text_detection"]["pixel_to_page"]
    for line in stage("retry.diacritic")["lines"]:
        matches = []
        for i,det in enumerate(detections):
            projected = [det["bbox"][0]*transform[0][0], det["bbox"][1]*transform[1][1],
                         det["bbox"][2]*transform[0][0], det["bbox"][3]*transform[1][1]]
            if all(abs(a-b) <= .011 for a,b in zip(projected,line["bbox"])):
                matches.append(i)
        assert len(matches) == 1, matches
        graph[matches[0]]["retries"]["diacritic"] = len(line["image_candidates"])
    assert sum(r["retries"].get("diacritic",0) for r in graph) == len(calls["retry.diacritic"]["ids"])
    counts = Counter()
    for row in graph:
        counts.update(row["retries"])
    assert sum(counts.values()) == 226
    report = dict(protocol="recorded-retry-lineage-v1", original_lines=len(graph),
        lines_with_retry=sum(bool(x["retries"]) for x in graph),
        lines_without_retry=sum(not x["retries"] for x in graph), retry_crops_by_reason=dict(counts),
        extra_crop_count=sum(counts.values()),
        extra_crops_per_original_line_histogram=dict(Counter(sum(x["retries"].values()) for x in graph)),
        source_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in [base/"fixed_crops.json",base/"retry_audits.json",base/"page-0123.json",Path(__file__)]},
        caveat="Recorded baseline routing only. Distinct padded/partition/rotated crops remain required evidence; not independent GT accuracy.",
        lines=graph)
    target = evidence/"retry_lineage.json"
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("lines","source_sha256")},ensure_ascii=False))


if __name__ == "__main__":
    main()
