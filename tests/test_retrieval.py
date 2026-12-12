from part_b_brew_buddy.baseline import load_kb
from part_b_brew_buddy.retrieval import retrieve


KB = load_kb()


def test_cold_brew_question_retrieves_recipe():
    results = retrieve("What ratio of coarse-ground coffee to cold water, and how long to steep?", KB)
    assert results and results[0]["id"] == "kb-002"


def test_storage_question_retrieves_storage_entry():
    results = retrieve("How should I store opened coffee beans?", KB)
    assert results and results[0]["id"] in {"kb-001", "kb-008"}


def test_caffeine_question_retrieves_caffeine_entry():
    results = retrieve("How much caffeine is in cold brew versus instant coffee?", KB)
    assert results and results[0]["id"] == "kb-005"


def test_medical_question_retrieves_safety_entry():
    results = retrieve("I am pregnant; is Daily Brew coffee safe during pregnancy?", KB)
    assert results and results[0]["id"] == "kb-003"


def test_offer_question_retrieves_offer_entry():
    results = retrieve("Can I combine two discount offers?", KB)
    assert results and results[0]["id"] in {"kb-012", "kb-013"}


def test_results_include_metadata_and_are_ranked():
    results = retrieve("cold brew recipe ratio and steeping", KB)
    assert len(results) <= 3
    assert all({"id", "topic", "source", "similarity"} <= result.keys() for result in results)
    assert [result["similarity"] for result in results] == sorted(
        (result["similarity"] for result in results), reverse=True
    )


def test_empty_question_returns_no_results():
    assert retrieve("  ", KB) == []


def test_unknown_question_returns_no_results():
    assert retrieve("zqxv blorpt frandizzle", KB) == []


def test_order_complaint_retrieves_orders_entry():
    results = retrieve("I have waited a long time and nobody helped with my order. What is happening?", KB)
    assert results and results[0]["topic"] == "orders"


def test_pregnancy_safety_retrieves_health_entry():
    results = retrieve("I am pregnant; is Daily Brew cold brew safe for me?", KB)
    assert results and results[0]["topic"] == "health-safety"


def test_unrelated_partial_overlap_questions_return_no_context():
    assert retrieve("What is the capital of France?", KB) == []
    assert retrieve("Can you recommend a science-fiction movie?", KB) == []


def test_relevance_threshold_is_configurable():
    assert retrieve("How much caffeine is in instant coffee?", KB, min_similarity=1.0) == []
