import re
from pathlib import Path

from pydub import AudioSegment

CHUNK_PATTERN = re.compile(r"^chapter-(\d+)-chunk-\d+\.mp3$")


def _group_chunks_by_chapter(audio_dir: Path) -> dict[str, list[Path]]:
    """Group chunk MP3 files by chapter number.

    Returns a dict mapping zero-padded chapter number strings (e.g. "01")
    to sorted lists of chunk file paths.
    """
    groups: dict[str, list[Path]] = {}
    for path in sorted(audio_dir.glob("chapter-*-chunk-*.mp3")):
        match = CHUNK_PATTERN.match(path.name)
        if not match:
            continue
        chapter_num = match.group(1)
        groups.setdefault(chapter_num, []).append(path)
    return groups


def concatenate_chapter(chunk_paths: list[Path], output_path: Path) -> Path:
    """Concatenate chunk MP3 files into a single chapter MP3.

    Args:
        chunk_paths: Ordered list of chunk MP3 file paths.
        output_path: Destination path for the concatenated MP3.

    Returns:
        The output_path.

    Raises:
        ValueError: If chunk_paths is empty.
        FileNotFoundError: If any chunk file does not exist.
    """
    if not chunk_paths:
        raise ValueError("No chunk paths provided")

    for p in chunk_paths:
        if not p.exists():
            raise FileNotFoundError(f"Chunk file not found: {p}")

    combined = AudioSegment.from_mp3(chunk_paths[0])
    for p in chunk_paths[1:]:
        combined += AudioSegment.from_mp3(p)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.export(str(output_path), format="mp3")
    return output_path


def concatenate_book(
    audio_dir: Path,
    output_dir: Path,
    skip_existing: bool = True,
) -> dict:
    """Concatenate all per-chunk MP3s into per-chapter MP3s.

    Args:
        audio_dir: Directory containing chunk MP3s (audio-chunked/).
        output_dir: Directory for chapter MP3s (audio-chapters/).
        skip_existing: Skip chapters whose output MP3 already exists and is non-empty.

    Returns:
        Stats dict with keys: total_chapters, concatenated, skipped, failed, errors.
    """
    groups = _group_chunks_by_chapter(audio_dir)

    if not groups:
        print("No chunk MP3 files found.")
        return {
            "total_chapters": 0,
            "concatenated": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    output_dir.mkdir(parents=True, exist_ok=True)

    stats = {
        "total_chapters": len(groups),
        "concatenated": 0,
        "skipped": 0,
        "failed": 0,
        "errors": [],
    }

    for idx, (chapter_num, chunks) in enumerate(sorted(groups.items()), 1):
        out_name = f"chapter-{chapter_num}.mp3"
        out_path = output_dir / out_name

        if skip_existing and out_path.exists() and out_path.stat().st_size > 0:
            print(f"[{idx}/{stats['total_chapters']}] {out_name} (skipped, already exists)")
            stats["skipped"] += 1
            continue

        print(f"[{idx}/{stats['total_chapters']}] {out_name} ({len(chunks)} chunks)")

        try:
            concatenate_chapter(chunks, out_path)
            stats["concatenated"] += 1
        except Exception as exc:
            stats["failed"] += 1
            stats["errors"].append((out_name, str(exc)))
            print(f"  ERROR: {exc}")

    return stats
