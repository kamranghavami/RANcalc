"""End-to-end tests for app.core.lte.calculator (ties earfcn + bands together)."""
from decimal import Decimal

import pytest

from app.core.lte import calculator


class TestFromEarfcn:
    def test_known_earfcn(self):
        result = calculator.from_earfcn(0)
        assert result.frequency_mhz == Decimal("2110")
        assert result.earfcn.success
        assert result.earfcn.band == "1"
        band_names = {m.band.name for m in result.matching_bands}
        assert "1" in band_names

    def test_invalid_earfcn_raises(self):
        with pytest.raises(ValueError):
            calculator.from_earfcn(999999999)


class TestFromFrequency:
    def test_known_frequency_has_earfcn(self):
        result = calculator.from_frequency(Decimal("2110"))
        assert result.earfcn.success
        assert result.earfcn.earfcn == 0

    def test_frequency_in_band_but_off_raster_has_no_earfcn(self):
        # 2110.05 MHz is within band 1's downlink range but not on the
        # 100 kHz raster - still a valid matching-bands result, just no EARFCN.
        result = calculator.from_frequency(Decimal("2110.05"))
        assert not result.earfcn.success
        assert any(m.band.name == "1" for m in result.matching_bands)

    def test_frequency_outside_any_band_raises(self):
        with pytest.raises(ValueError):
            calculator.from_frequency(Decimal("1"))

    def test_matching_bands_included(self):
        result = calculator.from_frequency(Decimal("2140"))
        band_names = {m.band.name for m in result.matching_bands}
        assert "1" in band_names
