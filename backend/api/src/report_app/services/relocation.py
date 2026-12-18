"""Find candidates for manual comparison, never transfer approvals by geometry alone."""

from collections import defaultdict


def provenance(payload):
    return {
        key: payload.get(key)
        for key in (
            "config_hash",
            "code_hash",
            "dictionary",
            "completion",
            "keyword_hash",
            "alias_hash",
            "text_hash",
        )
    }


def overlap(a, b):
    if not a or not b:
        return 0
    i = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    total = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / total if total > 0 else 0


def previous_events(events, old, new, before, after):
    same = (
        old["receipt"] == new["receipt"]
        and old["payload"]["rubric"] == new["payload"]["rubric"]
        and provenance(old["payload"]) == provenance(new["payload"])
    )
    by_page = defaultdict(list)
    for row in after.values():
        by_page[row["page"]].append(row)
    for event in events:
        links = []
        for ref in event["evidence"]:
            original = before[ref]
            exact = original == after.get(ref)
            candidate = (
                after[ref]
                if exact
                else max(
                    by_page[original["page"]],
                    key=lambda r: overlap(original["bbox"], r["bbox"]),
                    default=None,
                )
            )
            ratio = overlap(original["bbox"], candidate["bbox"]) if candidate else 0
            links.append(
                dict(
                    page=original["page"],
                    text=original["raw"],
                    match=candidate["id"] if exact or ratio > 0 else None,
                    equal=exact,
                    iou=ratio,
                )
            )
        yield dict(
            event=event, exact=same and all(link["equal"] for link in links), run=old["run"], links=links
        )
