"""Tests for the text cleaning pipeline."""

from audiobook_generator.clean import (
    clean_text,
    fix_exclamation_spaces,
    normalize_whitespace,
    rejoin_broken_lines,
    strip_figure_captions,
    strip_footnote_markers,
    strip_italic_parens,
    strip_page_boundaries,
)


class TestFixExclamationSpaces:
    def test_replaces_encoded_spaces_no_gaps(self):
        text = "This!book!does!not!represent"
        assert fix_exclamation_spaces(text) == "This book does not represent"

    def test_replaces_encoded_spaces_with_gaps(self):
        """PDF variant where ! is followed by a space."""
        text = "This! book! does! not! represent"
        assert fix_exclamation_spaces(text) == "This book does not represent"

    def test_preserves_newlines(self):
        """Newlines must survive so line-based transforms work downstream."""
        text = "word! word!\nword! word!\nword! word!"
        result = fix_exclamation_spaces(text)
        assert result.count("\n") == 2

    def test_preserves_real_exclamations(self):
        # Low density — 1 ! in 150+ chars is well under 1%
        text = ("Wow! This is a really great and wonderful thing to see in "
                "action. I am so happy about this result because it means "
                "everything worked out perfectly in the end.")
        assert fix_exclamation_spaces(text) == text

    def test_density_threshold(self):
        # Just under 1% density — should not trigger
        text = "a" * 200 + "!"
        assert fix_exclamation_spaces(text) == text

    def test_empty_string(self):
        assert fix_exclamation_spaces("") == ""

    def test_no_exclamations(self):
        text = "Just a normal sentence."
        assert fix_exclamation_spaces(text) == text


class TestRejoinBrokenLines:
    def test_hyphenated_line_break(self):
        text = "father-\nin-law"
        assert rejoin_broken_lines(text) == "father-in-law"

    def test_em_dash_line_break(self):
        text = "contributors—\nincluding me"
        assert rejoin_broken_lines(text) == "contributors—including me"

    def test_preserves_normal_hyphens(self):
        text = "well-known fact"
        assert rejoin_broken_lines(text) == "well-known fact"

    def test_preserves_normal_newlines(self):
        text = "end of line.\nStart of next."
        assert rejoin_broken_lines(text) == "end of line.\nStart of next."


class TestStripItalicParens:
    def test_word_paren_word(self):
        text = "creative(destruction"
        assert strip_italic_parens(text) == "creative destruction"

    def test_word_paren_space_word(self):
        text = "The( End( of( Twitter"
        assert strip_italic_parens(text) == "The End of Twitter"

    def test_preserves_legitimate_parens(self):
        text = "about twenty (Figure 1)."
        assert strip_italic_parens(text) == "about twenty (Figure 1)."

    def test_preserves_numbered_parens(self):
        text = "focused on two things: (1) the struggle and (2) the vision."
        assert strip_italic_parens(text) == "focused on two things: (1) the struggle and (2) the vision."


class TestStripPageBoundaries:
    def test_removes_page_numbers(self):
        text = "end of page.\n\n42\n\nStart of next page."
        result = strip_page_boundaries(text)
        assert "42" not in result
        assert "end of page.\n\nStart of next page." == result

    def test_removes_running_header(self):
        text = "Some text.\n\nChallenges and Hope\n\nMore text."
        result = strip_page_boundaries(text, chapter_title="1. Challenges and Hope")
        assert "Challenges and Hope" not in result

    def test_no_chapter_title(self):
        text = "Some text.\n\n7\n\nMore text."
        result = strip_page_boundaries(text)
        assert "7" not in result

    def test_preserves_numbers_in_text(self):
        text = "There are 42 reasons for this."
        result = strip_page_boundaries(text)
        assert "42" in result

    def test_header_without_numbering_prefix(self):
        text = "Introduction\n\nSome content."
        result = strip_page_boundaries(text, chapter_title="Introduction")
        assert result == "\n\nSome content."


class TestStripFigureCaptions:
    def test_removes_figure_caption(self):
        text = "Some text.\nFIGURE 1. CREATIVE DESTRUCTION IN ACTION.\nMore text."
        result = strip_figure_captions(text)
        assert "FIGURE" not in result
        assert "More text." in result

    def test_preserves_lowercase_figure_mentions(self):
        text = "As shown in figure 1, the data reveals..."
        result = strip_figure_captions(text)
        assert result == text

    def test_multi_digit_figure(self):
        text = "FIGURE 12. A COMPLEX DIAGRAM."
        result = strip_figure_captions(text)
        assert result.strip() == ""

    def test_multi_line_caption(self):
        text = (
            "Some text.\n"
            "FIGURE 1. CREATIVE DESTRUCTION IN ACTION. THE AVERAGE COMPANY\n"
            "LIFESPAN ON S&P INDEX HAS DECLINED OVER TIME.\n"
            "More text."
        )
        result = strip_figure_captions(text)
        assert "FIGURE" not in result
        assert "LIFESPAN" not in result
        assert "Some text." in result
        assert "More text." in result


class TestStripFootnoteMarkers:
    def test_removes_footnote_after_period(self):
        text = "destruction.1 When"
        result = strip_footnote_markers(text)
        assert result == "destruction. When"

    def test_removes_footnote_after_comma(self):
        text = "innovation,3 which"
        result = strip_footnote_markers(text)
        assert result == "innovation, which"

    def test_preserves_numbers_not_after_punctuation(self):
        text = "chapter 12 of the book"
        result = strip_footnote_markers(text)
        assert result == text

    def test_two_digit_footnote(self):
        text = "market.15 The"
        result = strip_footnote_markers(text)
        assert result == "market. The"

    def test_preserves_three_digit_numbers(self):
        text = "page.123 The"
        result = strip_footnote_markers(text)
        assert result == text


class TestNormalizeWhitespace:
    def test_collapses_multiple_newlines(self):
        text = "Hello.\n\n\n\n\nWorld."
        assert normalize_whitespace(text) == "Hello.\n\nWorld."

    def test_strips_trailing_whitespace(self):
        text = "Hello.   \nWorld.  "
        assert normalize_whitespace(text) == "Hello.\nWorld."

    def test_strips_leading_trailing(self):
        text = "\n\n  Hello.\n\n"
        assert normalize_whitespace(text) == "Hello."


class TestCleanTextIntegration:
    def test_full_pipeline_with_line_structure(self):
        """Simulates actual PDF output with proper line breaks."""
        text = (
            "This! is! the! end! of! a! page.\n"
            "\n"
            "42\n"
            "\n"
            "Challenges and Hope\n"
            "\n"
            "This! is! the! start! of! the! next! page.\n"
            "FIGURE 1. SOME VISUAL ELEMENT.\n"
            "More! text! here.1 And! more.\n"
            "The( End( of( Twitter! was! a! book.\n"
            "father-\n"
            "in-law! is! here."
        )
        result = clean_text(text, chapter_title="1. Challenges and Hope")

        assert "42" not in result
        assert "Challenges and Hope" not in result
        assert "FIGURE" not in result
        assert "This is the end of a page." in result
        assert "This is the start of the next page." in result
        assert "More text here. And more." in result
        assert "The End of Twitter was a book." in result
        assert "father-in-law is here." in result

    def test_clean_text_no_title(self):
        text = "Normal text.\n\n\n\nMore text."
        result = clean_text(text)
        assert result == "Normal text.\n\nMore text."

    def test_preserves_legitimate_parens(self):
        """Parentheses preceded by whitespace should survive."""
        text = "a! b! c! d! e! f! (1)! the! struggle! and! (2)! the! vision."
        result = clean_text(text)
        assert "(1)" in result
        assert "(2)" in result
