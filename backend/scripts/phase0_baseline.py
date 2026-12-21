"""Measure local HTTP and SQLite costs on a disposable, fixed-shape schema 001 store."""

import argparse
import gzip
import hashlib
import json
import platform
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from dti_engine.contracts import CODE_HASH, CONFIG_HASH, IND, RUBRIC
from dti_engine.weighting import make
from fastapi.testclient import TestClient
from report_app.core import Settings, atomic, digest, dump
from report_app.main import create_app
from report_app.persistence import StoreConnection, connection
from report_app.persistence.publication import report_document


def seed(settings, size, evidence_rows=0):
    """One complete synthetic publication with a review and 18 scores per document."""
    weights = dump(make())
    stamp = "2026-01-01T00:00:00+00:00"
    folder = settings.runs / "baseline"
    ids = []
    rows = [
        dict(id=f"p{i}", page=1, raw=f"Synthetic evidence {i}", bbox=None, sources=[], review=False)
        for i in range(evidence_rows)
    ]
    archive = gzip.compress(dump(rows).encode())
    with connection(settings, True) as db:
        db.execute(
            "insert into runs(id,created,weights,revision) values('baseline',?,?,?)",
            (stamp, weights, size),
        )
        for number in range(size):
            rid = f"doc{number:04d}"
            ids.append(rid)
            payload = dict(
                scores={
                    code: {"score": 2 if code == "IN2" else None, "evidence": [], "reason": "synthetic"}
                    for code in IND
                },
                keywords=[],
                approved=[],
                warnings={},
                evidence_sha256=hashlib.sha256(archive).hexdigest(),
                warning_count=0,
                n_rows=evidence_rows,
                ocr_status="NEEDS_REVIEW",
                pages=1,
                rubric=RUBRIC,
                config_hash=CONFIG_HASH,
                code_hash=CODE_HASH,
                metadata_source="manual",
                original=f"inputs/{rid}.pdf",
                sha=digest(rid),
                receipt=digest(["test", rid]),
            )
            atomic(folder / f"{rid}.json", report_document(rid, rid, 2024, payload))
            atomic(settings.evidence / f"{rid}.json.gz", archive)
            db.execute(
                "insert into reports values(?, 'baseline', ?, ?, 2024, 'UNKNOWN', ?, ?, ?, ?, ?)",
                (rid, rid, rid, payload["sha"], payload["receipt"], dump(payload), weights, stamp),
            )
            db.execute(
                """insert into reviews(event,report,code,score,reviewer,reason,evidence,
                reviewed_at,mode,row_version) values(?,?,'IN2',0,'test','synthetic','[]',?,'assisted',1)""",
                (f"event{number:04d}", rid, stamp),
            )
        result = dict(run="baseline", ids=ids, errors=[])
        atomic(
            folder / "manifest.json",
            dict(
                result,
                weights=json.loads(weights)["version"],
                config=CONFIG_HASH,
                code=CODE_HASH,
                rubric=RUBRIC,
            ),
        )
        atomic(settings.logs / "dti/baseline.json", dict(result, finished=stamp))
        db.execute("insert into closed_runs values('baseline')")


@dataclass
class Sample:
    selects: int = 0
    rows_returned: int = 0
    response_bytes: int = 0
    http_ms: float = 0
    write_ms: float = 0


def measure(client, settings, endpoint, size, *, contract="dti-1.5", viewer=None):
    sample = Sample()
    connect = sqlite3.connect

    class Probe(StoreConnection):
        started = None

        def execute(self, sql, parameters=()):
            # Deferred WAL transactions acquire the write lock during the first
            # mutation. Include that statement (and any wait) in the upper bound.
            if self.started is None and sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
                self.started = perf_counter_ns()
            cursor = super().execute(sql, parameters)
            if sql.upper().startswith("BEGIN IMMEDIATE"):
                self.started = perf_counter_ns()
            if sql.lstrip().upper().startswith("SELECT"):
                sample.selects += 1
                factory = cursor.row_factory

                def count_row(cur, row):
                    sample.rows_returned += 1
                    return factory(cur, row) if factory else row

                cursor.row_factory = count_row
            return cursor

        def executemany(self, sql, parameters):
            if self.started is None and sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
                self.started = perf_counter_ns()
            return super().executemany(sql, parameters)

        def commit(self):
            super().commit()
            if self.started is not None:
                sample.write_ms += (perf_counter_ns() - self.started) / 1e6
                self.started = None

    def open_db(path, **kwargs):
        if path != settings.db.as_uri() + "?mode=ro" and Path(path).resolve() != settings.db:
            raise RuntimeError("Unexpected database outside synthetic store")
        kwargs["factory"] = Probe
        return connect(path, **kwargs)

    # The phase 4 catalog retains a connection across page reads.
    service = client.app.state.service
    monitor = getattr(getattr(service, "page_catalog", None), "monitor", None)
    if monitor is not None:
        original = monitor.__class__
        monitor.__class__ = Probe
    try:
        with patch.object(sqlite3, "connect", open_db):
            start = perf_counter_ns()
            listing = endpoint == "dashboard" or endpoint.startswith("catalog")
            viewer = viewer or ("catalog" if listing else endpoint.split("reviewer=")[1])
            response = client.get(
                "/api/v1/" + endpoint, headers={"X-Client-Contract": contract, "X-DTI-Reviewer": viewer}
            )
            sample.http_ms = (perf_counter_ns() - start) / 1e6
    finally:
        if monitor is not None:
            monitor.__class__ = original
    response.raise_for_status()
    sample.response_bytes = len(response.content)
    data = response.json()
    if listing:
        if len(data["documents"]) != size or any(d["count"] != 1 for d in data["documents"]):
            raise RuntimeError("Incomplete dashboard fixture")
    elif data["id"] != "doc0000" or len(data["history"]) != 1:
        raise RuntimeError("Incorrect detail fixture")
    if not sample.selects or not sample.rows_returned:
        raise RuntimeError("SQL probe did not observe any data")
    if not listing and sample.write_ms <= 0:
        raise RuntimeError("SQL probe missed the exposure write")
    return asdict(sample)


def baseline(size, repeats, fresh_viewers=False, evidence_rows=0):
    with TemporaryDirectory(prefix="dti-baseline-") as temp:
        settings = Settings(isolated=True, DATA_ROOT=temp)
        app = create_app(settings)
        with TestClient(app) as client:
            owned = app.state.service.s
            seed(owned, size, evidence_rows)
            # Measure the same full catalog as GĐ1.4, after explicit opt-in.
            client.get(
                "/api/v1/dashboard?scope=all",
                headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "catalog"},
            ).raise_for_status()
            for name, path in (
                ("dashboard", "dashboard"),
                ("detail", "assessments/doc0000?reviewer=probe"),
            ):
                measure(client, settings, path, size)
                samples = []
                for i in range(repeats):
                    url = f"{path}-{i}" if fresh_viewers and name == "detail" else path
                    samples.append(measure(client, settings, url, size))
                with connection(owned) as db:
                    count = db.execute("SELECT count(*) FROM exposure").fetchone()[0]
                expected = (1 + repeats if fresh_viewers else 1) if name == "detail" else 0
                if count != size + expected:
                    raise RuntimeError("Unexpected number of committed exposures")
                yield {
                    "documents": size,
                    "endpoint": name,
                    "median": {k: round(median(s[k] for s in samples), 3) for k in samples[0]},
                    "samples": samples,
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[10, 100, 1000])
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--fresh-viewers", action="store_true")
    parser.add_argument("--evidence-rows", type=int, default=0)
    args = parser.parse_args()
    if args.evidence_rows < 0:
        parser.error("evidence rows must be nonnegative")
    if min(*args.sizes, args.repeats) < 1:
        parser.error("sizes and repeats must be positive")
    results = [
        row
        for n in args.sizes
        for row in baseline(n, args.repeats, args.fresh_viewers, args.evidence_rows)
    ]
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version,
                "warmups": 1,
                "fresh_viewers": args.fresh_viewers,
                "evidence_rows": args.evidence_rows,
                "repeats": args.repeats,
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
