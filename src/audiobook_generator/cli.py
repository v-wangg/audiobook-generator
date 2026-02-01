import argparse
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from audiobook_generator.chunk import chunk_text
from audiobook_generator.clean import clean_text
from audiobook_generator.extract import extract_book
from audiobook_generator.concat import concatenate_book
from audiobook_generator.tts import (
    DEFAULT_INSTRUCTIONS,
    DEFAULT_MODEL,
    DEFAULT_VOICE,
    VALID_VOICES,
    estimate_cost,
    generate_audio_for_book,
    get_client,
    synthesize_chunk,
)


def _check_prerequisites(args) -> None:
    """Validate environment prerequisites before doing any work."""
    needs_api_key = args.generate_audio or args.audition
    needs_ffmpeg = args.concatenate

    if needs_api_key and not os.environ.get("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY is not set.")
        print("Set it in your environment or in a .env file.")
        print("  export OPENAI_API_KEY=sk-...")
        sys.exit(1)

    if needs_ffmpeg and not shutil.which("ffmpeg"):
        print("Error: ffmpeg is not installed or not on PATH.")
        print("ffmpeg is required for audio concatenation.")
        print("Install it:")
        print("  macOS:  brew install ffmpeg")
        print("  Ubuntu: sudo apt install ffmpeg")
        print("  Windows: https://ffmpeg.org/download.html")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Extract chapters from a PDF book.")
    parser.add_argument("pdf_path", nargs="?", default=None, help="Path to the PDF file")
    parser.add_argument("--toc", dest="toc_path", default=None,
                        help="Path to a manual TOC JSON file (auto-discovered if not provided)")
    parser.add_argument("--chunk-only", action="store_true",
                        help="Chunk cleaned text into TTS-sized pieces and write chunk files")
    parser.add_argument("--generate-audio", action="store_true",
                        help="Generate audio for all chunks after extraction and chunking")
    parser.add_argument("--voice", choices=VALID_VOICES, default=DEFAULT_VOICE,
                        help=f"TTS voice to use (default: {DEFAULT_VOICE})")
    parser.add_argument("--audition", metavar="CHUNK_FILE",
                        help="Generate audio for a single chunk file to test a voice")
    parser.add_argument("--instructions", default=None,
                        help="Voice direction string for gpt-4o-mini-tts "
                        "(default narrator instructions used for --generate-audio; "
                        "no default for --audition)")
    parser.add_argument("--concatenate", action="store_true",
                        help="Concatenate per-chunk MP3s into per-chapter MP3s")
    parser.add_argument("--all", action="store_true",
                        help="Run full pipeline: chunk, generate audio, and concatenate")
    parser.add_argument("--no-resume", action="store_true",
                        help="Regenerate all chunks even if MP3 already exists")
    args = parser.parse_args()

    # --all implies --generate-audio and --concatenate
    if args.all:
        args.generate_audio = True
        args.concatenate = True

    _check_prerequisites(args)

    # --- Audition mode: generate one chunk and exit ---
    if args.audition:
        chunk_path = Path(args.audition)
        if not chunk_path.exists():
            print(f"File not found: {chunk_path}")
            sys.exit(1)
        text = chunk_path.read_text().strip()
        if not text:
            print("Chunk file is empty.")
            sys.exit(1)
        audition_dir = chunk_path.parent / "audition"
        audition_dir.mkdir(parents=True, exist_ok=True)
        mp3_path = audition_dir / chunk_path.with_suffix(".mp3").name
        print(f"Voice: {args.voice}")
        print(f"Generating audio for {chunk_path.name} ({len(text):,} chars)...")
        client = get_client()
        synthesize_chunk(client, text, mp3_path, voice=args.voice, instructions=args.instructions)
        print(f"Audio written to {mp3_path}")
        return

    # --- Normal mode: require PDF path ---
    if not args.pdf_path:
        parser.error("pdf_path is required (unless using --audition)")

    pdf_path = args.pdf_path
    if not Path(pdf_path).exists():
        print(f"File not found: {pdf_path}")
        sys.exit(1)

    if args.toc_path and not Path(args.toc_path).exists():
        print(f"TOC file not found: {args.toc_path}")
        sys.exit(1)

    book = extract_book(pdf_path, toc_path=args.toc_path)

    # Create output directory
    output_dir = Path("outputs") / book["title"]
    output_dir.mkdir(parents=True, exist_ok=True)

    # Filter out chapters marked as skip in the TOC sidecar
    skipped = [ch for ch in book["chapters"] if ch.get("skip")]
    book["chapters"] = [ch for ch in book["chapters"] if not ch.get("skip")]

    print(f"Book: {book['title']}")
    print(f"Chapters: {len(book['chapters'])}")
    if skipped:
        for ch in skipped:
            print(f"  Skipping: {ch['title']} (marked skip in TOC)")
    print()

    # Write raw extracted text
    raw_dir = output_dir / "raw-text"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for i, chapter in enumerate(book["chapters"], 1):
        (raw_dir / f"chapter-{i:02d}.txt").write_text(chapter["text"])

    # Clean text
    for chapter in book["chapters"]:
        chapter["text"] = clean_text(chapter["text"], chapter_title=chapter["title"])

    # Write cleaned text
    cleaned_dir = output_dir / "cleaned-text"
    cleaned_dir.mkdir(parents=True, exist_ok=True)
    for i, chapter in enumerate(book["chapters"], 1):
        (cleaned_dir / f"chapter-{i:02d}.txt").write_text(chapter["text"])

    if args.chunk_only or args.generate_audio or args.concatenate:
        max_chunk_size = 0
        total_chunks = 0
        total_chars = 0

        chunks_dir = output_dir / "chunked-text"
        chunks_dir.mkdir(parents=True, exist_ok=True)

        for i, chapter in enumerate(book["chapters"], 1):
            chunks = chunk_text(chapter["text"])
            total_chunks += len(chunks)

            for j, chunk in enumerate(chunks, 1):
                filename = f"chapter-{i:02d}-chunk-{j:03d}.txt"
                (chunks_dir / filename).write_text(chunk)
                max_chunk_size = max(max_chunk_size, len(chunk))
                total_chars += len(chunk)

            print(f"  {i:2d}. {chapter['title']}")
            print(f"      Pages {chapter['start_page']}–{chapter['end_page']}, "
                  f"{len(chapter['text']):,} chars → {len(chunks)} chunks")

        print(f"\n{total_chunks} total chunks, max size {max_chunk_size:,} chars")

        if args.generate_audio:
            cost_aud = estimate_cost(total_chars)
            print(f"\nEstimated cost: A${cost_aud:.2f} ({total_chars:,} chars)")
            confirm = input("Proceed with audio generation? [y/N] ").strip().lower()
            if confirm != "y":
                print("Aborted.")
                return

            print(f"\nGenerating audio with voice '{args.voice}'...\n")
            audio_dir = output_dir / "audio-chunked"
            audio_dir.mkdir(parents=True, exist_ok=True)
            instructions = args.instructions if args.instructions is not None else DEFAULT_INSTRUCTIONS
            stats = generate_audio_for_book(
                chunks_dir=chunks_dir,
                audio_dir=audio_dir,
                voice=args.voice,
                instructions=instructions,
                skip_existing=not args.no_resume,
            )

            print(f"\nDone. Generated: {stats['generated']}, "
                  f"skipped: {stats['skipped']}, failed: {stats['failed']}")
            if stats["errors"]:
                print("Errors:")
                for name, err in stats["errors"]:
                    print(f"  {name}: {err}")

        if args.concatenate:
            print("\nConcatenating chunks into chapter MP3s...\n")
            chapters_dir = output_dir / "audio-chapters"
            audio_chunked_dir = output_dir / "audio-chunked"
            chapter_titles = {
                f"{i:02d}": ch["title"]
                for i, ch in enumerate(book["chapters"], 1)
            }
            concat_stats = concatenate_book(
                audio_dir=audio_chunked_dir,
                output_dir=chapters_dir,
                skip_existing=not args.no_resume,
                chapter_titles=chapter_titles,
            )
            print(f"\nConcatenation done. Concatenated: {concat_stats['concatenated']}, "
                  f"skipped: {concat_stats['skipped']}, failed: {concat_stats['failed']}")
            if concat_stats["errors"]:
                print("Errors:")
                for name, err in concat_stats["errors"]:
                    print(f"  {name}: {err}")
    else:
        for i, chapter in enumerate(book["chapters"], 1):
            print(f"  {i:2d}. {chapter['title']}")
            print(f"      Pages {chapter['start_page']}–{chapter['end_page']}, "
                  f"{len(chapter['text']):,} chars")

    print(f"\nOutput written to {output_dir}/")


if __name__ == "__main__":
    main()
