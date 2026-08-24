# Model configuration

CLASSIFIER_MODEL = "qwen3:4b"
ANALYST_MODEL = "qwen3:8b"


# Database

DATABASE_PATH = "papers.db"


# Paper collection

MAX_PAPERS = 50
LOOKBACK_HOURS = 48


# PDF

PDF_DIR = "pdfs"


# Analysis

ANALYSIS_VERSION = 2
MAX_DIRECT_TOKENS = 20000


# User research interests

RESEARCH_INTERESTS = {
    "agentic_search": 5,
    "agents": 4,
    "llm_inference": 4,
    "local_llm": 4,
    "ai_coding": 4,
    "harness": 4,
    "mcp": 3,
}