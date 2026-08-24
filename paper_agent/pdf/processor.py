import os
import re
import urllib.request

import fitz
import tiktoken

from paper_agent.config import PDF_DIR


def download_pdf(arxiv_id):
    os.makedirs(PDF_DIR, exist_ok=True)

    pdf_path = os.path.join(
        PDF_DIR,
        f"{arxiv_id}.pdf"
    )

    if os.path.exists(pdf_path):
        return pdf_path

    url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

    print("  Downloading PDF...")

    try:
        urllib.request.urlretrieve(
            url,
            pdf_path
        )

        return pdf_path

    except Exception as error:
        print(
            f"  [ERROR] PDF download failed: {error}"
        )

        if os.path.exists(pdf_path):
            os.remove(pdf_path)

        return None


def extract_pdf_text(pdf_path):
    print("  Extracting PDF text...")

    document = fitz.open(pdf_path)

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