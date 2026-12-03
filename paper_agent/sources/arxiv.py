import hashlib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from paper_agent.config import (
    HTTP_TIMEOUT_SECONDS,
    LOOKBACK_HOURS,
    MAX_PAPERS,
    RESEARCH_INTERESTS,
    SOURCE_CACHE_HOURS,
)

from paper_agent.database.db import (
    get_connection,
    init_database,
    get_fresh_source_cache,
    save_source_cache,
)


ARXIV_API = "https://export.arxiv.org/api/query"


def build_arxiv_query():
    skills = " OR ".join(
        f'{field}:"{term}"'
        for term in RESEARCH_INTERESTS["agent skills"]
        for field in ("ti", "abs")
    )
    agents = " OR ".join(
        f'{field}:"{term}"'
        for term in (
            "agent", "agents", "agentic", "LLM", "LLMs", "language model",
        )
        for field in ("ti", "abs")
    )
    return (
        "(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.SE OR cat:cs.IR)"
        f" AND ({skills}) AND ({agents})"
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

    cached = get_fresh_source_cache(
        connection,
        "arxiv",
        query_hash,
        SOURCE_CACHE_HOURS,
    )

    if cached is not None:

        print(
            "Using cached arXiv results "
            f"({cached['age'].total_seconds() / 3600:.1f}h old)"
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

    with urllib.request.urlopen(
        request,
        timeout=HTTP_TIMEOUT_SECONDS,
    ) as response:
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
