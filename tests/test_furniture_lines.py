from nzcaseparse.paragraphs.furniture_lines import (
    is_judge_heading_line, is_toc_furniture_line, writer_wraps_to_next_line)

PAGE_WIDTH = 595.0


# ── is_judge_heading_line ──

def test_a_judge_list_is_a_judge_heading():
    assert is_judge_heading_line("GLAZEBROOK J")
    assert is_judge_heading_line("WINKELMANN CJ, ELLEN FRANCE AND WILLIAMS JJ")


def test_prose_and_title_case_are_not_judge_headings():
    assert not is_judge_heading_line("Glazebrook J")
    assert not is_judge_heading_line("The appeal is dismissed.")
    assert not is_judge_heading_line("")


def test_an_inline_writer_is_stripped_before_the_test():
    assert is_judge_heading_line("TIPPING AND MCGRATH JJ (DELIVERED BY TIPPING J)")
    assert is_judge_heading_line("TIPPING AND MCGRATH JJ (given by TIPPING J)")


def test_an_open_inline_writer_is_stripped_too():
    assert is_judge_heading_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM")


def test_a_writer_clause_alone_is_not_a_judge_heading():
    assert not is_judge_heading_line("(DELIVERED BY TIPPING J)")


# ── writer_wraps_to_next_line ──

def test_an_open_writer_closed_on_the_next_line_wraps():
    assert writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", "YOUNG J)")


def test_a_closed_writer_does_not_wrap():
    assert not writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY TIPPING J)", "YOUNG J)")


def test_the_next_line_must_close_the_bracket():
    assert not writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", "YOUNG J")


def test_no_next_line_does_not_wrap():
    assert not writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", None)
    assert not writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", "")


def test_the_line_must_itself_be_a_judge_heading():
    assert not writer_wraps_to_next_line("Some prose (DELIVERED BY WILLIAM", "YOUNG J)")


def test_trailing_space_after_the_closing_bracket_still_closes():
    assert writer_wraps_to_next_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", "YOUNG J)  ")


def test_a_line_with_no_writer_does_not_wrap():
    assert not writer_wraps_to_next_line("GLAZEBROOK J", "YOUNG J)")


# ── is_toc_furniture_line ──

def test_table_of_contents_heading_is_furniture():
    assert is_toc_furniture_line("Table of Contents")
    assert is_toc_furniture_line("  TABLE OF CONTENTS ")


def test_para_no_column_header_is_furniture():
    assert is_toc_furniture_line("Para No")
    assert is_toc_furniture_line("Para No.")


def test_title_and_header_on_one_line_is_furniture():
    assert is_toc_furniture_line("Table of Contents Paragraph")
    assert is_toc_furniture_line("Table of Contents Para No")
    assert is_toc_furniture_line("Table of Contents Paragraph Number")
    assert is_toc_furniture_line("Table of Contents Para")
    assert is_toc_furniture_line("Table of Contents Paragraphs Nos.")


def test_title_and_header_needs_the_whole_line():
    assert not is_toc_furniture_line("Table of Contents Paragraph and more")
    assert not is_toc_furniture_line("Table of Contents Parable")


def test_a_header_row_word_counts_only_in_the_right_hand_column():
    assert is_toc_furniture_line("Para", 500.0, PAGE_WIDTH)
    assert is_toc_furniture_line("No", 400.0, PAGE_WIDTH)
    assert not is_toc_furniture_line("Para", 100.0, PAGE_WIDTH)


def test_the_right_hand_column_starts_past_six_tenths_of_the_page():
    assert not is_toc_furniture_line("Para", 0.6 * PAGE_WIDTH, PAGE_WIDTH)
    assert is_toc_furniture_line("Para", 357.1, PAGE_WIDTH)


def test_a_header_row_word_with_no_position_is_not_furniture():
    assert not is_toc_furniture_line("Para")
    assert not is_toc_furniture_line("Para", None, PAGE_WIDTH)
    assert not is_toc_furniture_line("Para", 500.0)
    assert not is_toc_furniture_line("Para", 500.0, 0)


def test_ordinary_text_is_not_furniture():
    assert not is_toc_furniture_line("Introduction")
    assert not is_toc_furniture_line("Introduction", 500.0, PAGE_WIDTH)


def test_title_and_header_must_be_separated_by_whitespace():
    assert not is_toc_furniture_line("Table of ContentsPara")
