import json
import sqlite3
from unittest.mock import patch

from paper_agent.database.db import (
    init_database,
    save_source_cache,
)
from paper_agent.sources.arxiv import (
    build_arxiv_params,
    fetch_arxiv,
    normalize_arxiv_id,
)
import hashlib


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


def test_fetch_arxiv_uses_fresh_cache(
    tmp_path,
    monkeypatch,
):
    connection = sqlite3.connect(
        tmp_path / "test.db"
    )

    init_database(connection)

    monkeypatch.setattr(
        "paper_agent.sources.arxiv.get_connection",
        lambda: connection,
    )

    params = build_arxiv_params()

    query_hash = hashlib.sha256(
        json.dumps(
            params,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    cached_papers = [
        {
            "source": "arxiv",
            "source_id": "2608.12345",
            "arxiv_id": "2608.12345",
            "title": "Cached Paper",
            "summary": "Cached abstract.",
            "published": "2026-08-24T00:00:00Z",
            "url": "https://arxiv.org/abs/2608.12345",
        }
    ]

    save_source_cache(
        connection,
        "arxiv",
        query_hash,
        cached_papers,
    )

    with patch(
        "paper_agent.sources.arxiv.urllib.request.urlopen"
    ) as mock_urlopen:

        result = fetch_arxiv()

        mock_urlopen.assert_not_called()

    assert result == cached_papers

    connection.close()