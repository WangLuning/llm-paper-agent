RESEARCH_INTEREST_WEIGHTS = {
    "agentic search": 5,
    "agents": 4,
    "llm inference": 4,
    "local llm": 4,
    "ai coding": 4,
    "harness": 4,
    "mcp": 3,
}


def normalize_topic(topic):
    return topic.strip().lower()


def calculate_topic_score(topics):
    if not topics:
        return 0

    score = 0

    for topic in topics:
        normalized = normalize_topic(topic)

        if normalized in RESEARCH_INTEREST_WEIGHTS:
            score += RESEARCH_INTEREST_WEIGHTS[
                normalized
            ]

    return score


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