import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from paper_agent.config import MAX_PAPERS


ARXIV_API = "https://export.arxiv.org/api/query"


def normalize_arxiv_id(arxiv_url):
    arxiv_id = arxiv_url.rstrip("/").split("/")[-1]

    return re.sub(r"v\d+$", "", arxiv_id)


def fetch_arxiv():
    query = (
        "(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR "
        "cat:cs.CV OR cat:stat.ML)"
    )

    params = {
        "search_query": query,
        "start": 0,
        "max_results": MAX_PAPERS,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    url = ARXIV_API + "?" + urllib.parse.urlencode(params)

    print("Fetching papers from arXiv...")

    with urllib.request.urlopen(url) as response:
        data = response.read()

    root = ET.fromstring(data)

    namespace = {
        "atom": "http://www.w3.org/2005/Atom"
    }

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

        arxiv_url = entry.find(
            "atom:id", namespace
        ).text.strip()

        arxiv_id = normalize_arxiv_id(arxiv_url)

        papers.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "summary": abstract,
            "published": published,
        })

    return papers