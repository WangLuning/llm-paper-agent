# Model configuration

CLASSIFIER_MODEL = "qwen3:4b"
ANALYST_MODEL = "qwen3:8b"

# Ollama context windows (tokens). Without these, Ollama falls back
# to its small default and silently truncates long prompts.
# Lower ANALYST_NUM_CTX if the 8B model runs out of memory.
CLASSIFIER_NUM_CTX = 8192
ANALYST_NUM_CTX = 32768

OLLAMA_TIMEOUT_SECONDS = 900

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

ANALYSIS_VERSION = 2
MAX_DIRECT_TOKENS = 20000


# User research interests

RESEARCH_INTERESTS = {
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