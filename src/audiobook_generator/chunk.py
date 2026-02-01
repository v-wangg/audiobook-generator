"""Split cleaned chapter text into chunks for TTS API requests.

Each chunk stays within the OpenAI TTS character limit (4096 chars by default),
splitting at sentence boundaries when possible, with paragraph boundaries
preferred over mid-paragraph splits.

Assumes input text comes from ``clean_text()``:
- Whitespace normalized (``normalize_whitespace()``)
- Paragraph breaks are ``\\n\\n``
- Standard sentence-ending punctuation (``.``, ``!``, ``?``, and quoted variants)
- No TTS-hostile artifacts (URLs, page numbers, figure captions, etc.)
- Text may be empty; empty input returns an empty list
"""

from __future__ import annotations

import re

# Sentence-ending pattern: match punctuation (. ! ?) optionally followed by
# a closing quote/paren, then whitespace. We capture the punctuation+quote
# as group 1 and split manually rather than using a variable-length lookbehind.
_SENTENCE_END = re.compile(
    r'([.!?]["\u2019\u201d\')\]]?)\s+'
)


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences using regex.

    False splits on abbreviations (e.g. "Mr. Smith") are acceptable —
    they just produce a slightly earlier chunk boundary with identical audio.
    """
    # re.split with a capturing group interleaves content and captured
    # punctuation: ["Hello", ".", " World", "!", ""]
    # Even indices = content, odd indices = trailing punctuation.
    raw = _SENTENCE_END.split(text)
    sentences: list[str] = []
    for i in range(0, len(raw), 2):
        part = raw[i]
        # Attach the captured trailing punctuation from the next element
        if i + 1 < len(raw):
            part += raw[i + 1]
        if part.strip():
            sentences.append(part.strip())
    return sentences


def _hard_wrap(sentence: str, max_chars: int) -> list[str]:
    """Split a single sentence that exceeds max_chars at the last space before the limit."""
    chunks: list[str] = []
    remaining = sentence
    while len(remaining) > max_chars:
        # Find last space within limit
        split_at = remaining.rfind(" ", 0, max_chars)
        if split_at == -1:
            # No space at all — force split at max_chars
            split_at = max_chars
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining.strip():
        chunks.append(remaining.strip())
    return chunks


def chunk_text(text: str, max_chars: int = 4096) -> list[str]:
    """Split cleaned chapter text into chunks of at most *max_chars* characters.

    Splitting strategy (in order of preference):
    1. Paragraph boundary (``\\n\\n``) between sentences
    2. Sentence boundary (after ``.``, ``!``, ``?``)
    3. Last space before the limit (hard wrap fallback for oversized sentences)

    Returns a list of non-empty stripped strings. Concatenating them with a
    single space reproduces the original text content (modulo whitespace).
    """
    if not text or not text.strip():
        return []

    text = text.strip()

    # If the whole text fits, return it as a single chunk
    if len(text) <= max_chars:
        return [text]

    # Split into paragraphs, then sentences within each paragraph.
    # We track paragraph boundaries so we can prefer them as split points.
    paragraphs = text.split("\n\n")
    # Build a flat list of (sentence, is_paragraph_start) tuples
    units: list[tuple[str, bool]] = []
    for para in paragraphs:
        sentences = _split_sentences(para)
        for i, sent in enumerate(sentences):
            units.append((sent, i == 0 and len(units) > 0))

    chunks: list[str] = []
    current_parts: list[str] = []
    current_len = 0

    for sent, is_para_start in units:
        # Determine the separator that would precede this sentence in the chunk
        if not current_parts:
            sep = ""
        elif is_para_start:
            sep = "\n\n"
        else:
            sep = " "

        added_len = len(sep) + len(sent)

        if current_len + added_len <= max_chars:
            if sep:
                current_parts.append(sep)
            current_parts.append(sent)
            current_len += added_len
        else:
            # Finalize current chunk if non-empty
            if current_parts:
                chunks.append("".join(current_parts).strip())
                current_parts = []
                current_len = 0

            # Handle sentences longer than max_chars
            if len(sent) > max_chars:
                for piece in _hard_wrap(sent, max_chars):
                    chunks.append(piece)
            else:
                current_parts = [sent]
                current_len = len(sent)

    # Finalize last chunk
    if current_parts:
        chunk = "".join(current_parts).strip()
        if chunk:
            chunks.append(chunk)

    return [c for c in chunks if c]
