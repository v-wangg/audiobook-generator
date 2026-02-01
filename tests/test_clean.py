"""Tests for the text cleaning pipeline."""

from audiobook_generator.clean import (
    clean_text,
    downcase_allcaps_headers,
    fix_exclamation_spaces,
    fix_truncated_decimals,
    normalize_whitespace,
    rejoin_broken_lines,
    rejoin_fragmented_lines,
    strip_at_mentions,
    strip_figure_captions,
    strip_footers,
    strip_footnote_markers,
    strip_inline_figure_refs,
    strip_italic_parens,
    strip_page_boundaries,
    strip_part_dividers,
    strip_urls,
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


class TestStripUrls:
    def test_removes_https_url(self):
        text = "See https://example.com/page for details."
        assert strip_urls(text) == "See for details."

    def test_removes_http_url(self):
        text = "Visit http://example.com today."
        assert strip_urls(text) == "Visit today."

    def test_removes_www_url(self):
        text = "Go to www.example.com for more."
        assert strip_urls(text) == "Go to for more."

    def test_preserves_surrounding_text(self):
        text = "Baking soda timeline https://goo.gl/k3EG5d is here."
        assert strip_urls(text) == "Baking soda timeline is here."

    def test_url_at_end_of_line(self):
        text = "See https://example.com"
        assert strip_urls(text).strip() == "See"

    def test_multiple_urls(self):
        text = "Visit https://a.com and https://b.com today."
        assert strip_urls(text) == "Visit and today."

    def test_cleans_double_spaces(self):
        text = "before https://example.com after"
        result = strip_urls(text)
        assert "  " not in result


class TestRejoinFragmentedLines:
    def test_joins_word_per_line_run(self):
        text = "Donald\nNorman's\nHuman-centered\ndesign\nconsidered\nharmful"
        result = rejoin_fragmented_lines(text)
        assert result == "Donald Norman's Human-centered design considered harmful"

    def test_preserves_sentence_ending_lines(self):
        text = "First.\nSecond.\nThird."
        assert rejoin_fragmented_lines(text) == text

    def test_preserves_normal_paragraphs(self):
        text = "This is a normal paragraph with multiple words per line.\nAnd another line here."
        assert rejoin_fragmented_lines(text) == text

    def test_preserves_section_headers(self):
        """Standalone short lines surrounded by blank lines are headers, not fragments."""
        text = "Some paragraph text.\n\nIntroduction\n\nMore text here."
        assert rejoin_fragmented_lines(text) == text

    def test_handles_trailing_punctuation_on_fragments(self):
        text = "word1,\nword2:\nword3\nword4\nword5"
        # Comma and colon lines break the run, so only word3-word5 could form a run (3 lines)
        result = rejoin_fragmented_lines(text)
        assert "word3 word4 word5" in result

    def test_short_run_not_joined(self):
        """Runs of fewer than 3 lines should not be joined."""
        text = "hello\nworld\nThis is a normal line."
        assert rejoin_fragmented_lines(text) == text


class TestStripInlineFigureRefs:
    def test_removes_inline_figure_ref(self):
        text = "about twenty (Figure 1). This happened next."
        assert strip_inline_figure_refs(text) == "about twenty. This happened next."

    def test_removes_figure_ref_mid_sentence(self):
        text = "starts again (Figure 18). It continues."
        assert strip_inline_figure_refs(text) == "starts again. It continues."

    def test_removes_multi_digit_figure(self):
        text = "see the chart (Figure 35) for details"
        assert strip_inline_figure_refs(text) == "see the chart for details"

    def test_preserves_lowercase_figure(self):
        text = "as in figure 1 above"
        assert strip_inline_figure_refs(text) == text

    def test_preserves_text_without_figures(self):
        text = "no figures here at all"
        assert strip_inline_figure_refs(text) == text

    def test_multiple_refs(self):
        text = "see (Figure 1) and (Figure 2) for details"
        assert strip_inline_figure_refs(text) == "see and for details"


class TestDowncaseAllcapsHeaders:
    def test_multi_word_allcaps(self):
        text = "Some text.\nPUT IT TO WORK\nMore text."
        result = downcase_allcaps_headers(text)
        assert "Put It To Work" in result

    def test_single_long_word(self):
        text = "CHALLENGES"
        assert downcase_allcaps_headers(text) == "Challenges"

    def test_preserves_short_acronym(self):
        text = "JTBD"
        assert downcase_allcaps_headers(text) == "JTBD"

    def test_preserves_three_char_acronym(self):
        text = "TTS"
        assert downcase_allcaps_headers(text) == "TTS"

    def test_preserves_inline_text(self):
        text = "This is a normal sentence with SOME caps."
        assert downcase_allcaps_headers(text) == text

    def test_preserves_mixed_case_line(self):
        text = "Chapter One"
        assert downcase_allcaps_headers(text) == text

    def test_multi_word_header_with_short_words(self):
        text = "HIRING CRITERIA CONNECT STRUGGLES AND SOLUTIONS"
        result = downcase_allcaps_headers(text)
        assert result == "Hiring Criteria Connect Struggles And Solutions"


class TestStripPartDividers:
    def test_removes_part_divider_roman(self):
        text = "End of chapter.\n\nPart II\nDemand and Competition\n\nAs I've noted"
        result = strip_part_dividers(text)
        assert "Part II" not in result
        assert "Demand and Competition" not in result
        assert "End of chapter." in result
        assert "As I've noted" in result

    def test_removes_part_divider_arabic(self):
        text = "Some text.\n\nPart 3\nThe Final Act\n\nMore text."
        result = strip_part_dividers(text)
        assert "Part 3" not in result
        assert "The Final Act" not in result

    def test_preserves_inline_part_mention(self):
        text = "Read Parts I to III for background."
        assert strip_part_dividers(text) == text

    def test_preserves_part_in_sentence(self):
        text = "Part IV is where the practices begin."
        assert strip_part_dividers(text) == text

    def test_removes_multi_numeral_part(self):
        text = "End.\n\nPart XIV\nAdvanced Topics\n\nBegin."
        result = strip_part_dividers(text)
        assert "Part XIV" not in result
        assert "Advanced Topics" not in result
        assert "End." in result
        assert "Begin." in result


class TestFixTruncatedDecimals:
    def test_fixes_billion(self):
        assert fix_truncated_decimals("$2. billion") == "$2 billion"

    def test_fixes_million(self):
        assert fix_truncated_decimals("114. million") == "114 million"

    def test_fixes_with_currency(self):
        assert fix_truncated_decimals("€374. million") == "€374 million"

    def test_preserves_year_sentence(self):
        text = "in 2015. Yet another thing."
        assert fix_truncated_decimals(text) == text

    def test_preserves_chapter_heading(self):
        text = "Chapter 2. First Steps"
        assert fix_truncated_decimals(text) == text

    def test_case_insensitive(self):
        assert fix_truncated_decimals("$5. Billion") == "$5 Billion"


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

    def test_pipeline_strips_inline_figure_refs(self):
        text = "about twenty (Figure 1). This happened next."
        result = clean_text(text)
        assert "(Figure 1)" not in result
        assert "twenty." in result

    def test_pipeline_downcases_allcaps_headers(self):
        text = "Some text.\nPUT IT TO WORK\nMore text."
        result = clean_text(text)
        assert "PUT IT TO WORK" not in result
        assert "Put It To Work" in result

    def test_pipeline_strips_part_dividers(self):
        text = "End of chapter.\n\nPart II\nDemand and Competition\n\nNext chapter."
        result = clean_text(text)
        assert "Part II" not in result
        assert "Demand and Competition" not in result

    def test_pipeline_strips_at_mentions(self):
        text = "follow him (@rdkhatch) for updates"
        result = clean_text(text)
        assert "@rdkhatch" not in result

    def test_pipeline_strips_footers(self):
        text = "Paragraph one.\nAlan Klement\nMore text.\nAlan Klement\nFinal.\nAlan Klement\n"
        result = clean_text(text)
        assert "Alan Klement" not in result


class TestStripAtMentions:
    def test_standalone_parens_handle(self):
        text = "follow him (@rdkhatch) for updates"
        result = strip_at_mentions(text)
        assert "@rdkhatch" not in result
        assert "follow him for updates" == result.strip()

    def test_inline_handle(self):
        text = "follow me @jack on Twitter"
        result = strip_at_mentions(text)
        assert "@jack" not in result
        assert "follow me on Twitter" == result.strip()

    def test_bare_handle(self):
        text = "reach out to @someone today"
        result = strip_at_mentions(text)
        assert "@someone" not in result

    def test_preserves_email(self):
        text = "email user@domain.com for help"
        result = strip_at_mentions(text)
        assert "user@domain.com" in result

    def test_handle_at_start(self):
        text = "@handle is the founder"
        result = strip_at_mentions(text)
        assert "@handle" not in result
        assert "is the founder" in result

    def test_no_double_spaces(self):
        text = "before (@handle) after"
        result = strip_at_mentions(text)
        assert "  " not in result


class TestStripFooters:
    def test_removes_repeated_author_name(self):
        lines = ["Paragraph one.", "Alan Klement", "More text.",
                 "Alan Klement", "Final.", "Alan Klement"]
        text = "\n".join(lines)
        result = strip_footers(text)
        assert "Alan Klement" not in result
        assert "Paragraph one." in result
        assert "More text." in result

    def test_removes_repeated_book_title(self):
        lines = ["Text.", "When Coffee and Kale Compete",
                 "More.", "When Coffee and Kale Compete",
                 "End.", "When Coffee and Kale Compete"]
        text = "\n".join(lines)
        result = strip_footers(text)
        assert "When Coffee and Kale Compete" not in result

    def test_preserves_lines_appearing_twice(self):
        text = "Hello\nWorld\nHello\nEnd."
        result = strip_footers(text)
        assert result == text

    def test_preserves_sentence_ending_lines(self):
        """Lines ending with sentence punctuation are content, not footers."""
        lines = ["Start.", "This is content.", "Middle.",
                 "This is content.", "End.", "This is content."]
        text = "\n".join(lines)
        result = strip_footers(text)
        assert "This is content." in result

    def test_preserves_long_lines(self):
        long_line = "A" * 61
        lines = ["Start.", long_line, "Middle.", long_line, "End.", long_line]
        text = "\n".join(lines)
        result = strip_footers(text)
        assert long_line in result

    def test_no_footers_returns_unchanged(self):
        text = "Just normal text.\nWith lines.\nNothing repeated."
        assert strip_footers(text) == text
