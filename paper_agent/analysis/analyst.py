import json
import urllib.request

from paper_agent.config import (
    ANALYST_MODEL,
    RESEARCH_INTERESTS,
)


OLLAMA_API = "http://127.0.0.1:11434/api/chat"


def call_ollama(prompt):
    payload = {
        "model": ANALYST_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "stream": False,
        "format": "json",
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_API,
        data=data,
        headers={
            "Content-Type": "application/json"
        }
    )

    with urllib.request.urlopen(request) as response:
        result = json.loads(response.read())

    return json.loads(
        result["message"]["content"]
    )


def normalize_analysis(result):
    """
    Convert slightly different Qwen output formats
    into the standard analysis schema used by the database.
    """

    if not isinstance(result, dict):
        raise ValueError(
            "Qwen returned a non-dictionary result"
        )

    # ---------------------------------------------------------
    # summary
    # ---------------------------------------------------------

    summary = result.get(
        "summary",
        ""
    )

    # ---------------------------------------------------------
    # key_idea
    # ---------------------------------------------------------

    key_idea = result.get(
        "key_idea"
    )

    if key_idea is None:
        key_idea = result.get(
            "key_ideas"
        )

    if isinstance(key_idea, list):
        key_idea = "; ".join(
            str(item)
            for item in key_idea
        )

    if key_idea is None:
        key_idea = ""

    # ---------------------------------------------------------
    # novelty
    # ---------------------------------------------------------

    novelty = result.get(
        "novelty",
        ""
    )

    if isinstance(novelty, list):
        novelty = "; ".join(
            str(item)
            for item in novelty
        )

    # ---------------------------------------------------------
    # results
    # ---------------------------------------------------------

    results = result.get(
        "results",
        ""
    )

    if isinstance(results, dict):
        results = json.dumps(
            results,
            ensure_ascii=False
        )

    # ---------------------------------------------------------
    # limitations
    # ---------------------------------------------------------

    limitations = result.get(
        "limitations",
        ""
    )

    if isinstance(limitations, list):
        limitations = "; ".join(
            str(item)
            for item in limitations
        )

    # ---------------------------------------------------------
    # importance
    # ---------------------------------------------------------

    importance = result.get(
        "importance"
    )

    if importance is None:
        importance = result.get(
            "importance_rating"
        )

    try:
        importance = int(
            importance
        )
    except (
        TypeError,
        ValueError
    ):
        importance = 3

    importance = max(
        1,
        min(5, importance)
    )

    # ---------------------------------------------------------
    # Build normalized result
    # ---------------------------------------------------------

    normalized = {
        "summary": str(summary),
        "key_idea": str(key_idea),
        "novelty": str(novelty),
        "results": str(results),
        "limitations": str(limitations),
        "importance": importance,
    }

    # ---------------------------------------------------------
    # Only reject if genuinely unusable
    # ---------------------------------------------------------

    missing = []

    for field in [
        "summary",
        "key_idea",
        "novelty",
        "results",
        "limitations",
    ]:
        if not normalized[field].strip():
            missing.append(field)

    if missing:
        print("  [DEBUG] Raw Qwen response:")
        print(result)

        raise ValueError(
            f"Qwen response still missing usable fields: "
            f"{missing}"
        )

    return normalized


def analyze_paper(paper, full_text):
    interests = ", ".join(
        RESEARCH_INTERESTS.keys()
    )

    prompt = f"""
You are an expert LLM research analyst.

Analyze the following research paper in depth.

You have access to the full paper text.

Focus on:

1. What problem does the paper solve?
2. What is the core technical idea?
3. What is genuinely new?
4. How does the method compare with prior approaches?
5. What experiments and results support the claims?
6. What are the important limitations?
7. How relevant and useful is this paper to the user's research interests?

The user's research interests are:

{interests}

Pay particular attention to:
- agentic search
- LLM agents
- MCP
- local LLMs
- LLM inference
- AI coding
- agent harnesses

Paper title:
{paper["title"]}

Full paper text:
{full_text}

Return ONLY valid JSON.

Use exactly these field names:

{{
  "summary": "A concise but accurate explanation of the paper.",
  "key_idea": "The central technical idea.",
  "novelty": "What is genuinely new compared with prior work.",
  "results": "The most important experimental or theoretical results.",
  "limitations": "Important limitations, weaknesses, or unanswered questions.",
  "importance": 4
}}

IMPORTANT:

- Use "key_idea", not "key_ideas".
- Use "importance", not "importance_rating".
- Keep all six fields.
- "importance" must be an integer from 1 to 5.
- Do not invent information.
- Base your analysis on the paper text.
"""

    result = call_ollama(prompt)

    return normalize_analysis(result)