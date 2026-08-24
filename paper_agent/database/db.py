import json
import re
import sqlite3

from paper_agent.config import (
    ANALYSIS_VERSION,
    DATABASE_PATH,
)


def get_connection():
    return sqlite3.connect(DATABASE_PATH)


def init_database(connection):
    connection.execute("""
        CREATE TABLE IF NOT EXISTS papers (
            arxiv_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            published TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS classifications (
            arxiv_id TEXT PRIMARY KEY,
            relevant INTEGER NOT NULL,
            topics TEXT NOT NULL,
            reason TEXT NOT NULL,
            classified_at TEXT NOT NULL,
            FOREIGN KEY (arxiv_id)
                REFERENCES papers(arxiv_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            arxiv_id TEXT PRIMARY KEY,
            summary TEXT NOT NULL,
            key_idea TEXT NOT NULL,
            novelty TEXT NOT NULL,
            results TEXT NOT NULL,
            limitations TEXT NOT NULL,
            importance INTEGER NOT NULL,
            analyzed_at TEXT NOT NULL,
            FOREIGN KEY (arxiv_id)
                REFERENCES papers(arxiv_id)
        )
    """)

    cursor = connection.execute(
        "PRAGMA table_info(analyses)"
    )

    analysis_columns = {
        row[1]
        for row in cursor.fetchall()
    }

    if "analysis_version" not in analysis_columns:
        connection.execute(
            """
            ALTER TABLE analyses
            ADD COLUMN analysis_version INTEGER
            NOT NULL DEFAULT 1
            """
        )

    connection.commit()


def save_paper(connection, paper):
    connection.execute(
        """
        INSERT INTO papers (
            arxiv_id,
            title,
            summary,
            published
        )
        VALUES (?, ?, ?, ?)
        ON CONFLICT(arxiv_id)
        DO UPDATE SET
            title = excluded.title,
            summary = excluded.summary,
            published = excluded.published
        """,
        (
            paper["arxiv_id"],
            paper["title"],
            paper["summary"],
            paper["published"],
        )
    )

    connection.commit()


def get_classification(connection, arxiv_id):
    cursor = connection.execute(
        """
        SELECT relevant, topics, reason
        FROM classifications
        WHERE arxiv_id = ?
        """,
        (arxiv_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return None

    return {
        "relevant": bool(row[0]),
        "topics": json.loads(row[1]),
        "reason": row[2],
    }


def save_classification(
    connection,
    arxiv_id,
    classification
):
    connection.execute(
        """
        INSERT INTO classifications (
            arxiv_id,
            relevant,
            topics,
            reason,
            classified_at
        )
        VALUES (?, ?, ?, ?, datetime('now'))
        ON CONFLICT(arxiv_id)
        DO UPDATE SET
            relevant = excluded.relevant,
            topics = excluded.topics,
            reason = excluded.reason,
            classified_at = excluded.classified_at
        """,
        (
            arxiv_id,
            int(classification["relevant"]),
            json.dumps(
                classification["topics"],
                ensure_ascii=False
            ),
            classification["reason"],
        )
    )

    connection.commit()


def get_analysis(connection, arxiv_id):
    cursor = connection.execute(
        """
        SELECT
            summary,
            key_idea,
            novelty,
            results,
            limitations,
            importance,
            analysis_version
        FROM analyses
        WHERE arxiv_id = ?
        """,
        (arxiv_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return None

    # Only version 2 counts as a completed
    # full-paper analysis.
    if row[6] != ANALYSIS_VERSION:
        return None

    # Only treat complete and valid analyses as cached.
    if not row[0].strip():
        return None

    if not row[1].strip():
        return None

    try:
        importance = int(row[5])
    except (TypeError, ValueError):
        return None

    if not 1 <= importance <= 5:
        return None

    return {
        "summary": row[0],
        "key_idea": row[1],
        "novelty": row[2],
        "results": row[3],
        "limitations": row[4],
        "importance": importance,
        "analysis_version": row[6],
    }


def make_db_value(value):
    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            ensure_ascii=False
        )

    return str(value)


def save_analysis(
    connection,
    arxiv_id,
    analysis
):
    connection.execute(
        """
        INSERT INTO analyses (
            arxiv_id,
            summary,
            key_idea,
            novelty,
            results,
            limitations,
            importance,
            analysis_version,
            analyzed_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(arxiv_id)
        DO UPDATE SET
            summary = excluded.summary,
            key_idea = excluded.key_idea,
            novelty = excluded.novelty,
            results = excluded.results,
            limitations = excluded.limitations,
            importance = excluded.importance,
            analysis_version = excluded.analysis_version,
            analyzed_at = excluded.analyzed_at
        """,
        (
            arxiv_id,
            make_db_value(
                analysis.get("summary", "")
            ),
            make_db_value(
                analysis.get("key_idea", "")
            ),
            make_db_value(
                analysis.get("novelty", "")
            ),
            make_db_value(
                analysis.get("results", "")
            ),
            make_db_value(
                analysis.get("limitations", "")
            ),
            int(analysis.get("importance", 3)),
            ANALYSIS_VERSION,
        )
    )

    connection.commit()