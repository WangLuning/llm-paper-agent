# LLM Paper Agent

A local research pipeline that finds recent LLM papers, filters them for relevance, analyzes the relevant ones, ranks them against your research interests, and writes a daily HTML digest in English and Chinese.

The pipeline runs on your machine and caches results in SQLite. Inference can use local Qwen models through [Ollama](https://ollama.com) or the OpenAI API.

## Features

- **Sources:** arXiv, Hugging Face Daily Papers, [Anthropic Research](https://www.anthropic.com/research), [Anthropic Engineering](https://www.anthropic.com/engineering), and the [OpenAI News RSS feed](https://openai.com/news/rss.xml)
- **Cross-source deduplication** by normalized arXiv ID
- **Two-model design:** a classifier screens for relevance and an analyst reads the full paper
- **Full-text analysis** of arXiv PDFs and OpenAI and Anthropic articles
- **Ranking** by the analyst's importance score plus weights for your research interests
- **Reports** in English and Simplified Chinese with Feeds & Articles and Videos tabs. The Videos tab checks YouTube uploads from OpenAI, Anthropic, Google DeepMind, AI Engineer, Matt Pocock, and Stanford Engineering for agentic search and AI topics. Videos must have been uploaded in the past 14 days, be in English or Chinese, and meet one popularity threshold (10,000 subscribers, 10,000 views, or 500 likes). Optional `YOUTUBE_API_KEY` enables current subscriber and like counts and published audio-language metadata. The public-feed fallback uses visible views, verified subscriber lower bounds, and language inferred from metadata. The OpenAI video screen requires a concrete engineering takeaway from the available description, chapters, or transcript and caches its decision. For a publisher-provided transcript, set `VIDEO_TRANSCRIPT_DIR` to a directory with UTF-8 files named `<YouTube video ID>.txt`.
- **SQLite caching** of fetches, classifications, analyses, and translations
- **Daily scheduling** on Windows via Task Scheduler

## How it works

```text
  arXiv    Hugging Face    Anthropic    OpenAI
    │            │             │          │
    └────────────┴─┬───────────┴──────────┘
                   ▼
            Deduplicate by arXiv ID
                   ▼
       Classify relevance
                   ▼  relevant papers only
     Analyze full text
                   ▼
   Rank: importance + interest weights
                   ▼
   English report ──► translate ──► Chinese report
```

1. **Fetch.** Papers from the last 7 days are collected from each source. arXiv search targets agent skills, skill libraries, skill acquisition and reuse, and related terms in titles and abstracts. Source responses are cached for 24 hours.
2. **Deduplicate.** The same arXiv paper found in more than one source is kept once, preferring arXiv, then Hugging Face, then Anthropic.
3. **Classify.** The classifier reads the title and abstract (or the start of the article for blog posts). It looks for research on reusable LLM agent skills and the infrastructure that directly supports them. Domain applications qualify when their main contribution is a reusable agent-skill method.
4. **Analyze.** For relevant papers, the PDF (or article) is downloaded and its text is sent to the analyst, which returns a summary, key idea, novelty, results, limitations, and an importance score from 1 to 5. Text beyond `MAX_DIRECT_TOKENS` is truncated.
5. **Rank.** Score = `importance × 5` + the weight of each research interest the paper matches. Papers on agent skills receive the highest topic weight.
6. **Report.** An English report is written, each analysis is translated, and a Chinese report is written.

Every step checks the cache first, so a daily run only spends model time on new papers.

## Requirements

- Windows (for the scheduled run; the pipeline itself is plain Python)
- Python 3.13+
- For Qwen, [Ollama](https://ollama.com) with `qwen3:4b` and `qwen3:8b`. A GPU is strongly recommended. With the default 32k context, Qwen3 8B needs roughly 10 GB of VRAM to run fully on the GPU.
- For OpenAI, an `OPENAI_API_KEY` environment variable for an API project with access to the configured models.

## Installation

Create a virtual environment and install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

For local inference, pull the models:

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

### Choose a provider

```powershell
python main.py --provider qwen
python main.py --provider openai
```

The CLI flag takes priority over `PAPER_AGENT_PROVIDER`, which takes priority over `LLM_PROVIDER` in `paper_agent/config.py`. Set `$env:PAPER_AGENT_PROVIDER = "openai"` to select OpenAI for the current PowerShell session. For a scheduled task, set the provider and API key in the task user's environment, or pass `--provider openai` to `run_daily.bat` and set the key in that environment.

OpenAI mode sends input text to the OpenAI API and incurs API usage charges. It uses `gpt-6.1-terra` for classification and `gpt-6.2-sol` for analysis, translation, and agent decisions by default. Override these with the `OPENAI_CLASSIFIER_MODEL` and `OPENAI_ANALYST_MODEL` environment variables.

### Agent mode

As an experiment, the model can also decide which sources to search:

```powershell
python main.py --mode agent --goal "Find the most important recent LLM agent research"
```

The agent picks one source per step, for up to 5 steps. It must search arXiv, Anthropic, and OpenAI before it is allowed to stop, and unreadable or repeated choices fall back to the next unsearched source. Its relevant papers then go through the same analysis, ranking, and report steps as the pipeline.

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
| `ANALYSIS_VERSION` | `3` | Increase to re-analyze every paper |
| `RESEARCH_INTERESTS` | | Your interests, used for topic labels and ranking |

The context windows matter. Without them, Ollama falls back to its small default and silently drops most of a long paper.

If the 8B model doesn't fit in your GPU's memory, Ollama runs part of it on the CPU, which is much slower. In that case, lower `ANALYST_NUM_CTX` to `16384` and `MAX_DIRECT_TOKENS` to about `12000`.

Interest weights for ranking are in [`paper_agent/ranking/ranker.py`](paper_agent/ranking/ranker.py). Keep their names in sync with the keys of `RESEARCH_INTERESTS`.

## Caching

Qwen uses `papers.db`. Each OpenAI model pair uses its own `papers-openai-<id>.db` so switching providers or API models uses the matching cached results.

| Table | Contents |
| --- | --- |
| `papers` | Title, summary, publish date, and URL of every candidate |
| `classifications` | Relevance decision and topic labels |
| `analyses` | The paper analysis and the `ANALYSIS_VERSION` it was made with |
| `translations` | Chinese translation of each analysis |
| `source_cache` | Raw source listings, reused for `SOURCE_CACHE_HOURS` |

Cached results are reused automatically:

- Re-analyzing a paper clears its old translation.
- OpenAI and Anthropic articles are only downloaded again when the article text is still needed.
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
│   ├── sources/             # arXiv, Hugging Face, Anthropic, and OpenAI fetchers
│   ├── dedup/               # Cross-source deduplication
│   ├── filtering/           # Relevance classifier
│   ├── pdf/                 # PDF download, text extraction, token counting
│   ├── analysis/            # Paper analyst
│   ├── ranking/             # Ranking and interest weights
│   ├── reporting/           # HTML reports and Chinese translation
│   ├── llm/                 # Provider selection and clients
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
