from paper_agent.config import (
    CLASSIFIER_MODEL,
    CLASSIFIER_NUM_CTX,
    RESEARCH_INTERESTS,
)
from paper_agent.llm.ollama import call_ollama as _call_ollama


# Anthropic posts have no abstract; classify on the
# start of the article text instead.
MAX_FALLBACK_SUMMARY_CHARS = 4000


def get_classification_text(paper):
    summary = (paper.get("summary") or "").strip()

    if summary:
        return summary

    return (paper.get("text") or "").strip()[
        :MAX_FALLBACK_SUMMARY_CHARS
    ]


def call_ollama(prompt):
    return _call_ollama(
        CLASSIFIER_MODEL,
        prompt,
        num_ctx=CLASSIFIER_NUM_CTX,
    )


def classify_paper(paper):
    topic_labels = "\n".join(
        f"- {label}"
        for label in RESEARCH_INTERESTS
    )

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
{get_classification_text(paper)}

For "topics", use these exact labels whenever they apply:
{topic_labels}

If the paper is relevant but none of those labels fit, use one or two
short labels of your own (for example "LLM reasoning" or "RAG").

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