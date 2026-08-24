from paper_agent.sources.arxiv import normalize_arxiv_id


def test_normalize_arxiv_id():
    assert normalize_arxiv_id(
        "https://arxiv.org/abs/2608.21360"
    ) == "2608.21360"


def test_normalize_arxiv_id_removes_version():
    assert normalize_arxiv_id(
        "https://arxiv.org/abs/2608.21360v2"
    ) == "2608.21360"


def test_normalize_arxiv_id_with_trailing_slash():
    assert normalize_arxiv_id(
        "https://arxiv.org/abs/2608.21360v3/"
    ) == "2608.21360"