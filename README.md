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

Run the full pipeline (extract, clean, chunk, generate audio, concatenate):

```sh
audiobook-generator book.pdf --all --voice nova
```

Or run individual steps:

```sh
# Extract and clean only (no audio)
audiobook-generator book.pdf

# Extract, clean, chunk, and generate audio (no concatenation)
audiobook-generator book.pdf --generate-audio

# Chunk and concatenate existing audio
audiobook-generator book.pdf --concatenate

# Audition a voice on a single chunk
audiobook-generator --audition outputs/BookTitle/chunked-text/chapter-01-chunk-001.txt --voice coral
```

### Manual Table of Contents

If your PDF lacks an embedded TOC, create a `.toc.json` sidecar file:

```json
[
  {"title": "Chapter 1", "start_page": 1},
  {"title": "Chapter 2", "start_page": 25},
  {"title": "Appendix", "start_page": 200, "skip": true}
]
```

Place it next to the PDF (`book.pdf` -> `book.toc.json`) or pass it explicitly:

```sh
audiobook-generator book.pdf --toc book.toc.json --all
```

## Output

Files are written to `outputs/<BookTitle>/`:

- `raw-text/` - extracted text per chapter
- `cleaned-text/` - cleaned text per chapter
- `chunked-text/` - text chunks sized for TTS
- `audio-chunked/` - per-chunk MP3 files
- `audio-chapters/` - concatenated per-chapter MP3 files
