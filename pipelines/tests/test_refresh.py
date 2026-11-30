import json

from pipelines import refresh


def test_refresh_preserves_last_good_data_and_ignores_attempt_metadata(tmp_path, monkeypatch):
    manifest = tmp_path / "ingestion-manifest.json"
    manifest.write_text('{"id":"old","fetched_at":"old","status":"completed"}')
    data = tmp_path / "service.json"
    data.write_text('{"total":1}')

    def sync_ibge(output):
        (output / manifest.name).write_text('{"id":"new","fetched_at":"new","status":"completed"}')
        return {}

    def unavailable_service(output):
        (output / data.name).write_text('{"total":0}')
        raise RuntimeError("upstream unavailable")

    def sync_education(output):
        (output / "education.json").write_text('{"total":2}')
        return {}

    monkeypatch.setattr(refresh, "run_sync", sync_ibge)
    monkeypatch.setattr(refresh, "sync_services", unavailable_service)
    monkeypatch.setattr(refresh, "sync_es", sync_education)
    monkeypatch.setattr(refresh, "sync_reported_problems", lambda output: {})
    monkeypatch.setattr(refresh, "sync_falabr_public", lambda output: {})
    monkeypatch.setattr(refresh, "sync_municipal", lambda output: {})

    assert refresh.refresh(tmp_path) == 1
    assert json.loads(manifest.read_text())["id"] == "old"
    assert json.loads(data.read_text())["total"] == 1
    assert json.loads((tmp_path / "education.json").read_text())["total"] == 2
    assert json.loads((tmp_path / "refresh-status.json").read_text())["unavailable_service"] == "failed"
