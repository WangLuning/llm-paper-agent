from paper_agent.reporting.report import (
    generate_report,
)


def test_generate_report(tmp_path):
    papers = [
        {
            "arxiv_id": "2608.12345",
            "title": "Test LLM Agent Paper",
            "published": "2026-08-23",
            "ranking_score": 24,
            "classification": {
                "topics": [
                    "LLM",
                    "agents",
                ]
            },
            "analysis": {
                "summary": "A test summary.",
                "key_idea": "A test key idea.",
                "novelty": "A test novelty.",
                "results": "A test result.",
                "limitations": "A test limitation.",
                "importance": 4,
            },
        }
    ]

    report_file = generate_report(
        papers,
        output_dir=tmp_path,
    )

    assert report_file.exists()
    assert report_file.suffix == ".html"

    content = report_file.read_text(
        encoding="utf-8"
    )

    assert "LLM Research Digest" in content
    assert "Test LLM Agent Paper" in content
    assert "2608.12345" in content
    assert "24" in content
    assert "4/5" in content
    assert "A test summary." in content
    assert "A test key idea." in content
    assert "A test novelty." in content
    assert "A test result." in content
    assert "A test limitation." in content
    assert "LLM" in content
    assert "agents" in content


def test_generate_report_handles_missing_optional_fields(
    tmp_path,
):
    papers = [
        {
            "arxiv_id": "test.1",
            "title": "Minimal Paper",
            "classification": {},
            "analysis": {},
        }
    ]

    report_file = generate_report(
        papers,
        output_dir=tmp_path,
    )

    assert report_file.exists()
    assert report_file.suffix == ".html"

    content = report_file.read_text(
        encoding="utf-8"
    )

    assert "Minimal Paper" in content
    assert "Not available." in content
    assert "None" in content


def test_generate_report_includes_research_landscape(
    tmp_path,
):
    papers = [
        {
            "arxiv_id": "1",
            "title": "Paper One",
            "classification": {
                "topics": [
                    "agent memory",
                    "tool use",
                ]
            },
            "analysis": {},
        },
        {
            "arxiv_id": "2",
            "title": "Paper Two",
            "classification": {
                "topics": [
                    "agent memory",
                    "agent evaluation",
                ]
            },
            "analysis": {},
        },
        {
            "arxiv_id": "3",
            "title": "Paper Three",
            "classification": {
                "topics": [
                    "tool use",
                ]
            },
            "analysis": {},
        },
    ]

    report_file = generate_report(
        papers,
        output_dir=tmp_path,
    )

    content = report_file.read_text(
        encoding="utf-8"
    )

    assert "Research Landscape" in content
    assert "agent memory" in content
    assert "tool use" in content
    assert "agent evaluation" in content