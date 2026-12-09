"""GSCN <-> frequency conversion per the TS 38.104 global synchronization raster.

Reference: 3GPP TS 38.104 V19.6.0, clause 5.4.3.1,
Table 5.4.3.1-1 "GSCN parameters for the global frequency raster for above
3 MHz channel bandwidth", and Table 5.4.3.1-3 "Additional GSCN parameters
for the global frequency raster and for band n100".

Three frequency ranges, each with its own SSREF/GSCN formula:

    0 - 3000 MHz:        SSREF = N * 1200 kHz + M * 50 kHz,  N = 1:2499, M in {1,3,5}
                          GSCN  = 3N + (M-3)/2                 range 2 - 7498
    3000 - 24250 MHz:     SSREF = 3000 MHz + N * 1.44 MHz,     N = 0:14756
                          GSCN  = 7499 + N                     range 7499 - 22255
    24250 - 100000 MHz:   SSREF = 24250.08 MHz + N * 17.28 MHz, N = 0:4383
                          GSCN  = 22256 + N                    range 22256 - 26639

GSCN = 2 is reserved (paired with the reserved operating band n200) and is
never a usable value.

Table 5.4.3.1-2 (3 MHz channel bandwidth GSCN parameters) is implemented
separately in ``app.core.gscn_3mhz`` and selected automatically for GSCNs
defined on that raster.
"""
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.core.models import GscnLookup

RESERVED_GSCN = 2
_RESERVED_GSCN_REASON = (
    "GSCN 2 is reserved (paired with the reserved operating band n200) "
    "and is not a usable value."
)

GSCN_LOW_MIN, GSCN_LOW_MAX = 3, 7498
GSCN_MID_MIN, GSCN_MID_MAX = 7499, 22255
GSCN_HIGH_MIN, GSCN_HIGH_MAX = 22256, 26639

GSCN_MIN = GSCN_LOW_MIN
GSCN_MAX = GSCN_HIGH_MAX

_FREQ_LOW_MAX = Decimal("3000")
_FREQ_MID_MIN = Decimal("3000")
_FREQ_MID_MAX = Decimal("24250")
_FREQ_HIGH_MIN = Decimal("24250.08")
_FREQ_HIGH_MAX = Decimal("100000")

_STEP_LOW_N_MHZ = Decimal("1.2")  # 1200 kHz
_STEP_LOW_M_MHZ = Decimal("0.05")  # 50 kHz
_STEP_MID_MHZ = Decimal("1.44")
_STEP_HIGH_MHZ = Decimal("17.28")

_N_LOW_MIN, _N_LOW_MAX = 1, 2499
_N_MID_MIN, _N_MID_MAX = 0, 14756
_N_HIGH_MIN, _N_HIGH_MAX = 0, 4383

# Table 5.4.3.1-3: additional SSREF/GSCN pair for band n100 on the above-3-MHz
# channel bandwidth raster. GSCN 41637 is only valid on the 3 MHz raster.
SPECIAL_N100_GSCN_TO_FREQ = {
    41638: Decimal("921.45"),
}
SPECIAL_N100_FREQ_TO_GSCN = {v: k for k, v in SPECIAL_N100_GSCN_TO_FREQ.items()}


def _low_gscn_to_ssref(gscn: int) -> Optional[Decimal]:
    for k in (-1, 0, 1):
        if (gscn - k) % 3 == 0:
            n = (gscn - k) // 3
            m = 2 * k + 3
            if _N_LOW_MIN <= n <= _N_LOW_MAX and m in (1, 3, 5):
                return n * _STEP_LOW_N_MHZ + m * _STEP_LOW_M_MHZ
    return None


def _low_freq_to_gscn(freq_mhz: Decimal) -> Optional[int]:
    # freq = N * 1.2 + M * 0.05  =>  freq / 0.05 = N * 24 + M
    steps = freq_mhz / _STEP_LOW_M_MHZ
    if steps != steps.to_integral_value():
        return None
    steps_int = int(steps)
    n, m = divmod(steps_int, 24)
    if m not in (1, 3, 5) or not (_N_LOW_MIN <= n <= _N_LOW_MAX):
        return None
    return 3 * n + (m - 3) // 2


def gscn_to_frequency_mhz(gscn: int) -> GscnLookup:
    """Compute the SS block reference frequency (SSREF, MHz) for a GSCN."""
    if not isinstance(gscn, int):
        return GscnLookup(False, reason="GSCN must be an integer.")

    if gscn in SPECIAL_N100_GSCN_TO_FREQ:
        return GscnLookup(
            True, gscn=gscn, frequency_mhz=SPECIAL_N100_GSCN_TO_FREQ[gscn], special_n100=True
        )

    if gscn == RESERVED_GSCN:
        return GscnLookup(False, reason=_RESERVED_GSCN_REASON)

    if GSCN_LOW_MIN <= gscn <= GSCN_LOW_MAX:
        ssref = _low_gscn_to_ssref(gscn)
        if ssref is None:
            return GscnLookup(False, reason=f"GSCN {gscn} does not resolve to a valid SSREF.")
        return GscnLookup(True, gscn=gscn, frequency_mhz=ssref)

    if GSCN_MID_MIN <= gscn <= GSCN_MID_MAX:
        n = gscn - 7499
        ssref = _FREQ_MID_MIN + n * _STEP_MID_MHZ
        return GscnLookup(True, gscn=gscn, frequency_mhz=ssref)

    if GSCN_HIGH_MIN <= gscn <= GSCN_HIGH_MAX:
        n = gscn - 22256
        ssref = _FREQ_HIGH_MIN + n * _STEP_HIGH_MHZ
        return GscnLookup(True, gscn=gscn, frequency_mhz=ssref)

    return GscnLookup(
        False,
        reason=(
            f"GSCN {gscn} is not defined on the supported above-3-MHz or 3 MHz "
            "global synchronization rasters."
        ),
    )


def frequency_mhz_to_gscn(freq_mhz: Decimal) -> GscnLookup:
    """Compute the GSCN for a given frequency (MHz), if it lies on the SSB raster."""
    try:
        freq_mhz = Decimal(freq_mhz)
    except (InvalidOperation, TypeError):
        return GscnLookup(False, reason="Invalid frequency value.")

    if freq_mhz in SPECIAL_N100_FREQ_TO_GSCN:
        return GscnLookup(
            True,
            gscn=SPECIAL_N100_FREQ_TO_GSCN[freq_mhz],
            frequency_mhz=freq_mhz,
            special_n100=True,
        )

    if freq_mhz < 0 or freq_mhz > _FREQ_HIGH_MAX:
        return GscnLookup(
            False,
            reason=(
                f"Frequency {freq_mhz} MHz is outside the global synchronization raster "
                f"range (0 - {_FREQ_HIGH_MAX} MHz)."
            ),
        )

    if freq_mhz < _FREQ_LOW_MAX:
        gscn = _low_freq_to_gscn(freq_mhz)
        if gscn is None:
            return GscnLookup(
                False,
                reason=(
                    f"Frequency {freq_mhz} MHz does not fall on the SSB synchronization "
                    f"raster step/offset (N*1200 kHz + M*50 kHz, M in {{1,3,5}}) defined "
                    f"in TS 38.104 Table 5.4.3.1-1 for frequencies below 3000 MHz."
                ),
            )
        if gscn == RESERVED_GSCN:
            return GscnLookup(False, reason=_RESERVED_GSCN_REASON)
        return GscnLookup(True, gscn=gscn, frequency_mhz=freq_mhz)

    if _FREQ_MID_MIN <= freq_mhz < _FREQ_MID_MAX:
        n_dec = (freq_mhz - _FREQ_MID_MIN) / _STEP_MID_MHZ
        if n_dec != n_dec.to_integral_value():
            return GscnLookup(
                False,
                reason=(
                    f"Frequency {freq_mhz} MHz does not fall on the SSB synchronization "
                    f"raster step (N * 1.44 MHz from 3000 MHz) defined in TS 38.104 "
                    f"Table 5.4.3.1-1 for the 3000 - 24250 MHz range."
                ),
            )
        n = int(n_dec)
        if not (_N_MID_MIN <= n <= _N_MID_MAX):
            return GscnLookup(False, reason=f"Frequency {freq_mhz} MHz is out of the mid-range GSCN span.")
        return GscnLookup(True, gscn=7499 + n, frequency_mhz=freq_mhz)

    if _FREQ_HIGH_MIN <= freq_mhz <= _FREQ_HIGH_MAX:
        n_dec = (freq_mhz - _FREQ_HIGH_MIN) / _STEP_HIGH_MHZ
        if n_dec != n_dec.to_integral_value():
            return GscnLookup(
                False,
                reason=(
                    f"Frequency {freq_mhz} MHz does not fall on the SSB synchronization "
                    f"raster step (N * 17.28 MHz from 24250.08 MHz) defined in TS 38.104 "
                    f"Table 5.4.3.1-1 for the 24250 - 100000 MHz range."
                ),
            )
        n = int(n_dec)
        if not (_N_HIGH_MIN <= n <= _N_HIGH_MAX):
            return GscnLookup(False, reason=f"Frequency {freq_mhz} MHz is out of the high-range GSCN span.")
        return GscnLookup(True, gscn=22256 + n, frequency_mhz=freq_mhz)

    # Falls in the gap between the mid-range ceiling (~24248.64 MHz) and the
    # high-range floor (24250.08 MHz) where no SSREF is defined at all.
    return GscnLookup(
        False,
        reason=(
            f"Frequency {freq_mhz} MHz falls in a gap of the global synchronization "
            f"raster (between the 3000-24250 MHz and 24250-100000 MHz segments) where "
            f"no SSB reference frequency (SSREF) is defined."
        ),
    )
