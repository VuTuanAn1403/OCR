"""Compare the isolated fixed page and legacy full catalog under the same workload."""

import json
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from fastapi.testclient import TestClient
from phase0_baseline import measure, seed
from report_app.core import Settings
from report_app.main import create_app
from report_app.persistence import connection
from report_app.services.catalog import LATEST, PAGE_SIZE


def run(size):
    with TemporaryDirectory(prefix="gd4-load-") as temp:
        cfg = Settings(isolated=True, DATA_ROOT=temp)
        cfg.phase4 = True
        server = create_app(cfg, phase2=True)
        with TestClient(server) as client:
            s = server.state.service.s
            seed(s, size, evidence_rows=1)
            headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "catalog"}

            def page(**params):
                result = client.get("/api/v1/catalog", headers=headers, params=params)
                result.raise_for_status()
                return result.json()

            start = perf_counter()
            first = page()
            cold = (perf_counter() - start) * 1000
            keys = [r["id"] for r in first["documents"]]
            assert len(keys) == PAGE_SIZE and len(set(keys)) == PAGE_SIZE
            assert first["page"]["total"] == size
            if size > PAGE_SIZE:
                nxt = page(cursor=first["page"]["next"])
                ids = [r["id"] for r in nxt["documents"]]
                assert not set(ids).intersection(keys)
                assert page(cursor=nxt["page"]["previous"])["documents"] == first["documents"]
                assert page(focus=ids[-1])["documents"] == nxt["documents"]
            with connection(s) as db:
                plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + LATEST, ("[]", "[]"))]
                assert not any("SCAN reviews" in x or "SCAN v " in x for x in plan)
                assert not db.execute("select 1 from exposure where rater='catalog'").fetchone()
            opt = measure(
                client, s, "catalog?scope=all", PAGE_SIZE, contract="dti-2", viewer="page-user"
            )
            assert opt["write_ms"] > 0
            # Even after exposure writes, a warm page must not re-read the full run.
            after_write = measure(client, s, "catalog", PAGE_SIZE, contract="dti-2", viewer="page-user")
            assert after_write["rows_returned"] < 100
            client.get("/api/v1/dashboard?scope=all", headers=headers).raise_for_status()

            def warm(url, n):
                samples = [measure(client, s, url, n, contract="dti-2") for _ in range(3)]
                return {k: round(median(x[k] for x in samples), 3) for k in samples[0]}

            return dict(
                size=size,
                first_page_ms=round(cold, 3),
                first_opt_in=opt,
                after_write=after_write,
                page=warm("catalog", PAGE_SIZE),
                full=warm("dashboard", size),
                plan=plan,
            )


if __name__ == "__main__":
    results = [run(n) for n in (10, 100, 1000)]
    print(json.dumps(results, indent=2))
    for key in ("selects", "rows_returned"):
        assert results[-1]["page"][key] == results[-2]["page"][key]
