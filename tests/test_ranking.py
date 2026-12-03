from paper_agent.ranking.ranker import (
    calculate_topic_score,
    calculate_ranking_score,
    rank_papers,
)


def test_calculate_topic_score():
    topics = [
        "agents",
        "MCP",
        "multimodal",
    ]

    score = calculate_topic_score(
        topics
    )

    assert score == 7


def test_calculate_topic_score_is_case_insensitive():
    topics = [
        "Agents",
        "MCP",
    ]

    score = calculate_topic_score(
        topics
    )

    assert score == 7


def test_calculate_ranking_score():
    analysis = {
        "importance": 5,
    }

    classification = {
        "topics": [
            "agents",
            "MCP",
        ],
    }

    score = calculate_ranking_score(
        analysis,
        classification,
    )

    assert score == 32


def test_agent_skills_rank_above_adjacent_research():
    skills = calculate_ranking_score(
        {"importance": 3}, {"topics": ["agent skills"]}
    )
    adjacent = calculate_ranking_score(
        {"importance": 5}, {"topics": ["LLM agents", "MCP", "agent harnesses"]}
    )
    assert skills > adjacent


def test_rank_papers():
    papers = [
        {
            "arxiv_id": "paper-a",
            "title": "Multimodal Paper",
            "analysis": {
                "importance": 5,
            },
            "classification": {
                "topics": [
                    "multimodal",
                ],
            },
        },
        {
            "arxiv_id": "paper-b",
            "title": "Agent Paper",
            "analysis": {
                "importance": 4,
            },
            "classification": {
                "topics": [
                    "agents",
                    "MCP",
                ],
            },
        },
    ]

    ranked = rank_papers(
        papers
    )

    assert ranked[0]["arxiv_id"] == "paper-b"
    assert ranked[1]["arxiv_id"] == "paper-a"

    assert ranked[0]["ranking_score"] == 27
    assert ranked[1]["ranking_score"] == 25
