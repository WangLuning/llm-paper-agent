from paper_agent.dedup.deduplicator import (
    deduplicate_papers,
)


def test_arxiv_and_huggingface_duplicate():
    papers = [
        {
            "source": "arxiv",
            "source_id": "2608.26005",
            "arxiv_id": "2608.26005",
            "title": "VoiceMem",
            "url": "http://arxiv.org/abs/2608.26005v1",
        },
        {
            "source": "huggingface",
            "source_id": "2608.26005",
            "title": "VoiceMem",
            "url": "https://arxiv.org/abs/2608.26005",
        },
    ]

    result = deduplicate_papers(papers)

    assert len(result) == 1
    assert result[0]["source"] == "arxiv"