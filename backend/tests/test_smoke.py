from relay.smoke import smoke


def test_isolated_handover_does_not_load_credentials(monkeypatch, tmp_path):
    def unexpected(*args, **kwargs):
        raise AssertionError("Live provider configuration accessed")

    monkeypatch.setenv("NOTION_TOKEN", "unused")
    monkeypatch.setattr("relay.api.Sources.from_environment", unexpected)
    monkeypatch.setattr("relay.api.GeminiProvider.from_environment", unexpected)
    path = tmp_path / "existing.sqlite3"
    monkeypatch.setenv("RELAY_DB_PATH", str(path))
    result = smoke()
    assert not path.exists()
    assert result["transferred"] == result["outstanding"] == 1
    assert result["report_count"] == 3
    assert result["duplicate_acceptance"] == "handover_already_accepted"
