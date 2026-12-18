import hashlib
import unicodedata
from pathlib import Path

import jsonschema
import yaml

HOME = Path(__file__).resolve().parents[3]
CONFIG = HOME / "config"


def read(name):
    return yaml.safe_load((CONFIG / name).read_text(encoding="utf8"))


IND = read("indicators_18.yaml")
jsonschema.validate(IND, read("schemas/indicators.json"))
MAPPING = read("keyword_mapping.yaml")
NOISE = read("exclusions.yaml")
if len(MAPPING) != 86 or any(not isinstance(v, list) or set(v) - IND.keys() for v in MAPPING.values()):
    raise ValueError("Invalid keyword mapping")
AHP = read("ahp_demo.json")
PILLARS = dict(
    CX="Trải nghiệm khách hàng",
    ST="Chiến lược số",
    IN="Hạ tầng và công nghệ",
    OP="Vận hành số",
    CU="Văn hóa và nhân lực",
    DA="Dữ liệu",
)
RUBRIC = "dti-ar-3.1-st2-v2"


def checksum(base, files):
    h = hashlib.sha256()
    for file in sorted(files):
        h.update(file.relative_to(base).as_posix().encode() + b"\0" + file.read_bytes())
    return h.hexdigest()


CONFIG_HASH = checksum(CONFIG, [p for p in CONFIG.rglob("*") if p.is_file()])
CODE_HASH = checksum(HOME, HOME.glob("src/**/*.py"))


def norm(t):
    return " ".join(unicodedata.normalize("NFC", t).casefold().split())


def fold(t):
    return "".join(
        c for c in unicodedata.normalize("NFD", t.replace("đ", "d")) if not unicodedata.combining(c)
    )
