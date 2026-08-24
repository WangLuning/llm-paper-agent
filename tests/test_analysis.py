from paper_agent.analysis.analyst import analyze_paper


def test_analyze_paper(monkeypatch):
    expected = {
        "summary": "A paper summary.",
        "key_idea": "The central idea.",
        "novelty": "The novel contribution.",
        "results": "The main results.",
        "limitations": "The limitations.",
        "importance": 4,
    }

    def fake_call_ollama(prompt):
        return expected

    monkeypatch.setattr(
        "paper_agent.analysis.analyst.call_ollama",
        fake_call_ollama,
    )

    paper = {
        "arxiv_id": "2608.12345",
        "title": "Test LLM Agent Paper",
        "summary": "An abstract.",
        "published": "2026-08-23",
    }

    full_text = """
    Introduction

    This is a test research paper about LLM agents.

    Method

    The proposed method is evaluated experimentally.

    Results

    The method performs well.
    """

    result = analyze_paper(
        paper,
        full_text,
    )

    assert result["summary"] == expected["summary"]
    assert result["key_idea"] == expected["key_idea"]
    assert result["novelty"] == expected["novelty"]
    assert result["results"] == expected["results"]
    assert result["limitations"] == expected["limitations"]
    assert result["importance"] == 4