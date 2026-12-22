"""Weakness logging helper, paired statistical comparisons, and error inspection utilities."""
from __future__ import annotations

import json
from pathlib import Path
import random
import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[3]
WEAKNESS_LOG = ROOT / "research" / "external_gt" / "evidence" / "weakness_log.jsonl"


def append_weakness(entry: dict) -> None:
    WEAKNESS_LOG.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if WEAKNESS_LOG.is_file():
        existing = [json.loads(ln) for ln in WEAKNESS_LOG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # Upsert by id
    existing = [e for e in existing if e.get("id") != entry.get("id")]
    existing.append(entry)
    existing.sort(key=lambda e: e.get("id", ""))
    WEAKNESS_LOG.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in existing), encoding="utf-8")


def paired_comparison(
    eval_a_samples: list[dict],
    eval_b_samples: list[dict],
    metric_key: str,
    *,
    higher_is_better: bool = True,
    cluster_key: str = "cluster_id",
    seed: int = 20261201,
    B: int = 1000,
) -> dict:
    map_a = {s["sample_id"]: s for s in eval_a_samples}
    map_b = {s["sample_id"]: s for s in eval_b_samples}
    common = sorted(set(map_a) & set(map_b))

    pairs = []
    for sid in common:
        va = map_a[sid].get(metric_key)
        vb = map_b[sid].get(metric_key)
        if va is None or vb is None:
            continue
        cl = map_a[sid].get(cluster_key) or sid
        pairs.append((sid, cl, float(va), float(vb)))

    if not pairs:
        return {"n": 0, "mean_a": None, "mean_b": None, "delta_a_minus_b": None, "ci_low": None, "ci_high": None, "wilcoxon_p": None, "a_better_count": 0, "b_better_count": 0, "tie_count": 0}

    vals_a = np.array([p[2] for p in pairs])
    vals_b = np.array([p[3] for p in pairs])
    diffs = vals_a - vals_b

    by_cl: dict[str, list[float]] = {}
    for _, cl, va, vb in pairs:
        by_cl.setdefault(cl, []).append(va - vb)
    cl_keys = sorted(by_cl.keys())
    rng = random.Random(seed)
    boots = []
    for _ in range(B):
        samp = [cl_keys[rng.randrange(len(cl_keys))] for _ in range(len(cl_keys))]
        boots.append(float(np.mean([d for ck in samp for d in by_cl[ck]])))
    boots.sort()

    nonzero = diffs[np.abs(diffs) > 1e-12]
    if len(nonzero) >= 3:
        _, p_val = wilcoxon(nonzero)
        p_val = float(p_val)
    else:
        p_val = None

    if higher_is_better:
        a_better = int(np.sum(diffs > 1e-9))
        b_better = int(np.sum(diffs < -1e-9))
    else:
        a_better = int(np.sum(diffs < -1e-9))
        b_better = int(np.sum(diffs > 1e-9))
    ties = len(pairs) - a_better - b_better

    return {
        "n": len(pairs),
        "clusters": len(cl_keys),
        "mean_a": round(float(np.mean(vals_a)), 4),
        "mean_b": round(float(np.mean(vals_b)), 4),
        "delta_a_minus_b": round(float(np.mean(diffs)), 4),
        "ci_low": round(float(np.percentile(boots, 2.5)), 4),
        "ci_high": round(float(np.percentile(boots, 97.5)), 4),
        "wilcoxon_p": p_val,
        "a_better_count": a_better,
        "b_better_count": b_better,
        "tie_count": ties,
    }
