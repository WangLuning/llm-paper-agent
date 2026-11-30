import hashlib
import json
import urllib.parse
import urllib.request

from paper_agent.config import (
    HTTP_TIMEOUT_SECONDS,
    SOURCE_CACHE_HOURS,
)
from paper_agent.database.db import (
    get_connection,
    init_database,
    get_fresh_source_cache,
    save_source_cache,
)


HF_API = "https://huggingface.co/api/daily_papers"
HF_LIMIT = 50

HF_SOURCE = "huggingface"


def _get_query_hash():
    query = f"daily_papers:limit={HF_LIMIT}"

    return hashlib.sha256(
        query.encode("utf-8")
    ).hexdigest()


def fetch_huggingface():
    query_hash = _get_query_hash()

    db = get_connection()
    init_database(db)

    cached = get_fresh_source_cache(
        db,
        HF_SOURCE,
        query_hash,
        SOURCE_CACHE_HOURS,
    )

    if cached is not None:
        print(
            "Using cached Hugging Face results "
            f"({cached['age'].total_seconds() / 3600:.1f}h old)"
        )

        db.close()

        return cached["data"]

    print("Fetching papers from Hugging Face...")

    params = urllib.parse.urlencode(
        {
            "limit": HF_LIMIT,
        }
    )

    url = f"{HF_API}?{params}"

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "llm-paper-agent/1.0",
        },
    )

    with urllib.request.urlopen(
        request,
        timeout=HTTP_TIMEOUT_SECONDS,
    ) as response:
        raw_data = json.loads(
            response.read()
        )

    data = [
        _normalize_paper(item)
        for item in raw_data
    ]

    save_source_cache(
        db,
        HF_SOURCE,
        query_hash,
        data,
    )

    db.close()

    return data


def _normalize_paper(item):
    paper = item["paper"]

    arxiv_id = str(paper["id"])

    return {
        "source": "huggingface",
        "source_id": arxiv_id,
        "title": paper["title"],
        "summary": paper["summary"],
        "published": paper.get(
            "publishedAt",
            "",
        ),
        "url": (
            f"https://arxiv.org/abs/{arxiv_id}"
        ),
    }