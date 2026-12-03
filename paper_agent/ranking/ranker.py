import re

from paper_agent.config import RESEARCH_INTERESTS


# Keyed by the RESEARCH_INTERESTS labels the classifier is told to use.
RESEARCH_INTEREST_WEIGHTS = {
    "agent skills": 50,
    "agentic search": 5,
    "LLM agents": 4,
    "LLM inference": 4,
    "local LLMs": 4,
    "AI coding": 4,
    "agent harnesses": 4,
    "MCP": 3,
}

# Extra spellings seen in older cached classifications.
TOPIC_ALIASES = {
    "LLM agents": ["agents", "agent architectures"],
    "agent harnesses": ["harness", "agent orchestration"],
    "local LLMs": ["local llm"],
}


def normalize_topic(topic):
    return re.sub(r"\s+", " ", str(topic)).strip().lower()


def _build_interest_patterns():
    patterns = {}

    for interest in RESEARCH_INTEREST_WEIGHTS:
        terms = [
            interest,
            *RESEARCH_INTERESTS.get(interest, []),
            *TOPIC_ALIASES.get(interest, []),
        ]

        # A term must start at a word boundary but may be followed by
        # more letters, so "coding agent" also matches "coding agents"
        # and "harness" matches "harnesses".
        alternation = "|".join(
            re.escape(normalize_topic(term))
            for term in terms
        )

        patterns[interest] = re.compile(
            rf"(?<![a-z0-9])(?:{alternation})"
        )

    return patterns


INTEREST_PATTERNS = _build_interest_patterns()


def match_interests(topics):
    matched = set()

    for topic in topics or []:
        normalized = normalize_topic(topic)

        for interest, pattern in INTEREST_PATTERNS.items():
            if pattern.search(normalized):
                matched.add(interest)

    return matched


def calculate_topic_score(topics):
    # Each interest counts once per paper, however many topics hit it.
    return sum(
        RESEARCH_INTEREST_WEIGHTS[interest]
        for interest in match_interests(topics)
    )


def calculate_ranking_score(analysis, classification):
    importance = analysis.get(
        "importance",
        3
    )

    topics = classification.get(
        "topics",
        []
    )

    topic_score = calculate_topic_score(
        topics
    )

    return (
        importance * 5
        + topic_score
    )


def rank_papers(papers):
    ranked = []

    for paper in papers:

        analysis = paper.get(
            "analysis",
            {}
        )

        classification = paper.get(
            "classification",
            {}
        )

        score = calculate_ranking_score(
            analysis,
            classification
        )

        ranked.append({
            **paper,
            "ranking_score": score,
        })

    ranked.sort(
        key=lambda paper: (
            paper["ranking_score"],
            paper.get(
                "analysis",
                {}
            ).get(
                "importance",
                0
            ),
        ),
        reverse=True,
    )

    return ranked
