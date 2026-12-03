import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from paper_agent.config import (
    ANALYSIS_VERSION,
    CLASSIFICATION_VERSION,
    DATABASE_PATH,
    get_llm_models,
    get_llm_provider,
)


def get_connection():
    provider = get_llm_provider()
    if provider == "openai":
        models = json.dumps(get_llm_models(provider)).encode("utf-8")
        model_key = hashlib.sha256(models).hexdigest()[:12]
        return sqlite3.connect(f"papers-openai-{model_key}.db")
    return sqlite3.connect(DATABASE_PATH)


def init_database(connection):

    connection.execute("""
        CREATE TABLE IF NOT EXISTS papers (
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            published TEXT NOT NULL,
            url TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (source, source_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS classifications (
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            relevant INTEGER NOT NULL,
            topics TEXT NOT NULL,
            reason TEXT NOT NULL,
            classified_at TEXT NOT NULL,
            classification_version INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (source, source_id),
            FOREIGN KEY (source, source_id)
                REFERENCES papers(source, source_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            key_idea TEXT NOT NULL,
            novelty TEXT NOT NULL,
            results TEXT NOT NULL,
            limitations TEXT NOT NULL,
            importance INTEGER NOT NULL,
            analysis_version INTEGER NOT NULL,
            analyzed_at TEXT NOT NULL,
            PRIMARY KEY (source, source_id),
            FOREIGN KEY (source, source_id)
                REFERENCES papers(source, source_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS translations (
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            key_idea TEXT NOT NULL,
            novelty TEXT NOT NULL,
            results TEXT NOT NULL,
            limitations TEXT NOT NULL,
            translated_at TEXT NOT NULL,
            PRIMARY KEY (source, source_id),
            FOREIGN KEY (source, source_id)
                REFERENCES analyses(source, source_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS source_cache (
            source TEXT NOT NULL,
            query_hash TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            data TEXT NOT NULL,
            PRIMARY KEY (source, query_hash)
        )
    """)

    with connection:
        connection.execute("BEGIN IMMEDIATE")
        columns = connection.execute("PRAGMA table_info(classifications)")
        if not any(column[1] == "classification_version" for column in columns):
            connection.execute("""
                ALTER TABLE classifications
                ADD COLUMN classification_version INTEGER NOT NULL DEFAULT 1
            """)


def save_paper(connection, paper):

    source = paper["source"]
    source_id = paper["source_id"]

    connection.execute(
        """
        INSERT INTO papers (
            source,
            source_id,
            title,
            summary,
            published,
            url
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT(source, source_id)
        DO UPDATE SET
            title = excluded.title,
            summary = excluded.summary,
            published = excluded.published,
            url = excluded.url
        """,
        (
            source,
            source_id,
            paper.get("title", ""),
            paper.get("summary", ""),
            paper.get("published", ""),
            paper.get("url", ""),
        )
    )

    connection.commit()


def get_paper_summary(
    connection,
    source,
    source_id,
):

    row = connection.execute(
        """
        SELECT summary
        FROM papers
        WHERE source = ?
          AND source_id = ?
        """,
        (
            source,
            source_id,
        )
    ).fetchone()

    if row is None:
        return ""

    return row[0] or ""


def get_classification(
    connection,
    source,
    source_id,
):

    cursor = connection.execute(
        """
        SELECT
            relevant,
            topics,
            reason
        FROM classifications
        WHERE source = ?
          AND source_id = ?
          AND classification_version = ?
        """,
        (
            source,
            source_id,
            CLASSIFICATION_VERSION,
        )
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
    source,
    source_id,
    classification,
):

    connection.execute(
        """
        INSERT INTO classifications (
            source,
            source_id,
            relevant,
            topics,
            reason,
            classified_at,
            classification_version
        )
        VALUES (?, ?, ?, ?, ?, datetime('now'), ?)

        ON CONFLICT(source, source_id)
        DO UPDATE SET
            relevant = excluded.relevant,
            topics = excluded.topics,
            reason = excluded.reason,
            classified_at = excluded.classified_at,
            classification_version = excluded.classification_version
        """,
        (
            source,
            source_id,
            int(classification["relevant"]),
            json.dumps(
                classification["topics"],
                ensure_ascii=False,
            ),
            classification.get("reason", ""),
            CLASSIFICATION_VERSION,
        )
    )

    connection.commit()


def get_analysis(
    connection,
    source,
    source_id,
):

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
        WHERE source = ?
          AND source_id = ?
        """,
        (
            source,
            source_id,
        )
    )

    row = cursor.fetchone()

    if row is None:
        return None

    if row[6] != ANALYSIS_VERSION:
        return None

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


def get_translation(
    connection,
    source,
    source_id,
):

    cursor = connection.execute(
        """
        SELECT
            summary,
            key_idea,
            novelty,
            results,
            limitations
        FROM translations
        WHERE source = ?
          AND source_id = ?
        """,
        (
            source,
            source_id,
        )
    )

    row = cursor.fetchone()

    if row is None:
        return None

    return {
        "summary": row[0],
        "key_idea": row[1],
        "novelty": row[2],
        "results": row[3],
        "limitations": row[4],
    }


def save_translation(
    connection,
    source,
    source_id,
    translation,
):

    connection.execute(
        """
        INSERT INTO translations (
            source,
            source_id,
            summary,
            key_idea,
            novelty,
            results,
            limitations,
            translated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))

        ON CONFLICT(source, source_id)
        DO UPDATE SET
            summary = excluded.summary,
            key_idea = excluded.key_idea,
            novelty = excluded.novelty,
            results = excluded.results,
            limitations = excluded.limitations,
            translated_at = excluded.translated_at
        """,
        (
            source,
            source_id,
            make_db_value(
                translation.get("summary", "")
            ),
            make_db_value(
                translation.get("key_idea", "")
            ),
            make_db_value(
                translation.get("novelty", "")
            ),
            make_db_value(
                translation.get("results", "")
            ),
            make_db_value(
                translation.get("limitations", "")
            ),
        )
    )

    connection.commit()


def make_db_value(value):

    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            ensure_ascii=False,
        )

    return str(value)


def save_analysis(
    connection,
    source,
    source_id,
    analysis,
):

    connection.execute(
        """
        INSERT INTO analyses (
            source,
            source_id,
            summary,
            key_idea,
            novelty,
            results,
            limitations,
            importance,
            analysis_version,
            analyzed_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))

        ON CONFLICT(source, source_id)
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
            source,
            source_id,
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
            int(
                analysis.get(
                    "importance",
                    3,
                )
            ),
            ANALYSIS_VERSION,
        )
    )

    # A new analysis makes any earlier translation of it stale.
    connection.execute(
        """
        DELETE FROM translations
        WHERE source = ?
          AND source_id = ?
        """,
        (
            source,
            source_id,
        )
    )

    connection.commit()


def get_source_cache(
    connection,
    source,
    query_hash,
):
    cursor = connection.execute(
        """
        SELECT
            fetched_at,
            data
        FROM source_cache
        WHERE source = ?
          AND query_hash = ?
        """,
        (
            source,
            query_hash,
        )
    )

    row = cursor.fetchone()

    if row is None:
        return None

    return {
        "fetched_at": row[0],
        "data": json.loads(row[1]),
    }


def get_fresh_source_cache(
    connection,
    source,
    query_hash,
    max_age_hours,
):
    """
    Return the cached entry plus its age, or None if it is
    missing or older than max_age_hours.
    """

    cached = get_source_cache(
        connection,
        source,
        query_hash,
    )

    if cached is None:
        return None

    fetched_at = datetime.fromisoformat(
        cached["fetched_at"]
    ).replace(
        tzinfo=timezone.utc
    )

    age = datetime.now(timezone.utc) - fetched_at

    if age >= timedelta(hours=max_age_hours):
        return None

    return {
        **cached,
        "age": age,
    }


def save_source_cache(
    connection,
    source,
    query_hash,
    data,
):
    connection.execute(
        """
        INSERT INTO source_cache (
            source,
            query_hash,
            fetched_at,
            data
        )
        VALUES (
            ?,
            ?,
            datetime('now'),
            ?
        )

        ON CONFLICT(source, query_hash)
        DO UPDATE SET
            fetched_at = excluded.fetched_at,
            data = excluded.data
        """,
        (
            source,
            query_hash,
            json.dumps(
                data,
                ensure_ascii=False,
            ),
        )
    )

    connection.commit()
