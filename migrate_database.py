import sqlite3


DATABASE = "papers.db"


def main():
    connection = sqlite3.connect(DATABASE)

    print("Opening database...")

    # Check the existing schema.
    cursor = connection.execute(
        "PRAGMA table_info(papers)"
    )

    columns = {
        row[1]
        for row in cursor.fetchall()
    }

    required_old_columns = {
        "arxiv_id",
        "title",
        "summary",
        "published",
        "relevant",
        "topics",
        "reason",
        "classified_at",
    }

    if not required_old_columns.issubset(columns):
        print("The existing database does not match the expected V2 schema.")
        print("No changes were made.")
        connection.close()
        return

    print("V2 database detected.")

    # Create the new papers table.
    connection.execute("""
        CREATE TABLE IF NOT EXISTS papers_new (
            arxiv_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            published TEXT NOT NULL
        )
    """)

    # Create the classifications table.
    connection.execute("""
        CREATE TABLE IF NOT EXISTS classifications (
            arxiv_id TEXT PRIMARY KEY,
            relevant INTEGER NOT NULL,
            topics TEXT NOT NULL,
            reason TEXT NOT NULL,
            classified_at TEXT NOT NULL,
            FOREIGN KEY (arxiv_id)
                REFERENCES papers_new(arxiv_id)
        )
    """)

    # Copy paper metadata.
    connection.execute("""
        INSERT OR REPLACE INTO papers_new (
            arxiv_id,
            title,
            summary,
            published
        )
        SELECT
            arxiv_id,
            title,
            summary,
            published
        FROM papers
    """)

    # Copy existing classifications.
    connection.execute("""
        INSERT OR REPLACE INTO classifications (
            arxiv_id,
            relevant,
            topics,
            reason,
            classified_at
        )
        SELECT
            arxiv_id,
            relevant,
            topics,
            reason,
            classified_at
        FROM papers
        WHERE relevant IS NOT NULL
    """)

    connection.commit()

    # Count migrated records.
    paper_count = connection.execute(
        "SELECT COUNT(*) FROM papers_new"
    ).fetchone()[0]

    classification_count = connection.execute(
        "SELECT COUNT(*) FROM classifications"
    ).fetchone()[0]

    old_classification_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM papers
        WHERE relevant IS NOT NULL
        """
    ).fetchone()[0]

    print()
    print("=" * 60)
    print("Migration check")
    print("=" * 60)

    print(
        f"Old classifications: "
        f"{old_classification_count}"
    )

    print(
        f"New classifications: "
        f"{classification_count}"
    )

    print(
        f"Papers migrated: "
        f"{paper_count}"
    )

    if (
        old_classification_count
        == classification_count
    ):
        print()
        print("Migration data check PASSED.")
    else:
        print()
        print("Migration data check FAILED.")
        print("No destructive changes were made.")

    connection.close()


if __name__ == "__main__":
    main()