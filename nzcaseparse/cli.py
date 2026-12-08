"""The `nzcaseparse` command: parse one judgment PDF and write its JSON and Markdown files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

from .boxes import strip_boxes
from .markdown import render_markdown
from .pipeline import parse_pdf

TEXT_JSON = "judgment.json"
BOXES_JSON = "judgment.boxes.json"
MARKDOWN = "judgment.md"

EXIT_CODES = {"verified": 0, "checks_passed": 0, "flagged": 1, "unsupported": 3}

DESCRIPTION = f"""Parse a New Zealand judgment PDF and write three files:
  {TEXT_JSON}        text, structure, links, metadata and verification, with no coordinates
  {BOXES_JSON}  the same, with the page and bounding box of everything
  {MARKDOWN}          a reading copy

Exit codes: 0 parsed and every check passed, 1 parsed but flagged (see
verification.reasons), 2 bad command line, 3 unsupported (the file was not
parsed; the JSON holds the reason and {MARKDOWN} is a short notice)."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nzcaseparse", description=DESCRIPTION,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdf", type=Path, help="the judgment PDF")
    parser.add_argument("-o", "--output-dir", type=Path, metavar="DIR",
                        help="folder for the three files, created if missing "
                             "(default: a folder named after the PDF, in the current directory)")
    return parser


def output_directory(pdf: Path, given: Optional[Path]) -> Path:
    return given if given is not None else Path.cwd() / pdf.stem


def exit_code(result: dict) -> int:
    """0 for a clean parse, 1 for flagged, 3 for unsupported. Raises KeyError for an unknown status."""
    return EXIT_CODES[result["verification"]["status"]]


def unsupported_notice(result: dict) -> str:
    """The Markdown written in place of a reading copy when the file was not parsed."""
    reasons = [f"- {reason['code']}: {reason['message']}" for reason in result["verification"]["reasons"]]
    return f"# {result['source']}\n\nnzcaseparse did not parse this file.\n\n" + "\n".join(reasons) + "\n"


def write_outputs(result: dict, directory: Path) -> None:
    """Write the three files, replacing any already there. The Markdown reads the full result, before the strip."""
    directory.mkdir(parents=True, exist_ok=True)
    markdown = unsupported_notice(result) if result["verification"]["status"] == "unsupported" else render_markdown(result)
    for name, content in ((TEXT_JSON, strip_boxes(result)), (BOXES_JSON, result)):
        (directory / name).write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")
    (directory / MARKDOWN).write_text(markdown, encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        parser.error(f"no such file: {args.pdf}")
    directory = output_directory(args.pdf, args.output_dir)
    if directory.exists() and not directory.is_dir():
        parser.error(f"output path is not a folder: {directory}")
    result = parse_pdf(args.pdf)
    write_outputs(result, directory)
    print(f"{result['verification']['status']} ({result['verification']['tier']}): wrote {directory}")
    return exit_code(result)
