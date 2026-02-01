The project's goal is to generate audiobooks from text-based books. To start, we will focus on generating audiobooks from PDFs.

When considering solutions, use context7 to search for best practices and high quality pre-made tools, if they exist, that are easy to use and maintain.

Always use ultrathink

## Current Phase: Step 4 — Audio Generation

## Project Scope

### Step 1: PDF Text Extraction ✅
- Use **PyMuPDF** to extract text from the PDF.
- Extract the table of contents via `doc.get_toc()` to identify chapter boundaries (title + starting page number).
- Map each chapter to its page range.
- **Manual TOC sidecar**: For PDFs without an embedded TOC, create a `.toc.json` file next to the PDF with the same base name (e.g. `book.pdf` → `book.toc.json`). The JSON is a list of `{"title": str, "start_page": int}` objects — `end_page` is computed automatically from the next entry's `start_page` (last chapter runs to end of document). The sidecar is auto-discovered if it exists alongside the PDF, or can be passed explicitly via `--toc <path>`. Priority order: explicit `--toc` flag → auto-discovered `.toc.json` sidecar → embedded PDF TOC → treat entire book as one chapter.
- **Why**: PyMuPDF is the most mature Python PDF library and provides `get_toc()` for structured chapter metadata without guessing. Per-page text extraction maps naturally to chapter segmentation. Many PDFs (especially scanned or self-published books) lack an embedded TOC, so the JSON sidecar provides a simple manual override.

### Step 2: Chapter Segmentation ✅
- Using the TOC page ranges, extract text per chapter.
- Clean the text: strip headers/footers, page numbers, and formatting artifacts that would sound wrong when read aloud.
- **Why**: PDFs store visual layout, not semantic text — repeated headers, footers, page numbers, and hyphenated line breaks get baked into extracted text and would be read aloud verbatim by TTS if not stripped.

#### Step 2 — Remaining Issues (found in output review)

**High priority:** ✅ All resolved.
- ~~**Endnotes/bibliography chapters contain URLs**: Chapters 25-26 are entirely footnotes with URLs (e.g. `https://goo.gl/k3EG5d`) that TTS would spell out character by character. These chapters should be excluded or have URLs stripped.~~
- ~~**Fragmented word-per-line text in notes**: The PDF's narrow-column layout for endnotes produces single-word lines (`Donald\nNorman's\nHuman-centered\ndesign\nconsidered\nharmful`) that TTS would read with unnatural pauses. `rejoin_broken_lines` only handles `-\n` and `—\n`, not general narrow-column reflow.~~
- ~~**Truncated decimal numbers**: Extraction artifacts like `$2. billion` (should be `$2.x billion`) and `114. million` — TTS reads these as "two period billion." Likely caused by PDF text extraction splitting a number across elements.~~

**Medium priority:** ✅ All resolved.
- ~~**Inline `(Figure N)` references**: `strip_figure_captions` removes `FIGURE N.` caption blocks but not inline references like `"twenty (Figure 1)"`. Figures have no audio equivalent — meaningless to a listener.~~
- ~~**ALL CAPS section headers**: Headers like `CHALLENGES`, `HOPE`, `ABOUT ME` — some TTS engines spell out all-caps text letter by letter instead of reading them as words. Converting to title case would be safer.~~
- ~~**Part divider pages bleed into chapters**: Chapter 2 ends with `Part I\nThe Job to be Done\n...` — structural divider pages that fall within a chapter's page range get included in chapter text.~~

**Low priority:**
- **Twitter handles / @-mentions**: e.g. `(@rdkhatch)` — TTS reads awkwardly as "at R D K hatch."
- **Chapter 1 is acknowledgments, chapter 24 is an appendix summary**: These are not narrative content. May want a mechanism to tag/skip non-narrative chapters.
- **Footers not stripped**: `strip_page_boundaries` handles running headers (matching chapter title) but not repeated footer lines (author name, book title on alternating pages).

### Step 3: Text Chunking ✅
- Split each chapter's text into chunks under 4096 characters, respecting sentence boundaries.
- **Why**: OpenAI's TTS API has a 4096-character-per-request limit. Splitting on sentence boundaries avoids cutting sentences in half, which would produce awkward audio with unnatural pauses or clipped words.

### Step 4: Audio Generation
- Use **OpenAI TTS** (`gpt-4o-mini-tts` model) to convert each chunk to MP3.
- Select a voice (e.g. `alloy`, `coral`, `nova`) — audition before committing to a full run.
- **Why**: `gpt-4o-mini-tts` produces natural-sounding speech, outputs MP3 directly, and is simple to call via the Python SDK. Open-source alternatives (Coqui, Bark) require GPU, more setup, and generally lower quality for long-form narration. Cost is ~$0.015/1K chars.

### Step 5: Audio Concatenation
- Combine per-chunk MP3 files into one MP3 per chapter using **ffmpeg** (via **pydub**).
- Output: `chapter-01.mp3`, `chapter-02.mp3`, etc.
- **Why**: Each API call produces a separate MP3 for one chunk. ffmpeg can concatenate MP3s without re-encoding (lossless join). pydub is a Python wrapper that makes this easy to script.

### Key Decisions
- **Language**: Python (best library support for PyMuPDF and OpenAI SDK).
- **TOC fallback**: If the PDF has no embedded TOC, a `.toc.json` sidecar file can be created manually. A heuristic approach (e.g. detect large-font "Chapter X" text) is a potential future enhancement.
- **Rate limiting**: Basic retry/backoff logic for OpenAI API calls.