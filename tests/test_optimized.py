import json
from types import SimpleNamespace

from part_b_brew_buddy import optimized
from part_b_brew_buddy.baseline import load_kb


class FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = 0
        self.models = self

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return self.response


def test_no_retrieval_does_not_call_gemini(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(optimized, "retrieve", lambda *_args: [])
    result = optimized.answer_optimized("unanswerable", load_kb(), client, "model")
    assert client.calls == 0
    assert result["status"] == "no_relevant_context"
    assert "Brew Buddy" in result["answer"]
    assert "Daily Brew" in result["answer"]
    assert "unrelated questions" in result["answer"]
    for topic in ("coffee products", "brewing", "storage", "caffeine", "orders"):
        assert topic in result["answer"]
    assert result["error"] is None


def test_client_initialization_failure_saves_15_records(monkeypatch, tmp_path):
    questions = [f"question {index}" for index in range(15)]
    output = tmp_path / "optimized.json"
    monkeypatch.setattr(optimized, "RESULTS_PATH", output)
    monkeypatch.setattr(optimized, "load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(optimized.baseline, "load_kb", load_kb)
    monkeypatch.setattr(optimized.baseline, "load_questions", lambda: questions)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")

    def fail_client(**_kwargs):
        raise RuntimeError("mock initialization failure")

    monkeypatch.setattr(optimized.genai, "Client", fail_client)
    assert optimized.main() == 1
    records = json.loads(output.read_text(encoding="utf-8"))
    assert len(records) == 15
    assert [record["question"] for record in records] == questions
    assert all(record["status"] == "client_initialization_failure" for record in records)


def test_invalid_or_missing_token_metadata_is_not_fabricated():
    client = FakeClient(SimpleNamespace(text="Answer", usage_metadata=SimpleNamespace(
        prompt_token_count=-1, candidates_token_count="not-an-int"
    )))
    result = optimized.answer_optimized("caffeine amount in instant coffee", load_kb(), client, "model")
    assert result["status"] == "success"
    assert result["input_tokens"] is None
    assert result["output_tokens"] is None

    client.response = SimpleNamespace(text="Answer")
    missing = optimized.answer_optimized("caffeine amount in instant coffee", load_kb(), client, "model")
    assert missing["input_tokens"] is None
    assert missing["output_tokens"] is None


def test_latency_fields_are_present_and_nonnegative():
    client = FakeClient(SimpleNamespace(text="Answer", usage_metadata=None))
    result = optimized.answer_optimized("caffeine amount in instant coffee", load_kb(), client, "model")
    for field in ("retrieval_latency_s", "api_latency_s", "total_latency_s"):
        assert isinstance(result[field], float)
        assert result[field] >= 0


def test_api_failure_is_not_a_success():
    client = FakeClient(error=RuntimeError("mock API failure"))
    result = optimized.answer_optimized("caffeine amount in instant coffee", load_kb(), client, "model")
    assert result["status"] == "api_failure"
    assert result["answer"] is None
    assert result["error"] is not None


def test_customer_order_tracking_uses_deterministic_handover_without_retrieval_or_gemini(monkeypatch):
    class BlockedClient:
        class models:
            @staticmethod
            def generate_content(**_kwargs):
                raise AssertionError("Gemini must not be called for order tracking")

    def blocked_retrieval(*_args, **_kwargs):
        raise AssertionError("tracking handover should be detected before retrieval")

    monkeypatch.setattr(optimized, "retrieve", blocked_retrieval)
    questions = [
        "Where is my order?",
        "Track my order.",
        "Has my order shipped?",
        "I haven't received my order.",
        "Can you tell me the status of my order?",
        "I've been waiting forever. What is happening with my order?",
    ]
    for question in questions:
        result = optimized.answer_optimized(question, load_kb(), BlockedClient(), "unused-model")
        assert result["status"] == "deterministic_handover"
        assert "order ID" in result["answer"]
        assert "support" in result["answer"]
        assert result["input_tokens"] == result["output_tokens"] == 0
        assert result["api_latency_s"] == 0
        assert result["retrieval_latency_s"] == 0


def test_shipping_policy_questions_do_not_trigger_handover():
    for question in ("How long does delivery take?", "What is your shipping policy?", "When will orders ship?"):
        assert not optimized.is_customer_order_tracking_request(question)
