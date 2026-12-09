"""End-to-end tests for app.core.calculator (ties raster + GSCN + bands together)."""
from decimal import Decimal

import pytest

from app.core import calculator


class TestFromArfcn:
    def test_known_arfcn_with_valid_gscn(self):
        # NREF=609600 -> 3144 MHz, which also lands on valid GSCN 7599.
        result = calculator.from_arfcn(609600)
        assert result.frequency_mhz == Decimal("3144")
        assert result.arfcn.success
        assert result.gscn.success
        assert result.gscn.gscn == 7599

    def test_arfcn_with_no_valid_gscn(self):
        # 0.501 MHz (NREF=100 is 0.5 MHz; use an ARFCN landing off the GSCN grid).
        result = calculator.from_arfcn(101)  # 0.505 MHz
        assert result.arfcn.success
        assert not result.gscn.success

    def test_invalid_arfcn_raises(self):
        with pytest.raises(ValueError):
            calculator.from_arfcn(99999999)


class TestFromGscn:
    def test_known_gscn_has_arfcn(self):
        result = calculator.from_gscn(5279)
        assert result.frequency_mhz == Decimal("2112.05")
        assert result.arfcn.success
        assert result.gscn.success
        assert result.gscn.gscn == 5279

    def test_reserved_gscn_raises(self):
        with pytest.raises(ValueError):
            calculator.from_gscn(2)

    def test_out_of_range_gscn_error_covers_both_rasters(self):
        with pytest.raises(ValueError, match="above-3-MHz or 3 MHz"):
            calculator.from_gscn(31635)


class TestAutomaticGscnRaster:
    @pytest.mark.parametrize("band,first,last", [
        ("n254", 39060, 39129), ("n255", 34267, 34424), ("n256", 37492, 37629),
    ])
    def test_ntn_3mhz_raster_boundaries(self, band, first, last):
        for value in (first, last):
            result = calculator.from_gscn(value)
            assert any(m.band.name == band and m.matched_links == ["Downlink"] for m in result.matching_bands)
            assert result.gscn.three_mhz
            assert calculator.from_frequency(result.frequency_mhz).gscn_3mhz.gscn == value
            assert calculator.from_arfcn(result.arfcn.nref).gscn_3mhz.gscn == value

    @pytest.mark.parametrize("value", [26640, 31634, 33802, 33803, 33804])
    def test_terrestrial_3mhz_ranges_select_3mhz_raster(self, value):
        result = calculator.from_gscn(value)
        assert result.gscn.three_mhz
        assert result.gscn.gscn == value

    def test_gscn_41637_and_41638_select_distinct_n100_rasters(self):
        three_mhz = calculator.from_gscn(41637)
        assert three_mhz.gscn.three_mhz and three_mhz.frequency_mhz == Decimal("920.73")
        above_3mhz = calculator.from_gscn(41638)
        assert not above_3mhz.gscn.three_mhz
        assert above_3mhz.frequency_mhz == Decimal("921.45")

    def test_frequency_reports_both_rasters_and_respects_band_applicability(self):
        result = calculator.from_frequency(Decimal("921.45"))
        assert result.gscn.success and result.gscn.gscn == 41638
        assert result.gscn_3mhz is not None
        assert not result.gscn_3mhz.success
        assert result.gscn_3mhz.gscn == 31243
        assert "not listed for the matching band(s): n100" in result.gscn_3mhz.reason
        arfcn_result = calculator.from_arfcn(184290)
        assert arfcn_result.gscn.gscn == 41638
        assert arfcn_result.gscn_3mhz is not None
        assert not arfcn_result.gscn_3mhz.success
        assert arfcn_result.gscn_3mhz.gscn == 31243

    def test_frequency_with_3mhz_only_gscn_reports_that_raster(self):
        result = calculator.from_frequency(Decimal("0.95"))
        assert not result.gscn.success
        assert result.gscn_3mhz is not None
        assert result.gscn_3mhz.success and result.gscn_3mhz.gscn == 26640

    def test_global_3mhz_gscn_not_listed_for_n100_warns(self):
        result = calculator.from_gscn(31243)
        assert result.gscn.success and result.gscn.three_mhz
        assert "not listed for the matching band(s): n100" in result.gscn_applicability_warning

    @pytest.mark.parametrize(("input_kind", "value"), [
        ("frequency", Decimal("870.35")),
        ("gscn", 30987),
    ])
    def test_partial_3mhz_band_applicability_is_reported(self, input_kind, value):
        result = (
            calculator.from_frequency(value)
            if input_kind == "frequency"
            else calculator.from_gscn(value)
        )
        assert result.gscn_3mhz is None or result.gscn_3mhz.success
        assert result.gscn_applicability_warning == (
            "GSCN 30987 is listed for n5, n26 but not for n18."
        )

    def test_partial_3mhz_band_applicability_from_arfcn_is_reported(self):
        result = calculator.from_arfcn(
            calculator.from_frequency(Decimal("870.35")).arfcn.nref
        )
        assert result.gscn_3mhz is not None and result.gscn_3mhz.success
        assert result.gscn_applicability_warning == (
            "GSCN 30987 is listed for n5, n26 but not for n18."
        )


class TestFromFrequency:
    def test_known_frequency_has_both(self):
        result = calculator.from_frequency(Decimal("3144"))
        assert result.arfcn.success
        assert result.gscn.success

    def test_frequency_with_arfcn_but_no_gscn(self):
        result = calculator.from_frequency(Decimal("0.505"))
        assert result.arfcn.success
        assert not result.gscn.success

    def test_frequency_out_of_range_raises(self):
        with pytest.raises(ValueError):
            calculator.from_frequency(Decimal("200000"))

    def test_matching_bands_included(self):
        result = calculator.from_frequency(Decimal("2140"))
        band_names = {m.band.name for m in result.matching_bands}
        assert "n1" in band_names
