# Audiobook Generator

Generate audiobooks from PDF files using OpenAI's TTS API.

## Setup

```sh
git clone <repo-url>
cd audiobook-generator
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Configuration

Copy the example env file and add your OpenAI API key:

```sh
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

Install ffmpeg (required for audio concatenation):

```sh
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg
```

## Usage

### Quick Start

Run the full pipeline with a single command:

```sh
audiobook-generator book.pdf --all
```

This extracts text, cleans it, chunks it, generates audio via OpenAI TTS, and concatenates the chunks into per-chapter MP3s. You'll see a cost estimate and confirmation prompt before any API calls are made.

### Pipeline Steps

The pipeline runs in order: **extract → clean → chunk → generate audio → concatenate**. By default (no flags), only extraction and cleaning run. Use flags to control how far the pipeline goes:

| Flag | Steps performed |
|------|----------------|
| *(none)* | Extract + clean |
| `--chunk-only` | Extract + clean + chunk |
| `--generate-audio` | Extract + clean + chunk + generate audio |
| `--concatenate` | Extract + clean + chunk + concatenate (audio must already exist) |
| `--all` | All steps (equivalent to `--generate-audio --concatenate`) |

```sh
# Extract and clean only
audiobook-generator book.pdf

# Chunk text without generating audio
audiobook-generator book.pdf --chunk-only

# Generate audio but skip concatenation
audiobook-generator book.pdf --generate-audio

# Concatenate previously generated audio
audiobook-generator book.pdf --concatenate

# Full pipeline
audiobook-generator book.pdf --all
```

### Voice & Instructions

The default voice is `coral` using the `gpt-4o-mini-tts` model. Available voices:

`alloy`, `ash`, `ballad`, `coral`, `echo`, `fable`, `nova`, `onyx`, `sage`, `shimmer`

Override the voice with `--voice`:

```sh
audiobook-generator book.pdf --all --voice nova
```

When generating audio (`--generate-audio` or `--all`), default narrator instructions are applied automatically ("warm, conversational, steady pace"). Override them with `--instructions`:

```sh
audiobook-generator book.pdf --all --instructions "Read in a dramatic, theatrical style."
```

### Audition Mode

Test a voice on a single chunk before committing to a full book:

```sh
audiobook-generator --audition outputs/BookTitle/chunked-text/chapter-01-chunk-001.txt --voice sage
```

Audition outputs are written to an `audition/` subdirectory next to the chunk file. No narrator instructions are applied by default in audition mode (for clean voice comparison), but you can pass `--instructions` to test specific direction.

### Manual Table of Contents

If your PDF lacks an embedded TOC, create a `.toc.json` sidecar file:

```json
[
  {"title": "Chapter 1", "start_page": 1},
  {"title": "Chapter 2", "start_page": 25},
  {"title": "Appendix", "start_page": 200, "skip": true}
]
```

Place it next to the PDF (`book.pdf` → `book.toc.json`) for auto-discovery, or pass it explicitly with `--toc`:

```sh
audiobook-generator book.pdf --toc book.toc.json --all
```

TOC resolution priority: explicit `--toc` flag → auto-discovered `.toc.json` sidecar → embedded PDF TOC → entire book treated as one chapter.

Set `"skip": true` on any entry to exclude it from output (useful for appendices, acknowledgments, notes).

### Resumption

By default, existing MP3 files are skipped during both audio generation and concatenation. This means you can interrupt a run and resume later without re-generating completed files.

To force regeneration of all files:

```sh
audiobook-generator book.pdf --all --no-resume
```

### Output Structure

Files are written to `outputs/<BookTitle>/`:

```
outputs/BookTitle/
├── raw-text/           # Extracted text per chapter
├── cleaned-text/       # Cleaned text per chapter
├── chunked-text/       # Text chunks sized for TTS (≤4096 chars)
│   └── audition/       # Audition MP3s (if --audition was used)
├── audio-chunked/      # Per-chunk MP3 files
└── audio-chapters/     # Concatenated per-chapter MP3 files
```

### Cost

Audio generation costs approximately **$0.015 per 1,000 characters** (USD, via OpenAI TTS). The CLI shows a cost estimate and asks for confirmation before making any API calls.
