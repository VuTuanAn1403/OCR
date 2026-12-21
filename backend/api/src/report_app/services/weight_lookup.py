import json

from dti_engine.contracts import RUBRIC
from dti_engine.weighting import make

from ..core import (
    digest,
    inside,
    read,
)
from ..persistence import (
    connection,
    one,
)


class WeightLookup:
    def lookup_weight(self, version=None):
        if version is None:
            with connection(self.s) as db:
                latest = db.execute("select version from weights order by rowid desc limit 1").fetchone()
                version = latest["version"] if latest else "provisional"
        if version == "provisional":
            return make()
        if str(version).endswith(".json"):
            obj = read(inside(version, [self.s.weights]))
            version = obj["version"]
        else:
            obj = None
        with connection(self.s) as db:
            item = one(db, "select * from weights where version=?", version)
        w = json.loads(item["body"])
        if digest(w) != item["checksum"] or (obj and w != obj) or w["rubric"] != RUBRIC:
            raise ValueError("Trọng số đã thay đổi hoặc khác phiên bản thang")
        return w
