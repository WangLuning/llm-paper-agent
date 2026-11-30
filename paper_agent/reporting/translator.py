from paper_agent.config import (
    ANALYST_MODEL,
    ANALYST_NUM_CTX,
)
from paper_agent.llm.ollama import call_ollama as _call_ollama


def call_ollama(prompt):
    return _call_ollama(
        ANALYST_MODEL,
        prompt,
        num_ctx=ANALYST_NUM_CTX,
    )


def translate_analysis(analysis):
    """
    Translate an English paper analysis into Chinese.

    The translation does not change the original analysis
    or ranking-related fields.
    """

    prompt = f"""
You are a technical translator specializing in
large language model research papers.

Translate the following research analysis from English
into natural, accurate Simplified Chinese.

Requirements:

- Preserve the original meaning.
- Do not add information.
- Do not remove important technical details.
- Keep model names, paper names, benchmark names,
  algorithm names, and technical terms accurate.
- Keep abbreviations such as LLM, RAG, MCP, TTT, VLM.
- Do not translate proper names unnecessarily.
- The result should read naturally to a Chinese
  technical reader.

Return ONLY valid JSON with exactly these fields:

{{
  "summary": "...",
  "key_idea": "...",
  "novelty": "...",
  "results": "...",
  "limitations": "..."
}}

English analysis:

Summary:
{analysis.get("summary", "")}

Key idea:
{analysis.get("key_idea", "")}

Novelty:
{analysis.get("novelty", "")}

Results:
{analysis.get("results", "")}

Limitations:
{analysis.get("limitations", "")}
"""

    result = call_ollama(prompt)

    if not isinstance(result, dict):
        raise ValueError(
            "Qwen returned a non-dictionary translation"
        )

    required_fields = [
        "summary",
        "key_idea",
        "novelty",
        "results",
        "limitations",
    ]

    missing_fields = [
        field
        for field in required_fields
        if field not in result
        or not str(result[field]).strip()
    ]

    if missing_fields:
        raise ValueError(
            "Translation missing fields: "
            f"{missing_fields}"
        )

    return {
        field: str(result[field])
        for field in required_fields
    }