"""Tests for PDF extraction and TOC loading."""

import json
import tempfile
from pathlib import Path

from audiobook_generator.extract import load_manual_toc


class TestLoadManualToc:
    def test_skip_field_preserved(self):
        entries = [
            {"title": "Acknowledgements", "start_page": 1, "skip": True},
            {"title": "Chapter 1", "start_page": 5},
            {"title": "Notes", "start_page": 50, "skip": True},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toc.json", delete=False) as f:
            json.dump(entries, f)
            f.flush()
            result = load_manual_toc(f.name, page_count=60)

        assert result[0]["skip"] is True
        assert "skip" not in result[1]
        assert result[2]["skip"] is True

    def test_missing_skip_defaults_to_absent(self):
        entries = [
            {"title": "Chapter 1", "start_page": 1},
            {"title": "Chapter 2", "start_page": 10},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toc.json", delete=False) as f:
            json.dump(entries, f)
            f.flush()
            result = load_manual_toc(f.name, page_count=20)

        assert "skip" not in result[0]
        assert "skip" not in result[1]

    def test_skip_false_not_added(self):
        entries = [
            {"title": "Chapter 1", "start_page": 1, "skip": False},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toc.json", delete=False) as f:
            json.dump(entries, f)
            f.flush()
            result = load_manual_toc(f.name, page_count=20)

        # skip=False is falsy, so it shouldn't be added
        assert "skip" not in result[0]
