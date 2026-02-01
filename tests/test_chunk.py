"""Tests for text chunking (Step 3)."""

from audiobook_generator.chunk import chunk_text


class TestChunkText:
    """Core chunking behavior."""

    def test_short_text_single_chunk(self):
        text = "This is a short paragraph."
        result = chunk_text(text, max_chars=100)
        assert result == [text]

    def test_multiple_sentences_fit_one_chunk(self):
        text = "First sentence. Second sentence. Third sentence."
        result = chunk_text(text, max_chars=100)
        assert result == [text]

    def test_chunk_boundary_at_sentence_break(self):
        text = "Short sentence one. This is another sentence that is a bit longer."
        # Set limit so first sentence fits alone but both don't fit together,
        # and second sentence fits alone in a single chunk
        limit = len(text) - 5
        result = chunk_text(text, max_chars=limit)
        assert len(result) == 2
        assert result[0] == "Short sentence one."
        assert result[1] == "This is another sentence that is a bit longer."

    def test_paragraph_boundary_preferred(self):
        """When both paragraph and sentence boundaries are available,
        prefer splitting at the paragraph boundary."""
        para1 = "First paragraph sentence one. First paragraph sentence two."
        para2 = "Second paragraph sentence one. Second paragraph sentence two."
        text = f"{para1}\n\n{para2}"
        # Limit fits para1 but not both paragraphs
        limit = len(para1) + 5
        result = chunk_text(text, max_chars=limit)
        assert len(result) == 2
        assert result[0] == para1
        assert result[1] == para2

    def test_hard_wrap_long_sentence(self):
        """A single sentence exceeding max_chars is split at last space."""
        words = ["word"] * 50  # 50 * 5 = 250 chars with spaces
        text = " ".join(words) + "."
        result = chunk_text(text, max_chars=60)
        assert len(result) > 1
        for chunk in result:
            assert len(chunk) <= 60

    def test_empty_input(self):
        assert chunk_text("") == []

    def test_whitespace_only_input(self):
        assert chunk_text("   \n\n  ") == []

    def test_exact_boundary(self):
        text = "A" * 4096
        result = chunk_text(text, max_chars=4096)
        assert result == [text]

    def test_no_chunk_exceeds_max(self):
        """Property: no chunk exceeds max_chars."""
        sentences = [f"This is sentence number {i} with some padding text." for i in range(100)]
        text = " ".join(sentences)
        result = chunk_text(text, max_chars=200)
        for chunk in result:
            assert len(chunk) <= 200, f"Chunk exceeds limit: {len(chunk)} chars"

    def test_no_empty_chunks(self):
        """Property: no chunk is empty."""
        text = "Hello world. This is a test.\n\nAnother paragraph. More text here."
        result = chunk_text(text, max_chars=30)
        for chunk in result:
            assert chunk.strip(), "Found empty chunk"

    def test_round_trip_content_preserved(self):
        """Joining all chunks reproduces the original text content (words)."""
        text = (
            "First sentence of the chapter. Second sentence follows.\n\n"
            "New paragraph starts here. It has multiple sentences. "
            "And even more content to fill things up."
        )
        result = chunk_text(text, max_chars=60)
        # Extract all words from original and chunked
        original_words = text.split()
        chunked_words = " ".join(result).split()
        assert original_words == chunked_words

    def test_default_max_chars_is_4096(self):
        """Default limit is the OpenAI TTS API limit."""
        text = "A" * 4096
        result = chunk_text(text)
        assert result == [text]

        text2 = "A" * 4097
        result2 = chunk_text(text2)
        assert len(result2) > 1

    def test_single_sentence_no_spaces_hard_wrap(self):
        """A single long token with no spaces gets force-split."""
        text = "A" * 100
        result = chunk_text(text, max_chars=30)
        assert len(result) > 1
        for chunk in result:
            assert len(chunk) <= 30

    def test_preserves_paragraph_structure_within_chunk(self):
        """Paragraph breaks within a chunk are preserved."""
        para1 = "Short one."
        para2 = "Short two."
        text = f"{para1}\n\n{para2}"
        result = chunk_text(text, max_chars=100)
        assert result == [text]
        assert "\n\n" in result[0]

    def test_question_and_exclamation_marks(self):
        """Sentences ending with ? and ! are split correctly."""
        text = "Is this a question? Yes it is! And here is more."
        limit = len("Is this a question?") + 5
        result = chunk_text(text, max_chars=limit)
        assert result[0] == "Is this a question?"

    def test_quoted_sentence_endings(self):
        """Sentence-ending punctuation inside quotes splits correctly."""
        text = 'He said "hello." Then she left.'
        limit = len('He said "hello."') + 3
        result = chunk_text(text, max_chars=limit)
        assert result[0] == 'He said "hello."'
