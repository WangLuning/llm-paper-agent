import os
import re
import shutil
import urllib.request

import pymupdf
import tiktoken

from paper_agent.config import (
    HTTP_TIMEOUT_SECONDS,
    PDF_DIR,
)


def download_pdf(arxiv_id):
    os.makedirs(PDF_DIR, exist_ok=True)

    pdf_path = os.path.join(
        PDF_DIR,
        f"{arxiv_id}.pdf"
    )

    if os.path.exists(pdf_path):
        return pdf_path

    url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

    # Download to a temporary name and rename only when complete,
    # so an interrupted download never looks like a cached PDF.
    part_path = pdf_path + ".part"

    print("  Downloading PDF...")

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "llm-paper-agent/1.0"
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=HTTP_TIMEOUT_SECONDS,
        ) as response, open(part_path, "wb") as output:
            shutil.copyfileobj(response, output)

        os.replace(part_path, pdf_path)

        return pdf_path

    except Exception as error:
        print(
            f"  [ERROR] PDF download failed: {error}"
        )

        return None

    finally:
        if os.path.exists(part_path):
            os.remove(part_path)


def discard_pdf(pdf_path):
    """Delete a cached PDF that could not be read, so it is re-downloaded."""

    if pdf_path and os.path.exists(pdf_path):
        os.remove(pdf_path)


def extract_pdf_text(pdf_path):
    print("  Extracting PDF text...")

    document = pymupdf.open(pdf_path)

    pages = []

    for page in document:
        text = page.get_text()

        if text.strip():
            pages.append(text)

    document.close()

    full_text = "\n\n".join(pages)

    # Remove references section
    reference_patterns = [
        r"\n\s*References\s*\n",
        r"\n\s*REFERENCES\s*\n",
        r"\n\s*Bibliography\s*\n",
        r"\n\s*BIBLIOGRAPHY\s*\n",
    ]

    for pattern in reference_patterns:
        match = re.search(
            pattern,
            full_text
        )

        if match:
            full_text = full_text[:match.start()]
            print("  Removed references section")
            break

    return full_text


def count_tokens(text):
    encoder = tiktoken.get_encoding("cl100k_base")
    tokens = encoder.encode(text)

    return len(tokens)


def truncate_to_tokens(text, max_tokens):
    encoder = tiktoken.get_encoding("cl100k_base")
    tokens = encoder.encode(text)

    if len(tokens) <= max_tokens:
        return text

    return encoder.decode(tokens[:max_tokens])
