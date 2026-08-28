import re


def normalize_arxiv_id(value):
    if not value:
        return None

    value = value.strip().rstrip("/")

    match = re.search(
        r"(?:arxiv\.org/(?:abs|pdf)/)?"
        r"(\d{4}\.\d{4,5})(?:v\d+)?$",
        value,
        re.IGNORECASE,
    )

    if match:
        return match.group(1)

    return None


def get_paper_identity(paper):
    arxiv_id = paper.get("arxiv_id")

    if arxiv_id:
        normalized = normalize_arxiv_id(arxiv_id)

        if normalized:
            return f"arxiv:{normalized}"

    url = paper.get("url", "")

    normalized = normalize_arxiv_id(url)

    if normalized:
        return f"arxiv:{normalized}"

    source = paper.get("source", "")
    source_id = paper.get("source_id", "")

    return f"{source}:{source_id}"


def deduplicate_papers(papers):
    """
    Deduplicate papers across sources.

    When the same arXiv paper appears in multiple sources,
    prefer the source with the richest content for analysis:

        arxiv > huggingface > anthropic
    """

    priority = {
        "arxiv": 0,
        "huggingface": 1,
        "anthropic": 2,
    }

    unique = {}

    for paper in papers:
        identity = get_paper_identity(paper)

        if identity not in unique:
            unique[identity] = paper
            continue

        existing = unique[identity]

        existing_priority = priority.get(
            existing.get("source"),
            99,
        )

        new_priority = priority.get(
            paper.get("source"),
            99,
        )

        if new_priority < existing_priority:
            unique[identity] = paper

    return list(unique.values())