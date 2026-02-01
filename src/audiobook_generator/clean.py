"""Clean extracted PDF text for TTS narration.

Strips encoding artifacts, headers/footers, page numbers, figure captions,
and footnote markers that would sound wrong when read aloud.
"""

from __future__ import annotations

import re


def fix_exclamation_spaces(text: str) -> str:
    """Replace `!` used as space encoding with actual spaces.

    Some PDFs encode spaces as `!`. Detect this via density: normal English
    text rarely exceeds 0.5% exclamation marks. If `!` density is above 1%,
    they are almost certainly encoded spaces.

    Handles both `word!word` and `word! word` variants. Preserves newlines
    so that line-based transforms downstream still work.
    """
    if not text:
        return text

    density = text.count("!") / len(text)
    if density < 0.01:
        return text

    # Replace ! followed by optional space (but NOT newline) with a single space.
    # Preserving newlines is critical for downstream line-based transforms.
    text = re.sub(r"! ?", " ", text)
    # Clean up double spaces and trailing whitespace per line.
    # Trailing spaces are an artifact of ! at end-of-line becoming a space.
    # They must be stripped here so downstream line-based transforms
    # (page numbers, headers) can match clean line patterns.
    text = re.sub(r"  +", " ", text)
    text = re.sub(r" +$", "", text, flags=re.MULTILINE)
    return text


def rejoin_broken_lines(text: str) -> str:
    """Rejoin lines broken at hyphens or dashes.

    PDFs break long lines at hyphens, producing `father-\\nin-law` or
    `feature-\\nminimal`. Remove the newline to restore the intended text.
    """
    text = re.sub(r"-\n", "-", text)
    text = re.sub(r"—\n", "—", text)
    return text


def strip_italic_parens(text: str) -> str:
    """Remove `(` used to encode italic spans in some PDFs.

    Some PDFs insert a `(` before each word in an italic run, producing
    `creative(destruction` or `The( End( of( Twitter`. We detect this by
    looking for `(` preceded by a word character (legitimate opening parens
    are preceded by whitespace or start-of-line).
    """
    # Match ( preceded by a word character or punctuation (not by whitespace
    # or start-of-line, which would indicate a legitimate opening paren).
    return re.sub(r"(?<=\S)\( ?", " ", text)


def _header_form(chapter_title: str) -> str:
    """Derive the running-header form of a chapter title.

    TOC titles often have a numbering prefix like "1. " or "12. " that
    doesn't appear in the running header. Strip it.
    """
    return re.sub(r"^\d+\.\s+", "", chapter_title)


def strip_page_boundaries(text: str, chapter_title: str | None = None) -> str:
    """Remove page-number blocks and running headers.

    Page numbers appear as a bare number on its own line surrounded by blank
    lines. Running headers repeat the chapter title at the top of each page.
    """
    # Remove page-number blocks: \n\n123\n\n or \n\n123 at end of text
    text = re.sub(r"\n\n\d{1,4}\n\n", "\n\n", text)
    text = re.sub(r"\n\n\d{1,4}$", "", text)

    if chapter_title:
        header = _header_form(chapter_title)
        if header:
            # Escape for regex and remove header lines
            escaped = re.escape(header)
            text = re.sub(rf"^{escaped}$", "", text, flags=re.MULTILINE | re.IGNORECASE)

    return text


def strip_figure_captions(text: str) -> str:
    """Remove FIGURE captions including multi-line continuations.

    Captions describe visual elements with no audio equivalent. They start
    with `FIGURE N.` and may continue on subsequent ALL CAPS lines.
    """
    return re.sub(
        r"^FIGURE\s+\d+\..*(?:\n[A-Z][A-Z \d,.;:'()&/\-]*$)*",
        "",
        text,
        flags=re.MULTILINE,
    )


def strip_footnote_markers(text: str) -> str:
    """Remove superscript-style footnote reference numbers.

    Matches 1-2 digit numbers that appear immediately after punctuation,
    e.g. `destruction.1 When` → `destruction. When`.
    """
    return re.sub(r"(?<=[.,;:!?])\d{1,2}(?=\s)", "", text)


def normalize_whitespace(text: str) -> str:
    """Collapse excessive whitespace.

    - 3+ consecutive newlines → 2 newlines (one blank line)
    - Trailing whitespace on each line removed
    - Leading/trailing whitespace on the whole text removed
    """
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_text(text: str, chapter_title: str | None = None) -> str:
    """Run the full cleaning pipeline on extracted chapter text.

    Order matters:
    1. fix_exclamation_spaces — must run first so all patterns match real spaces
    2. strip_page_boundaries — remove page numbers and running headers (needs
       intact line structure, must run before rejoin_broken_lines)
    3. strip_figure_captions — remove visual element descriptions (line-based)
    4. rejoin_broken_lines — fix hyphenated line breaks
    5. strip_italic_parens — remove ( used as italic encoding
    6. strip_footnote_markers — remove superscript reference numbers
    7. normalize_whitespace — must run last
    """
    text = fix_exclamation_spaces(text)
    text = strip_page_boundaries(text, chapter_title)
    text = strip_figure_captions(text)
    text = rejoin_broken_lines(text)
    text = strip_italic_parens(text)
    text = strip_footnote_markers(text)
    text = normalize_whitespace(text)
    return text
