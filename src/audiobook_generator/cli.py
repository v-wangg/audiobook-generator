import argparse
import sys
from pathlib import Path

from audiobook_generator.chunk import chunk_text
from audiobook_generator.clean import clean_text
from audiobook_generator.extract import extract_book


def main():
    parser = argparse.ArgumentParser(description="Extract chapters from a PDF book.")
    parser.add_argument("pdf_path", help="Path to the PDF file")
    parser.add_argument("--toc", dest="toc_path", default=None,
                        help="Path to a manual TOC JSON file (auto-discovered if not provided)")
    parser.add_argument("--chunk-only", action="store_true",
                        help="Chunk cleaned text into TTS-sized pieces and write chunk files")
    args = parser.parse_args()

    pdf_path = args.pdf_path
    if not Path(pdf_path).exists():
        print(f"File not found: {pdf_path}")
        sys.exit(1)

    if args.toc_path and not Path(args.toc_path).exists():
        print(f"TOC file not found: {args.toc_path}")
        sys.exit(1)

    book = extract_book(pdf_path, toc_path=args.toc_path)

    # Create output directory
    output_dir = Path("output") / book["title"]
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Book: {book['title']}")
    print(f"Chapters: {len(book['chapters'])}")
    print()

    for chapter in book["chapters"]:
        chapter["text"] = clean_text(chapter["text"], chapter_title=chapter["title"])

    if args.chunk_only:
        max_chunk_size = 0
        total_chunks = 0

        for i, chapter in enumerate(book["chapters"], 1):
            chunks = chunk_text(chapter["text"])
            total_chunks += len(chunks)

            for j, chunk in enumerate(chunks, 1):
                filename = f"chapter-{i:02d}-chunk-{j:03d}.txt"
                (output_dir / filename).write_text(chunk)
                max_chunk_size = max(max_chunk_size, len(chunk))

            print(f"  {i:2d}. {chapter['title']}")
            print(f"      Pages {chapter['start_page']}–{chapter['end_page']}, "
                  f"{len(chapter['text']):,} chars → {len(chunks)} chunks")

        print(f"\n{total_chunks} total chunks, max size {max_chunk_size:,} chars")
    else:
        for i, chapter in enumerate(book["chapters"], 1):
            filename = f"chapter-{i:02d}.txt"
            filepath = output_dir / filename
            filepath.write_text(chapter["text"])

            print(f"  {i:2d}. {chapter['title']}")
            print(f"      Pages {chapter['start_page']}–{chapter['end_page']}, "
                  f"{len(chapter['text']):,} chars → {filename}")

    print(f"\nOutput written to {output_dir}/")


if __name__ == "__main__":
    main()
