import io
import json

import pytest

from paper_agent.database.db import get_connection
from paper_agent.llm import provider


def test_qwen_routes_classifier_to_local_model(monkeypatch):
    monkeypatch.setenv("PAPER_AGENT_PROVIDER", "qwen")

    def fake_ollama(model, prompt, **options):
        assert model == "qwen3:4b"
        assert prompt == "Classify this abstract"
        assert options == {"json_mode": True, "num_ctx": 8192}
        return {"relevant": False}

    monkeypatch.setattr(provider, "call_ollama", fake_ollama)
    assert provider.call_model("Classify this abstract", classifier=True) == {
        "relevant": False,
    }


@pytest.mark.parametrize("classifier", [True, False])
def test_openai_routes_json_and_plain_text(monkeypatch, classifier):
    monkeypatch.setenv("PAPER_AGENT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_CLASSIFIER_MODEL", "test-classifier")
    monkeypatch.setenv("OPENAI_ANALYST_MODEL", "test-analyst")

    def fake_urlopen(request, *, timeout):
        assert request.full_url == "https://api.openai.com/v1/chat/completions"
        assert request.get_header("Authorization") == "Bearer test-key"
        body = json.loads(request.data)
        assert body["store"] is False
        assert body["model"] == ("test-classifier" if classifier else "test-analyst")
        assert body.get("response_format") == (
            {"type": "json_object"} if classifier else None
        )
        content = '{"relevant": true}' if classifier else "SEARCH_ARXIV"
        return io.BytesIO(json.dumps({
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        }).encode())

    monkeypatch.setattr(provider.urllib.request, "urlopen", fake_urlopen)
    expected = {"relevant": True} if classifier else "SEARCH_ARXIV"
    assert provider.call_model(
        "Test prompt", classifier=classifier, json_mode=classifier
    ) == expected


def test_openai_models_use_separate_caches(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PAPER_AGENT_PROVIDER", "qwen")
    get_connection().close()
    monkeypatch.setenv("PAPER_AGENT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_ANALYST_MODEL", "first-analyst")
    get_connection().close()
    monkeypatch.setenv("OPENAI_ANALYST_MODEL", "second-analyst")
    get_connection().close()

    assert (tmp_path / "papers.db").is_file()
    assert len(list(tmp_path.glob("papers-openai-*.db"))) == 2
