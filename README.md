\# LLM Paper Agent



A local research pipeline for discovering, filtering, analyzing, ranking, and reporting recent LLM research papers.



The pipeline collects papers from multiple sources, removes cross-source duplicates, uses a small local LLM for relevance classification, uses a larger local LLM for paper analysis, caches results in SQLite, and generates a ranked English research report.



\## Features



\* Fetch recent papers from:



&#x20; \* arXiv

&#x20; \* Hugging Face Papers

&#x20; \* Anthropic Engineering

\* Cross-source deduplication

\* Local LLM-based paper relevance classification

\* Local LLM-based paper analysis

\* SQLite caching for classifications and analyses

\* Automatic reuse of previously analyzed papers

\* PDF downloading and text extraction for arXiv papers

\* Hugging Face → arXiv PDF fallback when an arXiv ID is available

\* Paper ranking

\* English HTML report generation

\* Daily automated execution on Windows



\## Pipeline



```text

&#x20;                   ┌─────────────┐

&#x20;                   │   arXiv     │

&#x20;                   └──────┬──────┘

&#x20;                          │

&#x20;                   ┌──────▼──────┐

&#x20;                   │ HuggingFace │

&#x20;                   └──────┬──────┘

&#x20;                          │

&#x20;                   ┌──────▼──────┐

&#x20;                   │  Anthropic  │

&#x20;                   └──────┬──────┘

&#x20;                          │

&#x20;                          ▼

&#x20;                   ┌─────────────┐

&#x20;                   │    Dedup    │

&#x20;                   └──────┬──────┘

&#x20;                          │

&#x20;                          ▼

&#x20;                 ┌─────────────────┐

&#x20;                 │ 4B Classifier   │

&#x20;                 │ LLM relevance   │

&#x20;                 └────────┬────────┘

&#x20;                          │

&#x20;                   Relevant papers

&#x20;                          │

&#x20;                          ▼

&#x20;                 ┌─────────────────┐

&#x20;                 │ 8B Analyst      │

&#x20;                 │ Paper analysis  │

&#x20;                 └────────┬────────┘

&#x20;                          │

&#x20;                          ▼

&#x20;                 ┌─────────────────┐

&#x20;                 │    Ranking      │

&#x20;                 └────────┬────────┘

&#x20;                          │

&#x20;                          ▼

&#x20;                 ┌─────────────────┐

&#x20;                 │  HTML Report    │

&#x20;                 └─────────────────┘

```



\## Requirements



\* Python 3.13+

\* Ollama

\* Qwen3 4B

\* Qwen3 8B



Python dependencies are listed in `requirements.txt`.



\## Installation



Clone the repository and create a virtual environment:



```powershell

python -m venv .venv

```



Activate it:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install dependencies:



```powershell

pip install -r requirements.txt

```



\## Ollama Setup



Install Ollama and make sure the required models are available locally.



For example:



```powershell

ollama pull qwen3:4b

ollama pull qwen3:8b

```



The pipeline communicates with the local Ollama server at:



```text

http://127.0.0.1:11434

```



Ollama is a local model runtime and is not a Python dependency.



\## Running



Run the main pipeline:



```powershell

python main.py

```



The pipeline will:



1\. Fetch recent papers from all configured sources.

2\. Deduplicate papers across sources.

3\. Save paper metadata to SQLite.

4\. Classify papers using Qwen3 4B.

5\. Analyze relevant papers using Qwen3 8B.

6\. Reuse cached classifications and analyses when available.

7\. Rank analyzed papers.

8\. Generate an English HTML report.



\## Caching



The project uses SQLite to avoid repeatedly processing the same papers.



Cached data includes:



\* Paper metadata

\* Relevance classifications

\* Paper analyses

\* Translations where applicable



When the pipeline is run again, previously processed papers can be reused instead of being sent through the LLM again.



This makes daily execution substantially cheaper and faster.



\## Deduplication



Papers are deduplicated across sources using a normalized paper identity.



For arXiv papers, the arXiv ID is normalized before comparison.



For example:



```text

arxiv:2608.26005

huggingface:2608.26005

```



can be recognized as the same underlying arXiv paper when the Hugging Face entry contains the corresponding arXiv identifier.



This prevents the same paper from being classified and analyzed twice.



\## Analysis



Relevant papers are passed to the Qwen3 8B analyst.



For arXiv-based papers, the pipeline downloads the PDF and extracts its text.



For Hugging Face papers with an arXiv ID, the same arXiv PDF path is used.



Anthropic Engineering articles use their extracted article text.



Papers within the configured token limit are analyzed directly. Longer papers can use the project's chunking path.



\## Ranking



Only papers with:



\* a successful relevance classification, and

\* a successful analysis



are passed to the ranking stage.



Papers without an analysis are skipped rather than being assigned an artificial score.



\## Output



Generated reports are stored under:



```text

reports/

```



The daily execution log is stored under:



```text

logs/

```



Downloaded PDFs are stored under:



```text

pdfs/

```



The SQLite database is stored locally and is not committed to Git.



\## Daily Scheduled Run on Windows



The repository includes:



```text

run\_daily.bat

```



The script uses the project's local virtual environment and does not contain a machine-specific absolute path.



To schedule the pipeline:



1\. Open Windows Task Scheduler:



```text

Win + R → taskschd.msc

```



2\. Create a Basic Task.

3\. Use a name such as:



```text

LLM Paper Agent Daily

```



4\. Set the trigger to \*\*Daily\*\*.

5\. Set the action to \*\*Start a program\*\*.

6\. Select the local `run\_daily.bat` file from the cloned repository.



The absolute path to the repository is configured in Windows Task Scheduler and should not be committed to Git.



The task can be run manually from Task Scheduler to verify the setup.



Logs can be monitored with:



```powershell

Get-Content .\\logs\\daily.log -Tail 30 -Wait

```



\## Project Structure



```text

llm-paper-agent/

│

├── main.py

├── requirements.txt

├── run\_daily.bat

├── README.md

│

├── paper\_agent/

│   ├── analysis/

│   ├── database/

│   ├── dedup/

│   ├── filtering/

│   ├── llm/

│   ├── pdf/

│   ├── ranking/

│   ├── reporting/

│   └── sources/

│       ├── arxiv.py

│       ├── huggingface.py

│       └── anthropic.py

│

└── tests/

```



Runtime-generated files such as the SQLite database, downloaded PDFs, reports, logs, virtual environments, and legacy code are excluded from Git.



\## Tests



Run the test suite with:



```powershell

python -m pytest -q

```



\## Current Design



The project intentionally uses a deterministic pipeline rather than an autonomous research agent.



The current design prioritizes:



\* predictable source coverage

\* reproducible processing

\* caching

\* cross-source deduplication

\* local inference

\* reliable report generation



An experimental agent implementation exists separately, but the primary workflow is currently the pipeline.



\## License



Add your preferred license here.



