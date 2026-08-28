from paper_agent.dedup.deduplicator import (
    deduplicate_papers,
    get_paper_identity,
)


def test_same_arxiv_paper_from_different_sources_is_deduplicated():
    papers = [
        {
            "source": "arxiv",
            "source_id": "2608.26005",
            "url": "http://arxiv.org/abs/2608.26005v1",
        },
        {
            "source": "huggingface",
            "source_id": "2608.26005",
            "url": "https://arxiv.org/abs/2608.26005",
        },
    ]

    result = deduplicate_papers(papers)

    assert len(result) == 1


def test_arxiv_id_variants_have_same_identity():
    paper_a = {
        "source": "arxiv",
        "source_id": "2608.26005",
    }

    paper_b = {
        "source": "huggingface",
        "source_id": "2608.26005v1",
        "url": "https://arxiv.org/abs/2608.26005v1",
    }

    assert get_paper_identity(paper_a) == get_paper_identity(
        paper_b
    )


def test_different_papers_are_not_deduplicated():
    papers = [
        {
            "source": "arxiv",
            "source_id": "2608.26005",
        },
        {
            "source": "huggingface",
            "source_id": "2608.99999",
            "url": "https://arxiv.org/abs/2608.99999",
        },
    ]

    result = deduplicate_papers(papers)

    assert len(result) == 2