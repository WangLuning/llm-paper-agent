from datetime import datetime
from pathlib import Path


def _format_topics(topics):
    if not topics:
        return "- None"

    return "\n".join(
        f"- {topic}"
        for topic in topics
    )


def _format_section(title, content):
    if not content:
        content = "Not available."

    return f"""### {title}

{content}

"""


def generate_report(
    papers,
    output_dir="reports",
    language="en",
):
    """
    Generate a Markdown research digest.

    language:
        "en" = English
        "zh" = Simplified Chinese

    Each paper is expected to contain:
    - title
    - arxiv_id
    - published
    - classification
    - analysis
    - ranking_score
    """

    output_path = Path(output_dir)

    output_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    if language == "zh":
        report_file = (
            output_path
            / f"paper_report_{today}_zh.md"
        )
    else:
        report_file = (
            output_path
            / f"paper_report_{today}.md"
        )

    lines = []

    if language == "zh":

        lines.append(
            "# LLM Research Digest 中文版\n\n"
        )

        lines.append(
            f"生成日期：{today}\n\n"
        )

        lines.append(
            f"论文数量：{len(papers)}\n\n"
        )

    else:

        lines.append(
            "# LLM Research Digest\n\n"
        )

        lines.append(
            f"Generated: {today}\n\n"
        )

        lines.append(
            f"Total papers: {len(papers)}\n\n"
        )

    lines.append(
        "---\n\n"
    )

    for index, paper in enumerate(
        papers,
        1,
    ):

        analysis = paper.get(
            "analysis",
            {},
        )

        classification = paper.get(
            "classification",
            {},
        )

        title = paper.get(
            "title",
            "Untitled",
        )

        arxiv_id = paper.get(
            "arxiv_id",
            "",
        )

        published = paper.get(
            "published",
            "Unknown",
        )

        ranking_score = paper.get(
            "ranking_score",
            0,
        )

        importance = analysis.get(
            "importance",
            0,
        )

        topics = classification.get(
            "topics",
            [],
        )

        lines.append(
            f"## {index}. {title}\n\n"
        )

        if language == "zh":

            lines.append(
                f"**arXiv：** {arxiv_id}\n\n"
            )

            lines.append(
                f"**发布日期：** {published}\n\n"
            )

            lines.append(
                f"**Ranking score：** "
                f"{ranking_score}\n\n"
            )

            lines.append(
                f"**重要性：** "
                f"{importance}/5\n\n"
            )

            lines.append(
                "**主题：**\n\n"
            )

            lines.append(
                _format_topics(topics)
            )

            lines.append("\n\n")

            lines.append(
                _format_section(
                    "摘要",
                    analysis.get(
                        "summary",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "核心思想",
                    analysis.get(
                        "key_idea",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "创新点",
                    analysis.get(
                        "novelty",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "实验结果",
                    analysis.get(
                        "results",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "局限性",
                    analysis.get(
                        "limitations",
                        "",
                    ),
                )
            )

        else:

            lines.append(
                f"**arXiv:** {arxiv_id}\n\n"
            )

            lines.append(
                f"**Published:** {published}\n\n"
            )

            lines.append(
                f"**Ranking score:** "
                f"{ranking_score}\n\n"
            )

            lines.append(
                f"**Importance:** "
                f"{importance}/5\n\n"
            )

            lines.append(
                "**Topics:**\n\n"
            )

            lines.append(
                _format_topics(topics)
            )

            lines.append("\n\n")

            lines.append(
                _format_section(
                    "Summary",
                    analysis.get(
                        "summary",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "Key Idea",
                    analysis.get(
                        "key_idea",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "Novelty",
                    analysis.get(
                        "novelty",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "Results",
                    analysis.get(
                        "results",
                        "",
                    ),
                )
            )

            lines.append(
                _format_section(
                    "Limitations",
                    analysis.get(
                        "limitations",
                        "",
                    ),
                )
            )

        lines.append(
            "---\n\n"
        )

    report_file.write_text(
        "".join(lines),
        encoding="utf-8",
    )

    return report_file