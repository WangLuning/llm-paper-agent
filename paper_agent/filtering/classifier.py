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
You are a paper relevance classifier.

The paper is relevant ONLY if its main research contribution is about improving, understanding, evaluating, or building LLMs or LLM-based agent systems themselves.

Relevant areas include:

- LLM architectures and training
- LLM reasoning
- LLM agents and agent architectures
- agent memory and context management
- agent planning and tool use
- agent training and reinforcement learning
- agent evaluation and benchmarks
- RAG methods
- long-context LLMs
- LLM inference and efficiency
- multimodal LLMs / VLMs
- LLM alignment and safety
- agent security
- language model systems
- agent orchestration, harnesses, and MCP

IMPORTANT:
Using an LLM or an agent to solve a problem in another field does NOT make the paper relevant.

For example, papers that mainly use LLMs or agents for:
- biology or medicine
- chemistry or drug discovery
- materials science
- finance
- robotics
- other domain-specific applications

are NOT relevant unless the paper also introduces a substantial new method for LLMs or agent systems themselves.

Ask:
"Is the LLM or agent itself the main research subject or methodological contribution?"

Paper title:
{paper["title"]}

Paper abstract:
{paper["summary"]}

Return ONLY valid JSON with exactly these two fields:

{{
  "relevant": true,
  "topics": ["LLM agents"]
}}

If the paper is not relevant:

{{
  "relevant": false,
  "topics": []
}}

Do not include any other fields.
"""

    result = call_ollama(prompt)

    if not isinstance(result, dict):
        raise ValueError(
            "Qwen returned a non-dictionary result"
        )

    required_fields = [
        "relevant",
        "topics",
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
    }