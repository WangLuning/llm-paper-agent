import sqlite3

from paper_agent.database.db import (
    ANALYSIS_VERSION,
    init_database,
    save_paper,
    get_classification,
    save_classification,
    get_analysis,
    save_analysis,
)


def test_database_initialization():
    connection = sqlite3.connect(":memory:")

    init_database(connection)

    tables = {
        row[0]
        for row in connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            """
        )
    }

    assert "papers" in tables
    assert "classifications" in tables
    assert "analyses" in tables

    connection.close()


def test_save_paper():
    connection = sqlite3.connect(":memory:")
    init_database(connection)

    paper = {
        "source": "arxiv",
        "source_id": "2608.00001",
        "title": "Test Paper",
        "summary": "Test abstract.",
        "published": "2026-08-23",
        "url": "https://arxiv.org/abs/2608.00001",
    }

    save_paper(connection, paper)

    row = connection.execute(
        """
        SELECT source, source_id, title, summary, published, url
        FROM papers
        WHERE source = ?
          AND source_id = ?
        """,
        ("arxiv", "2608.00001"),
    ).fetchone()

    assert row == (
        "arxiv",
        "2608.00001",
        "Test Paper",
        "Test abstract.",
        "2026-08-23",
        "https://arxiv.org/abs/2608.00001",
    )

    connection.close()


def test_save_and_get_classification():
    connection = sqlite3.connect(":memory:")
    init_database(connection)

    paper = {
        "source": "arxiv",
        "source_id": "2608.00002",
        "title": "Test Paper",
        "summary": "Test abstract.",
        "published": "2026-08-23",
        "url": "",
    }

    save_paper(connection, paper)

    classification = {
        "relevant": True,
        "topics": ["agents", "LLM"],
        "reason": "Relevant.",
    }

    save_classification(
        connection,
        "arxiv",
        "2608.00002",
        classification,
    )

    result = get_classification(
        connection,
        "arxiv",
        "2608.00002",
    )

    assert result == classification

    connection.execute(
        "UPDATE classifications SET classification_version = 1"
    )
    assert get_classification(connection, "arxiv", paper["source_id"]) is None

    connection.close()


def test_save_and_get_analysis():
    connection = sqlite3.connect(":memory:")
    init_database(connection)

    paper = {
        "source": "arxiv",
        "source_id": "2608.00003",
        "title": "Test Paper",
        "summary": "Test abstract.",
        "published": "2026-08-23",
        "url": "",
    }

    save_paper(connection, paper)

    analysis = {
        "summary": "A summary.",
        "key_idea": "The key idea.",
        "novelty": "Novel approach.",
        "results": "Strong results.",
        "limitations": "Some limitations.",
        "importance": 4,
    }

    save_analysis(
        connection,
        "arxiv",
        "2608.00003",
        analysis,
    )

    result = get_analysis(
        connection,
        "arxiv",
        "2608.00003",
    )

    assert result["summary"] == analysis["summary"]
    assert result["key_idea"] == analysis["key_idea"]
    assert result["novelty"] == analysis["novelty"]
    assert result["results"] == analysis["results"]
    assert result["limitations"] == analysis["limitations"]
    assert result["importance"] == 4
    assert result["analysis_version"] == ANALYSIS_VERSION

    connection.close()


def test_get_missing_classification_returns_none():
    connection = sqlite3.connect(":memory:")
    init_database(connection)

    assert get_classification(
        connection,
        "arxiv",
        "does-not-exist",
    ) is None

    connection.close()


def test_get_missing_analysis_returns_none():
    connection = sqlite3.connect(":memory:")
    init_database(connection)

    assert get_analysis(
        connection,
        "arxiv",
        "does-not-exist",
    ) is None

    connection.close()
