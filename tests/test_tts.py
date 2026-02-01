"""Tests for audiobook_generator.tts — all OpenAI calls are mocked."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from audiobook_generator.tts import (
    COST_PER_1K_CHARS_USD,
    USD_TO_AUD,
    estimate_cost,
    generate_audio_for_book,
    synthesize_chunk,
)


# ---------------------------------------------------------------------------
# estimate_cost
# ---------------------------------------------------------------------------

class TestEstimateCost:
    def test_zero_chars(self):
        assert estimate_cost(0) == 0.0

    def test_1k_chars(self):
        expected = COST_PER_1K_CHARS_USD * USD_TO_AUD
        assert estimate_cost(1000) == pytest.approx(expected)

    def test_realistic_book(self):
        # ~500K chars is a typical book
        cost = estimate_cost(500_000)
        assert cost == pytest.approx(500 * COST_PER_1K_CHARS_USD * USD_TO_AUD)

    def test_returns_float(self):
        assert isinstance(estimate_cost(12345), float)


# ---------------------------------------------------------------------------
# synthesize_chunk
# ---------------------------------------------------------------------------

class TestSynthesizeChunk:
    def _make_mock_client(self):
        client = MagicMock()
        streaming_resp = MagicMock()
        streaming_resp.__enter__ = MagicMock(return_value=streaming_resp)
        streaming_resp.__exit__ = MagicMock(return_value=False)
        client.audio.speech.with_streaming_response.create.return_value = streaming_resp
        return client

    def test_calls_api_with_correct_params(self, tmp_path):
        client = self._make_mock_client()
        out = tmp_path / "test.mp3"

        synthesize_chunk(client, "Hello world", out, voice="nova", model="gpt-4o-mini-tts")

        client.audio.speech.with_streaming_response.create.assert_called_once_with(
            model="gpt-4o-mini-tts", voice="nova", input="Hello world", response_format="mp3",
        )

    def test_passes_instructions_when_provided(self, tmp_path):
        client = self._make_mock_client()
        out = tmp_path / "test.mp3"

        synthesize_chunk(client, "Hello", out, instructions="Read calmly")

        call_kwargs = client.audio.speech.with_streaming_response.create.call_args[1]
        assert call_kwargs["instructions"] == "Read calmly"

    def test_no_instructions_kwarg_when_none(self, tmp_path):
        client = self._make_mock_client()
        out = tmp_path / "test.mp3"

        synthesize_chunk(client, "Hello", out)

        call_kwargs = client.audio.speech.with_streaming_response.create.call_args[1]
        assert "instructions" not in call_kwargs

    def test_creates_parent_dirs(self, tmp_path):
        client = self._make_mock_client()
        out = tmp_path / "sub" / "dir" / "test.mp3"

        synthesize_chunk(client, "Hello", out)

        assert out.parent.exists()

    def test_returns_path(self, tmp_path):
        client = self._make_mock_client()
        out = tmp_path / "test.mp3"

        result = synthesize_chunk(client, "Hello", out)
        assert result == out


# ---------------------------------------------------------------------------
# generate_audio_for_book
# ---------------------------------------------------------------------------

class TestGenerateAudioForBook:
    def _write_chunks(self, d: Path, chunks: dict[str, str]):
        """Write {filename: content} pairs into directory *d*."""
        d.mkdir(parents=True, exist_ok=True)
        for name, text in chunks.items():
            (d / name).write_text(text)

    @patch("audiobook_generator.tts.get_client")
    @patch("audiobook_generator.tts.synthesize_chunk")
    def test_generates_all_chunks(self, mock_synth, mock_client, tmp_path):
        chunks_dir = tmp_path / "chunks"
        audio_dir = tmp_path / "audio"
        self._write_chunks(chunks_dir, {
            "chapter-01-chunk-001.txt": "Hello world",
            "chapter-01-chunk-002.txt": "Goodbye world",
        })

        stats = generate_audio_for_book(chunks_dir, audio_dir, skip_existing=False)

        assert mock_synth.call_count == 2
        assert stats["generated"] == 2
        assert stats["skipped"] == 0
        assert stats["failed"] == 0

    @patch("audiobook_generator.tts.get_client")
    @patch("audiobook_generator.tts.synthesize_chunk")
    def test_skips_existing_files(self, mock_synth, mock_client, tmp_path):
        chunks_dir = tmp_path / "chunks"
        audio_dir = tmp_path / "audio"
        self._write_chunks(chunks_dir, {
            "chapter-01-chunk-001.txt": "Hello",
            "chapter-01-chunk-002.txt": "World",
        })
        # Pre-create one MP3
        audio_dir.mkdir(parents=True, exist_ok=True)
        (audio_dir / "chapter-01-chunk-001.mp3").write_bytes(b"\xff" * 100)

        stats = generate_audio_for_book(chunks_dir, audio_dir, skip_existing=True)

        assert mock_synth.call_count == 1
        assert stats["skipped"] == 1
        assert stats["generated"] == 1

    @patch("audiobook_generator.tts.get_client")
    @patch("audiobook_generator.tts.synthesize_chunk")
    def test_skips_empty_chunks(self, mock_synth, mock_client, tmp_path):
        chunks_dir = tmp_path / "chunks"
        audio_dir = tmp_path / "audio"
        self._write_chunks(chunks_dir, {
            "chapter-01-chunk-001.txt": "",
            "chapter-01-chunk-002.txt": "   ",
        })

        stats = generate_audio_for_book(chunks_dir, audio_dir, skip_existing=False)

        assert mock_synth.call_count == 0
        assert stats["skipped"] == 2

    def test_raises_on_empty_dir(self, tmp_path):
        chunks_dir = tmp_path / "empty"
        chunks_dir.mkdir()
        audio_dir = tmp_path / "audio"

        with pytest.raises(FileNotFoundError):
            generate_audio_for_book(chunks_dir, audio_dir)

    @patch("audiobook_generator.tts.get_client")
    @patch("audiobook_generator.tts.synthesize_chunk", side_effect=Exception("API error"))
    def test_records_failures(self, mock_synth, mock_client, tmp_path):
        chunks_dir = tmp_path / "chunks"
        audio_dir = tmp_path / "audio"
        self._write_chunks(chunks_dir, {"chapter-01-chunk-001.txt": "Hello"})

        stats = generate_audio_for_book(chunks_dir, audio_dir, skip_existing=False)

        assert stats["failed"] == 1
        assert stats["generated"] == 0
        assert len(stats["errors"]) == 1
        assert "API error" in stats["errors"][0][1]
