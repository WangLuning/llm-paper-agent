# LLM Paper Agent

A local research pipeline that finds recent LLM papers, filters them for relevance, analyzes the relevant ones, ranks them against your research interests, and writes a daily HTML digest in English and Chinese.

Everything runs on your own machine: models are served by [Ollama](https://ollama.com), and results are cached in SQLite so each paper is only processed once.

## Features

- **Three sources:** arXiv, Hugging Face Daily Papers, and the Anthropic Engineering blog
- **Cross-source deduplication** by normalized arXiv ID
- **Two-model design:** a small model (Qwen3 4B) screens for relevance; a larger one (Qwen3 8B) reads the full paper
- **Full-text analysis** of arXiv PDFs and Anthropic articles
- **Ranking** by the analyst's importance score plus weights for your research interests
- **Reports** in English and Simplified Chinese
- **SQLite caching** of fetches, classifications, analyses, and translations
- **Daily scheduling** on Windows via Task Scheduler

## How it works

```text
  arXiv      Hugging Face      Anthropic Engineering
    │              │                    │
    └──────────────┼────────────────────┘
                   ▼
            Deduplicate by arXiv ID
                   ▼
       Classify relevance (Qwen3 4B)
                   ▼  relevant papers only
     Analyze full text (Qwen3 8B)
                   ▼
   Rank: importance + interest weights
                   ▼
   English report ──► translate ──► Chinese report
```

1. **Fetch.** Papers from the last 7 days are collected from each source. Source responses are cached for 24 hours.
2. **Deduplicate.** The same arXiv paper found in more than one source is kept once, preferring arXiv, then Hugging Face, then Anthropic.
3. **Classify.** Qwen3 4B reads the title and abstract (or the start of the article for blog posts) and decides whether the paper's main contribution is about LLMs or LLM agents themselves. It tags each relevant paper with topic labels taken from your research interests.
4. **Analyze.** For relevant papers, the PDF (or article) is downloaded and its text is sent to Qwen3 8B, which returns a summary, key idea, novelty, results, limitations, and an importance score from 1 to 5. Text beyond `MAX_DIRECT_TOKENS` is truncated.
5. **Rank.** Score = `importance × 5` + the weight of each research interest the paper matches.
6. **Report.** An English report is written, each analysis is translated, and a Chinese report is written.

Every step checks the cache first, so a daily run only spends model time on new papers.

## Requirements

- Windows (for the scheduled run; the pipeline itself is plain Python)
- Python 3.13+
- [Ollama](https://ollama.com) with the `qwen3:4b` and `qwen3:8b` models
- A GPU is strongly recommended. With the default 32k context, Qwen3 8B needs roughly 10 GB of VRAM to run fully on the GPU. See [Configuration](#configuration) to lower it.

## Installation

Create a virtual environment and install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Pull the models:

```powershell
ollama pull qwen3:4b
ollama pull qwen3:8b
```

The pipeline talks to the Ollama server at `http://127.0.0.1:11434`, so make sure Ollama is running before you start.

## Usage

Run the pipeline:

```powershell
python main.py
```

Reports are written to `reports/paper_report_<date>.html` and `reports/paper_report_<date>_zh.html`.

### Agent mode

As an experiment, the model can also decide which sources to search:

```powershell
python main.py --mode agent --goal "Find the most important recent LLM agent research"
```

The agent picks one source per step, for up to 5 steps. It must search arXiv and Anthropic before it is allowed to stop, and unreadable or repeated choices fall back to the next unsearched source. Its relevant papers then go through the same analysis, ranking, and report steps as the pipeline.

The pipeline is the recommended mode: it always covers every source, so results are predictable.

## Configuration

Settings live in [`paper_agent/config.py`](paper_agent/config.py).

| Setting | Default | Purpose |
| --- | --- | --- |
| `CLASSIFIER_MODEL` | `qwen3:4b` | Relevance classifier |
| `ANALYST_MODEL` | `qwen3:8b` | Paper analysis, translation, and agent decisions |
| `CLASSIFIER_NUM_CTX` | `8192` | Context window for the classifier, in tokens |
| `ANALYST_NUM_CTX` | `32768` | Context window for the analyst, in tokens |
| `MAX_DIRECT_TOKENS` | `20000` | Paper text beyond this is truncated before analysis |
| `LOOKBACK_HOURS` | `168` | How far back to collect papers (7 days) |
| `MAX_PAPERS` | `50` | Maximum arXiv results per run |
| `SOURCE_CACHE_HOURS` | `24` | How long fetched source listings are reused |
| `HTTP_TIMEOUT_SECONDS` | `60` | Timeout for downloads |
| `OLLAMA_TIMEOUT_SECONDS` | `900` | Timeout for a single model call |
| `ANALYSIS_VERSION` | `2` | Increase to re-analyze every paper |
| `RESEARCH_INTERESTS` | | Your interests, used for topic labels and ranking |

The context windows matter. Without them, Ollama falls back to its small default and silently drops most of a long paper.

If the 8B model doesn't fit in your GPU's memory, Ollama runs part of it on the CPU, which is much slower. In that case, lower `ANALYST_NUM_CTX` to `16384` and `MAX_DIRECT_TOKENS` to about `12000`.

Interest weights for ranking are in [`paper_agent/ranking/ranker.py`](paper_agent/ranking/ranker.py). Keep their names in sync with the keys of `RESEARCH_INTERESTS`.

## Caching

All state is kept in `papers.db` (SQLite, not committed to Git):

| Table | Contents |
| --- | --- |
| `papers` | Title, summary, publish date, and URL of every candidate |
| `classifications` | Relevance decision and topic labels |
| `analyses` | The 8B analysis and the `ANALYSIS_VERSION` it was made with |
| `translations` | Chinese translation of each analysis |
| `source_cache` | Raw source listings, reused for `SOURCE_CACHE_HOURS` |

Cached results are reused automatically:

- Re-analyzing a paper clears its old translation.
- Anthropic articles are only downloaded again when the article text is still needed.
- PDFs are kept in `pdfs/`. An incomplete download is never cached, and a PDF that can't be read is deleted so it is downloaded again on the next run.

To redo one stage, delete the matching rows from the database. To re-analyze everything, increase `ANALYSIS_VERSION`.

## Daily scheduled run on Windows

[`run_daily.bat`](run_daily.bat) runs the pipeline with the project's virtual environment and appends output to `logs/daily.log`.

To schedule it:

1. Press `Win + R`, enter `taskschd.msc`, and open Task Scheduler.
2. Choose **Create Basic Task** and name it, for example, `LLM Paper Agent Daily`.
3. Set the trigger to **Daily** and pick a time when the GPU is otherwise free.
4. Set the action to **Start a program** and select `run_daily.bat` in your clone.
5. Right-click the task and choose **Run** to check that it works.

Follow the log while it runs:

```powershell
Get-Content .\logs\daily.log -Tail 30 -Wait
```

## Project structure

```text
llm-paper-agent/
├── main.py                  # Pipeline and agent entry point
├── run_daily.bat            # Windows scheduled-run wrapper
├── requirements.txt
├── paper_agent/
│   ├── config.py            # All settings
│   ├── agent.py             # Agent mode
│   ├── sources/             # arXiv, Hugging Face, Anthropic fetchers
│   ├── dedup/               # Cross-source deduplication
│   ├── filtering/           # Relevance classifier (4B)
│   ├── pdf/                 # PDF download, text extraction, token counting
│   ├── analysis/            # Paper analyst (8B)
│   ├── ranking/             # Ranking and interest weights
│   ├── reporting/           # HTML reports and Chinese translation
│   ├── llm/                 # Shared Ollama client
│   └── database/            # SQLite schema and cache access
└── tests/
```

The database, PDFs, reports, logs, and virtual environment are created at runtime and excluded from Git.

## Tests

The tests don't need Ollama or network access; model calls and downloads are faked.

```powershell
pip install pytest
python -m pytest -q
```
