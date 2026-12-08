"""Inline markup in `nzcaseparse.markdown`: emphasis, bold, block quotes, escapes and footnote markers."""
import random
from html.parser import HTMLParser

import pytest

from nzcaseparse.markdown import render_markdown
from tests.markdown_helpers import _doc, _para, _marker, _footnote, _heading, _runs


# ── bold ─────────────────────────────────────────────────────────────────
#
# The JSON records `bold_runs` (same shape as `italic_runs`) on paragraphs,
# footnotes, headings, ToC entries and the order banner. Bold, italic and
# their combinations are checked two ways: exact strings for the syntax
# agreed for the output (`**bold**`, `*italic*`, `***both***`, italic nested
# inside bold as `**a *b* c**` -- asterisks only, never underscores), and
# by rendering through a real CommonMark implementation (markdown-it-py)
# and reading the styles back, so the nesting is proven valid by something
# other than this module's own idea of what valid looks like.

def _render_inline_styles(md_text: str) -> list[tuple[str, bool, bool]]:
    """(char, bold, italic) for every non-whitespace character of `md_text`
    once a CommonMark renderer has parsed it. Whitespace is skipped
    deliberately: emphasis markers move inward past leading/trailing
    spaces (Markdown won't open `* x` or close `x *`), so a space's own
    style is legitimately not preserved -- what matters is which VISIBLE
    characters end up bold/italic."""
    markdown_it = pytest.importorskip("markdown_it")
    html = markdown_it.MarkdownIt().renderInline(md_text)

    class Collector(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.bold = self.italic = 0
            self.chars: list[tuple[str, bool, bool]] = []

        def handle_starttag(self, tag, attrs):
            self.bold += tag == "strong"
            self.italic += tag == "em"

        def handle_endtag(self, tag):
            self.bold -= tag == "strong"
            self.italic -= tag == "em"

        def handle_data(self, data):
            self.chars += [(c, self.bold > 0, self.italic > 0) for c in data if not c.isspace()]

    collector = Collector()
    collector.feed(html)
    return collector.chars


def _paragraph_line(md: str, number: str) -> str:
    prefix = f"[{number}]\t"
    return next(line for line in md.splitlines() if line.startswith(prefix))[len(prefix):]


# ── italics ───────────────────────────────────────────────────────────────

def test_italic_run_rendered_as_markdown_emphasis():
    text = "As held in Smith v Jones, the appeal succeeds."
    start = text.index("Smith v Jones")
    end = start + len("Smith v Jones")
    doc = _doc(paragraphs=[_para(
        "1", text,
        italic_runs=[{"start": start, "end": end, "text": "Smith v Jones", "boxes": []}],
    )])
    md = render_markdown(doc)
    assert "*Smith v Jones*" in md


def test_italic_run_and_footnote_marker_together():
    text = "As held in Smith v Jones, the appeal succeeds."
    start = text.index("Smith v Jones")
    end = start + len("Smith v Jones")
    doc = _doc(
        paragraphs=[_para(
            "1", text, marker_ids=["m1"],
            italic_runs=[{"start": start, "end": end, "text": "Smith v Jones", "boxes": []}],
        )],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "Citation detail.", referenced_by=["m1"])],
    )
    md = render_markdown(doc)
    assert "*Smith v Jones*, the appeal succeeds.[^1]" in md


# ── block quotes ─────────────────────────────────────────────────────────

def test_quote_at_end_of_paragraph_leaves_no_doubled_blank_lines():
    """A quote running to the end of a paragraph's text (the common case --
    the quoted material is the paragraph's last sentence) must not leave a
    stray extra blank line before whatever follows, e.g. the next heading."""
    doc = _doc(
        paragraphs=[_para("1", "The Judge concluded: Rights must be respected.",
                           quotes=[{"text": "Rights must be respected.", "boxes": []}])],
        headings=[_heading("Result", "2")],
    )
    doc["paragraphs"].append(_para("2", "Appeal dismissed."))
    md = render_markdown(doc)
    assert "\n\n\n\n" not in md


def test_quote_renders_as_blockquote_splitting_paragraph():
    text = "The court stated: Rights must be respected. That concluded the point."
    doc = _doc(paragraphs=[_para(
        "1", text, quotes=[{"text": "Rights must be respected.", "boxes": []}],
    )])
    md = render_markdown(doc)
    assert "The court stated:" in md
    assert "> Rights must be respected." in md
    assert "That concluded the point." in md


def test_quote_with_internal_italic_applies_emphasis():
    quote_text = "As in Smith v Jones, rights prevail."
    text = f"The court quoted: {quote_text}"
    q_start = text.index("Smith v Jones")
    q_end = q_start + len("Smith v Jones")
    doc = _doc(paragraphs=[_para(
        "1", text,
        quotes=[{"text": quote_text, "boxes": []}],
        italic_runs=[{"start": q_start, "end": q_end, "text": "Smith v Jones", "boxes": []}],
    )])
    md = render_markdown(doc)
    assert "> As in *Smith v Jones*, rights prevail." in md


def test_bold_run_rendered_as_strong_emphasis():
    text = "The Court held that Smith was liable."
    doc = _doc(paragraphs=[_para("1", text, bold_runs=_runs(text, "Smith"))])
    assert "[1]\tThe Court held that **Smith** was liable." in render_markdown(doc)


def test_bold_run_in_footnote_rendered():
    text = "See Smith v Jones at 12."
    doc = _doc(
        paragraphs=[_para("1", "Body.", marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, 5)],
        footnotes=[_footnote(1, text, referenced_by=["m1"], bold_runs=_runs(text, "at 12"))],
    )
    assert "[^1]: See Smith v Jones **at 12**." in render_markdown(doc)


def test_bold_run_inside_block_quote_rendered():
    quote = "Rights must be respected."
    text = f"The court stated: {quote}"
    doc = _doc(paragraphs=[_para(
        "1", text, quotes=[{"text": quote, "boxes": []}],
        bold_runs=_runs(text, "must"),
    )])
    assert "> Rights **must** be respected." in render_markdown(doc)


def test_span_that_is_both_bold_and_italic_renders_triple_asterisk():
    text = "As held in Smith v Jones, the appeal succeeds."
    runs = _runs(text, "Smith v Jones")
    doc = _doc(paragraphs=[_para("1", text, italic_runs=runs, bold_runs=runs)])
    assert "[1]\tAs held in ***Smith v Jones***, the appeal succeeds." in render_markdown(doc)


def test_italic_part_of_a_bold_span_nests_inside_the_bold():
    """The motivating case: a bold heading-like run with a case name in it.
    The reader must be able to see exactly which words are italic."""
    text = "The Erceg test applies"
    doc = _doc(paragraphs=[_para(
        "1", text, italic_runs=_runs(text, "Erceg"), bold_runs=_runs(text, "The Erceg test"),
    )])
    md = render_markdown(doc)
    assert "[1]\t**The *Erceg* test** applies" in md
    assert _render_inline_styles(_paragraph_line(md, "1")) == (
        [(c, True, False) for c in "The"] + [(c, True, True) for c in "Erceg"]
        + [(c, True, False) for c in "test"] + [(c, False, False) for c in "applies"]
    )


def test_bold_and_italic_runs_that_only_partly_overlap_still_nest_validly():
    """bold covers "aaaaa bbbbb", italic covers "bbbbb ccccc": neither
    contains the other, so the renderer must close and reopen one of them
    rather than cross the tags (which CommonMark would read as literal
    asterisks)."""
    text = "aaaaa bbbbb ccccc"
    doc = _doc(paragraphs=[_para(
        "1", text, bold_runs=_runs(text, "aaaaa bbbbb"), italic_runs=_runs(text, "bbbbb ccccc"),
    )])
    styled = _render_inline_styles(_paragraph_line(render_markdown(doc), "1"))
    assert styled == (
        [(c, True, False) for c in "aaaaa"] + [(c, True, True) for c in "bbbbb"]
        + [(c, False, True) for c in "ccccc"]
    )


def test_emphasis_markers_sit_inside_surrounding_whitespace():
    """`* Erceg *` is not emphasis in Markdown (a marker touching a space on
    its inner side never opens/closes), so the markers must move inward
    past the space that the PDF's run happened to include. The space itself
    stays where it was."""
    text = "See  Erceg v Erceg  in the Court."
    doc = _doc(paragraphs=[_para(
        "1", text,
        italic_runs=[{"start": 4, "end": 19, "text": " Erceg v Erceg ", "boxes": []}],
        bold_runs=[{"start": 19, "end": 27, "text": " in the ", "boxes": []}],
    )])
    md = render_markdown(doc)
    assert "[1]\tSee  *Erceg v Erceg*  **in the** Court." in md


def test_run_covering_only_whitespace_produces_no_markers():
    text = "One  two."
    doc = _doc(paragraphs=[_para("1", text, bold_runs=[
        {"start": 3, "end": 5, "text": "  ", "boxes": []},
    ])])
    assert "[1]\tOne  two." in render_markdown(doc)


def test_random_bold_italic_runs_survive_a_commonmark_round_trip():
    """Seeded fuzz: random bold and italic runs (nested, disjoint or only
    partly overlapping) over random words-and-spaces text must come back
    from a real CommonMark renderer with exactly the same visible characters
    bold/italic as the JSON said. Catches any nesting/adjacency case the
    hand-written examples above missed (delimiter runs like `****`, the
    rule-of-3, runs that touch, runs with edge whitespace).

    Run boundaries fall on word boundaries, as a font change does in a real
    PDF. A style that toggles in the MIDDLE of a word (`d***b`) can't be
    expressed reliably with asterisks alone -- CommonMark can't tell which of
    the adjacent delimiters close and which open -- see MARKDOWN_ANOMALIES.md."""
    pytest.importorskip("markdown_it")
    rng = random.Random(20260919)

    def random_text() -> tuple[str, list[int]]:
        text, bounds = "", {0}
        for _ in range(rng.randint(2, 7)):
            if text:
                text += " " * rng.choice([1, 1, 1, 2])
                bounds.add(len(text))
            text += "".join(rng.choice("abcde") for _ in range(rng.randint(1, 5)))
            bounds.add(len(text))
        text += rng.choice(["", " "])  # trailing whitespace inside/after a run
        bounds.add(len(text))
        return text, sorted(bounds)

    def random_runs(bounds: list[int]) -> list[tuple[int, int]]:
        k = rng.choice([0, 2, 2, 4, 4])
        cuts = sorted(rng.sample(bounds, k=min(k, len(bounds) - len(bounds) % 2)))
        return list(zip(cuts[0::2], cuts[1::2]))

    for _ in range(1000):
        text, bounds = random_text()
        bold, italic = random_runs(bounds), random_runs(bounds)

        def to_json(spans):
            return [{"start": s, "end": e, "text": text[s:e], "boxes": []} for s, e in spans]

        doc = _doc(paragraphs=[_para("1", text, bold_runs=to_json(bold), italic_runs=to_json(italic))])
        md_line = _paragraph_line(render_markdown(doc), "1")
        expected = [
            (c, any(s <= i < e for s, e in bold), any(s <= i < e for s, e in italic))
            for i, c in enumerate(text) if not c.isspace()
        ]
        assert _render_inline_styles(md_line) == expected, (text, bold, italic, md_line)


# ── literal asterisks in the text ────────────────────────────────────────
#
# Real NZSC text carries literal `*` (a formula in 2022-NZSC-113:
# "[Net Funding Amount]*[Tax Rate]"). Left bare, a pair of them would be
# read as italics the PDF never had. Escaped as `\*` they render as a plain
# star -- the raw Markdown differs from the JSON text by that backslash
# only (documented in the module docstring).

def test_literal_asterisk_in_paragraph_is_escaped():
    text = "Fee: [Net Funding Amount]*[Tax Rate] and 2 * T min."
    doc = _doc(paragraphs=[_para("1", text)])
    assert r"[Net Funding Amount]\*[Tax Rate] and 2 \* T min." in render_markdown(doc)


def test_escaped_asterisks_do_not_become_emphasis_when_rendered():
    """Two bare stars in one paragraph would italicise everything between
    them; escaped, a CommonMark renderer must show plain text and both stars."""
    markdown_it = pytest.importorskip("markdown_it")
    text = "a*b and c*d"
    md_line = _paragraph_line(render_markdown(_doc(paragraphs=[_para("1", text)])), "1")
    html = markdown_it.MarkdownIt().renderInline(md_line)
    assert "<em>" not in html
    assert html == "a*b and c*d"


def test_literal_asterisk_is_escaped_in_footnotes_and_headings_too():
    doc = _doc(
        paragraphs=[_para("1", "Body.", marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, 5)],
        footnotes=[_footnote(1, "See 2 * T min.", referenced_by=["m1"])],
        headings=[_heading("Step 1*", "1")],
    )
    md = render_markdown(doc)
    assert r"[^1]: See 2 \* T min." in md
    assert "## Step 1\\*\n" in md


def test_literal_asterisk_inside_an_italic_run_is_escaped_and_stays_italic():
    text = "See Smith* v Jones here."
    doc = _doc(paragraphs=[_para("1", text, italic_runs=_runs(text, "Smith* v Jones"))])
    assert "[1]\t" + r"See *Smith\* v Jones* here." in render_markdown(doc)


# ── footnote markers on quote boundaries ─────────────────────────────────

def test_marker_at_quote_start_is_owned_by_the_lead_in_and_printed_once():
    """Real shape (2024-NZSC-10 [4]): "As the Court of Appeal said:⁵" then
    the block quote. The marker's offset is exactly where the quote starts,
    which is also exactly where the lead-in ends -- it belongs to the lead-in
    (the PDF prints the number after the colon), not to both."""
    lead_in = "The court said: "
    quote = "Rights must be respected."
    doc = _doc(
        paragraphs=[_para("1", lead_in + quote, marker_ids=["m1"], quotes=[{"text": quote, "boxes": []}])],
        footnote_markers=[_marker("m1", 1, len(lead_in))],
        footnotes=[_footnote(1, "At [7].", referenced_by=["m1"])],
    )
    body = render_markdown(doc).partition("[^1]:")[0]
    assert body.count("[^1]") == 1
    assert "[1]\tThe court said: [^1]\n\n> Rights must be respected." in body


def test_marker_at_quote_end_stays_with_the_quote():
    quote = "Rights must be respected."
    text = f"The court said: {quote}"
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1"], quotes=[{"text": quote, "boxes": []}])],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "At [7].", referenced_by=["m1"])],
    )
    body = render_markdown(doc).partition("[^1]:")[0]
    assert body.count("[^1]") == 1
    assert "> Rights must be respected.[^1]" in body


def test_marker_at_paragraph_start_is_still_placed():
    doc = _doc(
        paragraphs=[_para("1", "Text.", marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, 0)],
        footnotes=[_footnote(1, "Note.", referenced_by=["m1"])],
    )
    assert "[1]\t[^1]Text." in render_markdown(doc)


def test_marker_at_start_of_a_paragraph_that_opens_with_a_quote_lands_in_the_quote():
    quote = "Rights must be respected."
    doc = _doc(
        paragraphs=[_para("1", quote, marker_ids=["m1"], quotes=[{"text": quote, "boxes": []}])],
        footnote_markers=[_marker("m1", 1, 0)],
        footnotes=[_footnote(1, "Note.", referenced_by=["m1"])],
    )
    body = render_markdown(doc).partition("[^1]:")[0]
    assert body.count("[^1]") == 1
    assert "> [^1]Rights must be respected." in body


# ── runs the parser could not locate in the text ────────────────────────

def test_run_without_offsets_is_skipped_not_guessed():
    """Real shape (2024-NZSC-113 [10]): the paragraph number `[10]` is bold in
    the PDF but isn't part of the paragraph's `.text`, so `bold_runs_json`
    records the run with its text and boxes but no `start`/`end`. The
    renderer must leave the text plain -- never guess a position, never
    crash."""
    text = "The appeal is allowed."
    unlocated = {"text": "[10]", "boxes": [{"page": 4, "bbox": (113.4, 163.7, 133.4, 177.0)}]}
    doc = _doc(
        paragraphs=[_para("10", text, bold_runs=[unlocated], italic_runs=[dict(unlocated, text="allowed")])],
        headings=[_heading("Result", "10", bold_runs=[unlocated])],
    )
    md = render_markdown(doc)
    assert "[10]\tThe appeal is allowed." in md
    assert "## Result\n" in md


# ── other text CommonMark would silently rewrite ────────────────────────
#
# Found by `checks/markdown_roundtrip.py` on the real NZSC corpus: text that
# is legal Markdown syntax and so gets consumed or restyled when rendered.
# Same principle as the literal-asterisk escape -- the visible text must
# come back exactly as the JSON has it.

def test_pinpoint_like_bracket_paren_is_not_turned_into_a_link():
    """"at [50](b)" is a real NZ pinpoint (para 50, sub-para (b)); CommonMark
    reads `[50](b)` as a link to "b" and the "(b)" disappears from the text."""
    text = "See above at [50](b) and [79](a)."
    md_line = _paragraph_line(render_markdown(_doc(paragraphs=[_para("1", text)])), "1")
    assert "".join(c for c, _, _ in _render_inline_styles(md_line)) == "Seeaboveat[50](b)and[79](a)."


def test_angle_bracketed_url_keeps_its_brackets():
    """`<https://…>` is an autolink in CommonMark: the brackets vanish and
    the URL becomes a link. Real footnote text (2024-NZSC-130)."""
    text = "See Te Aka Māori Dictionary “ahu” <https://maoridictionary.co.nz/>."
    md_line = _paragraph_line(render_markdown(_doc(paragraphs=[_para("1", text)])), "1")
    rendered = "".join(c for c, _, _ in _render_inline_styles(md_line))
    assert rendered == "SeeTeAkaMāoriDictionary“ahu”<https://maoridictionary.co.nz/>."


def test_punctuation_only_run_between_letters_is_not_wrapped_in_markers():
    """Real shape (2024-NZSC-26 [105]): a lone italic "." straight after a
    word. `different*.* It` can't open emphasis (opener after a letter,
    before punctuation), so CommonMark prints the asterisks literally --
    worse than losing the styling of one full stop."""
    text = "Policy 11 is different. It is directive."
    dot = text.index(".")
    doc = _doc(paragraphs=[_para("1", text, italic_runs=[{"start": dot, "end": dot + 1, "text": ".", "boxes": []}])])
    assert "[1]\tPolicy 11 is different. It is directive." in render_markdown(doc)


def test_run_edge_punctuation_that_cannot_be_flanked_is_left_unstyled_but_words_stay_styled():
    """A quote mark jammed against a letter on the outside (`word"Quote"tail`)
    can't carry an emphasis marker; the letters inside still can."""
    text = 'word"Quote"tail'
    start = text.index('"')
    doc = _doc(paragraphs=[_para("1", text, italic_runs=[
        {"start": start, "end": len('word"Quote"'), "text": '"Quote"', "boxes": []},
    ])])
    md_line = _paragraph_line(render_markdown(doc), "1")
    assert _render_inline_styles(md_line) == (
        [(c, False, False) for c in 'word"'] + [(c, False, True) for c in "Quote"]
        + [(c, False, False) for c in '"tail']
    )


def test_run_edge_punctuation_is_kept_where_markdown_can_flank_it():
    """Same quoted run, but with spaces around it: the quote marks are part
    of the italic span, exactly as the PDF has it."""
    text = 'see "Quote" now'
    doc = _doc(paragraphs=[_para("1", text, italic_runs=_runs(text, '"Quote"'))])
    assert '[1]\tsee *"Quote"* now' in render_markdown(doc)


def test_random_runs_with_punctuation_keep_every_word_styled_and_all_text_intact():
    """Fuzz again, now with words that start/end with punctuation and run
    boundaries wherever letters meet punctuation. Where an edge punctuation
    mark can't be flanked, its own styling may be dropped (see above) -- but
    the text must come back character for character, and every letter/digit
    must carry exactly the style the JSON gave it. Nested and disjoint runs
    only: two runs that partly overlap AND split a word at its punctuation
    (`j|-k`) need a marker no renderer can flank -- MARKDOWN_ANOMALIES.md."""
    pytest.importorskip("markdown_it")
    rng = random.Random(7)
    pieces = ["ab", "cde", "(f)", '"gh"', "i.", "[12]", "j-k", "l,", "m"]

    for _ in range(800):
        words = [rng.choice(pieces) for _ in range(rng.randint(2, 6))]
        text, bounds = "", {0}
        for w in words:
            if text:
                text += " "
                bounds.add(len(text))
            for ch in w:
                # a font change can land wherever letters meet punctuation, not just at spaces
                if text and not text[-1].isspace() and text[-1].isalnum() != ch.isalnum():
                    bounds.add(len(text))
                text += ch
            bounds.add(len(text))
        bounds = sorted(bounds)

        def runs(k):
            cuts = sorted(rng.sample(bounds, k=min(k, len(bounds) - len(bounds) % 2)))
            return list(zip(cuts[0::2], cuts[1::2]))

        bold, italic = runs(rng.choice([0, 2, 2])), runs(rng.choice([0, 2, 2]))
        if any(bs < is_ < be < ie or is_ < bs < ie < be for bs, be in bold for is_, ie in italic):
            continue  # partly-overlapping runs are the other fuzz test's job (word boundaries only)

        def to_json(spans):
            return [{"start": s, "end": e, "text": text[s:e], "boxes": []} for s, e in spans]

        doc = _doc(paragraphs=[_para("1", text, bold_runs=to_json(bold), italic_runs=to_json(italic))])
        md_line = _paragraph_line(render_markdown(doc), "1")
        got = _render_inline_styles(md_line)
        want = [
            (c, any(s <= i < e for s, e in bold), any(s <= i < e for s, e in italic))
            for i, c in enumerate(text) if not c.isspace()
        ]
        assert [c for c, _, _ in got] == [c for c, _, _ in want], (text, bold, italic, md_line)
        for (c, gb, gi), (_, wb, wi) in zip(got, want):
            if c.isalnum():
                assert (gb, gi) == (wb, wi), (text, bold, italic, md_line)


# ── escapes, quote lookup, flanking and marker placement, pinned exactly ──

def test_a_title_escapes_asterisks_angle_brackets_and_link_openers():
    doc = _doc(metadata={"parties": [{"name": "A*B <C> [1](x)", "role": "X"}]})
    assert "# A\\*B \\<C> [1\\](x)\n" in render_markdown(doc)


def test_a_quote_that_is_not_in_the_text_is_skipped_and_later_quotes_still_render():
    text = "Lead. Quoted words. Tail."
    doc = _doc(paragraphs=[_para("1", text, quotes=[{"text": "no such words"}, {"text": "Quoted words."}])])
    assert "> Quoted words." in render_markdown(doc)


def test_the_same_quote_twice_in_a_paragraph_is_two_blocks_each_found_after_the_last():
    doc = _doc(paragraphs=[_para("1", "AA bb AA", quotes=[{"text": "AA"}, {"text": "AA"}])])
    md = render_markdown(doc)
    assert md.count("AA") == 2
    assert "> AA\n\n bb \n\n> AA" in md


def test_run_starting_with_a_symbol_after_a_letter_leaves_the_symbol_unstyled():
    text = "a$bc"
    doc = _doc(paragraphs=[_para("1", text, italic_runs=_runs(text, "$bc"))])
    assert _paragraph_line(render_markdown(doc), "1") == "a$*bc*"


def test_run_starting_with_punctuation_after_punctuation_keeps_its_markers():
    text = "see.(Smith)"
    doc = _doc(paragraphs=[_para("1", text, italic_runs=_runs(text, "(Smith)"))])
    assert _paragraph_line(render_markdown(doc), "1") == "see.*(Smith)*"


def test_run_starting_with_punctuation_at_the_start_of_the_text_keeps_its_markers():
    text = "(Smith) said"
    doc = _doc(paragraphs=[_para("1", text, italic_runs=_runs(text, "(Smith)"))])
    assert _paragraph_line(render_markdown(doc), "1") == "*(Smith)* said"


def test_whitespace_covered_by_only_part_of_a_gap_is_not_bridged():
    runs = [{"start": 0, "end": 2}, {"start": 3, "end": 4}]
    doc = _doc(paragraphs=[_para("1", "a  b", italic_runs=runs)])
    assert _paragraph_line(render_markdown(doc), "1") == "*a*  *b*"


def test_two_markers_at_one_offset_are_both_printed_in_order():
    doc = _doc(
        paragraphs=[_para("1", "Point.", marker_ids=["m1", "m2"])],
        footnote_markers=[_marker("m1", 1, 6), _marker("m2", 2, 6)],
        footnotes=[_footnote(1, "A."), _footnote(2, "B.")],
    )
    assert _paragraph_line(render_markdown(doc), "1") == "Point.[^1][^2]"
