from paper_agent.sources.huggingface import (
    _normalize_paper,
)


def test_normalize_huggingface_paper():
    item = {
        "paper": {
            "id": "2608.26005",
            "title": "Test Paper",
            "summary": "Test summary.",
            "publishedAt": "2026-08-26T00:00:00.000Z",
        }
    }

    result = _normalize_paper(item)

    assert result["source"] == "huggingface"
    assert result["source_id"] == "2608.26005"
    assert result["title"] == "Test Paper"
    assert result["summary"] == "Test summary."
    assert result["published"] == "2026-08-26T00:00:00.000Z"
    assert result["url"] == (
        "https://arxiv.org/abs/2608.26005"
    )