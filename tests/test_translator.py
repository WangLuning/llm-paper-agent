from paper_agent.reporting.translator import (
    translate_analysis,
)


def test_translate_analysis(monkeypatch):
    expected = {
        "summary": "这是一篇关于LLM智能体的论文。",
        "key_idea": "核心思想是使用长期记忆。",
        "novelty": "提出了一种新的记忆机制。",
        "results": "实验结果优于基线。",
        "limitations": "需要更多实验验证。",
    }

    def fake_call_ollama(prompt):
        return expected

    monkeypatch.setattr(
        "paper_agent.reporting.translator.call_ollama",
        fake_call_ollama,
    )

    analysis = {
        "summary": "A paper about LLM agents.",
        "key_idea": "The core idea is long-term memory.",
        "novelty": "A new memory mechanism.",
        "results": "The method outperforms baselines.",
        "limitations": "More experiments are needed.",
        "importance": 4,
    }

    result = translate_analysis(
        analysis
    )

    assert result == expected

    assert "importance" not in result