import json

import jsonschema
from report_app.core import BASE, Settings
from report_app.main import create_app
from report_app.schemas import Review


def test_documents_match_live_api(tmp_path):
    path = BASE.parent / "contracts"
    spec = json.loads((path / "openapi/v1.json").read_text(encoding="utf8"))
    app = create_app(Settings(isolated=True, DATA_ROOT=tmp_path))
    assert spec == app.openapi()
    for name in ["review", "metadata"]:
        schema = json.loads((path / f"schemas/{name}.schema.json").read_text(encoding="utf8"))
        example = json.loads((path / f"examples/{name}.json").read_text(encoding="utf8"))
        jsonschema.validate(example, schema)
        if name == "review":
            assert Review.model_json_schema() == schema
            assert Review.model_validate(example).score == 1
