import sqlite3
from unittest.mock import patch

from paper_agent.database.db import (
    init_database,
    save_paper,
    save_analysis,
    save_translation,
    get_translation,
    save_source_cache,
    get_fresh_source_cache,
)
from paper_agent.filtering.classifier import (
    classify_paper,
    get_classification_text,
)
from paper_agent.pdf.processor import (
    count_tokens,
    truncate_to_tokens,
)
from paper_agent.ranking.ranker import calculate_topic_score
from paper_agent.sources import huggingface


def _memory_db():
    connection = sqlite3.connect(":memory:")
    init_database(connection)
    return connection


# --- Hugging Face cache expiry ---------------------------------------

def test_stale_source_cache_is_ignored():
    connection = _memory_db()

    save_source_cache(connection, "huggingface", "q", [{"x": 1}])

    connection.execute(
        "UPDATE source_cache SET fetched_at = datetime('now', '-25 hours')"
    )

    assert get_fresh_source_cache(
        connection, "huggingface", "q", 24
    ) is None

    assert get_fresh_source_cache(
        connection, "huggingface", "q", 48
    )["data"] == [{"x": 1}]


def test_fetch_huggingface_refetches_after_cache_expires(
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "test.db"
    connection = sqlite3.connect(db_path)
    init_database(connection)

    monkeypatch.setattr(
        huggingface,
        "get_connection",
        lambda: sqlite3.connect(db_path),
    )

    save_source_cache(
        connection,
        "huggingface",
        huggingface._get_query_hash(),
        [{"title": "old"}],
    )

    connection.execute(
        "UPDATE source_cache SET fetched_at = datetime('now', '-25 hours')"
    )
    connection.commit()
    connection.close()

    with patch(
        "paper_agent.sources.huggingface.urllib.request.urlopen"
    ) as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = (
            b'[{"paper": {"id": "2611.00001", "title": "new",'
            b' "summary": "s"}}]'
        )

        result = huggingface.fetch_huggingface()

    assert [paper["title"] for paper in result] == ["new"]


# --- Topic labels match ranking weights ------------------------------

def test_classifier_labels_get_ranking_weight():
    assert calculate_topic_score(["LLM agents"]) == 4
    assert calculate_topic_score(["agent harnesses"]) == 4
    assert calculate_topic_score(["local LLMs"]) == 4
    assert calculate_topic_score(["agentic search", "MCP"]) == 8


def test_older_free_form_topics_still_match():
    assert calculate_topic_score(
        ["agent orchestration, harnesses, and MCP"]
    ) == 7


def test_interest_counts_once_per_paper():
    assert calculate_topic_score(["LLM agents", "AI agents"]) == 4


def test_unrelated_topics_score_zero():
    assert calculate_topic_score(["multimodal", "LLM reasoning"]) == 0


def test_classifier_prompt_lists_interest_labels(monkeypatch):
    prompts = []

    def fake_call_model(prompt, *, classifier):
        prompts.append(prompt)
        return {"relevant": True, "topics": ["MCP"]}

    monkeypatch.setattr(
        "paper_agent.filtering.classifier.call_model",
        fake_call_model,
    )

    classify_paper({"title": "t", "summary": "s"})

    assert "- agent harnesses" in prompts[0]
    assert "- local LLMs" in prompts[0]


# --- Anthropic posts classified on article text ----------------------

def test_classification_text_falls_back_to_article_text():
    post = {"title": "t", "summary": "", "text": "Article body. " * 1000}

    text = get_classification_text(post)

    assert text.startswith("Article body.")
    assert len(text) <= 4000


def test_classification_text_prefers_abstract():
    paper = {"summary": "Abstract.", "text": "Body."}

    assert get_classification_text(paper) == "Abstract."


# --- Long papers are truncated explicitly ----------------------------

def test_truncate_to_tokens():
    text = "word " * 5000

    truncated = truncate_to_tokens(text, 100)

    assert count_tokens(truncated) <= 100
    assert truncate_to_tokens("short", 100) == "short"


# --- Re-analysis invalidates translation -----------------------------

def test_new_analysis_clears_old_translation():
    connection = _memory_db()

    save_paper(connection, {"source": "arxiv", "source_id": "1"})

    analysis = {
        "summary": "s",
        "key_idea": "k",
        "novelty": "n",
        "results": "r",
        "limitations": "l",
        "importance": 3,
    }

    save_analysis(connection, "arxiv", "1", analysis)
    save_translation(connection, "arxiv", "1", analysis)

    assert get_translation(connection, "arxiv", "1") is not None

    save_analysis(connection, "arxiv", "1", analysis)

    assert get_translation(connection, "arxiv", "1") is None
