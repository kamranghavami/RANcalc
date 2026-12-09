"""Tests for the automatic 3 MHz channel bandwidth GSCN raster
(TS 38.104 Table 5.4.3.1-2)."""
from decimal import Decimal

from app.core import bands, gscn_3mhz


class TestGscnToFrequency:
    def test_n100_3mhz_special_entry(self):
        result = gscn_3mhz.gscn_to_frequency_mhz(41637)
        assert result.success
        assert result.frequency_mhz == Decimal("920.73")
        assert result.special_n100 and result.three_mhz
        back = gscn_3mhz.frequency_mhz_to_gscn(result.frequency_mhz)
        assert back.success and back.gscn == 41637
        assert back.special_n100 and back.three_mhz
        assert not gscn_3mhz.gscn_to_frequency_mhz(41638).success
        regular = gscn_3mhz.frequency_mhz_to_gscn(Decimal("921.45"))
        assert regular.success and regular.gscn == 31243 and not regular.special_n100

    def test_fr1_band_entries_round_trip_within_downlink_ranges(self):
        catalog = {b.name: b for b in bands.load_all_bands() if b.range_type == "FR1"}
        tested = set()
        for name, band in catalog.items():
            for entry in bands.get_gscn_steps_for_band(name):
                if entry.get("bandwidth_mhz") != 3:
                    continue
                tested.add(name)
                for value in range(entry["first"], entry["last"] + 1, entry["step"]):
                    result = gscn_3mhz.gscn_to_frequency_mhz(value)
                    assert result.success, (name, value, result.reason)
                    assert band.dl_low_mhz <= result.frequency_mhz <= band.dl_high_mhz
                    assert gscn_3mhz.frequency_mhz_to_gscn(result.frequency_mhz).gscn == value
        assert tested == {"n5", "n12", "n26", "n28", "n31", "n72", "n85", "n87",
                          "n88", "n100", "n106", "n110"}

    def test_supported_description_keeps_terrestrial_out_of_ntn_ranges(self):
        terrestrial, ntn = gscn_3mhz.supported_gscn_description().split("(terrestrial); ")
        assert "41637" in terrestrial
        assert ntn == "34267-34424, 37492-37629, 39060-39129 (NTN)"

    def test_lower_boundary(self):
        # N=1, M=1 -> 0.6 + 0.05 + 0.3 = 0.95 MHz, GSCN = 26640 (table lower bound).
        result = gscn_3mhz.gscn_to_frequency_mhz(gscn_3mhz.GSCN_MIN)
        assert result.success
        assert result.frequency_mhz == Decimal("0.95")
        assert result.three_mhz

    def test_upper_boundary(self):
        # N=1665, M=5 -> 999 + 0.25 + 0.3 = 999.55 MHz, GSCN = 31634 (table upper bound).
        result = gscn_3mhz.gscn_to_frequency_mhz(gscn_3mhz.GSCN_MAX)
        assert result.success
        assert result.frequency_mhz == Decimal("999.55")
        assert result.three_mhz

    def test_out_of_range_gscn_fails(self):
        result = gscn_3mhz.gscn_to_frequency_mhz(gscn_3mhz.GSCN_MAX + 1)
        assert not result.success

    def test_negative_gscn_fails(self):
        result = gscn_3mhz.gscn_to_frequency_mhz(-5)
        assert not result.success

    def test_special_extra_points(self):
        for gscn_value, expected_freq in gscn_3mhz.SPECIAL_GSCN_TO_FREQ.items():
            result = gscn_3mhz.gscn_to_frequency_mhz(gscn_value)
            assert result.success
            assert result.frequency_mhz == expected_freq
            assert result.three_mhz


class TestFrequencyToGscn:
    def test_known_example(self):
        result = gscn_3mhz.frequency_mhz_to_gscn(Decimal("0.95"))
        assert result.success
        assert result.gscn == gscn_3mhz.GSCN_MIN
        assert result.three_mhz

    def test_unaligned_frequency_has_no_gscn(self):
        result = gscn_3mhz.frequency_mhz_to_gscn(Decimal("0.96"))
        assert not result.success
        assert "raster" in result.reason

    def test_frequency_above_main_range_fails(self):
        result = gscn_3mhz.frequency_mhz_to_gscn(Decimal("1000.01"))
        assert not result.success

    def test_special_extra_points(self):
        for freq, expected_gscn in gscn_3mhz.SPECIAL_FREQ_TO_GSCN.items():
            result = gscn_3mhz.frequency_mhz_to_gscn(freq)
            assert result.success
            assert result.gscn == expected_gscn
            assert result.three_mhz

    def test_round_trip_many_gscn_values(self):
        values = [gscn_3mhz.GSCN_MIN, 27000, 30000, gscn_3mhz.GSCN_MAX]
        values += list(gscn_3mhz.SPECIAL_GSCN_TO_FREQ)
        for value in values:
            looked_up = gscn_3mhz.gscn_to_frequency_mhz(value)
            assert looked_up.success, f"GSCN {value} should be valid"
            back = gscn_3mhz.frequency_mhz_to_gscn(looked_up.frequency_mhz)
            assert back.success
            assert back.gscn == value
