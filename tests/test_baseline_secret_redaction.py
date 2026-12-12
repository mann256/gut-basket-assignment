import json

from part_b_brew_buddy import baseline


def test_client_initialization_error_redacts_api_key_from_saved_results(monkeypatch, tmp_path, capsys):
    api_key = "test-secret-gemini-key"
    results_path = tmp_path / "results.json"
    questions = [f"test question {number}" for number in range(1, 16)]

    monkeypatch.setattr(baseline, "RESULTS_PATH", results_path)
    monkeypatch.setattr(baseline, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(baseline, "load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(baseline, "load_kb", lambda: [{"id": "kb-test", "topic": "test", "text": "test text"}])
    monkeypatch.setattr(baseline, "load_questions", lambda: questions)
    monkeypatch.setattr(baseline.os, "getenv", lambda name, default=None: {
        "GEMINI_API_KEY": api_key,
        "GEMINI_MODEL": "test-model",
    }.get(name, default))

    def fail_initialization(**_kwargs):
        raise RuntimeError(f"initialization failed with credential {api_key}")

    monkeypatch.setattr(baseline.genai, "Client", fail_initialization)
    assert baseline.main() == 1

    saved = results_path.read_text(encoding="utf-8")
    assert api_key not in saved
    assert "[REDACTED]" in saved
    records = json.loads(saved)
    assert len(records) == 15
    assert all(api_key not in str(record["error"]) for record in records)
    assert api_key not in capsys.readouterr().out
