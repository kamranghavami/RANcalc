"""Tests for E-UTRA (LTE) operating band lookup (TS 36.104 Table 5.5-1)."""
from decimal import Decimal

from app.core.lte import bands


class TestLoadBands:
    def test_loads_bands(self):
        all_bands = bands.load_all_bands()
        names = {b.name for b in all_bands}
        assert "1" in names  # FDD
        assert "38" in names  # TDD
        assert "29" in names  # SDL (downlink only)
        assert len(all_bands) > 50

    def test_reserved_bands_excluded(self):
        # Bands 15 and 16 are "Reserved" in Table 5.5-1 - not real bands.
        names = {b.name for b in bands.load_all_bands()}
        assert "15" not in names
        assert "16" not in names

    def test_footnote_contaminated_band_numbers_are_clean(self):
        # Source document quirk: bands 23, 24 and 103 have a superscript
        # footnote digit glued directly onto the band number in the Word
        # table (e.g. "23" + footnote "1" reads as "231" via plain text
        # extraction) - verify these were correctly resolved.
        names = {b.name for b in bands.load_all_bands()}
        assert {"23", "24", "103"}.issubset(names)
        assert not {"231", "249", "10310"} & names


class TestFormatBandNote:
    def test_no_notes_returns_empty_string(self):
        band = next(b for b in bands.load_all_bands() if not b.notes)
        assert bands.format_band_note(band) == ""

    def test_single_note_expanded_to_full_text(self):
        band = next(b for b in bands.load_all_bands() if b.name == "6")
        assert band.notes == "Note 1"
        assert bands.format_band_note(band) == "NOTE 1: Band 6, 23 are not applicable."

    def test_multiple_notes_each_expanded_on_its_own_line(self):
        band = next(b for b in bands.load_all_bands() if b.name == "46")
        result = bands.format_band_note(band)
        assert "NOTE 3:" in result
        assert "NOTE 4:" in result


class TestFindMatchingBands:
    def test_fdd_downlink_match(self):
        matches = bands.find_matching_bands(Decimal("2140"))
        band_names = {m.band.name: m for m in matches}
        assert "1" in band_names
        assert band_names["1"].matched_links == ["Downlink"]

    def test_fdd_uplink_match(self):
        matches = bands.find_matching_bands(Decimal("1950"))
        band_names = {m.band.name: m for m in matches}
        assert "1" in band_names
        assert band_names["1"].matched_links == ["Uplink"]

    def test_tdd_match_reported_once(self):
        matches = bands.find_matching_bands(Decimal("2600"))
        band_names = {m.band.name: m for m in matches}
        assert "38" in band_names
        assert band_names["38"].matched_links == ["Uplink/Downlink (TDD)"]

    def test_sdl_band_match(self):
        # Band 29 is downlink-only (717-728 MHz).
        matches = bands.find_matching_bands(Decimal("720"))
        band_names = {m.band.name: m for m in matches}
        assert "29" in band_names
        assert band_names["29"].matched_links == ["Downlink"]

    def test_no_match_for_unallocated_frequency(self):
        matches = bands.find_matching_bands(Decimal("1"))
        assert matches == []
