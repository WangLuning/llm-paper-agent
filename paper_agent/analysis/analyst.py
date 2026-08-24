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

Return ONLY valid JSON:

{{
  "summary": "A concise but accurate explanation of the paper.",
  "key_idea": "The central technical idea.",
  "novelty": "What is genuinely new compared with prior work.",
  "results": "The most important experimental or theoretical results.",
  "limitations": "Important limitations, weaknesses, or unanswered questions.",
  "importance": 4
}}

Importance:

1 = low relevance to the user's research interests
2 = limited relevance
3 = useful or interesting
4 = important
5 = highly relevant or potentially significant

Do not invent information.
Base your analysis on the paper text.
"""

    result = call_ollama(prompt)

    if not isinstance(result, dict):
        raise ValueError(
            "Qwen returned a non-dictionary result"
        )

    required_fields = [
        "summary",
        "key_idea",
        "novelty",
        "results",
        "limitations",
        "importance",
    ]

    missing_fields = [
        field
        for field in required_fields
        if field not in result
    ]

    if missing_fields:
        raise ValueError(
            f"Qwen response missing fields: "
            f"{missing_fields}"
        )

    return result