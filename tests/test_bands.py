"""Tests for NR operating band lookup (TS 38.104 Table 5.2-1 / Table 5.2-2)."""
from decimal import Decimal

import docx
import pytest

from app.core import bands
from app.core.band_overlap import LinkOverlap, find_overlapping_bands


class TestLoadBands:
    def test_loads_fr1_and_fr2_bands(self):
        all_bands = bands.load_all_bands()
        names = {b.name for b in all_bands}
        assert "n1" in names  # FR1 FDD
        assert "n78" in names  # FR1 TDD
        assert "n257" in names  # FR2 TDD
        assert len(all_bands) > 50

    def test_ntn_catalog_and_ku_band_limits(self):
        catalog = {b.name: b for b in bands.load_all_bands() if b.range_type.endswith("-NTN")}
        assert {b.name for b in catalog.values() if b.range_type == "FR1-NTN"} == {
            "n247", "n248", "n250", "n251", "n252", "n253", "n254", "n255", "n256",
        }
        assert {b.name for b in catalog.values() if b.range_type == "FR2-NTN"} == {
            "n508", "n509", "n510", "n511", "n512",
        }
        for name in ("n247", "n248", "n508", "n509"):
            band = catalog[name]
            assert band.dl_high_mhz == Decimal("12750")  # not the superscript note numbers
            assert "Region 2" in bands.format_band_note(band)


class TestFormatBandNote:
    def test_no_notes_returns_empty_string(self):
        band = next(b for b in bands.load_all_bands() if not b.notes)
        assert bands.format_band_note(band) == ""

    def test_single_note_expanded_to_full_text(self):
        # Band n100: "Note 10" -> full footnote text.
        band = next(b for b in bands.load_all_bands() if b.name == "n100")
        assert band.notes == "Note 10"
        result = bands.format_band_note(band)
        assert result == (
            "NOTE 10: This band is applicable to CEPT countries subject to "
            "ECC Decision (20)02 [21], for the RMR application."
        )

    def test_multiple_notes_each_expanded_on_its_own_line(self):
        band = next(
            b for b in bands.load_all_bands() if b.notes.count("Note") > 1
        )
        result = bands.format_band_note(band)
        note_numbers = bands.load_band_notes()[band.range_type]
        expected_refs = [n.strip() for n in band.notes.replace("Note", "").split(",")]
        for ref in expected_refs:
            assert f"NOTE {ref}: {note_numbers[ref]}" in result

    def test_fr1_and_fr2_note_numbers_are_independent(self):
        # Both FR1 and FR2 define their own "Note 1" with different text.
        all_notes = bands.load_band_notes()
        assert all_notes["FR1"]["1"] != all_notes["FR2"]["1"]


class TestArfcnSteps:
    def test_band_n1_has_separate_ul_dl_entries_in_arfcn_units(self):
        # TS 38.104 Table 5.4.2.3-1: n1 is 100 kHz raster, step <20>.
        steps = bands.get_arfcn_steps_for_band("n1")
        assert len(steps) == 1
        entry = steps[0]
        assert entry["delta_f_raster_khz"] == 100
        assert entry["ul"] == {"first": 384000, "step": 20, "last": 396000}
        assert entry["dl"] == {"first": 422000, "step": 20, "last": 434000}

    def test_band_with_multiple_raster_variants(self):
        # n78 (TDD) supports both 15 kHz (step <1>) and 30 kHz (step <2>) rasters.
        steps = bands.get_arfcn_steps_for_band("n78")
        rasters = {entry["delta_f_raster_khz"]: entry["ul"]["step"] for entry in steps}
        assert rasters == {15: 1, 30: 2}

    def test_sdl_band_has_no_ul_entry(self):
        # n29 is downlink-only.
        steps = bands.get_arfcn_steps_for_band("n29")
        assert steps[0]["ul"] is None
        assert steps[0]["dl"] is not None

    def test_unknown_band_returns_empty_list(self):
        assert bands.get_arfcn_steps_for_band("n99999") == []

    def test_known_source_document_anomaly_is_corrected(self):
        # See tools/extract_bands.py: a vertical-merge quirk in the source
        # table mislabels one of band n90's three raster variants as n89.
        n89 = bands.get_arfcn_steps_for_band("n89")
        n90 = bands.get_arfcn_steps_for_band("n90")
        assert len(n89) == 1
        assert len(n90) == 3


class TestGscnSteps:
    def test_n100_default_special_entry_and_applicability_note(self):
        steps = bands.get_gscn_steps_for_band("n100")
        entry = next(row for row in steps if row.get("first") == 41638)
        assert entry["last"] == 41638 and entry["step"] == 1
        assert "20 PRB" in entry["note"]
        assert "unpunctured PBCH" in entry["note"]

    def test_fr1_3mhz_source_extraction_and_bundled_entries(self):
        from tools.extract_bands import (
            DOCX_PATH, GSCN_STEPS_FR1_3MHZ_TABLE_INDEX, GSCN_STEPS_FR1_TABLE_INDEX,
            extract_fr1_3mhz_steps, extract_gscn_steps,
        )

        names = {b.name for b in bands.load_all_bands() if b.range_type == "FR1"}
        default_steps = extract_gscn_steps(
            docx.Document(DOCX_PATH).tables[GSCN_STEPS_FR1_TABLE_INDEX], names, [],
        )
        n100_default_special = next(
            row for row in default_steps["n100"] if row["first"] == 41638
        )
        assert "20 PRB" in n100_default_special["note"]
        assert "unpunctured PBCH" in n100_default_special["note"]
        extracted = extract_fr1_3mhz_steps(
            docx.Document(DOCX_PATH).tables[GSCN_STEPS_FR1_3MHZ_TABLE_INDEX], names,
        )
        expected = {
            "n5": [(30987, 31100)], "n12": [(30288, 30359)],
            "n26": [(30937, 31100)], "n28": [(30432, 30644)],
            "n31": [(28955, 28967)], "n72": [(28947, 28959)],
            "n85": [(30282, 30359)], "n87": [(28743, 28754)],
            "n88": [(28752, 28764)],
            "n100": [(31240, 31242), (31244, 31253), (41637, 41637)],
            "n106": [(31317, 31329)], "n110": [(33802, 33804)],
        }
        assert {name: [(r["first"], r["last"]) for r in rows] for name, rows in extracted.items()} == expected
        bundled = {
            name: [r for r in bands.get_gscn_steps_for_band(name) if r.get("bandwidth_mhz") == 3]
            for name in names
        }
        assert {name: rows for name, rows in bundled.items() if rows} == extracted
        for rows in extracted.values():
            assert all((r["scs"], r["pattern"], r["step"]) == ("15 kHz", "Case A", 1) for r in rows)
        assert "12 PRB" in extracted["n100"][-1]["note"]
        assert "punctured PBCH" in extracted["n100"][-1]["note"]

    def test_fr1_3mhz_extraction_rejects_partially_parseable_ranges(self):
        from tools.extract_bands import extract_fr1_3mhz_steps

        table = docx.Document().add_table(rows=2, cols=4)
        for cell, text in zip(table.rows[1].cells, (
            "n5", "15 kHz", "Case A", "30987 - <1> - 31100, invalid",
        )):
            cell.text = text
        with pytest.raises(ValueError, match="Invalid FR1 3 MHz synchronization range"):
            extract_fr1_3mhz_steps(table, {"n5"})

    def test_fr1_3mhz_extraction_rejects_gscn_gap(self):
        from tools.extract_bands import extract_fr1_3mhz_steps

        table = docx.Document().add_table(rows=2, cols=4)
        for cell, text in zip(table.rows[1].cells, (
            "n5", "15 kHz", "Case A", "32000 - <1> - 32000",
        )):
            cell.text = text
        with pytest.raises(ValueError, match="Invalid FR1 3 MHz synchronization range"):
            extract_fr1_3mhz_steps(table, {"n5"})

    def test_band_n1_single_variant_in_gscn_units(self):
        # TS 38.104 Table 5.4.3.3-1: n1, 15 kHz SCS, Case A, step <1>.
        steps = bands.get_gscn_steps_for_band("n1")
        assert steps == [{"scs": "15 kHz", "pattern": "Case A", "first": 5279, "step": 1, "last": 5419}]

    def test_band_with_multiple_scs_variants(self):
        # n5 supports both 15 kHz (Case A) and 30 kHz (Case B) SS block SCS.
        steps = bands.get_gscn_steps_for_band("n5")
        assert {(s["scs"], s["pattern"]) for s in steps} == {("15 kHz", "Case A"), ("30 kHz", "Case B")}

    def test_unknown_band_returns_empty_list(self):
        assert bands.get_gscn_steps_for_band("n99999") == []

    def test_corrupted_source_rows_are_excluded_not_misreported(self):
        # Band n79's table row has a footnote digit glued onto the "Last"
        # GSCN value (reads "...<1> - 88807" in the source document); the
        # extraction's consistency check rejects it rather than reporting a
        # physically-impossible GSCN value, so no entry is produced at all.
        assert bands.get_gscn_steps_for_band("n79") == []


class TestFindMatchingBands:
    def test_fdd_downlink_match(self):
        # Band n1 downlink is 2110-2170 MHz.
        matches = bands.find_matching_bands(Decimal("2140"))
        band_names = {m.band.name: m for m in matches}
        assert "n1" in band_names
        assert band_names["n1"].matched_links == ["Downlink"]

    def test_fdd_uplink_match(self):
        # Band n1 uplink is 1920-1980 MHz; downlink does not overlap here.
        matches = bands.find_matching_bands(Decimal("1950"))
        band_names = {m.band.name: m for m in matches}
        assert "n1" in band_names
        assert band_names["n1"].matched_links == ["Uplink"]

    def test_tdd_match_reported_once(self):
        # Band n78 (TDD) spans 3300-3800 MHz for both UL and DL.
        matches = bands.find_matching_bands(Decimal("3500"))
        band_names = {m.band.name: m for m in matches}
        assert "n78" in band_names
        assert band_names["n78"].matched_links == ["Uplink/Downlink (TDD)"]

    def test_sdl_band_match(self):
        # n29 is SDL only (717-728 MHz downlink, no uplink).
        matches = bands.find_matching_bands(Decimal("720"))
        band_names = {m.band.name: m for m in matches}
        assert "n29" in band_names
        assert band_names["n29"].matched_links == ["Downlink"]

    def test_fr2_match(self):
        matches = bands.find_matching_bands(Decimal("28000"))
        band_names = {m.band.name: m for m in matches}
        assert "n257" in band_names
        assert "n261" in band_names

    def test_no_match_for_unallocated_frequency(self):
        # Pick a frequency that falls between all defined operating bands.
        matches = bands.find_matching_bands(Decimal("1"))
        assert matches == []

    def test_overlapping_bands_both_returned(self):
        # 1900 MHz falls inside both n2 (1850-1910 UL) and n25 (1850-1915 UL).
        matches = bands.find_matching_bands(Decimal("1900"))
        band_names = {m.band.name for m in matches}
        assert {"n2", "n25"}.issubset(band_names)


class TestOverlappingBands:
    def test_tdd_containment_reported_once_and_touching_edges_excluded(self):
        catalog = {b.name: b for b in bands.load_all_bands()}
        # n258 ends exactly where n261 starts; n257 contains all of n261.
        matches = find_overlapping_bands(catalog["n261"], catalog.values())
        low, high = Decimal("27500"), Decimal("28350")
        assert {band.name: overlaps for band, overlaps in matches} == {
            "n257": [LinkOverlap("UL/DL", "UL/DL", low, high)],
            "n510": [LinkOverlap("UL/DL", "UL", low, high)],
            "n512": [LinkOverlap("UL/DL", "UL", low, high)],
        }

    def test_downlink_only_band_overlaps_uplink_only_band(self):
        catalog = {b.name: b for b in bands.load_all_bands()}
        overlaps = find_overlapping_bands(catalog["n29"], [catalog["n83"]])
        assert overlaps == [(catalog["n83"], [
            LinkOverlap("DL", "UL", Decimal("717"), Decimal("728")),
        ])]
