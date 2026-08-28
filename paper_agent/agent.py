from paper_agent.config import ANALYST_MODEL
from paper_agent.llm.ollama import call_ollama

from paper_agent.sources.anthropic import (
    fetch_anthropic,
    fetch_anthropic_article,
)

from paper_agent.sources.arxiv import fetch_arxiv
from paper_agent.sources.huggingface import (
    fetch_huggingface,
)
from paper_agent.filtering.classifier import classify_paper

from paper_agent.database.db import (
    get_connection,
    get_classification,
    save_classification,
    init_database,
    save_paper,
)

from paper_agent.dedup.deduplicator import (
    get_paper_identity,
)


ALLOWED_ACTIONS = {
    "SEARCH_ARXIV",
    "SEARCH_ANTHROPIC",
    "SEARCH_HUGGINGFACE",
    "STOP",
}

MAX_STEPS = 5


class AgentState:

    def __init__(self, goal):

        self.goal = goal
        self.findings = []
        self.open_questions = []
        self.actions = []
        self.step = 0

        self.searched_arxiv = False
        self.searched_anthropic = False
        self.searched_huggingface = False

        self.seen_paper_identities = set()


class ResearchAgent:

    def __init__(self, goal):

        self.state = AgentState(goal)

    def decide(self):

        prompt = f"""
You are a research agent.

Goal:
{self.state.goal}

Step:
{self.state.step}

Findings so far:
{self.state.findings}

Actions already taken:
{self.state.actions}

Choose exactly ONE action.

Allowed actions:

SEARCH_ARXIV
SEARCH_ANTHROPIC
SEARCH_HUGGINGFACE
STOP

Important:
- Do not repeat the same search unnecessarily.
- If the available evidence is sufficient, choose STOP.

Return ONLY the action name.

Do not explain.
Do not use JSON.
Do not add punctuation.
Do not add any other text.
"""

        result = call_ollama(
            ANALYST_MODEL,
            prompt,
            json_mode=False,
        )

        action = result.strip().upper()

        if action not in ALLOWED_ACTIONS:
            return "STOP"

        return action

    def run(self):

        while self.state.step < MAX_STEPS:

            self.state.step += 1

            print()
            print("=" * 60)
            print(f"Agent step {self.state.step}")
            print("=" * 60)

            action = self.decide()

            print(f"Action: {action}")

            self.state.actions.append(action)

            if action == "STOP":
                if not self.state.searched_arxiv:
                    reason = (
                        "STOP rejected. "
                        "The agent must search arXiv before stopping."
                    )

                    print(reason)

                    self.state.findings.append(
                        {
                            "tool": "STOP",
                            "status": "rejected",
                            "reason": reason,
                        }
                    )

                    continue

                if not self.state.searched_anthropic:
                    reason = (
                        "STOP rejected. "
                        "Anthropic has not been searched yet. "
                        "Search Anthropic before stopping."
                    )

                    print(reason)

                    self.state.findings.append(
                        {
                            "tool": "STOP",
                            "status": "rejected",
                            "reason": reason,
                        }
                    )

                    continue

                print("Agent decided to stop.")
                break

            if action == "SEARCH_ARXIV":
                print("Tool: fetch_arxiv()")

                papers = fetch_arxiv()
                db = get_connection()

                print(
                    f"Observation: found {len(papers)} papers"
                )

                print("Tool: classify_paper()")

                relevant_papers = []
                for paper in papers:
                    identity = get_paper_identity(paper)

                    if identity in self.state.seen_paper_identities:
                        print(
                            f"  [DEDUP] Skipping duplicate: "
                            f"{paper['title']}"
                        )
                        continue

                    self.state.seen_paper_identities.add(identity)

                    cached = get_classification(
                        db,
                        paper["source"],
                        paper["source_id"],
                    )

                    if cached is not None:

                        print(
                            f"  [CLASSIFICATION CACHED] "
                            f"{paper['title']}"
                        )

                        classification = cached

                    else:

                        print(
                            f"  [CLASSIFY 4B] "
                            f"{paper['title']}"
                        )

                        try:

                            classification = classify_paper(
                                paper
                            )

                            save_classification(
                                db,
                                paper["source"],
                                paper["source_id"],
                                classification,
                            )

                        except Exception as exc:

                            print(
                                f"  [WARN] Classification failed: "
                                f"{paper['title']}: {exc}"
                            )

                            continue

                    if classification["relevant"]:
                        relevant_papers.append(
                            {
                                **paper,
                                "classification": classification,
                            }
                        )

                db.close()
                print(
                    f"Relevant papers after 4B filter: "
                    f"{len(relevant_papers)}"
                )

                results = []

                for paper in relevant_papers[:10]:

                    results.append(
                        {
                            "title": paper.get(
                                "title",
                                "",
                            ),
                            "published": paper.get(
                                "published",
                                "",
                            ),
                            "summary": paper.get(
                                "summary",
                                "",
                            )[:500],
                            "topics": paper[
                                "classification"
                            ].get(
                                "topics",
                                [],
                            ),
                        }
                    )

                self.state.findings.append(
                    {
                        "tool": "SEARCH_ARXIV",
                        "count": len(papers),
                        "relevant_count": len(
                            relevant_papers
                        ),
                        "results": results,
                    }
                )

                self.state.searched_arxiv = True

                continue

            if action == "SEARCH_HUGGINGFACE":
                print("Tool: fetch_huggingface()")

                papers = fetch_huggingface()
                db = get_connection()
                init_database(db)

                print(
                    f"Observation: found {len(papers)} papers"
                )

                relevant_papers = []

                for paper in papers:

                    identity = get_paper_identity(paper)

                    if identity in self.state.seen_paper_identities:
                        print(
                            f"  [DEDUP] Skipping duplicate: "
                            f"{paper['title']}"
                        )
                        continue

                    self.state.seen_paper_identities.add(identity)

                    cached = get_classification(
                        db,
                        paper["source"],
                        paper["source_id"],
                    )

                    if cached is not None:
                        classification = cached

                    else:
                        print(
                            f"[4B] Classifying: "
                            f"{paper['title']}"
                        )

                        try:
                            classification = classify_paper(
                                paper
                            )

                        except Exception as exc:
                            print(
                                f"  [WARN] Classification failed: "
                                f"{paper['title']}: {exc}"
                            )
                            continue

                        save_classification(
                            db,
                            paper["source"],
                            paper["source_id"],
                            classification,
                        )

                    if classification["relevant"]:
                        relevant_papers.append(
                            {
                                **paper,
                                "classification": classification,
                            }
                        )

                db.close()

                print(
                    f"Relevant papers from Hugging Face: "
                    f"{len(relevant_papers)}"
                )

                self.state.findings.append(
                    {
                        "tool": "SEARCH_HUGGINGFACE",
                        "count": len(papers),
                        "relevant_count": len(
                            relevant_papers
                        ),
                        "results": relevant_papers,
                    }
                )

                self.state.searched_huggingface = True

                continue

            if action == "SEARCH_ANTHROPIC":
                print(
                    "Tool: fetch_anthropic()"
                )

                posts = fetch_anthropic()

                db = get_connection()
                init_database(db)

                new_posts = 0
                cached_posts = 0

                for post in posts:

                    try:
                        post["text"] = fetch_anthropic_article(
                            post["url"]
                        )

                    except Exception as error:
                        print(
                            f"[WARN] Anthropic article failed: "
                            f"{post['url']} - {error}"
                        )

                        post["text"] = ""

                    post["source"] = "anthropic"

                    post["source_id"] = post.get(
                        "source_id",
                        post["url"],
                    )

                    post["summary"] = post.get(
                        "summary",
                        post.get("text", ""),
                    )

                    post["published"] = post.get(
                        "published",
                        "",
                    )

                    post["title"] = post.get(
                        "title",
                        "",
                    )

                    post["url"] = post.get(
                        "url",
                        "",
                    )

                    existing = db.execute(
                        """
                        SELECT 1
                        FROM papers
                        WHERE source = ?
                          AND source_id = ?
                        """,
                        (
                            post["source"],
                            post["source_id"],
                        ),
                    ).fetchone()

                    if existing:
                        cached_posts += 1

                    else:
                        save_paper(
                            db,
                            post,
                        )

                        new_posts += 1

                db.close()

                observation = (
                    f"found {len(posts)} Anthropic posts; "
                    f"{cached_posts} cached, "
                    f"{new_posts} new"
                )

                print(
                    f"Observation: {observation}"
                )

                self.state.findings.append(
                    {
                        "tool": "SEARCH_ANTHROPIC",
                        "status": "success",
                        "count": len(posts),
                        "cached": cached_posts,
                        "new": new_posts,
                    }
                )

                self.state.searched_anthropic = True

                continue

        print()
        print("=" * 60)
        print("Agent finished")
        print("=" * 60)

        return self.state