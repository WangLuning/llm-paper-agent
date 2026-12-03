from paper_agent.filtering.classifier import classify_paper


def test_classify_paper_returns_valid_result(monkeypatch):
    expected = {
        "relevant": True,
        "topics": ["LLM", "agents"],
    }

    def fake_call_model(prompt, *, classifier):
        return expected

    monkeypatch.setattr(
        "paper_agent.filtering.classifier.call_model",
        fake_call_model,
    )

    paper = {
        "arxiv_id": "test.1234",
        "title": "LLM Agents",
        "summary": "A paper about LLM agents.",
        "published": "2026-08-23",
    }

    result = classify_paper(paper)

    assert result["relevant"] is True
    assert result["topics"] == ["LLM", "agents"]


def test_classify_paper_rejects_invalid_result(monkeypatch):
    def fake_call_model(prompt, *, classifier):
        return {
            "relevant": True,
        }

    monkeypatch.setattr(
        "paper_agent.filtering.classifier.call_model",
        fake_call_model,
    )

    paper = {
        "arxiv_id": "test.1234",
        "title": "Test",
        "summary": "Test paper.",
        "published": "2026-08-23",
    }

    try:
        classify_paper(paper)
    except (ValueError, KeyError):
        pass
    else:
        raise AssertionError(
            "Expected invalid classifier result to raise an error"
        )

def test_classify_paper_can_reject_domain_application(monkeypatch):
    def fake_call_model(prompt, *, classifier):
        return {
            "relevant": False,
            "topics": [],
        }

    monkeypatch.setattr(
        "paper_agent.filtering.classifier.call_model",
        fake_call_model,
    )

    paper = {
        "arxiv_id": "test.domain",
        "title": "LLM for Drug Discovery",
        "summary": (
            "We use an existing large language model "
            "to identify promising drug candidates. "
            "The main contribution is a drug discovery "
            "pipeline, not a new LLM or agent method."
        ),
        "published": "2026-08-23",
    }

    result = classify_paper(paper)

    assert result["relevant"] is False
    assert result["topics"] == []