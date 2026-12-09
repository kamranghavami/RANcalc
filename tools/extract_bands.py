"""
Extract NR operating bands and channel rasters from the TS 38.104 and
TS 38.101-5 V19.6.0 Word documents into app/data.

Run manually whenever the source spec document changes:
    python tools/extract_bands.py
"""
import json
import re
import sys
from pathlib import Path

import docx

ROOT = Path(__file__).resolve().parent.parent
REFERENCE_DIR = ROOT / "docs" / "3gpp"
DOCX_PATH = REFERENCE_DIR / "38104-j60.docx"
OUT_DIR = ROOT / "app" / "data"

sys.path.insert(0, str(ROOT))
from app.core.gscn import GSCN_MAX  # noqa: E402  (sanity-check bound for GSCN step parsing)
from app.core.raster import ARFCN_MAX  # noqa: E402  (sanity-check bound for NR-ARFCN step parsing)
from tools.extract_lte_bands import _cell_display_and_notes  # noqa: E402

# Table indices determined by locating the "Table 5.2-1" / "Table 5.2-2" captions
# in the document body (see tools/map_tables.py exploration helper).
FR1_TABLE_INDEX = 5
FR2_TABLE_INDEX = 6

# Table 5.4.2.3-1 / -2: "Applicable NR-ARFCN per operating band" (FR1 / FR2) -
# per-band NR-ARFCN raster step size(s), in NR-ARFCN units (not Hz).
ARFCN_STEPS_FR1_TABLE_INDEX = 21
ARFCN_STEPS_FR2_TABLE_INDEX = 22

# Table 5.4.3.3-1 / -2: "Applicable SS raster entries per operating band"
# (FR1 above-3MHz / FR2) - per-band GSCN raster step size(s), in GSCN units.
GSCN_STEPS_FR1_TABLE_INDEX = 29
GSCN_STEPS_FR2_TABLE_INDEX = 30
# Table 5.4.3.3-4: terrestrial FR1, 3 MHz channel bandwidth.
GSCN_STEPS_FR1_3MHZ_TABLE_INDEX = 32

DASH_RE = re.compile(r"\s*(?:-{1,2}|\u2013|\u2014)\s*")
NOTE_RE = re.compile(r"^NOTE\s+(\d+)\s*:\s*(.*)$")
# "<First> \u2013 <<Step>> \u2013 <Last>" as used in Table 5.4.2.3-1/-2 and
# 5.4.3.3-1/-2 (e.g. "384000 \u2013 <20> \u2013 396000"). Uses `search`, not
# `fullmatch`, so it tolerates (and ignores) trailing text some cells have
# (e.g. band n100's extra special-entry values after the main range).
STEP_RANGE_RE = re.compile(r"(\d+)\s*[-\u2013\u2014]+\s*<\s*(\d+)\s*>\s*[-\u2013\u2014]+\s*(\d+)")
# Strips a footnote-reference digit glued directly onto "kHz" by the same
# superscript-concatenation issue described on `_resolve_band_name` (e.g.
# Table 5.4.3.3-2's "960 kHz2" SCS cell for band n263, footnote 2).
SCS_FOOTNOTE_RE = re.compile(r"(kHz)\d+$")


def extract_notes(table):
    """Parse the 'NOTE <n>: <text>' footnote paragraphs in a band table's
    last (footnote) row into a {note_number_str: text} dict."""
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



def parse_range(cell_text):
    """Parse a 'low - high' MHz range cell into (low, high) floats, or None if N/A."""
    text = cell_text.strip()
    if not text or text.upper() == "N/A":
        return None
    parts = DASH_RE.split(text)
    parts = [p for p in parts if p.strip()]
    if len(parts) != 2:
        raise ValueError(f"Cannot parse frequency range: {text!r}")
    return float(parts[0]), float(parts[1])


def extract_fr1(table):
    rows = []
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        band = cells[0].strip()
        if not band.lower().startswith("n") or not band[1:].isdigit():
            continue  # skip footnote rows etc.
        ul = parse_range(cells[1])
        dl = parse_range(cells[2])
        duplex = cells[3].strip()
        notes = cells[4].strip()
        rows.append({
            "band": band,
            "range": "FR1",
            "ul_low_mhz": ul[0] if ul else None,
            "ul_high_mhz": ul[1] if ul else None,
            "dl_low_mhz": dl[0] if dl else None,
            "dl_high_mhz": dl[1] if dl else None,
            "duplex": duplex,
            "notes": notes,
        })
    return rows


def extract_fr2(table):
    rows = []
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        band = cells[0].strip()
        if not band.lower().startswith("n") or not band[1:].isdigit():
            continue
        rng = parse_range(cells[1])
        duplex = cells[2].strip()
        notes = cells[3].strip()
        rows.append({
            "band": band,
            "range": "FR2",
            # FR2 bands are TDD: same frequency range used for UL and DL.
            "ul_low_mhz": rng[0] if rng else None,
            "ul_high_mhz": rng[1] if rng else None,
            "dl_low_mhz": rng[0] if rng else None,
            "dl_high_mhz": rng[1] if rng else None,
            "duplex": duplex,
            "notes": notes,
        })
    return rows


def _resolve_band_name(raw_name, valid_names):
    """Resolve a (possibly footnote-digit-contaminated) band name token from
    Table 5.4.2.3-x / 5.4.3.3-x against the known valid band names.

    python-docx's plain-text extraction concatenates superscript footnote
    reference numbers directly onto the preceding text with no separator,
    so e.g. "n46" with a superscript "1" footnote reads as "n461". Since no
    real NR band name collides with this, we strip trailing digits one at a
    time until a known band name is matched.
    """
    name = raw_name.strip()
    if not name:
        return None
    if name in valid_names:
        return name
    candidate = name
    while len(candidate) > 2:
        candidate = candidate[:-1]
        if candidate in valid_names:
            return candidate
    return None


def _parse_step_range(text, max_value):
    """Parse a "First \u2013 <Step> \u2013 Last" cell into
    {"first": int, "step": int, "last": int}, or None if blank/N/A/unparsable.

    Includes consistency checks - (last - first) must be a multiple of
    step, and last must not exceed ``max_value`` (ARFCN_MAX or GSCN_MAX,
    depending on the table) - to reject cells corrupted by stray footnote
    digits glued onto a number (e.g. band n79's SS raster entry in Table
    5.4.3.3-1 reads "... <1> - 88807" instead of "... <1> - 8880", and band
    n90's reads "... <1> - 671710" instead of "... <1> - 6717" - both
    skipped rather than silently reported as wrong data).
    """
    text = (text or "").strip()
    if not text or text.upper() in ("N/A", ""):
        return None
    match = STEP_RANGE_RE.search(text)
    if not match:
        return None
    first, step, last = (int(match.group(i)) for i in (1, 2, 3))
    if step <= 0 or last < first or (last - first) % step != 0 or last > max_value:
        return None
    return {"first": first, "step": step, "last": last}


def extract_arfcn_steps(table, valid_names, warnings):
    """Extract Table 5.4.2.3-1 (FR1, has separate UL/DL columns) or
    5.4.2.3-2 (FR2, single combined UL+DL column) into
    {band: [{"delta_f_raster_khz": int, "ul": {...}|None, "dl": {...}|None}, ...]}.
    """
    has_separate_ul_dl = len(table.rows[0].cells) >= 4
    data = {}
    current_band = None
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or cells[0].upper().startswith("NOTE"):
            break  # footnote row

        raw_band = cells[0]
        if raw_band:
            resolved = _resolve_band_name(raw_band, valid_names)
            if resolved is None:
                warnings.append(f"ARFCN steps: could not resolve band name {raw_band!r}; skipping row.")
                current_band = None
                continue
            current_band = resolved
        if current_band is None or len(cells) < 3:
            continue

        raster_khz_text = cells[1]
        try:
            raster_khz = int(float(raster_khz_text))
        except ValueError:
            continue

        entry = {"delta_f_raster_khz": raster_khz}
        if has_separate_ul_dl:
            entry["ul"] = _parse_step_range(cells[2], ARFCN_MAX)
            entry["dl"] = _parse_step_range(cells[3], ARFCN_MAX) if len(cells) > 3 else None
        else:
            # FR2: one combined "Uplink and Downlink" column covers both.
            combined = _parse_step_range(cells[2], ARFCN_MAX)
            entry["ul"] = combined
            entry["dl"] = combined

        if entry["ul"] is None and entry["dl"] is None:
            continue  # nothing usable parsed from this row
        data.setdefault(current_band, []).append(entry)

    return data


def extract_gscn_steps(table, valid_names, warnings):
    """Extract Table 5.4.3.3-1 (FR1, above 3 MHz) or 5.4.3.3-2 (FR2) into
    {band: [{"scs": str, "pattern": str, "first": int, "step": int, "last": int}, ...]}
    (one entry per supported SS Block SCS/pattern combination)."""
    data = {}
    notes = extract_notes(table)
    current_band = None
    for row in table.rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) < 4 or cells[0].upper().startswith("NOTE"):
            break

        raw_band = cells[0]
        if raw_band:
            resolved = _resolve_band_name(raw_band, valid_names)
            if resolved is None:
                warnings.append(f"GSCN steps: could not resolve band name {raw_band!r}; skipping row.")
                current_band = None
                continue
            current_band = resolved
        if current_band is None:
            continue

        scs_text, pattern_text = cells[1], cells[2]
        range_text = cells[3]
        range_display, note_refs = _cell_display_and_notes(row.cells[3])
        if not scs_text:
            continue
        scs_text = SCS_FOOTNOTE_RE.sub(r"\1", scs_text)

        parsed = _parse_step_range(range_text, GSCN_MAX)
        if parsed is None:
            continue  # unparsable/corrupted (e.g. n79, n90) or a "see NOTE n" reference
        data.setdefault(current_band, []).append(
            {"scs": scs_text, "pattern": pattern_text, **parsed}
        )
        if current_band == "n100" and re.search(r",\s*41638\s*$", range_display):
            note = " ".join(notes.get(number, "") for number in note_refs).strip()
            if not note:
                raise ValueError("Missing applicability note for n100 GSCN 41638")
            data[current_band].append({
                "scs": scs_text,
                "pattern": pattern_text,
                "first": 41638,
                "step": 1,
                "last": 41638,
                "note": note,
            })

    return data


def extract_ntn_tables(tables, band_notes, arfcn_steps, gscn_steps):
    """TS 38.101-5 V19.6.0: operating bands (5.2) and channel/SS rasters (5.4)."""
    bands = []
    for index, range_type in ((5, "FR1-NTN"), (6, "FR2-NTN")):
        table = tables[index]  # Tables 5.2.2-1 and 5.2.3-1
        band_notes[range_type] = extract_notes(table)
        for row in table.rows[1:-1]:
            (name, ul, dl, duplex), refs = zip(*(_cell_display_and_notes(c) for c in row.cells))
            if not re.fullmatch(r"n\d+", name) or name in arfcn_steps:
                raise ValueError(f"Unexpected NTN operating band: {name!r}")
            ul_range = parse_range(ul.replace("MHz", ""))
            dl_range = parse_range(dl.replace("MHz", ""))
            if ul_range is None or dl_range is None:
                raise ValueError(f"Missing NTN link frequency range for {name}")
            bands.append({
                "band": name, "range": range_type, "duplex": duplex,
                "ul_low_mhz": ul_range[0], "ul_high_mhz": ul_range[1],
                "dl_low_mhz": dl_range[0], "dl_high_mhz": dl_range[1],
                "notes": ", ".join(f"Note {n}" for cell_refs in refs for n in cell_refs),
            })

    names = {band["band"] for band in bands}
    # 5.4.2.3-1/-2/-3 (regular, enhanced, FR2); 5.4.3.3-1/-1a/-2 (SS).
    for index in (15, 16, 17, 20, 21, 22):
        name = None
        for row in tables[index].rows[1:]:
            cells = row.cells
            if cells[0].text.startswith("NOTE"):
                break
            label, _ = _cell_display_and_notes(cells[0])
            name = label or name  # blank cell continues the preceding band's variants
            if name not in names:
                raise ValueError(f"Unknown band {name!r} in NTN raster table {index}")
            if index <= 17:
                ul = _parse_step_range(cells[2].text, ARFCN_MAX)
                dl = _parse_step_range(cells[3].text, ARFCN_MAX)
                if ul is None or dl is None:
                    raise ValueError(f"Invalid NTN channel range for {name}: {cells[2].text}, {cells[3].text}")
                entry = {"delta_f_raster_khz": int(cells[1].text), "ul": ul, "dl": dl}
                if index == 16:
                    entry["enhanced"] = True
                arfcn_steps.setdefault(name, []).append(entry)
            else:
                three_mhz = index == 21
                span = _parse_step_range(cells[3].text, 41636 if three_mhz else GSCN_MAX)
                if span is None:
                    raise ValueError(f"Invalid NTN synchronization range for {name}: {cells[3].text}")
                entry = {"scs": cells[1].text.strip(), "pattern": cells[2].text.strip(), **span}
                if three_mhz:
                    entry["bandwidth_mhz"] = 3
                gscn_steps.setdefault(name, []).append(entry)
    if not names or not names.issubset(arfcn_steps.keys() & gscn_steps.keys()):
        raise ValueError("Incomplete NTN operating band or raster tables")
    return bands


def extract_fr1_3mhz_steps(table, valid_names):
    """Extract Table 5.4.3.3-4, including n100's disjoint ranges and special point."""
    data = {}
    notes = extract_notes(table)
    for row in table.rows[1:]:
        if row.cells[0].text.strip().startswith("NOTE"):
            break
        (name, scs, pattern, ranges), refs = zip(*(_cell_display_and_notes(c) for c in row.cells))
        if name not in valid_names:
            raise ValueError(f"Unknown band {name!r} in FR1 3 MHz synchronization table")
        for text in ranges.split(","):
            text = text.strip()
            entry = {"scs": scs, "pattern": pattern, "bandwidth_mhz": 3}
            if name == "n100" and text == "41637":
                span = {"first": 41637, "step": 1, "last": 41637}
                entry["note"] = " ".join(notes[ref] for ref in refs[3])
                if not entry["note"]:
                    raise ValueError("Missing applicability note for n100 GSCN 41637")
            else:
                span = _parse_step_range(text, 33804) if STEP_RANGE_RE.fullmatch(text) else None
                in_gscn_3mhz_range = span is not None and (
                    26640 <= span["first"] <= span["last"] <= 31634
                    or 33802 <= span["first"] <= span["last"] <= 33804
                )
                if span is None or not in_gscn_3mhz_range:
                    raise ValueError(f"Invalid FR1 3 MHz synchronization range for {name}: {text!r}")
            entry.update(span)
            data.setdefault(name, []).append(entry)
    if not data:
        raise ValueError("Empty FR1 3 MHz synchronization table")
    return data


def main():
    doc = docx.Document(str(DOCX_PATH))
    fr1_table = doc.tables[FR1_TABLE_INDEX]
    fr2_table = doc.tables[FR2_TABLE_INDEX]
    fr1 = extract_fr1(fr1_table)
    fr2 = extract_fr2(fr2_table)
    band_notes = {"FR1": extract_notes(fr1_table), "FR2": extract_notes(fr2_table)}

    valid_names = {row["band"] for row in fr1} | {row["band"] for row in fr2}
    warnings = []

    arfcn_steps = extract_arfcn_steps(doc.tables[ARFCN_STEPS_FR1_TABLE_INDEX], valid_names, warnings)
    arfcn_steps.update(extract_arfcn_steps(doc.tables[ARFCN_STEPS_FR2_TABLE_INDEX], valid_names, warnings))

    # Known source-document anomaly: the Word table's vertical cell merge
    # puts the "n90" band-name label on the *second* of its three rows
    # instead of the first, so the preceding blank-named row (15 kHz /
    # step <3>) is misattributed to n89 by straightforward forward-fill.
    # Verified by computing the actual frequency (NREF 499200 -> 2496 MHz),
    # which matches band n90's published range (2496-2690 MHz), not n89's.
    if len(arfcn_steps.get("n89", [])) > 1:
        arfcn_steps.setdefault("n90", []).insert(0, arfcn_steps["n89"].pop())

    gscn_steps = extract_gscn_steps(doc.tables[GSCN_STEPS_FR1_TABLE_INDEX], valid_names, warnings)
    gscn_steps.update(extract_gscn_steps(doc.tables[GSCN_STEPS_FR2_TABLE_INDEX], valid_names, warnings))
    for name, entries in extract_fr1_3mhz_steps(
        doc.tables[GSCN_STEPS_FR1_3MHZ_TABLE_INDEX], {row["band"] for row in fr1},
    ).items():
        gscn_steps.setdefault(name, []).extend(entries)

    ntn = extract_ntn_tables(docx.Document(REFERENCE_DIR / "38101-5-j60.docx").tables,
                             band_notes, arfcn_steps, gscn_steps)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "bands_ntn.json").write_text(json.dumps(ntn, indent=2), encoding="utf-8")
    (OUT_DIR / "bands_fr1.json").write_text(
        json.dumps(fr1, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "bands_fr2.json").write_text(
        json.dumps(fr2, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "band_notes.json").write_text(
        json.dumps(band_notes, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "arfcn_steps.json").write_text(
        json.dumps(arfcn_steps, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "gscn_steps.json").write_text(
        json.dumps(gscn_steps, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"FR1 bands: {len(fr1)} rows -> {OUT_DIR / 'bands_fr1.json'}")
    print(f"FR2 bands: {len(fr2)} rows -> {OUT_DIR / 'bands_fr2.json'}")
    print(f"NTN bands: {len(ntn)} rows -> {OUT_DIR / 'bands_ntn.json'}")
    print(
        f"Band notes: FR1={len(band_notes['FR1'])}, FR2={len(band_notes['FR2'])} "
        f"-> {OUT_DIR / 'band_notes.json'}"
    )
    print(f"ARFCN steps: {len(arfcn_steps)} bands -> {OUT_DIR / 'arfcn_steps.json'}")
    print(f"GSCN steps: {len(gscn_steps)} bands -> {OUT_DIR / 'gscn_steps.json'}")
    for warning in warnings:
        print(f"WARNING: {warning}")


if __name__ == "__main__":
    main()
