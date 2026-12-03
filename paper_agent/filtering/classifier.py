from paper_agent.config import (
    RESEARCH_INTERESTS,
)
from paper_agent.llm.provider import call_model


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


def classify_paper(paper):
    topic_labels = "\n".join(
        f"- {label}"
        for label in RESEARCH_INTERESTS
    )

    prompt = f"""
You are a paper relevance classifier.

Mark a paper relevant only if its main contribution advances or evaluates
reusable skills for LLM agents, or directly advances infrastructure for
building, discovering, executing, or evaluating those skills.

A reusable skill is a procedure or workflow an agent can select and apply
across tasks. It can be stored as instructions (such as SKILL.md), code,
tool workflows, a skill library, or procedural memory. Include meaningful
work on acquiring, composing, transferring, and evaluating such skills.
The abstract needs to describe the contribution even if it uses different terms.
Use "agent skills" whenever reusable skills are central to the contribution.

Reject domain-specific applications, datasets, and evaluations in medicine,
healthcare, humanities, social science, and other fields when the main
contribution is to that field. A domain can serve as a testbed for a reusable
agent-skill method if the abstract describes the method and how it generalizes.
Reject generic tool use, generic LLM benchmarks, and papers on human skills
or broad model capabilities unless they meet the reusable-agent-skill criteria.
If the title and abstract give insufficient evidence, return false.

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
  "topics": ["agent skills"]
}}

If the paper is not relevant:

{{
  "relevant": false,
  "topics": []
}}

Do not include any other fields.
"""

    result = call_model(prompt, classifier=True)

    if not isinstance(result, dict):
        raise ValueError(
            "Classifier returned a non-dictionary result"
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
            f"Classifier response missing fields: "
            f"{missing_fields}"
        )

    relevant = result["relevant"]
    topics = result["topics"]
    if type(relevant) is not bool or not isinstance(topics, list) or not all(
        isinstance(topic, str) for topic in topics
    ):
        raise ValueError("Classifier must return a boolean and a list of topic labels")

    return {"relevant": relevant, "topics": topics if relevant else []}
