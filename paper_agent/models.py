from dataclasses import dataclass
from typing import Optional


@dataclass
class Paper:
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    pdf_url: str


@dataclass
class Analysis:
    summary: str
    key_idea: str
    novelty: str
    results: str
    limitations: str
    importance: int
    topics: Optional[list[str]] = None
    relevance: Optional[int] = None