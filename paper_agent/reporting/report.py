from collections import Counter
from datetime import datetime
from pathlib import Path
from html import escape


def _format_topics(topics):
    if not topics:
        return '<span class="muted">None</span>'

    return "".join(
        f'<span class="topic">{escape(str(topic))}</span>'
        for topic in topics
    )


def _format_section(title, content):
    if not content:
        content = "Not available."

    return f"""
        <section class="analysis-section">
            <h3>{escape(title)}</h3>
            <div class="section-content">
                {escape(str(content)).replace(chr(10), "<br>")}
            </div>
        </section>
    """


def _importance_stars(importance):
    try:
        importance = int(importance)
    except (TypeError, ValueError):
        importance = 0

    importance = max(0, min(5, importance))

    return (
        '<span class="stars">'
        + "★" * importance
        + '<span class="empty-stars">'
        + "★" * (5 - importance)
        + "</span>"
        + "</span>"
    )


def _render_videos(videos, language):
    heading = "近期视频" if language == "zh" else "Recent videos"
    if not videos:
        message = (
            "近期没有符合条件的视频。"
            if language == "zh"
            else "No recent videos matched the filters."
        )
        return f'<section class="landscape"><h2>{heading}</h2><p>{message}</p></section>'

    rows = []
    for video in videos:
        video_id = escape(video["id"], quote=True)
        title = escape(video["title"])
        details = escape(video["channel"])
        published = video.get("published")
        if published:
            details += " · " + escape(published[:10])
        for field, english, chinese in (
            ("subscribers", "subscribers", "订阅者"),
            ("views", "views", "次观看"),
            ("likes", "likes", "次点赞"),
        ):
            count = video.get(field)
            if count:
                label = chinese if language == "zh" else english
                prefix = "≥" if field == "subscribers" and not video.get("subscriber_count_live") else ""
                details += f" · {prefix}{count:,} {label}"
        if not video.get("language_verified"):
            details += " · 语言根据标题或描述推断" if language == "zh" else " · Language inferred from metadata"
        why = video.get(f"why_{language}")
        why_label = "推荐理由" if language == "zh" else "Why watch"
        takeaway = f"<p><strong>{why_label}:</strong> {escape(why)}</p>" if why else ""
        rows.append(f'''
            <li><a href="https://www.youtube.com/watch?v={video_id}">{title}</a>
                <div class="muted">{details}</div>
                {takeaway}
            </li>
        ''')
    return f'<section class="landscape"><h2>{heading}</h2><ul>{"".join(rows)}</ul></section>'


def generate_report(
    papers,
    output_dir="reports",
    language="en",
    *,
    videos=(),
):
    """
    Generate an HTML research digest.

    language:
        "en" = English
        "zh" = Simplified Chinese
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
            / f"paper_report_{today}_zh.html"
        )
    else:
        report_file = (
            output_path
            / f"paper_report_{today}.html"
        )

    if language == "zh":

        page_title = "LLM Research Digest 中文版"
        subtitle = f"生成日期：{today}"
        total_label = "论文数量"

    else:

        page_title = "LLM Research Digest"
        subtitle = f"Generated: {today}"
        total_label = "Total papers"


    feeds_label = "资讯与文章" if language == "zh" else "Feeds & Articles"
    videos_label = "视频" if language == "zh" else "Videos"
    sections_label = "报告分区" if language == "zh" else "Report sections"

    topic_counts = Counter()

    for paper in papers:
        topics = paper.get(
            "classification",
            {},
        ).get(
            "topics",
            [],
        )

        for topic in set(topics):
            topic_counts[str(topic)] += 1

    landscape_topics = sorted(
        topic_counts.items(),
        key=lambda item: (-item[1], item[0].lower()),
    )[:10]

    cards = []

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

        url = paper.get(
            "url",
            "",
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

        if language == "zh":

            arxiv_label = "arXiv"
            published_label = "发布日期"
            ranking_label = "Ranking score"
            importance_label = "重要性"
            topics_label = "主题"

            summary_title = "摘要"
            key_idea_title = "核心思想"
            novelty_title = "创新点"
            results_title = "实验结果"
            limitations_title = "局限性"

        else:

            arxiv_label = "arXiv"
            published_label = "Published"
            ranking_label = "Ranking score"
            importance_label = "Importance"
            topics_label = "Topics"

            summary_title = "Summary"
            key_idea_title = "Key Idea"
            novelty_title = "Novelty"
            results_title = "Results"
            limitations_title = "Limitations"

        cards.append(
            f"""
            <article class="paper-card">

                <div class="paper-header">

                    <div class="paper-number">
                        #{index}
                    </div>

                    <h2>
                        {
                            f'<a href="{escape(str(url))}" target="_blank">'
                            f'{escape(str(title))}'
                            f'</a>'
                            if url
                            else escape(str(title))
                        }
                    </h2>

                </div>

                <div class="meta">

                    <span>
                        <strong>{escape(arxiv_label)}:</strong>
                        {escape(str(arxiv_id))}
                    </span>

                    <span>
                        <strong>{escape(published_label)}:</strong>
                        {escape(str(published))}
                    </span>

                    <span>
                        <strong>{escape(ranking_label)}:</strong>
                        {escape(str(ranking_score))}
                    </span>

                    <span>
                        <strong>{escape(importance_label)}:</strong>
                        {_importance_stars(importance)}
                        <span class="importance-number">
                            {escape(str(importance))}/5
                        </span>
                    </span>

                </div>

                <div class="topics-row">

                    <span class="topics-label">
                        {escape(topics_label)}
                    </span>

                    <div class="topics">
                        {_format_topics(topics)}
                    </div>

                </div>

                {_format_section(
                    summary_title,
                    analysis.get("summary", ""),
                )}

                {_format_section(
                    key_idea_title,
                    analysis.get("key_idea", ""),
                )}

                {_format_section(
                    novelty_title,
                    analysis.get("novelty", ""),
                )}

                {_format_section(
                    results_title,
                    analysis.get("results", ""),
                )}

                {_format_section(
                    limitations_title,
                    analysis.get("limitations", ""),
                )}

            </article>
            """
        )

    html = f"""<!DOCTYPE html>
<html lang="{"zh-CN" if language == "zh" else "en"}">

<head>

    <meta charset="UTF-8">

    <meta
        name="viewport"
        content="width=device-width, initial-scale=1.0"
    >

    <title>{escape(page_title)}</title>

    <style>

        * {{
            box-sizing: border-box;
        }}

        body {{
            margin: 0;
            background: #f5f7fa;
            color: #1f2937;
            font-family:
                -apple-system,
                BlinkMacSystemFont,
                "Segoe UI",
                Arial,
                sans-serif;
            line-height: 1.7;
        }}

        .container {{
            max-width: 1100px;
            margin: 0 auto;
            padding: 40px 24px 80px;
        }}

        .hero {{
            background: white;
            border-radius: 18px;
            padding: 36px 40px;
            margin-bottom: 28px;
            box-shadow:
                0 4px 20px rgba(0, 0, 0, 0.06);
        }}

        .hero h1 {{
            margin: 0 0 8px;
            font-size: 32px;
            letter-spacing: -0.5px;
        }}

        .hero p {{
            margin: 4px 0;
            color: #6b7280;
        }}

        .count {{
            display: inline-block;
            margin-top: 18px;
            padding: 6px 12px;
            border-radius: 999px;
            background: #eef2ff;
            color: #4338ca;
            font-weight: 600;
        }}

        .landscape {{
            background: white;
            border-radius: 18px;
            padding: 28px 36px;
            margin-bottom: 24px;
            box-shadow:
                0 3px 16px rgba(0, 0, 0, 0.05);
        }}

        .landscape h2 {{
            margin: 0 0 18px;
            font-size: 22px;
        }}

        .landscape-topics {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
        }}

        .landscape-item {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 12px;
            border-radius: 10px;
            background: #f3f4f6;
        }}

        .landscape-topic {{
            font-weight: 600;
        }}

        .landscape-count {{
            color: #6b7280;
            font-size: 13px;
        }}
        .paper-card {{
            background: white;
            border-radius: 18px;
            padding: 32px 36px;
            margin-bottom: 24px;
            box-shadow:
                0 3px 16px rgba(0, 0, 0, 0.05);
        }}

        .paper-header {{
            display: flex;
            gap: 14px;
            align-items: flex-start;
            margin-bottom: 18px;
        }}

        .paper-number {{
            flex: 0 0 auto;
            font-size: 14px;
            font-weight: 700;
            color: #6b7280;
            padding-top: 6px;
        }}

        .paper-header h2 a {{
            color: inherit;
            text-decoration: none;
        }}

        .paper-header h2 a:hover {{
            text-decoration: underline;
        }}

        .paper-header h2 a:hover {{
            text-decoration: underline;
        }}

        .meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px 22px;
            padding: 14px 0;
            border-top: 1px solid #e5e7eb;
            border-bottom: 1px solid #e5e7eb;
            color: #6b7280;
            font-size: 14px;
        }}

        .meta strong {{
            color: #374151;
        }}

        .stars {{
            color: #f59e0b;
            letter-spacing: 1px;
        }}

        .empty-stars {{
            color: #d1d5db;
        }}

        .importance-number {{
            margin-left: 5px;
            color: #374151;
        }}

        .topics-row {{
            display: flex;
            gap: 12px;
            align-items: flex-start;
            padding: 16px 0 4px;
        }}

        .topics-label {{
            font-weight: 600;
            white-space: nowrap;
        }}

        .topics {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
        }}

        .topic {{
            display: inline-block;
            padding: 3px 9px;
            border-radius: 999px;
            background: #f3f4f6;
            color: #4b5563;
            font-size: 13px;
        }}

        .analysis-section {{
            margin-top: 24px;
        }}

        .analysis-section h3 {{
            margin: 0 0 7px;
            font-size: 17px;
            color: #111827;
        }}

        .section-content {{
            color: #4b5563;
        }}

        .muted {{
            color: #9ca3af;
        }}

        @media (max-width: 700px) {{

            .container {{
                padding: 20px 12px 50px;
            }}

            .hero {{
                padding: 26px 22px;
            }}

            .paper-card {{
                padding: 24px 20px;
            }}

            .paper-header h2 {{
                font-size: 20px;
            }}

            .topics-row {{
                display: block;
            }}

            .topics {{
                margin-top: 8px;
            }}

        }}

        .report-nav {{
            display: flex;
            gap: 8px;
            margin: 0 0 18px;
        }}

        .report-nav button {{
            font: inherit;
            padding: 8px 14px;
            border: 1px solid #64748b;
            border-radius: 6px;
            background: transparent;
            color: inherit;
            cursor: pointer;
        }}

        .report-nav button[aria-pressed="true"] {{
            background: #1d4ed8;
            border-color: #1d4ed8;
            color: #fff;
        }}

        #videos li + li {{ margin-top: 12px; }}

    </style>

</head>

<body>

    <main class="container">

        <header class="hero">

            <h1>{escape(page_title)}</h1>

            <p>{escape(subtitle)}</p>

            <div class="count">
                {escape(total_label)}: {len(papers)}
            </div>

        </header>

        <nav class="report-nav" aria-label="{escape(sections_label)}">
            <button type="button" aria-controls="feeds" aria-pressed="true">{escape(feeds_label)}</button>
            <button type="button" aria-controls="videos" aria-pressed="false">{escape(videos_label)}</button>
        </nav>

        <section id="feeds" aria-label="{escape(feeds_label)}">
        <section class="landscape">

            <h2>
                {
                    "研究领域概览"
                    if language == "zh"
                    else "Research Landscape"
                }
            </h2>

            <div class="landscape-topics">

                {
                    "".join(
                        f'''
                        <div class="landscape-item">
                            <span class="landscape-topic">
                                {escape(topic)}
                            </span>
                            <span class="landscape-count">
                                {count}
                            </span>
                        </div>
                        '''
                        for topic, count in landscape_topics
                    )
                    if landscape_topics
                    else
                    '<span class="muted">None</span>'
                }

            </div>

        </section>

        {"".join(cards)}
        </section>

        <section id="videos" aria-label="{escape(videos_label)}">
            {_render_videos(videos, language)}
        </section>

    </main>

    <script>
        const sectionButtons = document.querySelectorAll(".report-nav button");
        function showSection(selected) {{
            for (const button of sectionButtons) {{
                const active = button === selected;
                button.setAttribute("aria-pressed", String(active));
                document.getElementById(button.getAttribute("aria-controls")).hidden = !active;
            }}
        }}
        for (const button of sectionButtons) {{
            button.addEventListener("click", () => showSection(button));
        }}
        showSection(sectionButtons[0]);
    </script>

</body>

</html>
"""

    report_file.write_text(
        html,
        encoding="utf-8",
    )

    return report_file