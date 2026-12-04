import io
import os
import sqlite3
from unittest.mock import patch

import pytest

from paper_agent import agent as agent_module
from paper_agent.agent import ResearchAgent, parse_action
from paper_agent.database.db import (
    init_database,
    save_paper,
    save_classification,
)
from paper_agent.pdf import processor
from paper_agent.sources import anthropic


# --- Agent action handling -------------------------------------------

@pytest.mark.parametrize(
    "reply, expected",
    [
        ("SEARCH_ARXIV", "SEARCH_ARXIV"),
        ("search_huggingface.", "SEARCH_HUGGINGFACE"),
        ("<think>hmm</think>\nSTOP", "STOP"),
        ("I will SEARCH_ANTHROPIC next", "SEARCH_ANTHROPIC"),
        ("no idea", None),
        ("", None),
    ],
)
def test_parse_action(reply, expected):
    assert parse_action(reply) == expected


def test_unreadable_reply_falls_back_to_next_source():
    agent = ResearchAgent("goal")

    assert agent.choose_action(None)[0] == "SEARCH_ARXIV"


def test_early_stop_runs_required_search_instead():
    agent = ResearchAgent("goal")
    agent.state.searched.add("SEARCH_ARXIV")

    assert agent.choose_action("STOP")[0] == "SEARCH_ANTHROPIC"


def test_repeated_search_is_redirected():
    agent = ResearchAgent("goal")
    agent.state.searched.add("SEARCH_ARXIV")

    assert agent.choose_action("SEARCH_ARXIV")[0] == "SEARCH_ANTHROPIC"


def test_stop_allowed_after_required_searches():
    agent = ResearchAgent("goal")
    agent.state.searched.update(["SEARCH_ARXIV", "SEARCH_ANTHROPIC"])

    assert agent.choose_action("STOP")[0] == "SEARCH_OPENAI"
    agent.state.searched.add("SEARCH_OPENAI")
    assert agent.choose_action("STOP") == ("STOP", None)


def _paper(source, source_id, title):
    return {
        "source": source,
        "source_id": source_id,
        "title": title,
        "summary": f"About {title}.",
        "published": "",
        "url": f"https://example.com/{source_id}",
    }


def test_confused_agent_still_searches_every_source(tmp_path, monkeypatch):
    db_path = tmp_path / "agent.db"

    monkeypatch.setattr(
        agent_module, "get_connection", lambda: sqlite3.connect(db_path)
    )
    monkeypatch.setattr(
        agent_module, "call_model", lambda *args, **kwargs: "not sure"
    )
    monkeypatch.setattr(
        agent_module, "fetch_arxiv", lambda: [_paper("arxiv", "1", "A")]
    )
    monkeypatch.setattr(
        agent_module, "fetch_huggingface", lambda: [_paper("huggingface", "2", "B")]
    )
    monkeypatch.setattr(
        agent_module, "fetch_anthropic", lambda: [_paper("anthropic", "3", "C")]
    )
    monkeypatch.setattr(
        agent_module, "prepare_anthropic_posts", lambda db, posts: posts
    )
    monkeypatch.setattr(
        agent_module, "prepare_openai_posts", lambda db: [_paper("openai", "4", "D")]
    )
    monkeypatch.setattr(
        agent_module,
        "classify_paper",
        lambda paper: {"relevant": paper["title"] != "B", "topics": ["MCP"]},
    )

    state = ResearchAgent("goal").run()

    assert state.searched == {
        "SEARCH_ARXIV",
        "SEARCH_ANTHROPIC",
        "SEARCH_HUGGINGFACE",
        "SEARCH_OPENAI",
    }
    assert [p["title"] for p in state.relevant_papers] == ["A", "C", "D"]

    # Findings sent back to the model stay compact.
    for finding in state.findings:
        for result in finding["results"]:
            assert set(result) == {"title", "topics"}

    # Papers are saved so the report stage can find them.
    connection = sqlite3.connect(db_path)
    assert connection.execute("SELECT COUNT(*) FROM papers").fetchone()[0] == 4


# --- Atomic PDF downloads --------------------------------------------

class _BrokenStream(io.BytesIO):
    def read(self, *args):
        raise ConnectionResetError("dropped")


def _fake_urlopen(body):
    def urlopen(request, timeout):
        assert timeout == processor.HTTP_TIMEOUT_SECONDS
        return body

    return urlopen


def test_interrupted_pdf_download_leaves_no_file(tmp_path, monkeypatch):
    monkeypatch.setattr(processor, "PDF_DIR", str(tmp_path))
    monkeypatch.setattr(
        processor.urllib.request, "urlopen", _fake_urlopen(_BrokenStream())
    )

    assert processor.download_pdf("2611.00001") is None
    assert os.listdir(tmp_path) == []


def test_completed_pdf_download_is_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(processor, "PDF_DIR", str(tmp_path))
    monkeypatch.setattr(
        processor.urllib.request, "urlopen", _fake_urlopen(io.BytesIO(b"%PDF-1.4"))
    )

    path = processor.download_pdf("2611.00001")

    assert os.listdir(tmp_path) == ["2611.00001.pdf"]
    with open(path, "rb") as handle:
        assert handle.read() == b"%PDF-1.4"


# --- Anthropic articles fetched only when needed ---------------------

def _post():
    url = "https://www.anthropic.com/engineering/post"

    return {
        "source": "anthropic",
        "source_id": url,
        "title": "Post",
        "summary": "",
        "published": "",
        "url": url,
    }


def _anthropic_db():
    connection = sqlite3.connect(":memory:")
    init_database(connection)
    return connection


def test_new_anthropic_post_is_fetched():
    connection = _anthropic_db()

    with patch.object(
        anthropic, "fetch_anthropic_article", return_value="Body text."
    ) as fetch:
        [post] = anthropic.prepare_anthropic_posts(connection, [_post()])

    fetch.assert_called_once()
    assert post["summary"] == "Body text."


def test_processed_anthropic_post_is_not_refetched():
    connection = _anthropic_db()
    post = _post()

    save_paper(connection, {**post, "summary": "Stored summary."})
    save_classification(
        connection,
        post["source"],
        post["source_id"],
        {"relevant": False, "topics": []},
    )

    with patch.object(anthropic, "fetch_anthropic_article") as fetch:
        [result] = anthropic.prepare_anthropic_posts(connection, [post])

    fetch.assert_not_called()
    assert result["summary"] == "Stored summary."


def test_relevant_post_without_analysis_is_refetched():
    connection = _anthropic_db()
    post = _post()

    save_paper(connection, {**post, "summary": "Stored summary."})
    save_classification(
        connection,
        post["source"],
        post["source_id"],
        {"relevant": True, "topics": ["MCP"]},
    )

    with patch.object(
        anthropic, "fetch_anthropic_article", return_value="Body text."
    ) as fetch:
        [result] = anthropic.prepare_anthropic_posts(connection, [post])

    fetch.assert_called_once()
    assert result["text"] == "Body text."
