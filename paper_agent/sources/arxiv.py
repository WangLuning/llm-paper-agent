import hashlib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from paper_agent.config import (
    LOOKBACK_HOURS,
    MAX_PAPERS,
    SOURCE_CACHE_HOURS,
)

from paper_agent.database.db import (
    get_connection,
    init_database,
    get_source_cache,
    save_source_cache,
)


ARXIV_API = "https://export.arxiv.org/api/query"


def build_arxiv_query():
    return (
        "(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR "
        "cat:cs.CV OR cat:stat.ML OR cat:cs.DC)"
        " AND "
        "("
        'all:"agentic search" OR '
        'all:"deep research" OR '
        'all:"research agent" OR '
        'all:"search agent" OR '
        'all:"web agent" OR '
        'all:"tool-using agent" OR '
        'all:"agentic retrieval" OR '
        'all:"LLM agent" OR '
        'all:"AI agent" OR '
        'all:"MCP"'
        ")"
    )


def build_arxiv_params():
    return {
        "search_query": build_arxiv_query(),
        "start": 0,
        "max_results": MAX_PAPERS,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }


def normalize_arxiv_id(arxiv_url):
    arxiv_id = arxiv_url.rstrip("/").split("/")[-1]

    return re.sub(r"v\d+$", "", arxiv_id)


def fetch_arxiv():
    params = build_arxiv_params()

    query_hash = hashlib.sha256(
        json.dumps(
            params,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    url = (
        ARXIV_API
        + "?"
        + urllib.parse.urlencode(params)
    )

    connection = get_connection()
    init_database(connection)

    cached = get_source_cache(
        connection,
        "arxiv",
        query_hash,
    )

    if cached is not None:

        fetched_at = datetime.fromisoformat(
            cached["fetched_at"]
        )

        fetched_at = fetched_at.replace(
            tzinfo=timezone.utc
        )

        age = (
            datetime.now(timezone.utc)
            - fetched_at
        )

        if age < timedelta(
            hours=SOURCE_CACHE_HOURS
        ):

            print(
                "Using cached arXiv results "
                f"({age.total_seconds() / 3600:.1f}h old)"
            )

            connection.close()

            return cached["data"]

    print("Fetching papers from arXiv...")

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "llm-paper-agent/1.0"
        },
    )

    with urllib.request.urlopen(request) as response:
        data = response.read()

    root = ET.fromstring(data)

    namespace = {
        "atom": "http://www.w3.org/2005/Atom"
    }

    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=LOOKBACK_HOURS
    )

    papers = []

    for entry in root.findall("atom:entry", namespace):

        title = entry.find(
            "atom:title", namespace
        ).text.strip()

        abstract = entry.find(
            "atom:summary", namespace
        ).text.strip()

        published = entry.find(
            "atom:published", namespace
        ).text.strip()

        published_dt = datetime.fromisoformat(
            published.replace("Z", "+00:00")
        )

        if published_dt < cutoff:
            continue

        arxiv_url = entry.find(
            "atom:id", namespace
        ).text.strip()

        arxiv_id = normalize_arxiv_id(
            arxiv_url
        )

        papers.append({
            "source": "arxiv",
            "source_id": arxiv_id,
            "arxiv_id": arxiv_id,
            "title": title,
            "summary": abstract,
            "published": published,
            "url": arxiv_url,
        })

    print(
        f"arXiv papers fetched: {len(papers)}"
    )

    save_source_cache(
        connection,
        "arxiv",
        query_hash,
        papers,
    )

    connection.close()

    return papers