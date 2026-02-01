from __future__ import annotations

import json
from pathlib import Path

import fitz


def load_manual_toc(toc_path: str | Path, page_count: int) -> list[dict]:
    """Load a manual TOC from a JSON sidecar file.

    The JSON should be a list of {"title": str, "start_page": int} objects.
    end_page is computed automatically from the next chapter's start_page.
    """
    toc_path = Path(toc_path)
    with open(toc_path) as f:
        entries = json.load(f)

    chapters = []
    for i, entry in enumerate(entries):
        if i + 1 < len(entries):
            end_page = entries[i + 1]["start_page"] - 1
        else:
            end_page = page_count
        chapter = {
            "title": entry["title"],
            "start_page": entry["start_page"],
            "end_page": end_page,
        }
        if entry.get("skip"):
            chapter["skip"] = True
        chapters.append(chapter)

    return chapters


def extract_toc(doc: fitz.Document) -> list[dict]:
    """Extract top-level chapter boundaries from the PDF table of contents."""
    raw_toc = doc.get_toc()
    top_level = [entry for entry in raw_toc if entry[0] == 1]

    chapters = []
    for i, (level, title, start_page) in enumerate(top_level):
        if i + 1 < len(top_level):
            end_page = top_level[i + 1][2] - 1
        else:
            end_page = doc.page_count
        chapters.append({
            "title": title,
            "start_page": start_page,
            "end_page": end_page,
        })

    return chapters


def extract_pages_text(doc: fitz.Document, start_page: int, end_page: int) -> str:
    """Extract text from a range of pages (1-based, inclusive)."""
    texts = []
    for page_num in range(start_page - 1, end_page):  # convert to 0-based
        page = doc[page_num]
        texts.append(page.get_text(sort=True))
    return "\n".join(texts)


def _discover_toc_json(pdf_path: str | Path) -> Path | None:
    """Look for a .toc.json sidecar file next to the PDF."""
    pdf = Path(pdf_path)
    toc_path = pdf.with_suffix(".toc.json")
    if toc_path.exists():
        return toc_path
    return None


def extract_book(pdf_path: str, toc_path: str | Path | None = None) -> dict:
    """Extract structured chapter text from a PDF.

    Args:
        pdf_path: Path to the PDF file.
        toc_path: Optional path to a manual TOC JSON file. If not provided,
            auto-discovers a .toc.json sidecar file next to the PDF.

    Returns dict with 'title' and 'chapters' list, where each chapter has
    'title', 'start_page', 'end_page', and 'text'.
    """
    doc = fitz.open(pdf_path)
    title = doc.metadata.get("title", "") or pdf_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]

    # Try manual TOC first (explicit or auto-discovered)
    if toc_path is None:
        toc_path = _discover_toc_json(pdf_path)

    if toc_path is not None:
        chapters = load_manual_toc(toc_path, doc.page_count)
    else:
        chapters = extract_toc(doc)

    if not chapters:
        # No TOC — treat entire book as one chapter
        chapters = [{
            "title": "Full Book",
            "start_page": 1,
            "end_page": doc.page_count,
        }]

    for chapter in chapters:
        chapter["text"] = extract_pages_text(doc, chapter["start_page"], chapter["end_page"])

    doc.close()
    return {"title": title, "chapters": chapters}
