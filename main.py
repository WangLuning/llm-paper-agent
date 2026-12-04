import argparse
import os

from paper_agent.config import (
    LLM_PROVIDERS,
    MAX_DIRECT_TOKENS,
    get_llm_models,
    get_llm_provider,
)
from paper_agent.llm.provider import get_openai_api_key

from paper_agent.sources.openai import prepare_openai_posts
from paper_agent.sources.youtube import fetch_youtube_videos

from paper_agent.sources.arxiv import fetch_arxiv
from paper_agent.sources.huggingface import fetch_huggingface
from paper_agent.sources.anthropic import (
    fetch_anthropic,
    prepare_anthropic_posts,
)

from paper_agent.filtering.classifier import classify_paper

from paper_agent.pdf.processor import (
    discard_pdf,
    download_pdf,
    extract_pdf_text,
    count_tokens,
)

from paper_agent.analysis.analyst import analyze_paper
from paper_agent.reporting.report import generate_report
from paper_agent.reporting.translator import translate_analysis

from paper_agent.agent import ResearchAgent
from paper_agent.dedup.deduplicator import (
    deduplicate_papers,
)

from paper_agent.database.db import (
    get_connection,
    init_database,
    save_paper,
    get_classification,
    save_classification,
    get_analysis,
    save_analysis,
    get_translation,
    save_translation,
)

from paper_agent.ranking.ranker import rank_papers


def pipeline_main():
    connection = get_connection()

    init_database(connection)

    papers = fetch_arxiv()

    for paper in papers:
        paper["source"] = "arxiv"
        paper["source_id"] = paper["arxiv_id"]
        paper["url"] = (
            f"https://arxiv.org/abs/{paper['arxiv_id']}"
        )

    huggingface_papers = fetch_huggingface()

    print(
        f"Hugging Face papers fetched: "
        f"{len(huggingface_papers)}"
    )

    papers.extend(huggingface_papers)

    anthropic_posts = prepare_anthropic_posts(
        connection,
        fetch_anthropic(),
    )

    papers.extend(anthropic_posts)
    papers.extend(prepare_openai_posts(connection))

    before_dedup = len(papers)

    papers = deduplicate_papers(papers)

    print(
        f"Dedup: {before_dedup} -> {len(papers)} papers"
    )

    print()
    print(f"Found {len(papers)} candidate papers")
    classifier_model, analyst_model = get_llm_models(get_llm_provider())
    print(f"Classifier: {classifier_model}")
    print(f"Analyst: {analyst_model}")
    print()

    relevant_papers = []

    cached_classifications = 0
    new_classifications = 0

    # ---------------------------------------------------------
    # Classification
    # ---------------------------------------------------------

    for index, paper in enumerate(papers, 1):

        save_paper(connection, paper)

        classification = get_classification(
            connection,
            paper["source"],
            paper["source_id"],
        )

        if classification is not None:

            cached_classifications += 1

            print(
                f"[{index}/{len(papers)}] "
                f"[CLASSIFIED] {paper['title']}"
            )

        else:

            new_classifications += 1

            print(
                f"[{index}/{len(papers)}] "
                f"Classifying: {paper['title']}"
            )

            try:
                classification = classify_paper(
                    paper
                )

                save_classification(
                    connection,
                    paper["source"],
                    paper["source_id"],
                    classification
                )

            except Exception as error:

                print(
                    f"  [ERROR] Classification failed: "
                    f"{error}"
                )

                continue

        if not classification.get(
            "relevant",
            False
        ):
            print("  [NO] Not relevant")
            continue

        print("  [YES] Relevant to agent skills")

        relevant_papers.append(paper)

    # ---------------------------------------------------------
    # Classification summary
    # ---------------------------------------------------------

    print()
    print("=" * 80)
    print("Classification complete")
    print("=" * 80)

    print(
        f"Candidate papers: {len(papers)}"
    )

    print(
        f"Cached classifications: "
        f"{cached_classifications}"
    )

    print(
        f"New classifications: "
        f"{new_classifications}"
    )

    print(
        f"Papers relevant to agent skills: "
        f"{len(relevant_papers)}"
    )

    analyze_rank_and_report(
        connection,
        relevant_papers,
    )

    connection.close()


def analyze_rank_and_report(connection, relevant_papers):
    """
    Analyze relevant papers, rank them, and write the English
    and Chinese reports. Shared by pipeline and agent modes.
    """

    cached_analyses = 0
    new_analyses = 0
    successful_analyses = 0
    failed_analyses = 0
    skipped_analyses = 0

    # ---------------------------------------------------------
    # Analysis
    # ---------------------------------------------------------

    print()
    print("=" * 80)
    print("Starting paper analysis")
    print("=" * 80)
    print()

    for index, paper in enumerate(
        relevant_papers,
        1
    ):

        analysis = get_analysis(
            connection,
            paper["source"],
            paper["source_id"],
        )

        if analysis is not None:

            cached_analyses += 1

            print(
                f"[{index}/{len(relevant_papers)}] "
                f"[CACHED] {paper['title']}"
            )

            continue

        new_analyses += 1

        print(
            f"[{index}/{len(relevant_papers)}] "
            f"Analyzing: {paper['title']}"
        )

                # Get source content
        if paper["source"] in (
            "arxiv",
            "huggingface",
        ):

            arxiv_id = paper.get(
                "arxiv_id"
            )

            if not arxiv_id:
                arxiv_id = paper.get(
                    "source_id"
                )

            pdf_path = download_pdf(
                arxiv_id
            )

            if pdf_path is None:
                skipped_analyses += 1

                print(
                    "  [SKIP] Could not download PDF"
                )

                continue

            try:

                full_text = extract_pdf_text(
                    pdf_path
                )

            except Exception as error:

                failed_analyses += 1

                print(
                    f"  [ERROR] PDF extraction failed: "
                    f"{error}"
                )

                # Likely a corrupt file; fetch it fresh next run.
                discard_pdf(pdf_path)

                continue

        else:

            full_text = paper.get(
                "text",
                ""
            )

            if not full_text.strip():

                skipped_analyses += 1

                print(
                    "  [SKIP] No article text"
                )

                continue

        if not full_text.strip():
            skipped_analyses += 1
            print(
                "  [ERROR] No extractable text"
            )

            continue

        print(
            f"  Extracted "
            f"{len(full_text):,} characters"
        )

        token_count = count_tokens(
            full_text
        )

        print(
            f"  Estimated tokens: "
            f"{token_count:,}"
        )

        if token_count <= MAX_DIRECT_TOKENS:

            print(
                "  [DIRECT] Paper fits within token limit"
            )

        else:

            print(
                f"  [LONG] Truncating to first "
                f"{MAX_DIRECT_TOKENS:,} tokens"
            )

        # Analyze with the configured analyst model.
        max_attempts = 2
        analysis = None

        for attempt in range(
            1,
            max_attempts + 1
        ):

            try:

                analysis = analyze_paper(
                    paper,
                    full_text
                )

                save_analysis(
                    connection,
                    paper["source"],
                    paper["source_id"],
                    analysis
                )

                successful_analyses += 1

                print(
                    f"  [DONE] Importance: "
                    f"{analysis.get('importance', 3)}/5"
                )

                break

            except Exception as error:

                if attempt < max_attempts:

                    print(
                        f"  [WARN] Analysis failed: "
                        f"{error}"
                    )

                    print(
                        "  Retrying..."
                    )

                else:
                    failed_analyses += 1
                    print(
                        f"  [ERROR] Analysis failed "
                        f"after {max_attempts} attempts: "
                        f"{error}"
                    )

    # ---------------------------------------------------------
    # Analysis summary
    # ---------------------------------------------------------

    print()
    print("=" * 80)
    print("Analysis complete")
    print("=" * 80)

    print(
        f"Relevant papers: "
        f"{len(relevant_papers)}"
    )

    print(
        f"Cached analyses: "
        f"{cached_analyses}"
    )

    print(
        f"New analyses: "
        f"{new_analyses}"
    )

    print(
        f"Successful analyses: "
        f"{successful_analyses}"
    )

    print(
        f"Failed analyses: "
        f"{failed_analyses}"
    )

    print(
        f"Skipped analyses: "
        f"{skipped_analyses}"
    )

    # ---------------------------------------------------------
    # Ranking
    # ---------------------------------------------------------

    print()
    print("=" * 80)
    print("Ranking papers")
    print("=" * 80)
    print()

    rankable_papers = []

    for paper in relevant_papers:

        analysis = get_analysis(
            connection,
            paper["source"],
            paper["source_id"],
        )

        classification = get_classification(
            connection,
            paper["source"],
            paper["source_id"],
        )

        if analysis is None:
            print(
                f"[SKIP] No analysis: "
                f"{paper['title']}"
            )
            continue

        if classification is None:
            print(
                f"[SKIP] No classification: "
                f"{paper['title']}"
            )
            continue

        rankable_papers.append(
            {
                **paper,
                "analysis": analysis,
                "classification": classification,
            }
        )

    ranked_papers = rank_papers(
        rankable_papers
    )

    print(
        f"Ranked papers: "
        f"{len(ranked_papers)}"
    )


    # ---------------------------------------------------------
    # English report
    # ---------------------------------------------------------

    videos = fetch_youtube_videos(connection)

    english_report = generate_report(
        ranked_papers,
        language="en",
        videos=videos,
    )

    print(
        f"[DONE] English report: "
        f"{english_report}"
    )

    # ---------------------------------------------------------
    # Chinese translation
    # ---------------------------------------------------------

    print()
    print(
        "Translating analyses for "
        "Chinese report..."
    )

    chinese_papers = []

    for index, paper in enumerate(
        ranked_papers,
        1,
    ):
        analysis = None

        print(
            f"[{index}/{len(ranked_papers)}] "
            f"Translating: {paper['title']}"
        )

        translated = get_translation(
            connection,
            paper["source"],
            paper["source_id"],
        )

        if translated is not None:

            print(
                "  [TRANSLATION CACHED]"
            )

        else:

            try:

                translated = translate_analysis(
                    paper["analysis"]
                )

                if translated is not None:

                    save_translation(
                        connection,
                        paper["source"],
                        paper["source_id"],
                        translated,
                    )

                print(
                    "  [DONE]"
                )

            except Exception as error:

                print(
                    f"  [WARN] Translation failed: "
                    f"{error}"
                )

        chinese_paper = {
            **paper,
        }

        if translated is not None:

            chinese_paper["analysis"] = {
                **paper["analysis"],
                **translated,
            }

        chinese_papers.append(
            chinese_paper
        )

    chinese_report = generate_report(
        chinese_papers,
        language="zh",
        videos=videos,
    )

    print(
        f"[DONE] Chinese report: "
        f"{chinese_report}"
    )


def main():

    parser = argparse.ArgumentParser(
        description="LLM Paper Research Agent"
    )

    parser.add_argument(
        "--mode",
        choices=["pipeline", "agent"],
        default="pipeline",
        help="Run pipeline mode or agent mode",
    )

    parser.add_argument(
        "--goal",
        default="Find the most important recent research on reusable LLM agent skills",
        help="Research goal for agent mode",
    )

    parser.add_argument(
        "--provider",
        choices=LLM_PROVIDERS,
        help="Override PAPER_AGENT_PROVIDER for this run",
    )
    args = parser.parse_args()

    if args.provider is not None:
        os.environ["PAPER_AGENT_PROVIDER"] = args.provider
    try:
        provider = get_llm_provider()
        if provider == "openai":
            get_openai_api_key()
    except ValueError as error:
        parser.error(str(error))
    print(f"LLM provider: {provider}")

    if args.mode == "pipeline":

        pipeline_main()

    elif args.mode == "agent":

        agent = ResearchAgent(
            args.goal
        )

        state = agent.run()

        connection = get_connection()
        init_database(connection)

        analyze_rank_and_report(
            connection,
            state.relevant_papers,
        )

        connection.close()


if __name__ == "__main__":
    main()
