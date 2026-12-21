"""Black-box checks of the delegation audit with synthetic sessions only."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
SINCE = "2026-12-01T00:00:00Z"
TESTS = {"role": "test_engineer", "scope": "tests", "writes": ["backend/tests/a.py"]}
REVIEW = {"role": "independent_reviewer", "scope": "review", "writes": []}
SECRET = "private-prompt-never-echo"


def usage(thread="L", response="r", *, inputs=100, cached=40, outputs=10, at=SINCE):
    return {
        "type": "token_usage_record",
        "timestamp": at,
        "payload": {
            "thread_id": thread,
            "response_id": response,
            "usage": {
                "input_tokens": inputs,
                "cached_input_tokens": cached,
                "output_tokens": outputs,
                "reasoning_output_tokens": 5,
            },
        },
    }


def session(thread, *events, parent=None):
    metadata = {"id": thread}
    if parent:
        metadata["source"] = {"subagent": {"thread_spawn": {"parent_thread_id": parent}}}
    return [{"type": "session_meta", "payload": metadata}, *events]


@pytest.fixture()
def audit(tmp_path):
    def run(expected, *, tier="standard", agents=(), proposal=TESTS, used=30, logs=None):
        plan = {"tier": tier, "lead": "L", "since": SINCE, "agents": agents}
        if proposal is not None:
            plan["next"] = proposal
        path = tmp_path / "plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        command = [sys.executable, "-B", "scripts/audit_agent_usage.py", "--plan", str(path)]
        if used is not None:
            command += ["--used-percent", str(used)]
        if logs is None:
            logs = [session("L", usage())]
        for i, events in enumerate(logs):
            log = tmp_path / f"{i}.jsonl"
            log.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
            command += ["--log", str(log)]
        result = subprocess.run(command, cwd=BACKEND, capture_output=True, encoding="utf-8", timeout=15)
        assert SECRET not in result.stdout + result.stderr
        assert result.returncode == (2 if expected == "BLOCK" else 0), (result.stdout, result.stderr)
        report = json.loads(result.stdout)
        assert report["decision"] == expected, report
        assert isinstance(report["reasons"], list)
        if expected == "BLOCK":
            assert report["reasons"]
        return report

    return run


def test_ledger_counts_each_local_response_once_across_resets(audit):
    lead = session(
        "L",
        usage(response="old", at="2026-11-30T23:59:59Z"),
        usage(),
        {"type": "response_item", "payload": {"content": SECRET}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": None}}},
        usage(),
        usage(response="later", at="2026-12-08T00:00:00Z"),
    )
    child = session("A", usage(response="inherited"), usage("A"), parent="L")
    report = audit("REPORT", agents=[dict(TESTS, id="A")], proposal=None, logs=[lead, child])
    assert report["agents"] == 1
    assert report["calls"] == 3
    assert report["input_tokens"] == 300
    assert report["uncached_input_tokens"] == 180
    assert report["output_tokens"] == 30


@pytest.mark.parametrize(
    ("tier", "input_cap", "output_cap"),
    [
        ("small", 15000, 4000),
        ("standard", 40000, 10000),
        ("complex", 80000, 20000),
        ("critical", 120000, 35000),
    ],
)
def test_each_budget_blocks_even_review_at_85_percent(audit, tier, input_cap, output_cap):
    for inputs, outputs in [(input_cap * 85 // 100, 10), (60, output_cap * 85 // 100)]:
        for delta, expected in [(-1, "ALLOW"), (0, "BLOCK")]:
            event = usage(inputs=inputs + 40 + delta, outputs=outputs + delta)
            audit(expected, tier=tier, proposal=REVIEW, logs=[session("L", event)])


@pytest.mark.parametrize(("inputs", "outputs"), [(26000, 10), (60, 6500)])
def test_review_only_at_65_percent_of_either_budget(audit, inputs, outputs):
    for delta, expected in [(-1, "ALLOW"), (0, "BLOCK")]:
        event = usage(inputs=inputs + 40 + delta, outputs=outputs + delta)
        audit(expected, logs=[session("L", event)])


def test_account_thresholds(audit):
    assert not audit("ALLOW", used=64)["warnings"]
    assert audit("ALLOW", used=65)["warnings"]
    audit("ALLOW", used=74)
    audit("BLOCK", used=75)
    audit("ALLOW", used=84, proposal=REVIEW)
    for used in [85, 95, None, -1, 101]:
        audit("BLOCK", used=used, proposal=REVIEW)


@pytest.mark.parametrize(
    ("tier", "limit"), [("small", 1), ("standard", 2), ("complex", 3), ("critical", 4)]
)
def test_last_lifetime_slot_reserved_for_review(audit, tier, limit):
    team = [
        dict(TESTS, id="A"),
        {"id": "B", "role": "backend_engineer", "scope": "api", "writes": ["backend/api/b.py"]},
        {"id": "C", "role": "frontend_engineer", "scope": "ui", "writes": ["frontend/c.ts"]},
        dict(REVIEW, id="D"),
    ]
    logs = [session("L", usage())] + [session(t, usage(t), parent="L") for t in "ABCD"]
    previous = team[: limit - 1]
    writer = {"role": "ocr_engineer", "scope": "layout", "writes": ["backend/ocr/src/ocr_layout.py"]}
    audit("BLOCK", tier=tier, agents=previous, proposal=writer, logs=logs[:limit])
    audit("ALLOW", tier=tier, agents=previous, proposal=REVIEW, logs=logs[:limit])
    audit(
        "BLOCK",
        tier=tier,
        agents=team[:limit],
        proposal=dict(REVIEW, scope="second"),
        logs=logs[: limit + 1],
    )


def test_scope_and_write_conflicts_before_final_slot(audit):
    kwargs = {
        "tier": "complex",
        "agents": [dict(TESTS, id="A")],
        "logs": [session("L", usage()), session("A", usage("A"), parent="L")],
    }
    work = {"role": "backend_engineer", "scope": "api", "writes": ["backend/api/b.py"]}
    audit("ALLOW", proposal=work, **kwargs)
    audit("BLOCK", proposal=dict(work, scope="tests"), **kwargs)
    for path in ["backend/tests/a.py", "backend/tests"]:
        audit("BLOCK", proposal=dict(work, writes=[path]), **kwargs)


@pytest.mark.parametrize("role", ["independent_reviewer", "benchmark_auditor", "unknown"])
def test_reject_unauthorized_writer(audit, role):
    audit("BLOCK", proposal=dict(TESTS, role=role))


@pytest.mark.parametrize(
    "events",
    [
        [],
        [usage(at="2026-11-30T23:59:59Z")],
        [usage("A")],
        [usage(cached=101)],
        [usage(outputs=-1)],
        [usage(), usage(inputs=101)],
    ],
)
def test_missing_or_inconsistent_evidence_blocks_new_work(audit, events):
    audit("BLOCK", logs=[session("L", *events)])


def test_child_requires_matching_log_and_parent(audit):
    agents = [dict(TESTS, id="A")]
    logs = [session("L", usage())]
    audit("BLOCK", agents=agents, proposal=REVIEW, logs=logs)
    audit("BLOCK", agents=agents, proposal=REVIEW, logs=logs + [session("A", usage("A"), parent="B")])
    audit("BLOCK", agents=agents, proposal=REVIEW, logs=logs + [session("A", usage(), parent="L")])
