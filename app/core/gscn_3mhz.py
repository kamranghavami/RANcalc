"""GSCN <-> frequency conversion for the 3 MHz channel
bandwidth global synchronization raster.

Reference: 3GPP TS 38.104 V19.6.0, clause 5.4.3.1, Table 5.4.3.1-2
"GSCN parameters for the global frequency raster for 3 MHz channel
bandwidth":

    0 - 1000 MHz (plus three extra points in 1432 - 1435 MHz):
        SSREF = N * 600 kHz + M * 50 kHz + 300 kHz
        GSCN  = 26638 + 3N + (M-3)/2

        N = 1:1665, M in {1,3,5}                   -> GSCN 26640 - 31634
        N = 2388, M in {3,5} or N = 2389, M in {1}   -> GSCN 33802 - 33804
          (three discrete extra SSREF/GSCN points; see NOTE_1_TEXT)

Table 5.4.3.3-4 lists per-band FR1 entries, including the additional n100
GSCN 41637 / 920.73 MHz pair (Table 5.4.3.1-3, 12 PRB configuration).

TS 38.101-5 uses the same formula with N up to 4999. Outside the terrestrial
entries, support the satellite channels listed in its Table 5.4.3.3-1a.

This raster is separate from the Table 5.4.3.1-1 raster implemented in
``app.core.gscn``. It applies only to GSCN <-> frequency conversion; the
NR-ARFCN <-> frequency raster (``app.core.raster``) is shared by both modes.
"""
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Optional

from app.core.bands import load_all_bands, load_gscn_steps
from app.core.models import GscnLookup

NOTE_1_TEXT = (
    "Only applicable for the 15 PRB transmission bandwidth configuration "
    "within a 3 MHz channel bandwidth with punctured PBCH, as defined in "
    "TS 38.211 clause 7.4.3.1. Exception: band n100 GSCN 41637 uses "
    "12 PRB with punctured PBCH (TS 38.104 Table 5.4.3.1-3)."
)

GSCN_MIN, GSCN_MAX = 26640, 31634

_FREQ_MAX = Decimal("3000")

_OFFSET_GSCN = 26638
_STEP_N_MHZ = Decimal("0.6")  # 600 kHz
_STEP_M_MHZ = Decimal("0.05")  # 50 kHz
_OFFSET_MHZ = Decimal("0.3")  # 300 kHz

_N_MIN, _N_MAX = 1, 4999

# Three discrete extra SSREF/GSCN points for the 1432 - 1435 MHz range
# (N=2388/2389), listed explicitly since they fall outside the regular
# N=1:1665 numbering used by the formula above.
SPECIAL_GSCN_TO_FREQ = {
    33802: Decimal("1433.25"),  # N=2388, M=3
    33803: Decimal("1433.35"),  # N=2388, M=5
    33804: Decimal("1433.75"),  # N=2389, M=1
}
SPECIAL_FREQ_TO_GSCN = {v: k for k, v in SPECIAL_GSCN_TO_FREQ.items()}
_N100_GSCN = 41637
_N100_FREQ = Decimal("920.73")


@lru_cache(maxsize=1)
def _ntn_ranges() -> tuple[range, ...]:
    return tuple(sorted((
        range(row["first"], row["last"] + 1, row["step"])
        for band in load_all_bands() if band.range_type.endswith("-NTN")
        for row in load_gscn_steps().get(band.name, [])
        if row.get("bandwidth_mhz") == 3
    ), key=lambda span: span.start))


def supported_gscn_description() -> str:
    ntn = ", ".join(f"{span[0]}-{span[-1]}" for span in _ntn_ranges())
    return f"{GSCN_MIN}-{GSCN_MAX}, 33802-33804, {_N100_GSCN} (terrestrial); {ntn} (NTN)"


def _supported_gscn(value: int) -> bool:
    return (GSCN_MIN <= value <= GSCN_MAX or value in SPECIAL_GSCN_TO_FREQ
            or value == _N100_GSCN
            or any(value in span for span in _ntn_ranges()))


def is_3mhz_gscn(value: int) -> bool:
    """Return whether ``value`` is defined on a supported 3 MHz GSCN raster."""
    return isinstance(value, int) and _supported_gscn(value)


def _gscn_to_ssref(gscn: int) -> Optional[Decimal]:
    base = gscn - _OFFSET_GSCN
    for k in (-1, 0, 1):
        if (base - k) % 3 == 0:
            n = (base - k) // 3
            m = 2 * k + 3
            if _N_MIN <= n <= _N_MAX and m in (1, 3, 5):
                return n * _STEP_N_MHZ + m * _STEP_M_MHZ + _OFFSET_MHZ
    return None


def _freq_to_gscn(freq_mhz: Decimal) -> Optional[int]:
    # freq - 0.3 = N * 0.6 + M * 0.05  =>  (freq - 0.3) / 0.05 = N * 12 + M
    steps = (freq_mhz - _OFFSET_MHZ) / _STEP_M_MHZ
    if steps != steps.to_integral_value():
        return None
    steps_int = int(steps)
    n, m = divmod(steps_int, 12)
    if m not in (1, 3, 5) or not (_N_MIN <= n <= _N_MAX):
        return None
    return _OFFSET_GSCN + 3 * n + (m - 3) // 2


def gscn_to_frequency_mhz(gscn: int) -> GscnLookup:
    """Compute the SS block reference frequency (SSREF, MHz) for a GSCN on
    the 3 MHz channel bandwidth raster."""
    if not isinstance(gscn, int):
        return GscnLookup(False, reason="GSCN must be an integer.")

    if gscn == _N100_GSCN:
        return GscnLookup(True, gscn=gscn, frequency_mhz=_N100_FREQ,
                          special_n100=True, three_mhz=True)

    if _supported_gscn(gscn):
        ssref = _gscn_to_ssref(gscn)
        if ssref is None:
            return GscnLookup(
                False,
                reason=(
                    f"GSCN {gscn} does not resolve to a valid SSREF on the 3 MHz "
                    f"channel bandwidth raster."
                ),
            )
        return GscnLookup(True, gscn=gscn, frequency_mhz=ssref, three_mhz=True)

    return GscnLookup(
        False,
        reason=(
            f"GSCN {gscn} is outside the supported 3 MHz channel bandwidth raster "
            f"({supported_gscn_description()})."
        ),
    )


def frequency_mhz_to_gscn(freq_mhz: Decimal) -> GscnLookup:
    """Compute the GSCN for a given frequency (MHz) on the 3 MHz channel
    bandwidth raster, if it lies on that raster."""
    try:
        freq_mhz = Decimal(freq_mhz)
    except (InvalidOperation, TypeError):
        return GscnLookup(False, reason="Invalid frequency value.")

    if freq_mhz == _N100_FREQ:
        return GscnLookup(True, gscn=_N100_GSCN, frequency_mhz=freq_mhz,
                          special_n100=True, three_mhz=True)

    if freq_mhz < 0 or freq_mhz > _FREQ_MAX:
        return GscnLookup(
            False,
            reason=(
                f"Frequency {freq_mhz} MHz is outside the 3 MHz channel bandwidth "
                f"raster range (0 - {_FREQ_MAX} MHz)."
            ),
        )

    gscn = _freq_to_gscn(freq_mhz)
    if gscn is None:
        return GscnLookup(
            False,
            reason=(
                f"Frequency {freq_mhz} MHz does not fall on the 3 MHz channel "
                f"bandwidth SSB raster step/offset (N*600 kHz + M*50 kHz + 300 kHz, "
                f"M in {{1,3,5}}) defined in TS 38.104 and TS 38.101-5 Table 5.4.3.1-2."
            ),
        )
    if not _supported_gscn(gscn):
        return GscnLookup(False, reason=f"GSCN {gscn} is outside the supported 3 MHz raster "
                                       f"({supported_gscn_description()}).")
    return GscnLookup(True, gscn=gscn, frequency_mhz=freq_mhz, three_mhz=True)
