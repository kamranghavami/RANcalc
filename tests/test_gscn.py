"""Tests for GSCN <-> frequency conversion (TS 38.104 Table 5.4.3.1-1/-3)."""
from decimal import Decimal

import pytest

from app.core import gscn


class TestGscnToFrequency:
    def test_low_range_known_example_band_n1(self):
        # GSCN 5279 is the first SS raster entry for band n1 (DL 2110-2170 MHz).
        result = gscn.gscn_to_frequency_mhz(5279)
        assert result.success
        assert result.frequency_mhz == Decimal("2112.05")

    def test_low_range_lower_boundary(self):
        result = gscn.gscn_to_frequency_mhz(gscn.GSCN_LOW_MIN)
        assert result.success
        assert result.frequency_mhz == Decimal("1.35")

    @pytest.mark.parametrize(("value", "frequency"), [
        (3, Decimal("1.35")),
        (21, Decimal("8.55")),
    ])
    def test_low_range_gscns_below_22_round_trip(self, value, frequency):
        result = gscn.gscn_to_frequency_mhz(value)
        assert result.success
        assert result.frequency_mhz == frequency
        back = gscn.frequency_mhz_to_gscn(frequency)
        assert back.success
        assert back.gscn == value

    def test_low_range_upper_boundary(self):
        result = gscn.gscn_to_frequency_mhz(gscn.GSCN_LOW_MAX)
        assert result.success
        assert result.frequency_mhz < Decimal("3000")

    def test_mid_range_starts_at_3000_mhz(self):
        result = gscn.gscn_to_frequency_mhz(gscn.GSCN_MID_MIN)
        assert result.success
        assert result.frequency_mhz == Decimal("3000")

    def test_mid_range_example(self):
        # GSCN = 7499 + N; N=100 -> 3000 + 100*1.44 = 3144 MHz
        result = gscn.gscn_to_frequency_mhz(7599)
        assert result.success
        assert result.frequency_mhz == Decimal("3144")

    def test_high_range_starts_at_24250_08_mhz(self):
        result = gscn.gscn_to_frequency_mhz(gscn.GSCN_HIGH_MIN)
        assert result.success
        assert result.frequency_mhz == Decimal("24250.08")

    def test_high_range_example(self):
        # GSCN = 22256 + N; N=10 -> 24250.08 + 10*17.28 = 24422.88 MHz
        result = gscn.gscn_to_frequency_mhz(22266)
        assert result.success
        assert result.frequency_mhz == Decimal("24422.88")

    def test_reserved_gscn_2_fails(self):
        result = gscn.gscn_to_frequency_mhz(2)
        assert not result.success
        assert "reserved" in result.reason

    def test_out_of_range_gscn_fails(self):
        result = gscn.gscn_to_frequency_mhz(gscn.GSCN_MAX + 1)
        assert not result.success
        assert "above-3-MHz or 3 MHz" in result.reason

    def test_negative_gscn_fails(self):
        result = gscn.gscn_to_frequency_mhz(-5)
        assert not result.success

    def test_n100_gscn_41637_requires_3mhz_raster(self):
        result = gscn.gscn_to_frequency_mhz(41637)
        assert not result.success

    def test_special_n100_gscn_41638_is_default_raster(self):
        result = gscn.gscn_to_frequency_mhz(41638)
        assert result.success
        assert result.frequency_mhz == Decimal("921.45")
        assert result.special_n100


class TestFrequencyToGscn:
    def test_known_example_band_n1(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("2112.05"))
        assert result.success
        assert result.gscn == 5279

    def test_3000_mhz(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("3000"))
        assert result.success
        assert result.gscn == 7499

    def test_mid_range_example(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("3144"))
        assert result.success
        assert result.gscn == 7599

    def test_high_range_example(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("24422.88"))
        assert result.success
        assert result.gscn == 22266

    def test_unaligned_frequency_has_no_gscn(self):
        # Arbitrary frequency that does not land on any SSREF grid point.
        result = gscn.frequency_mhz_to_gscn(Decimal("2112.06"))
        assert not result.success
        assert "raster" in result.reason

    def test_frequency_in_the_raster_gap_has_no_gscn(self):
        # Between the mid-range nominal ceiling (24250 MHz) and the high-range
        # floor (24250.08 MHz) there is a genuine gap with no SSREF defined.
        result = gscn.frequency_mhz_to_gscn(Decimal("24250.04"))
        assert not result.success
        assert "gap" in result.reason

    def test_n100_frequency_920_73_requires_3mhz_raster(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("920.73"))
        assert not result.success

    def test_special_n100_frequency_921_45_is_default_raster(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("921.45"))
        assert result.success
        assert result.gscn == 41638
        assert result.special_n100

    def test_reserved_gscn_2_is_not_returned_for_frequency(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("1.25"))
        assert not result.success
        assert "GSCN 2 is reserved" in result.reason

    def test_frequency_above_max_fails(self):
        result = gscn.frequency_mhz_to_gscn(Decimal("100000.5"))
        assert not result.success

    def test_round_trip_many_gscn_values(self):
        values = (*range(3, 7499), 7499, 10000, 22255, 22256, 25000, 26639)
        for value in values:
            looked_up = gscn.gscn_to_frequency_mhz(value)
            assert looked_up.success, f"GSCN {value} should be valid"
            back = gscn.frequency_mhz_to_gscn(looked_up.frequency_mhz)
            assert back.success
            assert back.gscn == value
