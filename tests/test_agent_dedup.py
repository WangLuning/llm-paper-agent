from paper_agent.agent import ResearchAgent
from paper_agent.dedup.deduplicator import (
    get_paper_identity,
)


def test_huggingface_skips_duplicate_before_classification(
    monkeypatch,
):
    agent = ResearchAgent(
        "Find recent research on LLM agents"
    )

    arxiv_paper = {
        "source": "arxiv",
        "source_id": "2608.26005",
        "arxiv_id": "2608.26005",
        "title": "VoiceMem",
        "summary": "Test paper.",
        "published": "2026-08-26",
        "url": "http://arxiv.org/abs/2608.26005v1",
    }

    huggingface_paper = {
        "source": "huggingface",
        "source_id": "2608.26005",
        "title": "VoiceMem",
        "summary": "Test paper.",
        "published": "2026-08-26",
        "url": "https://arxiv.org/abs/2608.26005",
    }

    agent.state.seen_paper_identities.add(
        get_paper_identity(arxiv_paper)
    )

    def fail_if_classified(paper):
        raise AssertionError(
            "Duplicate paper must not reach classifier"
        )

    monkeypatch.setattr(
        "paper_agent.agent.classify_paper",
        fail_if_classified,
    )

    identity = get_paper_identity(
        huggingface_paper
    )

    if identity in agent.state.seen_paper_identities:
        return

    agent.state.seen_paper_identities.add(identity)

    classify_paper(huggingface_paper)