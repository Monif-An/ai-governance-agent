"""Tests for the M3a-P30R two-column table geometry.

Pure geometry over synthetic word boxes, plus fast assertions against the
committed NIST extract. The defect being guarded: reading a two-column table
line by line splices the columns together, so GOVERN 5's category cell and
GOVERN 5.1's subcategory body came out as one interleaved clause.
"""

from __future__ import annotations

from pathlib import Path

from src.columns import consensus_split, header_row_bottom, straddle_free_split, table_bottom

_PROCESSED = Path(__file__).parent.parent / "corpus" / "processed"


def _word(text: str, x0: float, x1: float, top: float = 100.0) -> dict[str, float | str]:
    return {"text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 10}


def _two_columns(rows: int = 40, gap: tuple[float, float] = (190, 210)) -> list[dict]:
    """A page of word boxes in two columns with a clean gap between them."""
    words = []
    for r in range(rows):
        top = 100.0 + r * 12
        words.append(_word(f"left{r}", 90, gap[0] - 5, top))
        words.append(_word(f"right{r}", gap[1] + 5, 500, top))
    return words


class TestStraddleFreeSplit:
    def test_finds_the_gap_between_two_columns(self):
        split = straddle_free_split(_two_columns())
        assert split is not None
        assert 185 <= split <= 211

    def test_no_split_when_a_word_spans_the_whole_width(self):
        # a full-width line on every row leaves no x that words do not cross
        words = _two_columns()
        for r in range(40):
            words.append(_word(f"span{r}", 90, 500, 100.0 + r * 12))
        assert straddle_free_split(words, max_straddle=2) is None

    def test_a_few_spanning_words_are_tolerated(self):
        # the real pages have long caption words crossing the gap
        words = _two_columns()
        words.append(_word("caption-word-that-spans", 120, 460, 80))
        assert straddle_free_split(words, max_straddle=2) is not None

    def test_too_few_words_is_not_a_table(self):
        assert straddle_free_split(_two_columns(rows=3)) is None

    def test_a_lopsided_sliver_is_rejected(self):
        # one stray word far left leaves a clean x, but nearly everything is on
        # one side of it -- that is whitespace, not a column boundary
        words = [_word(f"body{r}", 200, 500, 100.0 + r * 12) for r in range(40)]
        words.append(_word("stray", 90, 100, 60))
        assert straddle_free_split(words) is None

    def test_the_most_balanced_candidate_wins(self):
        split = straddle_free_split(_two_columns(gap=(250, 270)))
        assert split is not None
        assert 245 <= split <= 271


class TestConsensusSplit:
    def test_takes_the_median_of_agreeing_pages(self):
        assert consensus_split([196.0, 198.0, 196.0, 200.0]) == 197.0

    def test_ignores_pages_that_did_not_answer(self):
        assert consensus_split([None, 196.0, None, 196.0, 196.0]) == 196.0

    def test_too_few_answers_means_no_consensus(self):
        assert consensus_split([196.0, 198.0]) is None

    def test_all_none_means_no_consensus(self):
        assert consensus_split([None, None, None, None]) is None


class TestHeaderRowBottom:
    def test_finds_the_header_row(self):
        words = [_word("Categories", 118, 170, 92), _word("Subcategories", 207, 278, 92)]
        assert header_row_bottom(words, "Categories Subcategories") == 102

    def test_orders_words_by_x_not_by_input_order(self):
        words = [_word("Subcategories", 207, 278, 92), _word("Categories", 118, 170, 92)]
        assert header_row_bottom(words, "Categories Subcategories") == 102

    def test_absent_header_returns_none(self):
        assert header_row_bottom(_two_columns(), "Categories Subcategories") is None

    def test_a_prose_mention_is_not_the_header_row(self):
        # the words appear on a line with other text, so the line is not the header
        words = [
            _word("The", 90, 110, 92),
            _word("Categories", 118, 170, 92),
            _word("Subcategories", 207, 278, 92),
            _word("follow.", 285, 330, 92),
        ]
        assert header_row_bottom(words, "Categories Subcategories") is None


def _prose(first_top: float, lines: int = 4) -> list[dict]:
    """Full-width lines that cross the column boundary at x=200."""
    return [_word(f"prose{r}", 90, 520, first_top + r * 14) for r in range(lines)]


class TestTableBottom:
    def test_a_table_to_the_page_end_has_no_bottom(self):
        assert table_bottom(_two_columns(), 200, 90) is None

    def test_prose_under_the_table_ends_it(self):
        # rows end at top 568 (bottom 578); prose starts 10 below, no section gap
        words = _two_columns() + _prose(588)
        assert table_bottom(words, 200, 90) == 588

    def test_a_section_heading_above_the_prose_moves_the_cut_up(self):
        # "5.2 Map" sits in the left column 50 below the last row, then the prose
        words = _two_columns() + [_word("5.2 Map", 90, 140, 628)] + _prose(653)
        assert table_bottom(words, 200, 90) == 628

    def test_one_crossing_line_is_not_prose(self):
        # a single long merged word in a cell must not end the table
        words = _two_columns() + [_word("merged-cell-word", 150, 260, 300)]
        assert table_bottom(words, 200, 90) is None

    def test_crossing_lines_above_the_body_are_ignored(self):
        # the table caption spans the page above the header row
        words = _two_columns() + _prose(40, lines=3)
        assert table_bottom(words, 200, 90) is None


class TestShippedNistExtract:
    def test_no_subcategory_runs_into_a_function_introduction(self):
        # M3a-P30Y: the prose under the GOVERN, MAP, MEASURE and MANAGE tables was cut
        # in two at the column boundary and glued to the last subcategory
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        for intro in (
            "The MAP function establishes the context",
            "The MEASURE function employs quantitative",
            "The MANAGE function entails allocating",
            "AI RMF use-case profiles are implementations",
        ):
            assert intro in text
        assert "\nion employs quantitative" not in text

    def test_govern_5_1_is_contiguous(self):
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        start = text.index("GOVERN 5.1:")
        block = text[start : start + 300]
        assert "to collect, consider, prioritize, and integrate feedback" in block
        # the left column's cell must not be spliced into the subcategory body
        assert "Processes are in" not in block

    def test_the_category_cell_survives_separately(self):
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        assert "Processes are in" in text

    def test_no_line_splices_the_two_columns(self):
        # the interleaved signature: a left-column cell followed on the same line
        # by right-column prose
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        for line in text.splitlines():
            assert not line.startswith("Processes are in to collect")
            assert not line.startswith("place for robust external")
