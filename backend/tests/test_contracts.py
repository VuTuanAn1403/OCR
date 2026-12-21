import json

import jsonschema
from report_app.core import BASE, Settings
from report_app.main import create_app
from report_app.schemas import Review


def test_openapi_cli_uses_only_disposable_storage(tmp_path, monkeypatch):
    from report_app import cli

    # Both the settings and contract destinations must remain local to this test.
    forbidden = tmp_path / "operator"
    monkeypatch.setenv("DATA_ROOT", str(forbidden))
    monkeypatch.setenv("DATABASE_PATH", str(forbidden / "live.sqlite"))
    monkeypatch.setattr(cli, "BASE", tmp_path / "backend")
    scratch = []

    def isolated_settings(**kwargs):
        assert kwargs.get("isolated") is True
        settings = Settings(**kwargs)
        assert settings.db.is_relative_to(settings.data)
        scratch.append(settings.data)
        return settings

    monkeypatch.setattr(cli, "Settings", isolated_settings)
    assert cli.main(["openapi"]) == 0
    assert scratch and all(not path.exists() for path in scratch)
    assert not forbidden.exists()
    for file in ("openapi/v1.json", "schemas/review.schema.json"):
        actual = (tmp_path / "contracts" / file).read_bytes()
        assert actual == (BASE.parent / "contracts" / file).read_bytes()


def test_documents_match_live_api(tmp_path):
    path = BASE.parent / "contracts"
    spec = json.loads((path / "openapi/v1.json").read_text(encoding="utf8"))
    app = create_app(Settings(isolated=True, DATA_ROOT=tmp_path))
    try:
        assert spec == app.openapi()
    finally:
        app.state.service.close()
    for name in ["review", "metadata"]:
        schema = json.loads((path / f"schemas/{name}.schema.json").read_text(encoding="utf8"))
        example = json.loads((path / f"examples/{name}.json").read_text(encoding="utf8"))
        jsonschema.validate(example, schema)
        if name == "review":
            assert Review.model_json_schema() == schema
            assert Review.model_validate(example).score == 1
