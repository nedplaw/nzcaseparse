from nzcaseparse.layout import Line
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.parties import parse_parties
from nzcaseparse.metadata.party_roles import (
    RolesToFill, backfill_party_roles, fill_roles_from_counsel, find_parties_needing_roles)
from tests.factories import word

NAME_X = 250.0
KEYWORD_X = 181.0


def _lines(*rows, pitch=14.0):
    """Lines from rows: a text at the name column, or a (text, x0) pair."""
    lines, top = [], 100.0
    for row in rows:
        text, x0 = (row, NAME_X) if isinstance(row, str) else row
        lines.append(Line(page=1, elements=[word(text, x0, top, width=len(text) * 6)]))
        top += pitch
    return lines


def _find(*rows):
    lines = _lines(*rows)
    return find_parties_needing_roles(lines, parse_parties(lines)), lines


# -- find_parties_needing_roles ------------------------------------------------

def test_parties_the_parser_found_are_returned_as_they_are_with_nothing_to_fill():
    (parties, used, roles), lines = _find(("BETWEEN ALPHA LIMITED", KEYWORD_X), "Appellant")
    assert parties == [{"name": "ALPHA LIMITED", "role": "Appellant"}]
    assert [line.text for line in used] == ["ALPHA LIMITED", "Appellant"] and roles is None


def test_a_pending_group_becomes_one_party_with_no_role_to_be_filled_from_counsel():
    (parties, used, roles), lines = _find(("Re ALPHA LIMITED", KEYWORD_X))
    assert parties == [{"name": "ALPHA LIMITED", "role": ""}]
    assert [line.text for line in used] == ["ALPHA LIMITED"]
    assert roles == RolesToFill(boundary=1, side_one=True, side_two=False)


def test_a_pending_groups_name_lines_are_joined_with_spaces():
    (parties, _, _), _ = _find(("Re ALPHA", KEYWORD_X), "LIMITED")
    assert parties[0]["name"] == "ALPHA LIMITED"


def test_a_bare_v_with_no_roles_needs_both_sides_filled_with_its_boundary():
    (parties, used, roles), lines = _find("ALPHA LIMITED", "v", "BETA LIMITED")
    assert [(p["name"], p["role"]) for p in parties] == [("ALPHA LIMITED", ""), ("BETA LIMITED", "")]
    assert roles == RolesToFill(boundary=1, side_one=True, side_two=True)


def test_a_bare_v_with_one_role_printed_needs_only_the_other_side():
    (_, _, roles), _ = _find("ALPHA LIMITED", "v", "BETA LIMITED", "Respondent")
    assert roles == RolesToFill(boundary=1, side_one=True, side_two=False)


def test_a_bare_v_with_both_roles_printed_needs_nothing():
    (parties, _, roles), _ = _find("ALPHA LIMITED", "Appellant", "v", "BETA LIMITED", "Respondent")
    assert roles is None and [p["role"] for p in parties] == ["Appellant", "Respondent"]


def test_with_no_parties_at_all_there_is_nothing_to_return():
    (parties, used, roles), _ = _find("Some heading")
    assert (parties, used, roles) == ([], [], None)


def test_the_bare_v_is_not_tried_when_a_pending_group_was_found():
    (parties, _, roles), _ = _find(("Re ALPHA LIMITED", KEYWORD_X), "v", "BETA LIMITED")
    assert [p["name"] for p in parties] == ["ALPHA LIMITED"] and roles.boundary == 1


# -- backfill_party_roles ---------------------------------------------------------

def _pair(first="ALPHA LIMITED", second="BETA LIMITED", first_role="", second_role=""):
    return [{"name": first, "role": first_role}, {"name": second, "role": second_role}]


def test_each_side_takes_the_next_distinct_role_word_from_the_counsel_lines():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["A Smith for Appellant", "B Jones for Respondent"])
    assert [p["role"] for p in parties] == ["Appellant", "Respondent"]
    assert all("role_inferred" not in p for p in parties)


def test_the_role_is_the_word_as_printed_in_the_counsel_line():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["A Smith for the APPELLANT", "B Jones for Crown"])
    assert [p["role"] for p in parties] == ["APPELLANT", "Crown"]


def test_a_repeated_or_plural_role_word_is_the_same_side():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True),
                         ["A Smith for Appellant", "B Jones for remaining Appellants", "C Lee for Crown"])
    assert [p["role"] for p in parties] == ["Appellant", "Crown"]


def test_interested_party_and_parties_are_one_role():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True),
                         ["A Smith for Interested Party", "B Jones for Interested Parties", "C Lee for Respondent"])
    assert [p["role"] for p in parties] == ["Interested Party", "Respondent"]


def test_the_role_words_are_found_in_each_counsel_line_in_document_order():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["for Applicant and Respondent"])
    assert [p["role"] for p in parties] == ["Applicant", "Respondent"]


def test_every_party_on_a_side_gets_its_sides_role():
    parties = [{"name": n, "role": ""} for n in ("A", "B", "C")]
    backfill_party_roles(parties, RolesToFill(2, True, True), ["x for Appellants", "y for Respondent"])
    assert [p["role"] for p in parties] == ["Appellants", "Appellants", "Respondent"]


def test_with_no_role_in_counsel_the_default_is_used_and_flagged_as_inferred():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["A Smith in person"])
    assert [(p["role"], p["role_inferred"]) for p in parties] == [("Appellant", True), ("Respondent", True)]


def test_the_first_sides_default_can_be_overridden():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), [], side_one_default="Applicant")
    assert parties[0]["role"] == "Applicant"


def test_a_criminal_file_with_the_crown_first_defaults_the_other_side_to_defendant():
    for crown in ("THE KING", "THE QUEEN", "R"):
        parties = _pair(first=crown)
        backfill_party_roles(parties, RolesToFill(1, True, True), [], criminal=True)
        assert parties[1]["role"] == "Defendant"


def test_a_criminal_file_with_the_crown_named_as_the_first_sides_role_defaults_to_defendant():
    parties = _pair(first_role="Crown")
    backfill_party_roles(parties, RolesToFill(1, False, True), [], criminal=True)
    assert parties[1]["role"] == "Defendant"


def test_a_criminal_file_with_someone_else_first_still_defaults_to_respondent():
    parties = _pair(first="SMITH")
    backfill_party_roles(parties, RolesToFill(1, True, True), [], criminal=True)
    assert parties[1]["role"] == "Respondent"


def test_a_non_criminal_file_with_the_crown_first_defaults_to_respondent():
    parties = _pair(first="THE KING")
    backfill_party_roles(parties, RolesToFill(1, True, True), [], criminal=False)
    assert parties[1]["role"] == "Respondent"


def test_the_known_side_keeps_its_role_and_the_other_takes_the_next_distinct_one():
    parties = _pair(first_role="Appellant")
    backfill_party_roles(parties, RolesToFill(1, False, True), ["x for Appellant", "y for Crown"])
    assert [p["role"] for p in parties] == ["Appellant", "Crown"]


def test_a_known_second_side_is_left_out_of_the_candidates_for_the_first():
    parties = _pair(second_role="Respondent")
    backfill_party_roles(parties, RolesToFill(1, True, False), ["x for Respondent", "y for Applicant"])
    assert [p["role"] for p in parties] == ["Applicant", "Respondent"]


def test_a_known_role_matches_its_plural_in_counsel():
    parties = _pair(first_role="Appellants")
    backfill_party_roles(parties, RolesToFill(1, False, True), ["x for Appellant", "y for Respondent"])
    assert parties[1]["role"] == "Respondent"


def test_when_only_the_second_side_is_missing_it_takes_the_first_candidate():
    parties = _pair(first_role="Appellant")
    backfill_party_roles(parties, RolesToFill(1, False, True), ["y for Respondent"])
    assert parties[1]["role"] == "Respondent"


def test_when_the_first_side_found_a_candidate_the_second_takes_the_one_after_it():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["y for Respondent"])
    assert parties[0]["role"] == "Respondent" and parties[1]["role"] == "Respondent"
    assert parties[1]["role_inferred"] is True


def test_nothing_is_filled_when_neither_side_needs_it():
    parties = _pair(first_role="Appellant", second_role="Respondent")
    backfill_party_roles(parties, RolesToFill(1, False, False), ["x for Crown"])
    assert [p["role"] for p in parties] == ["Appellant", "Respondent"]


def test_a_known_side_with_no_role_of_its_own_excludes_nothing():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, False, True), ["x for Appellant"])
    assert parties[1]["role"] == "Appellant"


def test_an_unfilled_side_with_no_parties_is_skipped():
    parties = [{"name": "A", "role": ""}]
    backfill_party_roles(parties, RolesToFill(1, False, True), ["x for Appellant"])
    assert parties[0]["role"] == ""


# -- fill_roles_from_counsel ---------------------------------------------------------

def _md(court="IN THE SUPREME COURT OF NEW ZEALAND", parties=None, counsel=None, file_numbers=None):
    md = Metadata()
    if court:
        md.set("court", court)
    md.fields["parties"] = md.fields.get("parties") or _field(parties if parties is not None else _pair())
    if counsel is not None:
        md.set("counsel", counsel)
    if file_numbers is not None:
        md.set("file_number", file_numbers)
    return md


def _field(value):
    from nzcaseparse.metadata.model import Field
    return Field(value=value)


def test_roles_are_filled_in_place_from_the_counsel_field():
    md = _md(counsel=["x for Appellant", "y for Respondent"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert [p["role"] for p in md.fields["parties"].value] == ["Appellant", "Respondent"]


def test_with_no_roles_to_fill_nothing_changes():
    md = _md(counsel=["x for Crown"])
    fill_roles_from_counsel(md, [], None)
    assert [p["role"] for p in md.fields["parties"].value] == ["", ""]


def test_with_no_parties_field_nothing_happens():
    md = Metadata()
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields == {}


def test_with_no_counsel_field_the_defaults_are_used():
    md = _md()
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert [p["role"] for p in md.fields["parties"].value] == ["Appellant", "Respondent"]


def test_a_high_court_criminal_file_defaults_the_accused_to_defendant():
    md = _md(court="IN THE HIGH COURT OF NEW ZEALAND", parties=_pair(first="THE KING"), file_numbers=["CRI-2020-063-4302"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Defendant"


def test_a_criminal_file_number_in_another_court_is_not_criminal():
    md = _md(parties=_pair(first="THE KING"), file_numbers=["CRI-2020-063-4302"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Respondent"


def test_a_high_court_civil_file_is_not_criminal():
    md = _md(court="IN THE HIGH COURT OF NEW ZEALAND", parties=_pair(first="THE KING"), file_numbers=["CIV-2020-404-1"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Respondent"


def test_any_criminal_number_among_several_makes_the_file_criminal():
    md = _md(court="IN THE HIGH COURT OF NEW ZEALAND", parties=_pair(first="THE KING"),
             file_numbers=["CIV-2020-404-1", "cri-2020-063-4302"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Defendant"


def test_with_no_court_the_file_is_not_criminal():
    md = _md(court=None, parties=_pair(first="THE KING"), file_numbers=["CRI-2020-063-4302"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Respondent"


def test_an_in_the_matter_clause_makes_the_first_sides_default_applicant():
    md = _md()
    lines = _lines("IN THE MATTER OF an application")
    fill_roles_from_counsel(md, lines, RolesToFill(1, True, True))
    assert md.fields["parties"].value[0]["role"] == "Applicant"


def test_without_an_in_the_matter_clause_the_first_sides_default_is_appellant():
    md = _md()
    fill_roles_from_counsel(md, _lines("Some heading"), RolesToFill(1, True, True))
    assert md.fields["parties"].value[0]["role"] == "Appellant"


# -- cases that pin one rule each -------------------------------------------------

def test_every_role_word_a_counsel_line_can_name_is_recognised():
    for word_ in ["Appellant", "Applicant", "Respondent", "Referrer", "Crown", "Plaintiff", "Defendant", "Intervener",
                  "Interested Party", "Judgment Creditor", "Judgment Debtors"]:
        parties = _pair()
        backfill_party_roles(parties, RolesToFill(1, True, False), [f"x for {word_}"])
        assert parties[0]["role"] == word_ and "role_inferred" not in parties[0]


def test_role_words_are_matched_in_any_case():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, False), ["x for appellant"])
    assert parties[0]["role"] == "appellant"


def test_the_second_side_takes_the_second_distinct_word_not_a_later_one():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["x for Appellant", "y for Respondent", "z for Crown"])
    assert [p["role"] for p in parties] == ["Appellant", "Respondent"]


def test_only_the_side_that_needs_a_role_is_marked_inferred():
    parties = _pair(second_role="Respondent")
    backfill_party_roles(parties, RolesToFill(1, True, False), ["x for Applicant"])
    assert "role_inferred" not in parties[0] and "role_inferred" not in parties[1]


def test_two_role_words_in_one_counsel_line_are_both_read():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["for Applicant and Respondent"])
    assert all("role_inferred" not in p for p in parties)


def test_the_known_role_is_taken_from_the_first_party_of_the_second_side():
    parties = [{"name": n, "role": r} for n, r in (("A", ""), ("B", ""), ("C", "Respondent"), ("D", "Crown"))]
    backfill_party_roles(parties, RolesToFill(2, True, False), ["x for Respondent", "y for Applicant"])
    assert [p["role"] for p in parties[:2]] == ["Applicant", "Applicant"]


def test_the_crown_is_recognised_by_a_name_in_any_case():
    parties = _pair(first="The King")
    backfill_party_roles(parties, RolesToFill(1, True, True), [], criminal=True)
    assert parties[1]["role"] == "Defendant"


def test_a_court_line_in_mixed_case_is_still_the_high_court():
    md = _md(court="In the High Court of New Zealand", parties=_pair(first="THE KING"), file_numbers=["CRI-2020-063-4302"])
    fill_roles_from_counsel(md, [], RolesToFill(1, True, True))
    assert md.fields["parties"].value[1]["role"] == "Defendant"


def test_a_role_taken_from_the_counsel_lines_is_marked_backfilled_because_no_party_line_printed_it():
    parties = _pair()
    backfill_party_roles(parties, RolesToFill(1, True, True), ["A Smith for Appellant", "B Jones for Respondent"])
    assert all(p["role_backfilled"] is True for p in parties)


def test_a_role_the_party_block_printed_is_not_marked_backfilled():
    parties = _pair(first_role="Applicant")
    backfill_party_roles(parties, RolesToFill(1, False, True), ["B Jones for Respondent"])
    assert "role_backfilled" not in parties[0] and parties[1]["role_backfilled"] is True
