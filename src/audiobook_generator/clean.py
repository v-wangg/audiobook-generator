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


def strip_footers(text: str) -> str:
    """Remove repeated footer lines (author name, book title, etc.).

    After page numbers are stripped, footers appear as short lines that
    repeat many times throughout the text. Detect lines ≤60 chars that
    appear 3+ times and don't end with sentence punctuation — these are
    almost certainly running footers, not content.
    """
    lines = text.split("\n")
    counts: dict[str, int] = {}
    for line in lines:
        stripped = line.strip()
        if stripped and len(stripped) <= 60:
            counts[stripped] = counts.get(stripped, 0) + 1

    footer_lines = set()
    for line_text, count in counts.items():
        if count >= 3 and not line_text.rstrip().endswith((".", "!", "?", '"', "'")):
            footer_lines.add(line_text)

    if not footer_lines:
        return text

    result = [line for line in lines if line.strip() not in footer_lines]
    return "\n".join(result)


def downcase_allcaps_headers(text: str) -> str:
    """Convert ALL CAPS section headers to title case.

    Some TTS engines spell out all-caps text letter by letter. Lines that are
    entirely uppercase words are likely section headers and should be title-cased.
    Single words under 5 characters are left alone (likely acronyms like JTBD).
    """

    def _title_if_allcaps(match: re.Match) -> str:
        line = match.group(0)
        words = line.split()
        if all(w.isupper() and w.isalpha() for w in words):
            if len(words) >= 2 or (len(words) == 1 and len(words[0]) >= 5):
                return line.title()
        return line

    return re.sub(r"^[A-Z][A-Z \d']+$", _title_if_allcaps, text, flags=re.MULTILINE)


def strip_part_dividers(text: str) -> str:
    """Remove structural part divider pages from chapter text.

    Book part dividers like ``Part II\\nDemand and Competition`` bleed into
    chapter text because they fall within a chapter's page range. Only matches
    ``Part N`` when it appears as a standalone block (preceded by a blank line)
    to avoid stripping inline mentions.
    """
    return re.sub(
        r"\n\nPart\s+[IVX\d]+\n[^\n]+\n",
        "\n\n",
        text,
    )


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


def strip_inline_figure_refs(text: str) -> str:
    """Remove inline ``(Figure N)`` references meaningless to listeners.

    Figures have no audio equivalent. The existing ``strip_figure_captions``
    handles ``FIGURE N.`` caption blocks; this catches inline mentions like
    ``twenty (Figure 1)`` that remain in the text.
    """
    return re.sub(r"\s*\(Figure\s+\d+\)", "", text)


def strip_at_mentions(text: str) -> str:
    """Remove Twitter handles / @-mentions that TTS reads awkwardly.

    Matches ``@username`` with optional surrounding parentheses like
    ``(@rdkhatch)``. Preserves email addresses (``user@domain.com``)
    by requiring whitespace or start-of-string before the ``@``.
    """
    text = re.sub(r"(?<=\s)\(?@\w+\)?", "", text)
    text = re.sub(r"^(\(?@\w+\)?)", "", text)
    text = re.sub(r"  +", " ", text)
    return text


def strip_urls(text: str) -> str:
    """Remove URLs that TTS would spell out character by character.

    Matches http://, https://, and www. URLs. Cleans up double spaces
    left after removal.
    """
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"www\.\S+", "", text)
    text = re.sub(r"  +", " ", text)
    return text


def rejoin_fragmented_lines(text: str) -> str:
    """Rejoin word-per-line fragments from narrow-column PDF layouts.

    Endnotes and footnotes often have narrow columns that produce one
    word per line. Detect runs of 3+ consecutive lines where each line
    is a single short token (≤15 chars, no internal spaces, not ending
    with sentence punctuation) and join them with spaces.
    """
    lines = text.split("\n")
    result: list[str] = []
    i = 0

    while i < len(lines):
        # Check if this starts a fragment run
        run_start = i
        while i < len(lines):
            line = lines[i].strip()
            # A fragment line: non-empty, single token ≤15 chars,
            # no internal spaces, doesn't end with sentence punctuation
            if (
                line
                and len(line) <= 15
                and " " not in line
                and not line.rstrip(",;:").endswith((".", "!", "?"))
            ):
                i += 1
            else:
                break

        run_length = i - run_start
        if run_length >= 3:
            # Join the fragment run with spaces
            joined = " ".join(lines[j].strip() for j in range(run_start, i))
            result.append(joined)
        else:
            # Not a fragment run — emit lines as-is
            for j in range(run_start, i):
                result.append(lines[j])
            # Also emit the line that broke the run
            if i < len(lines):
                result.append(lines[i])
                i += 1

    return "\n".join(result)


def fix_truncated_decimals(text: str) -> str:
    """Fix orphaned decimal points between numbers and magnitude words.

    PDF extraction sometimes splits numbers like `$2.5 billion` into
    `$2. billion`. Remove the orphaned period so TTS reads it naturally.
    """
    return re.sub(
        r"(\d+)\.\s+(billion|million|thousand|percent|hundred)",
        r"\1 \2",
        text,
        flags=re.IGNORECASE,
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
    1.   fix_exclamation_spaces — must run first so all patterns match real spaces
    2.   strip_page_boundaries — remove page numbers and running headers (needs
         intact line structure, must run before rejoin_broken_lines)
    2.1  strip_footers — remove repeated footer lines (benefits from page numbers
         already being gone)
    2.5  downcase_allcaps_headers — headers are line-based, must run before
         line-rejoining transforms
    2.7  strip_part_dividers — structural blocks, needs intact line structure
    3.   strip_figure_captions — remove visual element descriptions (line-based)
    3.5  strip_inline_figure_refs — remove inline (Figure N) references
    3.7  strip_at_mentions — remove @handles before URL stripping
    4.   strip_urls — remove URLs before fragment rejoining so URL lines don't
         break up word-per-line runs
    5.   rejoin_fragmented_lines — rejoin word-per-line narrow-column fragments
    6.   rejoin_broken_lines — fix hyphenated line breaks
    7.   strip_italic_parens — remove ( used as italic encoding
    8.   strip_footnote_markers — remove superscript reference numbers
    9.   fix_truncated_decimals — fix orphaned decimal points before magnitude words
    10.  normalize_whitespace — must run last
    """
    text = fix_exclamation_spaces(text)
    text = strip_page_boundaries(text, chapter_title)
    text = strip_footers(text)
    text = downcase_allcaps_headers(text)
    text = strip_part_dividers(text)
    text = strip_figure_captions(text)
    text = strip_inline_figure_refs(text)
    text = strip_at_mentions(text)
    text = strip_urls(text)
    text = rejoin_fragmented_lines(text)
    text = rejoin_broken_lines(text)
    text = strip_italic_parens(text)
    text = strip_footnote_markers(text)
    text = fix_truncated_decimals(text)
    text = normalize_whitespace(text)
    return text
