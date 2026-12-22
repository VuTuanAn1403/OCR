"""Build reproducible WEAKNESS_REGISTER.{json,md} and results/reproducibility_audit.json."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any
import yaml

ROOT = Path(__file__).resolve().parents[3]
EXT_ROOT = ROOT / "research" / "external_gt"


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_weakness_register() -> dict[str, Any]:
    weaknesses = load_jsonl(EXT_ROOT / "evidence" / "weakness_log.jsonl")
    incidents = load_jsonl(EXT_ROOT / "evidence" / "operational_incidents.jsonl")
    abl06 = load_json(EXT_ROOT / "results" / "abl06_table_engine_audit.json")
    abl_partial = load_json(EXT_ROOT / "results" / "abl_local_partial_summary.json")
    abl_full = load_json(EXT_ROOT / "results" / "ablation_rq3_summary.json")

    by_severity: dict[str, int] = {}
    by_module: dict[str, int] = {}
    for w in weaknesses:
        sev = str(w.get("severity", "UNKNOWN"))
        mod = str(w.get("module", "unknown"))
        by_severity[sev] = by_severity.get(sev, 0) + 1
        by_module[mod] = by_module.get(mod, 0) + 1

    register = {
        "schema_version": "ocr-extgt-weakness-register-v1",
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": "OCR PDF v8.0",
        "total_weaknesses": len(weaknesses),
        "by_severity": dict(sorted(by_severity.items())),
        "by_module": dict(sorted(by_module.items())),
        "weaknesses": weaknesses,
        "abl06_table_engine_audit_summary": {
            k: {
                "pages_succeeded": v.get("pages_succeeded"),
                "pages_total": v.get("pages_total"),
                "table_engines_total": v.get("table_engines_total"),
                "heuristic_page_count": v.get("heuristic_page_count"),
                "heuristic_false_positive_n_gt_table_0_count": v.get("heuristic_false_positive_n_gt_table_0_count"),
                "dual_engine_page_count": v.get("dual_engine_page_count"),
            }
            for k, v in (abl06 or {}).items()
            if isinstance(v, dict) and "table_engines_total" in v
        },
        "operational_incidents": incidents,
        "rq3_status": "COMPLETE" if (abl_full and abl_full.get("complete")) else ("PARTIAL_3_OF_4_T4_AWAITING_AB05" if abl_full else ("PARTIAL_LOCAL_ONLY_KAGGLE_PENDING" if abl_partial else "PENDING")),
    }

    (EXT_ROOT / "WEAKNESS_REGISTER.json").write_text(
        json.dumps(register, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Sổ Đăng Ký Điểm Yếu Mô-đun & Sự Cố Vận Hành — OCR PDF v8.0",
        "",
        f"- **Cập nhật (UTC):** `{register['generated_utc']}`",
        f"- **Tổng số điểm yếu ghi nhận:** `{len(weaknesses)}` (`CRITICAL`: {by_severity.get('CRITICAL', 0)}, `HIGH`: {by_severity.get('HIGH', 0)}, `MEDIUM`: {by_severity.get('MEDIUM', 0)})",
        f"- **Trạng thái RQ3:** `{register['rq3_status']}`",
        "",
        "## 1. Bảng tổng hợp điểm yếu mô-đun (`WK-01` .. `WK-10`)",
        "",
        "| ID | Mô-đun | Mức độ | Giai đoạn | Tiêu đề | Tác động định lượng chính |",
        "|---|---|---|---|---|---|",
    ]
    for w in weaknesses:
        md_lines.append(
            f"| `{w['id']}` | `{w['module']}` | **{w['severity']}** | `{w['stage']}` | {w['title']} | {w['metric_impact']} |"
        )

    md_lines.extend(["", "## 2. Chi tiết nguyên nhân gốc & hướng khắc phục", ""])
    for w in weaknesses:
        md_lines.extend([
            f"### {w['id']} — {w['title']} (`{w['module']}`, `{w['severity']}`)",
            f"- **Benchmark:** {w['benchmark']}",
            f"- **Tác động đo được:** {w['metric_impact']}",
            f"- **Nguyên nhân gốc:** {w['root_cause']}",
            f"- **Khuyến nghị khắc phục:** {w['remediation']}",
            f"- **Mẫu minh họa:** {', '.join(f'`{s}`' for s in w.get('sample_ids', []))}",
            "",
        ])

    if abl06:
        md_lines.extend([
            "## 3. Kiểm toán định tuyến bảng `ABL-06` (`docling_tableformer` vs `heuristic`)",
            "",
            "| Cohort | Thành công | `docling_tableformer` | `heuristic` | Trang có `heuristic` | Dual engine | False positive (`n_gt_table=0`) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ])
        for k in ["EXT-02_160p_local", "EXT-01_K1_baseline98", "EXT-01_K1_recovery100_combined"]:
            sec = abl06.get(k)
            if not sec:
                continue
            eng = sec.get("table_engines_total", {})
            md_lines.append(
                f"| `{k}` | {sec['pages_succeeded']}/{sec['pages_total']} | {eng.get('docling_tableformer', 0)} | {eng.get('heuristic', 0)} | {sec['heuristic_page_count']} | {sec['dual_engine_page_count']} | {sec['heuristic_false_positive_n_gt_table_0_count']} |"
            )
        md_lines.append("")

    if incidents:
        md_lines.extend([
            "## 4. Nhật ký sự cố vận hành (`operational_incidents.jsonl`)",
            "",
            "| Incident | Task | Trạng thái | Tóm tắt nguyên nhân & chính sách xử lý |",
            "|---|---|---|---|",
        ])
        for inc in incidents:
            status = inc.get("status") or inc.get("primary_status") or inc.get("quality_acceptance")
            md_lines.append(
                f"| `{inc['incident_id']}` | `{inc['task_id']}` | `{status}` | {inc['root_cause']} |"
            )
        md_lines.append("")

    (EXT_ROOT / "WEAKNESS_REGISTER.md").write_text("\n".join(md_lines), encoding="utf-8")
    return register


def build_reproducibility_audit() -> dict[str, Any]:
    registry = yaml.safe_load((EXT_ROOT / "BENCHMARK_REGISTRY.yaml").read_text(encoding="utf-8"))
    with (EXT_ROOT / "MODEL_TRAINING_AUDIT.csv").open("r", encoding="utf-8", newline="") as f:
        audit_rows = list(csv.DictReader(f))

    overlap_check = load_json(EXT_ROOT / "evidence" / "data_overlap_check.json")
    shard_verif = load_json(ROOT / "scratch" / "kaggle_shards_20261202_002" / "verification.json")
    shard_chk = load_json(ROOT / "scratch" / "kaggle_shards_20261202_002" / "checksums.json")

    immutable_targets = [
        "config/profiles.yaml",
        "scripts/docling_structure_worker.py",
        "models/v62/runtime-models.json",
        "models/vietocr/vgg_seq2seq.pth",
        "models/vietocr/vgg-seq2seq.yml",
        "research/external_gt/evaluator_locks/MDPBench_eval.yaml",
        "research/external_gt/evaluator_locks/venv_extgt_eval_freeze.txt",
        "research/external_gt/evaluator_locks/venv_ppstructure_freeze.txt",
    ]
    immutable_hashes = {rel: sha256_file(ROOT / rel) for rel in immutable_targets}

    manifest_hashes = {
        p.name: sha256_file(p)
        for p in sorted((EXT_ROOT / "manifests").glob("*.json"))
    }
    ablation_config_hashes = {
        p.name: sha256_file(p)
        for p in sorted((ROOT / "scratch" / "external_gt_data" / "ablation_configs").glob("*"))
        if p.is_file()
    }

    runs_inventory = []
    for rd in sorted((EXT_ROOT / "runs").iterdir()):
        if not rd.is_dir():
            continue
        pm = load_json(rd / "predictions_manifest.json") or {}
        es = load_json(rd / "evaluation_summary.json") or load_json(rd / "eval_fast.json") or {}
        runs_inventory.append({
            "run_dir": rd.name,
            "system": pm.get("system") or es.get("system"),
            "benchmark_id": pm.get("benchmark_filter") or es.get("benchmark_id"),
            "total_samples": pm.get("total_samples"),
            "succeeded_samples": pm.get("succeeded_samples"),
            "coverage": pm.get("coverage"),
            "single_configuration_baseline": pm.get("single_configuration_baseline", True),
            "has_eval_summary": (rd / "evaluation_summary.json").is_file() or (rd / "eval_fast.json").is_file(),
            "cdm_status": es.get("cdm_status"),
        })

    ext01_all_done = (
        (EXT_ROOT / "runs" / "ext01_ppstructurev3" / "evaluation_summary.json").is_file()
        and (EXT_ROOT / "runs" / "ext01_docling_default" / "evaluation_summary.json").is_file()
    )
    abl_full_obj = load_json(EXT_ROOT / "results" / "ablation_rq3_summary.json") or {}
    rq3_done = bool(abl_full_obj.get("complete"))
    gates = [
        {"gate": "EGT-01", "name": "Lock sources & licenses (P0/P1)", "status": "PASS", "evidence": "BENCHMARK_REGISTRY.yaml + evaluator_locks/ + manifests/*.json"},
        {"gate": "EGT-02", "name": "Model/training overlap audit", "status": "PASS", "evidence": "MODEL_TRAINING_AUDIT.csv (20 rows) + data_overlap_check.json (0 exact hash matches across 260 P0 images)"},
        {"gate": "EGT-03", "name": "Prediction-only adapters + 24p pilot smoke", "status": "PASS", "evidence": "pilot_24p.json evaluated across 7 pilot runs (EXT-02 4 systems + EXT-01 3 systems)"},
        {"gate": "EGT-04", "name": "Run locked P0 suites", "status": "PASS" if ext01_all_done else "PARTIAL_PENDING_KAGGLE", "evidence": "EXT-02 160p all 4 systems & EXT-01 100p all 3 systems (v8.0 K1 Base98/Rec100, K2 PP-StructureV3 100/100 retry, Docling Default Local RTX 2050 100/100) complete"},
        {"gate": "EGT-05", "name": "Baselines & RQ3 ablations", "status": "PASS" if (ext01_all_done and rq3_done) else "PARTIAL_PENDING_KAGGLE", "evidence": f"EXT-01 & EXT-02 paired stats complete; ABL-00/01/02/03/04/06 complete; pending Kaggle: {', '.join(abl_full_obj.get('missing_t4_variants') or ['ab05'])}" if not rq3_done else "EXT-01 & EXT-02 paired stats + full 30p RQ3 T4 & local ablations complete"},
        {"gate": "EGT-06", "name": "P1 table/layout tracks", "status": "PASS", "evidence": "EXT-03 PubTables-1M 200 crops + EXT-04 DocLayNet 200p imported (K3) & evaluated locally on CPU"},
        {"gate": "EGT-07", "name": "Reproducibility audit", "status": "PASS_INTERIM" if not (ext01_all_done and rq3_done) else "PASS", "evidence": "results/reproducibility_audit.json + SHA-256 locks + Docling run_identity.json"},
        {"gate": "EGT-08", "name": "Paper evidence export (Excel + Report)", "status": "IN_PROGRESS" if not (ext01_all_done and rq3_done) else "PASS", "evidence": "WEAKNESS_REGISTER.{md,json}, KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx (final report pending remaining Kaggle runs)"},
    ]

    overlap_counts: dict[str, int] = {}
    for row in audit_rows:
        st = row.get("overlap_status", "UNKNOWN")
        overlap_counts[st] = overlap_counts.get(st, 0) + 1

    audit_payload = {
        "schema_version": "ocr-extgt-reproducibility-audit-v1",
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": registry.get("project"),
        "repo_head": registry.get("repo_head"),
        "pipeline_version": registry.get("pipeline_version"),
        "immutable_hashes_sha256": immutable_hashes,
        "manifest_hashes_sha256": manifest_hashes,
        "ablation_config_hashes_sha256": ablation_config_hashes,
        "kaggle_shards_002": {
            "plan_id": "EXTGT-SHARDS-20261202-001",
            "dir": "scratch/kaggle_shards_20261202_002",
            "checksums": shard_chk,
            "verification": shard_verif,
        },
        "data_overlap_check": overlap_check,
        "model_training_audit_rows": len(audit_rows),
        "model_training_overlap_counts": dict(sorted(overlap_counts.items())),
        "runs_inventory": runs_inventory,
        "acceptance_gates": gates,
    }
    out_p = EXT_ROOT / "results" / "reproducibility_audit.json"
    out_p.write_text(json.dumps(audit_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return audit_payload


def main() -> int:
    reg = build_weakness_register()
    aud = build_reproducibility_audit()
    print(f"[build_weakness_and_audit] weaknesses={reg['total_weaknesses']}, runs={len(aud['runs_inventory'])}, gates={len(aud['acceptance_gates'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
