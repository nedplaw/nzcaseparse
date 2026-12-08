# nzcaseparse

A deterministic parser for New Zealand court judgment PDFs. It uses no language model and no OCR. For each judgment it links every numbered paragraph to its text, every footnote marker to its footnote, and every front-page field (court, citation, parties, judges, counsel, dates) to its value, each with a page number and a bounding box. Then it checks its own output.

nzcaseparse reads one PDF you hand it. It does not download or scrape anything.

## Install

```
pip install nzcaseparse
```

Python 3.10 or later, on Windows, macOS or Linux. The only runtime dependency is [PyMuPDF](https://pymupdf.readthedocs.io/), held to versions that give the same output (see `pyproject.toml`).

## Use

From the command line:

```
nzcaseparse judgment.pdf -o out
```

This writes three files into `out/` (without `-o`, into a folder named after the PDF in the current directory):

| File | Holds |
|---|---|
| `judgment.json` | text, structure, links, metadata and `verification`, with no coordinates |
| `judgment.boxes.json` | the same, with the page and bounding box of everything |
| `judgment.md` | a Markdown reading copy |

Exit codes: `0` parsed and every check passed, `1` parsed but flagged (see `verification.reasons`), `2` bad command line, `3` unsupported (the file was not parsed; the JSON holds the reason).

From Python:

```python
from nzcaseparse.pipeline import parse_pdf

result = parse_pdf("judgment.pdf")        # the full result, boxes included
print(result["verification"]["status"])
for paragraph in result["paragraphs"]:
    print(paragraph["number"], paragraph["text"][:80])
```

## Output

The top-level keys are `source`, `source_site`, `source_url`, `calibration`, `pages`, `metadata`, `preamble`, `paragraphs`, `headings`, `footnote_markers`, `footnotes`, `appendices`, `removed` and `verification`. `judgment.json` is `judgment.boxes.json` with every bounding box and the page sizes removed.

The output is described by a JSON Schema, shipped in the package as `nzcaseparse/data/judgment.schema.json` (draft 2020-12). Both JSON files validate against it. An unsupported file is a stub holding only `source`, `source_site`, `source_url` and `verification`.

`source_site` and `source_url` say where the PDF came from. Both keys are always present. The parser is handed a file, so it writes `null`; whatever fetched the file fills them in.

`removed` lists text left out on purpose (labels, page numbers, running headers and footers) with the reason. Text the parser reads but cannot place is reported by the `text_ledger` check as `text_lost`, which flags the file, and is printed in the Markdown: see [Checking the Markdown against the PDF](#checking-the-markdown-against-the-pdf).

### Trusting a result

Check `verification` before using a judgment.

- `status`: `verified` (every check passed, and the court and date are in a `supported` range with a recorded accuracy sample), `checks_passed` (every check passed otherwise), `flagged` (a check other than `required_fields`, `internal_consistency` and `parser_warnings` failed; those three only add `verification.notes`) or `unsupported`.
- `tier`: `supported` (Supreme Court and Court of Appeal), `experimental` (High Court), `unmeasured` (any other court, or a date outside those ranges) or `unsupported`. **No accuracy figure has been measured for any court yet.** `checks_passed` means the output agrees with itself, not that a person has checked it, and nothing reads `verified` today.
- `reasons` and `notes`: what failed, and what is worth knowing without being a failure. Each has a check name, a code and a message, and a page and box where there is one.

## How it performs

Version 0.1.0 over 53,771 judgments from Judicial Decisions Online and the courts' own sites, run on 9 December 2026 with PyMuPDF 1.28.2.

**These are the parser's results from checks on its own output, not a true verified accuracy measurement.** Medians of unplaced words are measured only with reference to judgments with unplaced words.

| Court | Judgments | No flags | With unplaced text | Median unplaced words | Median share of the judgment |
|---|---|---|---|---|---|
| Supreme Court | 3,339 | 3,206 (96.0%) | 124 (3.7%) | 3 | 0.20% |
| Court of Appeal | 6,993 | 6,480 (92.7%) | 424 (6.1%) | 7 | 0.22% |
| High Court | 38,676 | 29,896 (77.3%) | 7,908 (20.4%) | 7 | 0.27% |
| District Court | 2,011 | 986 (49.0%) | 986 (49.0%) | 3 | 0.10% |
| Family Court | 1,143 | 657 (57.5%) | 424 (37.1%) | 11 | 0.30% |
| Youth Court | 232 | 70 (30.2%) | 153 (65.9%) | 30 | 0.72% |
| Employment Court | 497 | 181 (36.4%) | 314 (63.2%) | 11 | 0.91% |
| Environment Court | 425 | 0 (0.0%) | 425 (100.0%) | 61 | 1.46% |
| Māori Land Court | 408 | 0 (0.0%) | 407 (99.8%) | 39 | 1.06% |
| Māori Appellate Court | 47 | 0 (0.0%) | 46 (97.9%) | 62.5 | 1.81% |
| **All** | **53,771** | **41,476 (77.1%)** | **11,211 (20.8%)** | **8** | **0.30%** |

- **No flags:** the status is `checks_passed`.
- **With unplaced text:** at least one `text_lost` reason. A word is a run of letters or digits.
- A file can be flagged for something else, such as a footnote or paragraph numbering problem: 1,071 flagged files have no unplaced text. 13 files were `unsupported`.
- Each court's row covers all its judgments in the set, including dates outside the ranges under [Scope](#scope).

## Checking the Markdown against the PDF

**`judgment.md` holds every word the parser reads from the PDF, except what it leaves out on purpose.** Words it cannot put in their place are printed at the end under **Text the parser did not place**, with page numbers, and the file is flagged. The same lines are in the JSON as `text_lost` reasons under `verification`.

Left out on purpose: page numbers, running headers and footers, some printed labels such as "Copy to:", and some raised endings such as the "th" in a date. The JSON lists them under `removed`.

The parser checks this by looking for the text of every line of the PDF in the finished Markdown. What the promise does not cover:

- Only the PDF's text layer is read. Words inside pictures, stamps or signatures are not.
- It is a check on words, not on layout. A word can be present but in the wrong place, in the wrong order or with the wrong formatting (e.g. tables present particular difficulties).
- When one copy of a repeated word is missing, the unplaced section may show it against a different page.
- A run of one letter, such as a redaction printed "XXXXXX", can be shortened to half its length, because doubled letters are read as a bold-print effect.
- An unsupported file gets only a short notice.

The Markdown can be relied on for search purposes. Check anything you rely on against the PDF.

## Scope

- **Supported:** court-issued PDFs (Judicial Decisions Online and the courts' own sites) of the Supreme Court (from 2005) and Court of Appeal (from 2003).
- **Experimental:** the High Court (from 2012).
- **Unmeasured:** earlier judgments of those courts, and other courts, including the District, Family, Youth, Employment, Environment and Māori courts. The same code reads them, and nothing measures how well.
- **Not supported:** law reports (NZLR and others), Westlaw, Lexis and NZLII exports, tribunals, and scanned PDFs with no text layer. A law report or a scan comes back `unsupported`. **Exports are not detected**, so don't pass them in: the output may look usable and be wrong.

## Reporting an error

Open an issue with the judgment's neutral citation, the `verification` block from the output, and what is wrong (the paragraph number, footnote number or field name, and what the PDF shows). Do not attach a judgment that is suppressed or not public.

## Licence

AGPL-3.0-only, see `LICENSE`. This follows from PyMuPDF's own AGPL licence.
