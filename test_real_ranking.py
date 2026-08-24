import json

from paper_agent.database.db import get_connection
from paper_agent.ranking.ranker import rank_papers


db = get_connection()

rows = db.execute("""
    SELECT
        p.arxiv_id,
        p.title,
        c.topics,
        a.importance
    FROM papers p
    JOIN classifications c
        ON p.arxiv_id = c.arxiv_id
    JOIN analyses a
        ON p.arxiv_id = a.arxiv_id
    WHERE c.relevant = 1
""").fetchall()


papers = []

for row in rows:
    papers.append({
        "arxiv_id": row[0],
        "title": row[1],
        "classification": {
            "topics": json.loads(row[2])
        },
        "analysis": {
            "importance": row[3]
        },
    })


ranked = rank_papers(papers)

print(f"Total: {len(ranked)}")
print()

for index, paper in enumerate(ranked, 1):
    print(
        f"{index:2}. "
        f"[{paper['ranking_score']:2}] "
        f"[Importance {paper['analysis']['importance']}/5] "
        f"{paper['title']}"
    )
    print(
        f"    Topics: "
        f"{paper['classification']['topics']}"
    )

db.close()