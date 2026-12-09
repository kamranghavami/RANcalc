"""Tests for EARFCN <-> frequency conversion (TS 36.104 clause 5.7.3 / Table 5.7.3-1)."""
from decimal import Decimal

import pytest

from app.core.lte import earfcn


class TestEarfcnToFrequency:
    def test_band1_downlink_first(self):
        # Band 1: FDL_low=2110, NOffs-DL=0, NDL 0-599.
        result = earfcn.earfcn_to_frequency_mhz(0)
        assert result.success
        assert result.frequency_mhz == Decimal("2110")
        assert result.direction == "Downlink"
        assert result.band == "1"

    def test_band1_downlink_last(self):
        result = earfcn.earfcn_to_frequency_mhz(599)
        assert result.success
        assert result.frequency_mhz == Decimal("2169.9")
        assert result.band == "1"

    def test_band1_uplink_first(self):
        # Band 1: FUL_low=1920, NOffs-UL=18000, NUL 18000-18599.
        result = earfcn.earfcn_to_frequency_mhz(18000)
        assert result.success
        assert result.frequency_mhz == Decimal("1920")
        assert result.direction == "Uplink"
        assert result.band == "1"

    def test_tdd_band_same_frequency_either_direction(self):
        # Band 33 (TDD): FDL_low=FUL_low=1900, NOffs-DL=NOffs-UL=36000.
        result = earfcn.earfcn_to_frequency_mhz(36000)
        assert result.success
        assert result.frequency_mhz == Decimal("1900")
        assert result.band == "33"

    def test_earfcn_not_in_any_band_fails(self):
        # Gap between band 32's NDL range (ends 10359) and the first UL
        # block (starts 18000) - genuinely unused by any band.
        result = earfcn.earfcn_to_frequency_mhz(11000)
        assert not result.success

    def test_negative_earfcn_fails(self):
        result = earfcn.earfcn_to_frequency_mhz(-1)
        assert not result.success

    def test_earfcn_above_max_fails(self):
        result = earfcn.earfcn_to_frequency_mhz(earfcn.EARFCN_MAX + 1)
        assert not result.success

    def test_non_integer_fails(self):
        result = earfcn.earfcn_to_frequency_mhz(1.5)
        assert not result.success


class TestFrequencyMhzToEarfcnForBand:
    def test_band1_downlink(self):
        result = earfcn.frequency_mhz_to_earfcn_for_band(Decimal("2110"), "1", "Downlink")
        assert result.success
        assert result.earfcn == 0

    def test_band1_uplink(self):
        result = earfcn.frequency_mhz_to_earfcn_for_band(Decimal("1920"), "1", "Uplink")
        assert result.success
        assert result.earfcn == 18000

    def test_downlink_only_band_has_no_uplink(self):
        # Band 29 is downlink-only (SDL).
        result = earfcn.frequency_mhz_to_earfcn_for_band(Decimal("720"), "29", "Uplink")
        assert not result.success

    def test_unaligned_frequency_fails(self):
        result = earfcn.frequency_mhz_to_earfcn_for_band(Decimal("2110.05"), "1", "Downlink")
        assert not result.success

    def test_unknown_band_fails(self):
        result = earfcn.frequency_mhz_to_earfcn_for_band(Decimal("2110"), "99999", "Downlink")
        assert not result.success


class TestFrequencyMhzToEarfcn:
    def test_known_frequency_resolves(self):
        result = earfcn.frequency_mhz_to_earfcn(Decimal("2110"))
        assert result.success
        assert result.earfcn == 0
        assert result.band == "1"

    def test_unaligned_frequency_fails(self):
        result = earfcn.frequency_mhz_to_earfcn(Decimal("2110.05"))
        assert not result.success

    def test_frequency_outside_any_band_fails(self):
        result = earfcn.frequency_mhz_to_earfcn(Decimal("1"))
        assert not result.success

    def test_round_trip_for_specific_bands(self):
        # Round-trip per-band (unambiguous); the generic frequency_mhz_to_earfcn
        # may legitimately resolve an overlapping frequency to a different
        # band than the one an EARFCN originally came from (real-world band
        # allocations do overlap, e.g. band 2 FDD uplink and band 33 TDD).
        cases = [(0, "1", "Downlink"), (599, "1", "Downlink"), (18000, "1", "Uplink"), (36000, "33", "Downlink")]
        for value, band, direction in cases:
            looked_up = earfcn.earfcn_to_frequency_mhz(value)
            assert looked_up.success, f"EARFCN {value} should be valid"
            back = earfcn.frequency_mhz_to_earfcn_for_band(looked_up.frequency_mhz, band, direction)
            assert back.success
            assert back.earfcn == value
