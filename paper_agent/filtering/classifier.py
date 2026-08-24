import json
import urllib.request

from paper_agent.config import CLASSIFIER_MODEL


OLLAMA_API = "http://127.0.0.1:11434/api/chat"


def call_ollama(prompt):
    payload = {
        "model": CLASSIFIER_MODEL,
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


def classify_paper(paper):
    prompt = f"""
You are a research paper relevance classifier.

Determine whether this paper is relevant to:

- Large Language Models
- LLM agents
- LLM reasoning
- LLM training and alignment
- RL for LLMs
- RAG
- long-context LLMs
- LLM inference and efficiency
- multimodal LLMs / VLMs
- LLM evaluation
- LLM architectures
- language model systems

Paper title:
{paper["title"]}

Paper abstract:
{paper["summary"]}

Return ONLY valid JSON:

{{
  "relevant": true,
  "topics": ["LLM", "agents"],
  "reason": "short explanation"
}}

If the paper is not relevant:

{{
  "relevant": false,
  "topics": [],
  "reason": "short explanation"
}}
"""

    result = call_ollama(prompt)

    if not isinstance(result, dict):
        raise ValueError(
            "Qwen returned a non-dictionary result"
        )

    required_fields = [
        "relevant",
        "topics",
        "reason",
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

    return {
        "relevant": bool(result["relevant"]),
        "topics": result["topics"],
        "reason": str(result["reason"]),
    }