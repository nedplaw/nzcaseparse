from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.hc_closing_counsel import set_closing_counsel
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

STEP = 14.0  # a line height is 13.8pt, so a 0.2pt gap
FOOTER = "Smith v Jones [2020] NZHC 5 [1 May 2020]"
DELIVERED = "This judgment was delivered by me on 5 May 2020"


def _line(text, top, x0=100.0):
    return word(text, x0, top, width=len(text) * 6)


def _run(pages, heights=None):
    doc = make_doc(pages)
    md = Metadata()
    set_closing_counsel({n: group_lines(doc.page_elements(n)) for n in sorted(pages)}, md, heights)
    return md


def _names(md):
    return md.fields["closing_counsel"].value if "closing_counsel" in md.fields else None


def test_names_under_a_copy_to_label_are_the_closing_counsel():
    md = _run({1: [_line("Copy to:", 100.0), _line("A B Smith", 100.0 + STEP), _line("C D Jones", 100.0 + 2 * STEP)]})
    assert _names(md) == ["A B Smith", "C D Jones"]


def test_a_name_on_the_label_line_is_taken_and_a_gap_ends_the_block():
    md = _run({1: [_line("Copy to: A B Smith", 100.0), _line("later", 100.0 + STEP + 40.0)]})
    assert _names(md) == ["A B Smith"]


def test_the_field_is_boxed_on_the_label_and_name_lines():
    md = _run({1: [_line("Copy to:", 100.0), _line("A B Smith", 100.0 + STEP)]})
    assert md.fields["closing_counsel"].bbox[1] == 100.0
    assert md.fields["closing_counsel"].bbox[3] == 100.0 + STEP + 12 * 1.15


def test_no_label_means_no_field_and_nothing_unverified():
    md = _run({1: [_line("A B Smith", 100.0)]})
    assert md.fields == {} and md.unverified == []


def test_a_label_with_no_names_sets_nothing():
    assert _names(_run({1: [_line("Copy to:", 100.0)]})) is None


def test_the_copy_labels_are_all_taken_in_any_case():
    for label in ("Copy to:", "Copy for:", "Copy to counsel:", "Copy:", "COPY TO:", "Copy for counsel:"):
        assert _names(_run({1: [_line(f"{label} X Y", 100.0)]})) == ["X Y"], label


def test_a_plain_counsel_label_counts_only_after_a_solicitors_label():
    before = _run({1: [_line("Counsel: A B Smith", 100.0)]})
    after = _run({1: [_line("Solicitors:", 100.0), _line("Counsel: A B Smith", 200.0)]})
    assert _names(before) is None
    assert _names(after) == ["A B Smith"]


def test_a_plain_counsel_label_counts_after_the_delivery_notice():
    md = _run({1: [_line(DELIVERED, 100.0), _line("Counsel: A B Smith", 200.0)]})
    assert _names(md) == ["A B Smith"]


def test_the_solicitor_label_may_be_singular_and_indented():
    md = _run({1: [_line("  Solicitor for the plaintiff", 100.0), _line("Counsel: A B Smith", 200.0)]})
    assert _names(md) == ["A B Smith"]


def test_a_copy_label_counts_without_a_solicitors_label():
    assert _names(_run({1: [_line("Copy to: A", 100.0)]})) == ["A"]


def test_the_solicitors_state_carries_to_later_pages():
    md = _run({1: [_line("Solicitors:", 100.0)], 2: [_line("Counsel: A B Smith", 100.0)]})
    assert _names(md) == ["A B Smith"]


def test_counsel_solicitors_keeps_only_barristers():
    md = _run({1: [_line("Counsel/Solicitors:", 100.0), _line("Smith & Co, Auckland", 100.0 + STEP),
                   _line("A B Jones, Barrister, Auckland", 100.0 + 2 * STEP), _line("C D Brown QC", 100.0 + 3 * STEP),
                   _line("E F Green KC", 100.0 + 4 * STEP)]})
    assert _names(md) == ["A B Jones, Barrister, Auckland", "C D Brown QC", "E F Green KC"]


def test_barristers_in_the_plural_count_and_a_word_inside_another_does_not():
    md = _run({1: [_line("Counsel / Solicitors:", 100.0), _line("Smith, Barristers", 100.0 + STEP),
                   _line("Barristerly Co", 100.0 + 2 * STEP), _line("XQCY", 100.0 + 3 * STEP)]})
    assert _names(md) == ["Smith, Barristers"]


def test_a_second_label_ends_the_first_block_and_adds_its_names():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line("Copy to:", 100.0 + 2 * STEP),
                   _line("B", 100.0 + 3 * STEP)]})
    assert _names(md) == ["A", "B"]


def test_names_gather_across_pages_in_order():
    md = _run({1: [_line("Copy to: A", 100.0)], 2: [_line("Copy to: B", 100.0)]})
    assert _names(md) == ["A", "B"]


def test_another_label_line_ends_the_block():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line("Hearing: 1 May", 100.0 + 2 * STEP)]})
    assert _names(md) == ["A"]


def test_a_numbered_line_ends_the_block():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line("1 A footnote", 100.0 + 2 * STEP)]})
    assert _names(md) == ["A"]


def test_a_line_starting_with_a_digit_and_no_space_does_not_end_the_block():
    md = _run({1: [_line("Copy to:", 100.0), _line("2nd floor", 100.0 + STEP)]})
    assert _names(md) == ["2nd floor"]


def test_the_running_footer_ends_the_block():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line(FOOTER, 100.0 + STEP + 13.8 + 17.0)]})
    assert _names(md) == ["A"]


def test_an_inline_name_takes_only_hanging_indent_lines():
    md = _run({1: [_line("Copy to: A B Smith", 100.0), _line("Auckland", 100.0 + STEP, x0=130.0),
                   _line("C D Jones", 100.0 + 2 * STEP, x0=105.0)]})
    assert _names(md) == ["A B Smith", "Auckland"]


def test_a_line_just_past_five_points_right_of_the_label_continues_an_inline_name():
    inside = _run({1: [_line("Copy to: A", 100.0), _line("B", 100.0 + STEP, x0=105.0)]})
    past = _run({1: [_line("Copy to: A", 100.0), _line("B", 100.0 + STEP, x0=105.5)]})
    assert _names(inside) == ["A"]
    assert _names(past) == ["A", "B"]


def test_with_no_inline_name_a_line_at_the_labels_edge_is_a_name():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP, x0=100.0)]})
    assert _names(md) == ["A"]


def test_the_gap_limit_is_one_and_a_half_line_heights():
    near = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + 13.8 + 20.0)]})
    far = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + 13.8 + 21.0)]})
    assert _names(near) == ["A"]
    assert _names(far) is None


def test_the_gap_limit_is_never_under_six_points():
    tiny = word("Copy to:", 100.0, 100.0, size=2.0, width=24.0)
    md = _run({1: [tiny, _line("A", 100.0 + 2.3 + 5.5)]})
    assert _names(md) == ["A"]


def test_names_are_stripped_and_blank_entries_after_a_label_are_kept_out():
    md = _run({1: [_line("Copy to:  ", 100.0), _line("  A B  ", 100.0 + STEP)]})
    assert _names(md) == ["A B"]


def test_a_footer_beside_a_page_does_not_end_another_pages_block():
    md = _run({1: [_line(FOOTER, 700.0)], 2: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP)]})
    assert _names(md) == ["A"]


# gaps found by mutation


def test_a_space_may_come_before_the_colon_of_a_closing_label():
    assert _names(_run({1: [_line("Copy to : A", 100.0)]})) == ["A"]
    assert _names(_run({1: [_line("Copy to :A", 100.0)]})) == ["A"]


def test_a_label_like_line_is_one_capital_then_one_to_thirty_more_characters_and_a_colon():
    def after(text):
        return _names(_run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line(text, 100.0 + 2 * STEP)]}))
    assert after("Ab: x") == ["A"]
    assert after("A: x") == ["A", "A: x"]
    assert after("A" + "b" * 30 + ": x") == ["A"]
    assert after("A" + "b" * 31 + ": x") == ["A", "A" + "b" * 31 + ": x"]


def test_a_label_like_line_may_hold_spaces_and_slashes():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line("Counsel for B/C: x", 100.0 + 2 * STEP)]})
    assert _names(md) == ["A"]


def test_a_multi_digit_number_opens_a_footnote_line_and_ends_the_block():
    md = _run({1: [_line("Copy to:", 100.0), _line("A", 100.0 + STEP), _line("12 A footnote", 100.0 + 2 * STEP)]})
    assert _names(md) == ["A"]


def test_the_gap_is_measured_from_the_line_just_above_not_from_the_label():
    label = _line("Copy to:", 100.0)
    tiny = word("tiny", 100.0, 100.0 + STEP, size=2.0, width=24.0)
    after_tiny = tiny.bbox[3]
    md = _run({1: [label, tiny, _line("far", after_tiny + 10.0)]})
    assert _names(md) == ["tiny"]


def test_lines_read_as_names_are_not_read_again_as_labels():
    md = _run({1: [_line("Copy to:", 100.0), _line("Solicitors for X", 100.0 + STEP),
                   _line("Counsel: B", 100.0 + 2 * STEP + 40.0)]})
    assert _names(md) == ["Solicitors for X"]



def test_a_fax_line_stays_with_the_counsel_name_above_it():
    md = _run({1: [_line("Solicitors:", 100.0), _line("Counsel: A B Smith, Auckland", 200.0),
                   _line("Fax: (09) 303-2018", 200.0 + STEP, x0=185.0)]})
    assert _names(md) == ["A B Smith, Auckland Fax: (09) 303-2018"]


def test_a_to_block_is_read_like_a_counsel_block():
    md = _run({1: [_line("Solicitors:", 100.0), _line("To: D K Rupa, Auckland", 200.0)]})
    assert _names(md) == ["D K Rupa, Auckland"]


def test_a_counsel_label_low_on_the_page_counts_before_any_solicitors_label():
    md = _run({1: [_line("Counsel: A B Smith", 700.0)]}, heights={1: 842.0})
    assert _names(md) == ["A B Smith"]
    assert _names(_run({1: [_line("Counsel: A B Smith", 300.0)]}, heights={1: 842.0})) is None
