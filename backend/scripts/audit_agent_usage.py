"""Read explicit local Codex rollouts and evaluate one proposed delegation. No writes."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

# Uncached input, output (includes reasoning), cumulative children.
BUDGETS = {
    "small": (15_000, 4_000, 1),
    "standard": (40_000, 10_000, 2),
    "complex": (80_000, 20_000, 3),
    "critical": (120_000, 35_000, 4),
}
REVIEW = "independent_reviewer"
READ_ONLY = {REVIEW, "benchmark_auditor"}
ROLES = READ_ONLY | {"backend_engineer", "frontend_engineer", "test_engineer", "ocr_engineer"}


class Invalid(Exception):
    """Only constant reason codes can be returned to the caller."""


def require(valid, code):
    if not valid:
        raise Invalid(code)


def identifier(value):
    require(isinstance(value, str) and value.strip() and value == value.strip(), "invalid_identifier")
    return value


def instant(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None, "timezone_required")
    return dt


def paths(writes):
    require(isinstance(writes, list), "invalid_writes")
    result = set()
    for name in writes:
        parts = tuple(identifier(name).replace("\\", "/").casefold().split("/"))
        require(
            all(p and p == p.strip() and p == p.rstrip(".") for p in parts)
            and not any(c in name for c in ':*?"<>|\0'),
            "invalid_relative_path",
        )
        result.add(parts)
    return result


def validate_scopes(plan, assignments):
    scopes = set()
    owned = paths(plan.get("lead_writes", []))
    for entry in assignments:
        role = entry["role"]
        require(role in ROLES, "unknown_role")
        scope = " ".join(identifier(entry["scope"]).casefold().split())
        require(scope not in scopes, "duplicate_scope")
        scopes.add(scope)
        targets = paths(entry["writes"])
        require(not targets or role not in READ_ONLY, "read_only_role")
        for path in targets:
            for prev in owned:
                require(path[: len(prev)] != prev and prev[: len(path)] != path, "write_conflict")
        owned.update(targets)


def counts(usage):
    inputs, cached, outputs = (
        usage[k] for k in ("input_tokens", "cached_input_tokens", "output_tokens")
    )
    reasoning = usage.get("reasoning_output_tokens", 0)
    require(
        all(type(n) is int and n >= 0 for n in (inputs, cached, outputs, reasoning))
        and cached <= inputs
        and reasoning <= outputs
        and inputs + outputs > 0,
        "invalid_usage",
    )
    return inputs, cached, outputs


def read_log(path, lead, children, since, records):
    with path.open(encoding="utf-8-sig") as log:
        first = json.loads(log.readline())
        require(first["type"] == "session_meta", "missing_session_metadata")
        metadata = first["payload"]
        thread = identifier(metadata["id"])
        source = metadata.get("source")
        if thread != lead:
            require(thread in children, "unlisted_thread")
            parent = source["subagent"]["thread_spawn"]["parent_thread_id"]
            require(parent == lead, "wrong_parent")
        else:
            require(not isinstance(source, dict) or "subagent" not in source, "nested_delegation")
        for line in log:
            event = json.loads(line)
            kind = event["type"]
            if kind not in ("token_usage_record", "event_msg"):
                continue
            data = event["payload"]
            if kind == "event_msg":
                # Ignore cumulative token_count and replayed activity from other threads.
                if data.get("type") != "item_completed" or data.get("thread_id") != thread:
                    continue
                item = data["item"]
                if item.get("type") == "SubAgentActivity" and instant(event["timestamp"]) >= since:
                    target = item["agent_thread_id"]
                    if thread == lead:
                        require(target in children, "unlisted_child")
                    else:
                        # A child can send status or results back to its Lead.
                        require(target == lead and item.get("kind") == "interacted", "nested_delegation")
                continue
            if data["thread_id"] != thread or instant(event["timestamp"]) < since:
                continue
            key = (thread, identifier(data["response_id"]))
            usage = counts(data["usage"])
            require(records.setdefault(key, usage) == usage, "conflicting_usage")


def audit(plan, logs, used):
    lead = identifier(plan["lead"])
    since = instant(plan["since"])
    entries = plan["agents"]
    require(isinstance(entries, list), "invalid_ledger")
    children = {identifier(a["id"]) for a in entries}
    require(lead not in children and len(entries) == len(children), "duplicate_thread")
    cap_in, cap_out, limit = BUDGETS[plan["tier"]]
    records = {}
    for log in logs:
        read_log(log, lead, children, since, records)
    require({thread for thread, _ in records} == children | {lead}, "missing_usage")
    inputs, cached, outputs = (sum(column) for column in zip(*records.values()))
    uncached = inputs - cached
    percent = max(uncached * 100 / cap_in, outputs * 100 / cap_out)
    reasons, warnings = [], []
    proposed = plan.get("next")
    if "next" in plan:
        require(isinstance(proposed, dict), "invalid_proposal")
    assignments = entries if proposed is None else [*entries, proposed]
    try:
        validate_scopes(plan, assignments)
    except Invalid as invalid:
        reasons.append(str(invalid))
    if len(assignments) > limit:
        reasons.append("agent_limit")
    if proposed is not None:
        if any(a["role"] == REVIEW for a in entries):
            reasons.append("reuse_reviewer_or_owner")
        if len(assignments) == limit and proposed["role"] != REVIEW:
            reasons.append("reserve_reviewer")

    if used is None:
        warnings.append("account_unknown")
        if proposed is not None:
            reasons.append("account_unknown")
    else:
        require(0 <= used <= 100, "invalid_account_percent")
    pressure = max(percent, used if used is not None else percent)
    if pressure >= 95:
        action = "STOP"
    elif pressure >= 85:
        action = "HANDOFF"
    elif percent >= 65 or (used is not None and used >= 75):
        action = "REVIEW_ONLY"
    elif pressure >= 65:
        action = "PLANNED_ONLY"
    elif pressure >= 50:
        action = "WATCH"
    else:
        action = "NORMAL"
    if pressure >= 65:
        warnings.append(action)
    if proposed is not None:
        if action in ("STOP", "HANDOFF"):
            reasons.append("budget_stop")
        elif action == "REVIEW_ONLY" and proposed["role"] != REVIEW:
            reasons.append("review_only")
    return {
        "decision": "BLOCK" if reasons else "REPORT" if proposed is None else "ALLOW",
        "action": action,
        "reasons": reasons,
        "warnings": warnings,
        "agents": len(entries),
        "agent_limit": limit,
        "calls": len(records),
        "input_tokens": inputs,
        "cached_input_tokens": cached,
        "uncached_input_tokens": uncached,
        "output_tokens": outputs,
        "task_percent": round(percent, 3),
        "account_percent": used,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, help="Task JSON file or - for stdin")
    parser.add_argument(
        "--log", action="append", type=Path, required=True, help="One local JSONL rollout"
    )
    parser.add_argument("--used-percent", type=float, help="Current shared 5-hour account usage, 0..100")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.plan == "-" else Path(args.plan).read_text(encoding="utf-8-sig")
        result = audit(json.loads(raw), args.log, args.used_percent)
    except Invalid as invalid:
        result = {"decision": "BLOCK", "reasons": [str(invalid)]}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        result = {"decision": "BLOCK", "reasons": ["invalid_or_unreadable_input"]}
    print(json.dumps(result, allow_nan=False))
    return 2 if result["decision"] == "BLOCK" else 0


if __name__ == "__main__":
    sys.exit(main())
