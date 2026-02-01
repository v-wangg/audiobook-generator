from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

from audiobook_generator.concat import (
    _group_chunks_by_chapter,
    _slugify,
    concatenate_chapter,
    concatenate_book,
)


# ---------------------------------------------------------------------------
# _group_chunks_by_chapter
# ---------------------------------------------------------------------------

class TestGroupChunksByChapter:
    def test_single_chapter(self, tmp_path):
        for name in ["chapter-01-chunk-001.mp3", "chapter-01-chunk-002.mp3"]:
            (tmp_path / name).touch()
        groups = _group_chunks_by_chapter(tmp_path)
        assert list(groups.keys()) == ["01"]
        assert len(groups["01"]) == 2

    def test_multiple_chapters(self, tmp_path):
        for name in [
            "chapter-01-chunk-001.mp3",
            "chapter-02-chunk-001.mp3",
            "chapter-02-chunk-002.mp3",
        ]:
            (tmp_path / name).touch()
        groups = _group_chunks_by_chapter(tmp_path)
        assert sorted(groups.keys()) == ["01", "02"]
        assert len(groups["01"]) == 1
        assert len(groups["02"]) == 2

    def test_sorting(self, tmp_path):
        # Create in reverse order
        for name in ["chapter-01-chunk-003.mp3", "chapter-01-chunk-001.mp3", "chapter-01-chunk-002.mp3"]:
            (tmp_path / name).touch()
        groups = _group_chunks_by_chapter(tmp_path)
        names = [p.name for p in groups["01"]]
        assert names == [
            "chapter-01-chunk-001.mp3",
            "chapter-01-chunk-002.mp3",
            "chapter-01-chunk-003.mp3",
        ]

    def test_ignores_non_chunk_files(self, tmp_path):
        (tmp_path / "chapter-01-chunk-001.mp3").touch()
        (tmp_path / "chapter-01.mp3").touch()
        (tmp_path / "notes.txt").touch()
        groups = _group_chunks_by_chapter(tmp_path)
        assert list(groups.keys()) == ["01"]
        assert len(groups["01"]) == 1

    def test_empty_dir(self, tmp_path):
        groups = _group_chunks_by_chapter(tmp_path)
        assert groups == {}


# ---------------------------------------------------------------------------
# concatenate_chapter
# ---------------------------------------------------------------------------

class TestConcatenateChapter:
    @patch("audiobook_generator.concat.AudioSegment")
    def test_correct_order(self, mock_audio_cls, tmp_path):
        chunks = []
        for name in ["chunk-001.mp3", "chunk-002.mp3", "chunk-003.mp3"]:
            p = tmp_path / name
            p.write_bytes(b"fake")
            chunks.append(p)

        seg1, seg2, seg3 = MagicMock(), MagicMock(), MagicMock()
        combined_12 = MagicMock()
        combined_123 = MagicMock()
        seg1.__iadd__ = MagicMock(return_value=combined_12)
        combined_12.__iadd__ = MagicMock(return_value=combined_123)
        mock_audio_cls.from_mp3.side_effect = [seg1, seg2, seg3]

        out = tmp_path / "out" / "chapter-01.mp3"
        result = concatenate_chapter(chunks, out)

        assert result == out
        assert mock_audio_cls.from_mp3.call_count == 3
        seg1.__iadd__.assert_called_once_with(seg2)
        combined_12.__iadd__.assert_called_once_with(seg3)
        combined_123.export.assert_called_once_with(str(out), format="mp3")

    @patch("audiobook_generator.concat.AudioSegment")
    def test_parent_dir_creation(self, mock_audio_cls, tmp_path):
        p = tmp_path / "chunk.mp3"
        p.write_bytes(b"fake")
        seg = MagicMock()
        mock_audio_cls.from_mp3.return_value = seg

        out = tmp_path / "deep" / "nested" / "chapter-01.mp3"
        concatenate_chapter([p], out)
        assert out.parent.exists()

    @patch("audiobook_generator.concat.AudioSegment")
    def test_returns_path(self, mock_audio_cls, tmp_path):
        p = tmp_path / "chunk.mp3"
        p.write_bytes(b"fake")
        seg = MagicMock()
        mock_audio_cls.from_mp3.return_value = seg

        out = tmp_path / "chapter-01.mp3"
        assert concatenate_chapter([p], out) == out

    def test_empty_list_error(self, tmp_path):
        with pytest.raises(ValueError, match="No chunk paths"):
            concatenate_chapter([], tmp_path / "out.mp3")

    def test_missing_file_error(self, tmp_path):
        missing = tmp_path / "does-not-exist.mp3"
        with pytest.raises(FileNotFoundError):
            concatenate_chapter([missing], tmp_path / "out.mp3")

    @patch("audiobook_generator.concat.AudioSegment")
    def test_single_chunk(self, mock_audio_cls, tmp_path):
        p = tmp_path / "chunk.mp3"
        p.write_bytes(b"fake")
        seg = MagicMock()
        mock_audio_cls.from_mp3.return_value = seg

        out = tmp_path / "chapter-01.mp3"
        concatenate_chapter([p], out)

        mock_audio_cls.from_mp3.assert_called_once_with(p)
        seg.export.assert_called_once_with(str(out), format="mp3")


# ---------------------------------------------------------------------------
# concatenate_book
# ---------------------------------------------------------------------------

class TestConcatenateBook:
    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_all_chapters_concatenated(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        for name in [
            "chapter-01-chunk-001.mp3",
            "chapter-01-chunk-002.mp3",
            "chapter-02-chunk-001.mp3",
        ]:
            (audio_dir / name).touch()

        out_dir = tmp_path / "audio-chapters"
        stats = concatenate_book(audio_dir, out_dir)

        assert stats["total_chapters"] == 2
        assert stats["concatenated"] == 2
        assert stats["skipped"] == 0
        assert stats["failed"] == 0
        assert mock_concat.call_count == 2

    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_resume_skip(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()
        (audio_dir / "chapter-02-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        out_dir.mkdir()
        # Pre-create chapter-01 output with non-zero size
        (out_dir / "chapter-01.mp3").write_bytes(b"existing")

        stats = concatenate_book(audio_dir, out_dir, skip_existing=True)

        assert stats["skipped"] == 1
        assert stats["concatenated"] == 1
        # Only chapter-02 should have been concatenated
        mock_concat.assert_called_once()
        call_args = mock_concat.call_args
        assert call_args[0][1] == out_dir / "chapter-02.mp3"

    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_no_skip_mode(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        out_dir.mkdir()
        (out_dir / "chapter-01.mp3").write_bytes(b"existing")

        stats = concatenate_book(audio_dir, out_dir, skip_existing=False)

        assert stats["skipped"] == 0
        assert stats["concatenated"] == 1

    def test_no_chunks(self, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        out_dir = tmp_path / "audio-chapters"

        stats = concatenate_book(audio_dir, out_dir)
        assert stats["total_chapters"] == 0

    @patch("audiobook_generator.concat.concatenate_chapter", side_effect=Exception("ffmpeg error"))
    def test_failure_recording(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        stats = concatenate_book(audio_dir, out_dir)

        assert stats["failed"] == 1
        assert stats["concatenated"] == 0
        assert len(stats["errors"]) == 1
        assert stats["errors"][0][0] == "chapter-01.mp3"
        assert "ffmpeg error" in stats["errors"][0][1]

    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_chapter_titles_in_filenames(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()
        (audio_dir / "chapter-02-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        titles = {"01": "The Power of Habit", "02": "Cue, Routine, Reward"}
        stats = concatenate_book(audio_dir, out_dir, chapter_titles=titles)

        assert stats["concatenated"] == 2
        call_paths = [c[0][1] for c in mock_concat.call_args_list]
        assert call_paths[0] == out_dir / "01-the-power-of-habit.mp3"
        assert call_paths[1] == out_dir / "02-cue-routine-reward.mp3"

    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_resume_skip_with_titles(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()
        (audio_dir / "chapter-02-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        out_dir.mkdir()
        (out_dir / "01-introduction.mp3").write_bytes(b"existing")

        titles = {"01": "Introduction", "02": "Getting Started"}
        stats = concatenate_book(audio_dir, out_dir, skip_existing=True, chapter_titles=titles)

        assert stats["skipped"] == 1
        assert stats["concatenated"] == 1
        call_args = mock_concat.call_args
        assert call_args[0][1] == out_dir / "02-getting-started.mp3"

    @patch("audiobook_generator.concat.concatenate_chapter")
    def test_no_titles_falls_back(self, mock_concat, tmp_path):
        audio_dir = tmp_path / "audio-chunked"
        audio_dir.mkdir()
        (audio_dir / "chapter-01-chunk-001.mp3").touch()

        out_dir = tmp_path / "audio-chapters"
        stats = concatenate_book(audio_dir, out_dir)

        call_path = mock_concat.call_args[0][1]
        assert call_path == out_dir / "chapter-01.mp3"


# ---------------------------------------------------------------------------
# _slugify
# ---------------------------------------------------------------------------

class TestSlugify:
    def test_basic(self):
        assert _slugify("The Power of Habit") == "the-power-of-habit"

    def test_strips_leading_number(self):
        assert _slugify("1. Challenges and Hope") == "challenges-and-hope"
        assert _slugify("22. Tools for JTBD") == "tools-for-jtbd"

    def test_special_chars(self):
        assert _slugify("Chapter 1: Why We Do What We Do") == "chapter-1-why-we-do-what-we-do"

    def test_colons_and_punctuation(self):
        assert _slugify("Hello, World! (Part 2)") == "hello-world-part-2"

    def test_empty_string(self):
        assert _slugify("") == ""

    def test_truncation(self):
        long = "a " * 50  # 100 chars worth
        result = _slugify(long, max_len=10)
        assert len(result) <= 10
        assert not result.endswith("-")

    def test_unicode(self):
        result = _slugify("Café résumé")
        assert result == "caf-r-sum"
