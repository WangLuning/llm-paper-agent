import os

# Model configuration

LLM_PROVIDER = "qwen"
LLM_PROVIDERS = ("qwen", "openai")

CLASSIFIER_MODEL = "qwen3:4b"
ANALYST_MODEL = "qwen3:8b"
OPENAI_CLASSIFIER_MODEL = "gpt-6.1-terra"
OPENAI_ANALYST_MODEL = "gpt-6.2-sol"


def get_llm_provider():
    provider = os.environ.get("PAPER_AGENT_PROVIDER", LLM_PROVIDER)
    if provider not in LLM_PROVIDERS:
        raise ValueError("PAPER_AGENT_PROVIDER must be qwen or openai")
    return provider


def get_llm_models(provider):
    if provider == "openai":
        return (
            os.environ.get("OPENAI_CLASSIFIER_MODEL", OPENAI_CLASSIFIER_MODEL),
            os.environ.get("OPENAI_ANALYST_MODEL", OPENAI_ANALYST_MODEL),
        )
    return CLASSIFIER_MODEL, ANALYST_MODEL

# Ollama context windows (tokens). Without these, Ollama falls back
# to its small default and silently truncates long prompts.
# Lower ANALYST_NUM_CTX if the 8B model runs out of memory.
CLASSIFIER_NUM_CTX = 8192
ANALYST_NUM_CTX = 32768

OLLAMA_TIMEOUT_SECONDS = 900
OPENAI_TIMEOUT_SECONDS = 180

# Network timeout for arXiv, Hugging Face, Anthropic and PDF downloads.
HTTP_TIMEOUT_SECONDS = 60


# Database

DATABASE_PATH = "papers.db"


# Paper collection

MAX_PAPERS = 50
LOOKBACK_HOURS = 24 * 7
RESEARCH_DAYS = 7
SOURCE_CACHE_HOURS = 24


# PDF

PDF_DIR = "pdfs"


# Analysis

ANALYSIS_VERSION = 3
MAX_DIRECT_TOKENS = 20000


# User research interests

CLASSIFICATION_VERSION = 2

RESEARCH_INTERESTS = {
    "agent skills": [
        "agent skill", "agent skills", "skill library", "skill libraries",
        "skill acquisition", "skill reuse", "skill composition",
        "procedural memory", "reusable workflows", "SKILL.md",
    ],
    "agentic search": [
        "agentic search",
        "deep research",
        "research agent",
        "search agent",
        "web search agent",
        "agentic retrieval",
    ],

    "LLM agents": [
        "LLM agents",
        "AI agents",
        "language agents",
        "tool-using agents",
        "autonomous agents",
        "multi-agent systems",
    ],

    "agent harnesses": [
        "agent harness",
        "agent runtime",
        "agent framework",
        "coding agent",
        "software engineering agent",
    ],

    "MCP": [
        "Model Context Protocol",
        "MCP",
        "MCP tools",
        "MCP server",
    ],

    "LLM inference": [
        "LLM inference",
        "inference optimization",
        "test-time training",
        "KV cache",
        "long context",
    ],

    "local LLMs": [
        "local LLM",
        "on-device LLM",
        "small language model",
        "efficient language model",
    ],

    "AI coding": [
        "coding agent",
        "code agent",
        "AI programming",
        "software engineering agent",
    ],
}
