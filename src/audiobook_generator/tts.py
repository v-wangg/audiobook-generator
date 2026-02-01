"""Convert text chunks to MP3 audio using OpenAI's TTS API."""

from __future__ import annotations

from pathlib import Path

from openai import OpenAI
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn, MofNCompleteColumn

VALID_VOICES = ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"]
DEFAULT_VOICE = "coral"
DEFAULT_MODEL = "gpt-4o-mini-tts"
DEFAULT_INSTRUCTIONS = (
    "Read this as an audiobook narrator. Use a warm, conversational, steady pace. "
    "Speak clearly and naturally, as if explaining ideas to a curious friend. "
    "Pause briefly at paragraph breaks. Do not sound overly enthusiastic or dramatic."
)
COST_PER_1K_CHARS_USD = 0.015
USD_TO_AUD = 1.60


def get_client() -> OpenAI:
    """Create an OpenAI client with retry and timeout settings."""
    return OpenAI(max_retries=3, timeout=120.0)


def estimate_cost(total_chars: int) -> float:
    """Return estimated cost in AUD for the given character count."""
    return (total_chars / 1000) * COST_PER_1K_CHARS_USD * USD_TO_AUD


def synthesize_chunk(
    client: OpenAI,
    text: str,
    output_path: Path,
    voice: str = DEFAULT_VOICE,
    model: str = DEFAULT_MODEL,
    instructions: str | None = None,
) -> Path:
    """Convert a text chunk to an MP3 file via the OpenAI TTS API.

    Streams the response directly to disk to avoid buffering in memory.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    kwargs: dict = dict(model=model, voice=voice, input=text, response_format="mp3")
    if instructions:
        kwargs["instructions"] = instructions

    with client.audio.speech.with_streaming_response.create(**kwargs) as response:
        response.stream_to_file(output_path)

    return output_path


def generate_audio_for_book(
    chunks_dir: Path,
    audio_dir: Path,
    voice: str = DEFAULT_VOICE,
    model: str = DEFAULT_MODEL,
    instructions: str | None = None,
    skip_existing: bool = True,
) -> dict:
    """Generate MP3 files for all chunk .txt files in *chunks_dir*.

    Returns a stats dict with keys: total, skipped, generated, failed,
    total_chars, estimated_cost_aud, errors.
    """
    chunks_dir = Path(chunks_dir)
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)

    chunk_files = sorted(chunks_dir.glob("chapter-*-chunk-*.txt"))
    if not chunk_files:
        raise FileNotFoundError(f"No chunk files found in {chunks_dir}")

    client = get_client()
    stats: dict = dict(
        total=len(chunk_files), skipped=0, generated=0, failed=0,
        total_chars=0, estimated_cost_aud=0.0, errors=[],
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
    ) as progress:
        task = progress.add_task("Generating audio", total=len(chunk_files))

        for chunk_path in chunk_files:
            mp3_name = chunk_path.stem + ".mp3"
            mp3_path = audio_dir / mp3_name
            progress.update(task, description=f"[cyan]{mp3_name}")

            # Resume support: skip existing non-empty MP3s
            if skip_existing and mp3_path.exists() and mp3_path.stat().st_size > 0:
                stats["skipped"] += 1
                progress.advance(task)
                continue

            text = chunk_path.read_text().strip()
            if not text:
                stats["skipped"] += 1
                progress.advance(task)
                continue

            stats["total_chars"] += len(text)

            try:
                synthesize_chunk(client, text, mp3_path, voice=voice, model=model, instructions=instructions)
                stats["generated"] += 1
            except Exception as exc:
                stats["failed"] += 1
                stats["errors"].append((chunk_path.name, str(exc)))

            progress.advance(task)

    stats["estimated_cost_aud"] = estimate_cost(stats["total_chars"])
    return stats
