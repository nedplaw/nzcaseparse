import json
import subprocess
import sys

import pymupdf
import pytest

from nzcaseparse import cli
from nzcaseparse.boxes import strip_boxes
from nzcaseparse.markdown import render_markdown
from nzcaseparse.pipeline import parse_pdf
from nzcaseparse.verify.report import unsupported_result

JUDGMENT_LINES = [
    "IN THE SUPREME COURT OF NEW ZEALAND", "SC 1/2020 [2020] NZSC 1", "BETWEEN A B", "Appellant", "AND C D", "Respondent",
    "[1] This is the first paragraph of the judgment and it has some words.",
    "[2] This is the second paragraph of the judgment and it has some words.",
]


def _judgment_pdf(path, lines=JUDGMENT_LINES):
    document = pymupdf.open()
    page = document.new_page(width=595.2, height=841.8)
    for index, text in enumerate(lines):
        page.insert_text((113.4, 90 + 20 * index), text, fontsize=12)
    document.save(path)
    return path


@pytest.fixture
def flagged(monkeypatch):
    """The synthetic judgment passes its checks (missing fields only warn), so fail a hard check to get a flag."""
    import nzcaseparse.verify as verify
    from nzcaseparse.verify.model import CheckResult, Reason
    monkeypatch.setattr(verify, "check_paragraph_sequence", lambda r: CheckResult(
        "paragraph_sequence", False, [Reason("paragraph_out_of_sequence", "expected [1], found [2]")]))


def _blank_pdf(path):
    document = pymupdf.open()
    document.new_page()
    document.save(path)
    return path


def _box_keys(value):
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if "box" in key:
                found.add(key)
            found |= _box_keys(item)
    elif isinstance(value, list):
        for item in value:
            found |= _box_keys(item)
    return found


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_exit_code_is_zero_for_a_clean_parse_one_for_flagged_and_three_for_unsupported():
    assert cli.exit_code({"verification": {"status": "verified"}}) == 0
    assert cli.exit_code({"verification": {"status": "checks_passed"}}) == 0
    assert cli.exit_code({"verification": {"status": "flagged"}}) == 1
    assert cli.exit_code({"verification": {"status": "unsupported"}}) == 3


def test_exit_code_fails_loudly_on_a_status_it_does_not_know():
    with pytest.raises(KeyError):
        cli.exit_code({"verification": {"status": "mystery"}})


def test_a_parsed_pdf_writes_three_files_into_a_folder_named_for_the_pdf_in_the_working_directory(tmp_path, monkeypatch, flagged):
    pdf = _judgment_pdf(tmp_path / "2020-NZSC-1.pdf")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert cli.main([str(pdf)]) == 1
    folder = work / "2020-NZSC-1"
    assert sorted(p.name for p in folder.iterdir()) == ["judgment.boxes.json", "judgment.json", "judgment.md"]
    assert not list(tmp_path.glob("*.json"))


def test_the_text_json_has_no_boxes_and_the_boxes_json_is_the_full_result(tmp_path):
    pdf = _judgment_pdf(tmp_path / "2020-NZSC-1.pdf")
    out = tmp_path / "out"
    cli.main([str(pdf), "-o", str(out)])
    full = parse_pdf(pdf)
    assert _read(out / "judgment.boxes.json") == json.loads(json.dumps(full))
    text = _read(out / "judgment.json")
    assert _box_keys(text) == set() and "pages" not in text
    assert text == json.loads(json.dumps(strip_boxes(full)))
    assert _box_keys(_read(out / "judgment.boxes.json")), "the full file must keep its boxes"


def test_the_markdown_is_rendered_from_the_full_result(tmp_path):
    pdf = _judgment_pdf(tmp_path / "2020-NZSC-1.pdf")
    out = tmp_path / "out"
    cli.main([str(pdf), "-o", str(out)])
    assert (out / "judgment.md").read_text(encoding="utf-8") == render_markdown(parse_pdf(pdf))


def test_the_markdown_step_is_handed_the_full_result_boxes_included(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "render_markdown", lambda result: seen.append(result) or "# md\n")
    cli.main([str(_judgment_pdf(tmp_path / "a.pdf")), "-o", str(tmp_path / "out")])
    assert len(seen) == 1 and _box_keys(seen[0]) and "pages" in seen[0]


def test_an_output_folder_is_used_as_given_and_created_with_its_parents(tmp_path):
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    out = tmp_path / "x" / "y" / "z"
    cli.main([str(pdf), "--output-dir", str(out)])
    assert (out / "judgment.json").is_file()


def test_a_second_run_replaces_the_files(tmp_path):
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    out = tmp_path / "out"
    (out).mkdir()
    (out / "judgment.json").write_text("old", encoding="utf-8")
    cli.main([str(pdf), "-o", str(out)])
    assert _read(out / "judgment.json")["source"] == "a.pdf"


def test_the_json_keeps_non_ascii_text_readable(tmp_path):
    result = {"source": "a.pdf", "paragraphs": [{"number": "1", "text": "Tēnā koutou"}], "verification": {"status": "flagged"}}
    cli.write_outputs(result, tmp_path)
    assert "Tēnā koutou" in (tmp_path / "judgment.json").read_text(encoding="utf-8")
    assert "Tēnā koutou" in (tmp_path / "judgment.boxes.json").read_text(encoding="utf-8")


def test_a_clean_result_gives_exit_code_zero(tmp_path, monkeypatch):
    stub = {"source": "a.pdf", "verification": {"status": "checks_passed", "tier": "experimental"}}
    monkeypatch.setattr(cli, "parse_pdf", lambda path: stub)
    monkeypatch.setattr(cli, "render_markdown", lambda result: "# md\n")
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    assert cli.main([str(pdf), "-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "judgment.md").read_text(encoding="utf-8") == "# md\n"


def test_an_unsupported_file_still_gets_its_stub_and_a_short_notice_instead_of_markdown(tmp_path):
    pdf = _blank_pdf(tmp_path / "scan.pdf")
    out = tmp_path / "out"
    assert cli.main([str(pdf), "-o", str(out)]) == 3
    expected = json.loads(json.dumps(parse_pdf(pdf)))
    assert _read(out / "judgment.json") == expected
    assert _read(out / "judgment.boxes.json") == expected
    notice = (out / "judgment.md").read_text(encoding="utf-8")
    assert notice.startswith("# scan.pdf\n")
    assert "did not parse" in notice and "no_text_layer" in notice and "scanned image" in notice


def test_the_notice_names_every_reason_and_the_source():
    result = unsupported_result("b.pdf", "not_court_issued", "a law report")
    assert cli.unsupported_notice(result) == (
        "# b.pdf\n\nnzcaseparse did not parse this file.\n\n"
        "- not_court_issued: only court-issued NZSC, NZCA and NZHC judgments are supported (a law report)\n")


def test_the_notice_puts_each_reason_on_its_own_line():
    result = unsupported_result("b.pdf", "no_text_layer")
    result["verification"]["reasons"].append({"check": "support", "code": "second", "message": "another"})
    assert cli.unsupported_notice(result).endswith("OCR is not supported\n- second: another\n")


def test_a_summary_line_says_the_status_and_where_the_files_went(tmp_path, capsys, flagged):
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    out = tmp_path / "out"
    cli.main([str(pdf), "-o", str(out)])
    printed = capsys.readouterr().out
    assert "flagged" in printed and str(out) in printed


def test_a_missing_pdf_is_a_usage_error_and_writes_nothing(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as error:
        cli.main([str(tmp_path / "nope.pdf")])
    assert error.value.code == 2
    assert "nope.pdf" in capsys.readouterr().err
    assert not (tmp_path / "nope").exists()


def test_an_output_path_that_is_a_file_is_a_usage_error(tmp_path, capsys):
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    taken = tmp_path / "taken"
    taken.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        cli.main([str(pdf), "-o", str(taken)])
    assert error.value.code == 2
    assert "taken" in capsys.readouterr().err


def test_help_describes_the_files_and_the_exit_codes(capsys):
    with pytest.raises(SystemExit) as error:
        cli.main(["--help"])
    assert error.value.code == 0
    text = capsys.readouterr().out
    for word in ("judgment.json", "judgment.boxes.json", "judgment.md", "--output-dir", "flagged", "unsupported"):
        assert word in text


def test_running_the_package_as_a_module_does_the_same(tmp_path):
    pdf = _judgment_pdf(tmp_path / "a.pdf")
    out = tmp_path / "out"
    done = subprocess.run([sys.executable, "-m", "nzcaseparse", str(pdf), "-o", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr  # the synthetic judgment passes: missing fields only warn
    assert (out / "judgment.md").is_file()
