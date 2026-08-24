import sqlite3


db = sqlite3.connect("papers.db")

rows = db.execute("""
    SELECT
        p.arxiv_id,
        p.title,
        a.importance,
        a.summary
    FROM papers p
    JOIN analyses a
        ON p.arxiv_id = a.arxiv_id
    WHERE a.importance = 0
""").fetchall()


for row in rows:
    print()
    print("ID:", row[0])
    print("TITLE:", row[1])
    print("IMPORTANCE:", row[2])
    print("SUMMARY:", row[3])


db.close()