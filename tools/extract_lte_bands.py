"""
One-off extraction script: parses the E-UTRA (LTE) operating-band table
(5.5-1) and the EARFCN channel-number table (5.7.3-1) directly out of the
3GPP TS 36.104 V19.2.0 Word document and writes clean JSON data files
consumed by the application (app/data/lte_*.json).

Run manually whenever the source spec document changes:
    python tools/extract_lte_bands.py
"""
import json
import re
from pathlib import Path

import docx

ROOT = Path(__file__).resolve().parent.parent
DOCX_PATH = ROOT / "docs" / "3gpp" / "36104-j20.docx"
OUT_DIR = ROOT / "app" / "data"

# Table indices determined by locating the "Table 5.5-1" / "Table 5.7.3-1"
# captions in the document body (same technique as tools/extract_bands.py).
BANDS_TABLE_INDEX = 4
EARFCN_TABLE_INDEX = 11

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
NOTE_PAREN_RE = re.compile(r"\(\s*NOTE[^)]*\)", re.IGNORECASE)
NOTE_NUM_RE = re.compile(r"\d+")
NOTE_RE = re.compile(r"^NOTE\s+(\d+)\s*:\s*(.*)$")


def _cell_display_and_notes(cell):
    """Return (clean_display_text, [note_number_str, ...]) for a table cell.

    Works around two different footnote-reference conventions used in this
    document's tables: a superscript digit glued directly onto adjacent
    text with no separator (python-docx's plain `.text` would otherwise
    read e.g. "23" + superscript "1" as "231"), and a literal "(NOTE n)" or
    "(NOTE n, NOTE m)" parenthetical (sometimes on its own line). Superscript
    runs are detected via ``run.font.superscript`` rather than guessed from
    digit patterns, so real multi-digit band/channel numbers are never
    mistaken for footnote references.
    """
    raw_parts = []
    note_refs = []
    for para in cell.paragraphs:
        for run in para.runs:
            if run.font.superscript:
                digits = NOTE_NUM_RE.findall(run.text)
                note_refs.extend(digits)
                continue
            raw_parts.append(run.text)
        raw_parts.append("\n")
    raw_text = "".join(raw_parts)

    for match in NOTE_PAREN_RE.finditer(raw_text):
        note_refs.extend(NOTE_NUM_RE.findall(match.group(0)))

    display_text = NOTE_PAREN_RE.sub("", raw_text)
    display_text = re.sub(r"\s+", " ", display_text).strip()
    return display_text, note_refs


def _parse_mhz_range(text):
    """Parse a frequency-range cell (possibly split/duplicated across
    multiple merged sub-cells, already joined by the caller) into
    (low, high) floats, or None if blank/N/A/Reserved."""
    if not text or text.strip().upper() in ("N/A", "RESERVED", ""):
        return None
    numbers = NUM_RE.findall(text)
    if len(numbers) < 2:
        return None
    return float(numbers[0]), float(numbers[1])


def extract_notes(table):
    """Parse the 'NOTE <n>: <text>' footnote paragraphs in a table's last
    (footnote) row into a {note_number_str: text} dict."""
    notes = {}
    cell = table.rows[-1].cells[0]
    for para in cell.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        match = NOTE_RE.match(text)
        if match:
            notes[match.group(1)] = match.group(2).strip()
    return notes


def extract_lte_bands(table):
    """Parse Table 5.5-1 "E-UTRA frequency bands" into a list of band dicts."""
    rows = []
    for row in table.rows[2:]:
        band_text, band_notes = _cell_display_and_notes(row.cells[0])
        if not band_text.isdigit():
            continue  # footnote row, "..." placeholder row, etc.

        ul_text = " ".join(c.text for c in row.cells[1:4])
        dl_text = " ".join(c.text for c in row.cells[4:7])
        ul = _parse_mhz_range(ul_text)
        dl = _parse_mhz_range(dl_text)
        if ul is None and dl is None:
            continue  # "Reserved" band (e.g. 15, 16) - not a real usable band

        duplex_text, duplex_notes = _cell_display_and_notes(row.cells[7])
        all_notes = sorted(set(band_notes + duplex_notes), key=int)

        rows.append({
            "band": band_text,
            "ul_low_mhz": ul[0] if ul else None,
            "ul_high_mhz": ul[1] if ul else None,
            "dl_low_mhz": dl[0] if dl else None,
            "dl_high_mhz": dl[1] if dl else None,
            "duplex": duplex_text.split()[0] if duplex_text else "",
            "notes": ", ".join(f"Note {n}" for n in all_notes),
        })
    return rows


def extract_earfcn_table(table, valid_bands):
    """Parse Table 5.7.3-1 "E-UTRA channel numbers" into
    {band: {"fdl_low", "noffs_dl", "ndl_first", "ndl_last",
             "ful_low", "noffs_ul", "nul_first", "nul_last"}}.

    Column 5 (index 5, the second "FUL_low [MHz]" header) is a merged-cell
    duplicate of column 4 and is deliberately never read: one row (band 111)
    has a data-entry error there (it holds a copy of the NOffs-UL value
    instead of FUL_low), which this avoids entirely rather than needing a
    special case, since every other needed value (FUL_low at index 4,
    NOffs-UL at index 6, Range of NUL at index 7) is unaffected.
    """
    data = {}
    for row in table.rows[2:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 8:
            continue
        band_text, _ = _cell_display_and_notes(row.cells[0])
        if not band_text.isdigit() or band_text not in valid_bands:
            continue

        try:
            fdl_low = float(NUM_RE.findall(cells[1])[0])
            noffs_dl = int(NUM_RE.findall(cells[2])[0])
        except IndexError:
            continue
        ndl_range = _parse_int_range(cells[3])
        if ndl_range is None:
            continue

        entry = {
            "fdl_low": fdl_low,
            "noffs_dl": noffs_dl,
            "ndl_first": ndl_range[0],
            "ndl_last": ndl_range[1],
        }

        ul_nums = NUM_RE.findall(cells[4])
        nul_range = _parse_int_range(cells[7])
        if ul_nums and nul_range is not None:
            entry["ful_low"] = float(ul_nums[0])
            entry["noffs_ul"] = int(NUM_RE.findall(cells[6])[0])
            entry["nul_first"] = nul_range[0]
            entry["nul_last"] = nul_range[1]
        else:
            entry["ful_low"] = None
            entry["noffs_ul"] = None
            entry["nul_first"] = None
            entry["nul_last"] = None

        data[band_text] = entry
    return data


def _parse_int_range(text):
    numbers = NUM_RE.findall(text)
    if len(numbers) < 2:
        return None
    return int(float(numbers[0])), int(float(numbers[1]))


def main():
    doc = docx.Document(str(DOCX_PATH))
    bands_table = doc.tables[BANDS_TABLE_INDEX]
    earfcn_table = doc.tables[EARFCN_TABLE_INDEX]

    bands = extract_lte_bands(bands_table)
    band_notes = extract_notes(bands_table)
    valid_bands = {row["band"] for row in bands}
    earfcn = extract_earfcn_table(earfcn_table, valid_bands)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "lte_bands.json").write_text(
        json.dumps(bands, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "lte_band_notes.json").write_text(
        json.dumps(band_notes, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "lte_earfcn.json").write_text(
        json.dumps(earfcn, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"LTE bands: {len(bands)} rows -> {OUT_DIR / 'lte_bands.json'}")
    print(f"LTE band notes: {len(band_notes)} -> {OUT_DIR / 'lte_band_notes.json'}")
    print(f"LTE EARFCN entries: {len(earfcn)} bands -> {OUT_DIR / 'lte_earfcn.json'}")

    missing = valid_bands - set(earfcn)
    if missing:
        print(f"WARNING: bands with no EARFCN table entry: {sorted(missing, key=int)}")


if __name__ == "__main__":
    main()
