"""Tests for ARFCN <-> frequency conversion (TS 38.104 Table 5.4.2.1-1)."""
from decimal import Decimal

import pytest

from app.core import raster


class TestArfcnToFrequency:
    def test_zero_arfcn_is_zero_hz(self):
        result = raster.arfcn_to_frequency_mhz(0)
        assert result.success
        assert result.frequency_mhz == Decimal("0")

    def test_low_range_example(self):
        # NREF=100 -> 0 + 0.005 MHz * 100 = 0.5 MHz
        result = raster.arfcn_to_frequency_mhz(100)
        assert result.success
        assert result.frequency_mhz == Decimal("0.5")

    def test_low_range_upper_boundary(self):
        # Last NREF of the low segment -> just under 3000 MHz
        result = raster.arfcn_to_frequency_mhz(599999)
        assert result.success
        assert result.frequency_mhz == Decimal("2999.995")

    def test_mid_range_starts_at_3000_mhz(self):
        result = raster.arfcn_to_frequency_mhz(600000)
        assert result.success
        assert result.frequency_mhz == Decimal("3000")

    def test_mid_range_example(self):
        # NREF=620000 -> 3000 + 0.015*(620000-600000) = 3000 + 300 = 3300 MHz (n78 range)
        result = raster.arfcn_to_frequency_mhz(620000)
        assert result.success
        assert result.frequency_mhz == Decimal("3300")

    def test_high_range_starts_at_24250_08_mhz(self):
        result = raster.arfcn_to_frequency_mhz(2016667)
        assert result.success
        assert result.frequency_mhz == Decimal("24250.08")

    def test_high_range_last_arfcn(self):
        result = raster.arfcn_to_frequency_mhz(3279165)
        assert result.success

    def test_out_of_range_arfcn_fails(self):
        result = raster.arfcn_to_frequency_mhz(raster.ARFCN_MAX + 1)
        assert not result.success
        assert "outside" in result.reason

    def test_negative_arfcn_fails(self):
        result = raster.arfcn_to_frequency_mhz(-1)
        assert not result.success


class TestFrequencyToArfcn:
    def test_3000_mhz_round_trips(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("3000"))
        assert result.success
        assert result.nref == 600000

    def test_aligned_low_range_frequency(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("0.5"))
        assert result.success
        assert result.nref == 100

    def test_aligned_mid_range_frequency(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("3300"))
        assert result.success
        assert result.nref == 620000

    def test_aligned_high_range_frequency(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("24250.08"))
        assert result.success
        assert result.nref == 2016667

    def test_unaligned_low_range_frequency_fails(self):
        # 0.001 MHz is not a multiple of the 5 kHz (0.005 MHz) granularity.
        result = raster.frequency_mhz_to_arfcn(Decimal("0.001"))
        assert not result.success
        assert "raster granularity" in result.reason

    def test_unaligned_mid_range_frequency_fails(self):
        # 15 kHz granularity -> +0.001 MHz offset should fail.
        result = raster.frequency_mhz_to_arfcn(Decimal("3300.001"))
        assert not result.success

    def test_unaligned_high_range_frequency_fails(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("24250.1"))
        assert not result.success

    def test_frequency_above_max_fails(self):
        result = raster.frequency_mhz_to_arfcn(Decimal("100000.001"))
        assert not result.success

    def test_frequency_in_high_range_above_last_arfcn_fails(self):
        # 99999.96 MHz is the last aligned point (NREF=3279165); one more
        # 60 kHz step (100000.02 MHz) is beyond the table's upper frequency
        # bound and should fail outright, while a value past the last valid
        # NREF but still under 100000 MHz should fail the range check.
        result = raster.frequency_mhz_to_arfcn(Decimal("99999.99"))
        assert not result.success

    def test_round_trip_many_values(self):
        for nref in (0, 1, 599999, 600000, 650000, 2016666, 2016667, 2100000, 3279165):
            freq = raster.arfcn_to_frequency_mhz(nref)
            assert freq.success
            back = raster.frequency_mhz_to_arfcn(freq.frequency_mhz)
            assert back.success
            assert back.nref == nref
