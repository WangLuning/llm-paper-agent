import re

from paper_agent.llm.provider import call_model

from paper_agent.sources.anthropic import (
    fetch_anthropic,
    prepare_anthropic_posts,
)
from paper_agent.sources.openai import prepare_openai_posts
from paper_agent.sources.arxiv import fetch_arxiv
from paper_agent.sources.huggingface import fetch_huggingface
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


SEARCH_ACTIONS = [
    "SEARCH_ARXIV",
    "SEARCH_ANTHROPIC",
    "SEARCH_OPENAI",
    "SEARCH_HUGGINGFACE",
]

ALLOWED_ACTIONS = set(SEARCH_ACTIONS) | {"STOP"}

# The agent may not stop before these have been searched.
REQUIRED_BEFORE_STOP = [
    "SEARCH_ARXIV",
    "SEARCH_ANTHROPIC",
    "SEARCH_OPENAI",
]

MAX_STEPS = 5

# How many relevant papers per search are shown back to the model.
MAX_FINDINGS_PER_SEARCH = 10

ACTION_PATTERN = re.compile(
    r"\b(" + "|".join(sorted(ALLOWED_ACTIONS)) + r")\b"
)


def parse_action(text):
    """Return the first allowed action named in the reply, or None."""

    match = ACTION_PATTERN.search(
        (text or "").upper()
    )

    if match is None:
        return None

    return match.group(1)


class AgentState:

    def __init__(self, goal):

        self.goal = goal
        self.findings = []
        self.actions = []
        self.step = 0

        self.searched = set()

        self.seen_paper_identities = set()

        # Full records of relevant papers, for analysis and reporting.
        self.relevant_papers = []


class ResearchAgent:

    def __init__(self, goal):

        self.state = AgentState(goal)

        self.tools = {
            "SEARCH_ARXIV": self.search_arxiv,
            "SEARCH_ANTHROPIC": self.search_anthropic,
            "SEARCH_OPENAI": prepare_openai_posts,
            "SEARCH_HUGGINGFACE": self.search_huggingface,
        }

    # ---------------------------------------------------------
    # Deciding
    # ---------------------------------------------------------

    def _next_unsearched(self, actions=SEARCH_ACTIONS):

        for action in actions:
            if action not in self.state.searched:
                return action

        return None

    def _format_findings(self):

        if not self.state.findings:
            return "None yet."

        lines = []

        for finding in self.state.findings:
            lines.append(
                f"- {finding['tool']}: "
                f"{finding['relevant_count']} relevant "
                f"of {finding['count']} found"
            )

            for result in finding["results"]:
                topics = ", ".join(result["topics"])

                lines.append(
                    f"    * {result['title']} [{topics}]"
                )

        return "\n".join(lines)

    def decide(self):

        prompt = f"""
You are a research agent.

Goal:
{self.state.goal}

Step:
{self.state.step} of {MAX_STEPS}

Findings so far:
{self._format_findings()}

Sources already searched:
{", ".join(sorted(self.state.searched)) or "none"}

Choose exactly ONE action.

Allowed actions:

SEARCH_ARXIV
SEARCH_ANTHROPIC
SEARCH_OPENAI
SEARCH_HUGGINGFACE
STOP

Important:
- Do not repeat a search that was already done.
- If the available evidence is sufficient, choose STOP.

Return ONLY the action name.

Do not explain.
Do not use JSON.
Do not add punctuation.
Do not add any other text.
"""

        result = call_model(prompt, json_mode=False)

        return parse_action(result)

    def choose_action(self, proposed):
        """
        Turn the model's proposal into an action that makes progress,
        so a confused reply never wastes a step.
        """

        if proposed is None:
            fallback = self._next_unsearched() or "STOP"

            return fallback, (
                f"Could not read the model's action; "
                f"using {fallback}."
            )

        if proposed == "STOP":
            required = self._next_unsearched(
                REQUIRED_BEFORE_STOP
            )

            if required is not None:
                return required, (
                    f"STOP rejected: {required} must run "
                    f"before stopping."
                )

            return "STOP", None

        if proposed in self.state.searched:
            fallback = self._next_unsearched() or "STOP"

            return fallback, (
                f"{proposed} was already done; "
                f"using {fallback}."
            )

        return proposed, None

    # ---------------------------------------------------------
    # Tools
    # ---------------------------------------------------------

    def search_arxiv(self, db):

        print("Tool: fetch_arxiv()")

        return fetch_arxiv()

    def search_huggingface(self, db):

        print("Tool: fetch_huggingface()")

        return fetch_huggingface()

    def search_anthropic(self, db):

        print("Tool: fetch_anthropic()")

        return prepare_anthropic_posts(
            db,
            fetch_anthropic(),
        )

    def _classify(self, db, paper):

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

            return cached

        print(
            f"  [CLASSIFY 4B] "
            f"{paper['title']}"
        )

        try:
            classification = classify_paper(paper)

        except Exception as exc:
            print(
                f"  [WARN] Classification failed: "
                f"{paper['title']}: {exc}"
            )

            return None

        save_classification(
            db,
            paper["source"],
            paper["source_id"],
            classification,
        )

        return classification

    def run_search(self, action):

        db = get_connection()
        init_database(db)

        try:
            papers = self.tools[action](db)

            print(
                f"Observation: found {len(papers)} items"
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

                save_paper(db, paper)

                classification = self._classify(db, paper)

                if classification and classification["relevant"]:
                    relevant_papers.append(
                        {
                            **paper,
                            "classification": classification,
                        }
                    )

        finally:
            db.close()

        print(
            f"Relevant after classification: "
            f"{len(relevant_papers)}"
        )

        self.state.relevant_papers.extend(relevant_papers)

        # Keep what goes back into the prompt small.
        self.state.findings.append(
            {
                "tool": action,
                "count": len(papers),
                "relevant_count": len(relevant_papers),
                "results": [
                    {
                        "title": paper.get("title", ""),
                        "topics": paper[
                            "classification"
                        ].get("topics", []),
                    }
                    for paper in relevant_papers[
                        :MAX_FINDINGS_PER_SEARCH
                    ]
                ],
            }
        )

        self.state.searched.add(action)

    # ---------------------------------------------------------
    # Loop
    # ---------------------------------------------------------

    def run(self):

        while self.state.step < MAX_STEPS:

            self.state.step += 1

            print()
            print("=" * 60)
            print(f"Agent step {self.state.step}")
            print("=" * 60)

            if self._next_unsearched() is None:
                print("All sources searched; stopping.")
                break

            action, note = self.choose_action(
                self.decide()
            )

            if note:
                print(note)

            print(f"Action: {action}")

            self.state.actions.append(action)

            if action == "STOP":
                print("Agent decided to stop.")
                break

            self.run_search(action)

        print()
        print("=" * 60)
        print(
            f"Agent finished: "
            f"{len(self.state.relevant_papers)} relevant papers"
        )
        print("=" * 60)

        return self.state
