"""Download small, pinned public source files for STATIC review only."""
import datetime
import hashlib
import json
from pathlib import Path
import urllib.request

root = Path("scratch/phase_a_perf_20261211/upstream_pinned")
root.mkdir(parents=True, exist_ok=False)
rows = []
for name, repo, branch, paths in [
    ("vietocr", "pbcquoc/vietocr", "master", ["LICENSE", "vietocr/tool/translate.py", "vietocr/tool/predictor.py"]),
    ("mineru_vietocr", "nhducminh/MinerU-VietOCR", "vietocr-integration",
     ["LICENSE", "LICENSE.md", "mineru/model/ocr/vietocr_fast_batch.py", "VIETOCR_BENCHMARK_RESULTS.md"]),
]:
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/commits/{branch}",
                                    headers={"User-Agent": "OCR-Performance-Audit"})
    with urllib.request.urlopen(request, timeout=20) as stream:
        commit = json.load(stream)["sha"]
    for path in paths:
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
        try:
            with urllib.request.urlopen(url, timeout=20) as stream:
                content = stream.read(1_000_001)
            if len(content) > 1_000_000:
                raise ValueError("Unexpectedly large review file")
            local = root / (name + "_" + path.replace("/", "_"))
            local.write_bytes(content)
            rows.append(dict(repo=repo, commit=commit, path=path, url=url, local=str(local),
                             sha256=hashlib.sha256(content).hexdigest(), bytes=len(content), review_only=True))
        except Exception as exc:
            rows.append(dict(repo=repo, commit=commit, path=path, error=str(exc)))
save = root / "manifest.json"
save.write_text(json.dumps(dict(fetched_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                files=rows), indent=2), encoding="utf-8")
print(save)
for row in rows:
    print(row["repo"], row["commit"], row["path"], row.get("bytes", row.get("error")))
