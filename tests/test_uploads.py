from pathlib import Path

from openpyxl import Workbook

from pitchence.parsing import list_files
from pitchence.rules import REQUIRED_DOCS, doc_present, find_file, run_rules
from pitchence.uploads import guess_doc_type, problems, save_dataroom, unreadable_checks

DATA = Path(__file__).resolve().parent.parent / "data"


def test_guess_from_file_name():
    assert guess_doc_type("Qamar Pitch Deck 2026.pdf") == "pitch_deck"
    assert guess_doc_type("P&L forecast.xlsx") == "financials"
    assert guess_doc_type("Use of Funds.xlsx") == "use_of_funds"
    assert guess_doc_type("cap-table.xlsx") == "cap_table"
    assert guess_doc_type("Lab test results.pdf") == "technical_report"
    # a guess must fit the file format: a PDF is never pre-filled as the financial model
    assert guess_doc_type("financials.pdf") != "financials"


def test_problems():
    assert problems([]) == ["Upload at least your pitch deck."]
    assert problems([("deck.pdf", 10, "pitch_deck")]) == []
    assert any("exactly one" in p for p in problems([("a.pdf", 10, "technical_report")]))
    assert any("must be .xlsx" in p for p in problems([("d.pdf", 10, "pitch_deck"),
                                                         ("f.pdf", 10, "financials")]))


def test_saved_names_are_recognised_by_the_analyst(tmp_path):
    files = [("My Deck.pdf", b"x", "pitch_deck"), ("Model.xlsx", b"x", "financials"),
             ("Lab A.pdf", b"x", "technical_report"), ("Lab B.pdf", b"x", "technical_report"),
             ("Budget.xlsx", b"x", "use_of_funds"), ("Owners.xlsx", b"x", "cap_table"),
             ("Letter.pdf", b"x", "other")]
    names = save_dataroom(files, tmp_path)
    assert names == ["pitch_deck.pdf", "financials.xlsx", "technical_report_1.pdf",
                     "technical_report_2.pdf", "use_of_funds.xlsx", "cap_table.xlsx", "supporting_1.pdf"]
    for doc_type in REQUIRED_DOCS:
        assert doc_present(doc_type, names)
    assert find_file("pitch_deck", names) == "pitch_deck.pdf"
    assert find_file("financials", names) == "financials.xlsx"
    # a re-upload replaces the previous files
    assert save_dataroom([("d.pdf", b"x", "pitch_deck")], tmp_path) == ["pitch_deck.pdf"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["pitch_deck.pdf"]


def test_terravolt_files_renamed_still_read(tmp_path):
    src = DATA / "v1"
    types = {"deck_v1.pdf": "pitch_deck", "financials_v1.xlsx": "financials",
             "tech_report_v1.pdf": "technical_report", "use_of_funds_v1.xlsx": "use_of_funds"}
    save_dataroom([(n, (src / n).read_bytes(), t) for n, t in types.items()], tmp_path)
    files = list_files(tmp_path)
    assert unreadable_checks(tmp_path, files) == []


def test_other_spreadsheet_layouts_are_reported_not_fatal(tmp_path):
    for name in ("financials.xlsx", "use_of_funds.xlsx"):
        wb = Workbook()
        wb.active.append(["Something else entirely"])
        wb.save(tmp_path / name)
    files = list_files(tmp_path)
    assert len(unreadable_checks(tmp_path, files)) == 2
    assert all(f.flaw_id.value == "missing_document" for f in run_rules([], tmp_path, files))
