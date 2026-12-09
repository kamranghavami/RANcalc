"""NR-ARFCN <-> frequency conversion per the TS 38.104 global frequency raster.

Reference: 3GPP TS 38.104 V19.6.0, clause 5.4.2.1 and Table 5.4.2.1-1
"NR-ARFCN parameters for the global frequency raster".

    F_REF = F_REF-Offs + delta_F_Global * (N_REF - N_REF-Offs)

All arithmetic is done with ``Decimal`` on an exact kHz grid so that raster
alignment checks (the hardest part of this conversion) never suffer from
binary floating point rounding error.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional, Tuple

from app.core.models import ArfcnLookup

_KHZ_PER_MHZ = Decimal(1000)


@dataclass(frozen=True)
class _RasterSegment:
    freq_min_mhz: Decimal
    freq_max_mhz: Decimal  # inclusive upper bound of the nominal frequency range
    delta_f_global_khz: Decimal
    fref_offs_mhz: Decimal
    nref_offs: int
    nref_min: int
    nref_max: int


# Table 5.4.2.1-1
SEGMENTS: Tuple[_RasterSegment, ...] = (
    _RasterSegment(Decimal("0"), Decimal("3000"), Decimal("5"), Decimal("0"), 0, 0, 599999),
    _RasterSegment(Decimal("3000"), Decimal("24250"), Decimal("15"), Decimal("3000"), 600000, 600000, 2016666),
    _RasterSegment(Decimal("24250"), Decimal("100000"), Decimal("60"), Decimal("24250.08"), 2016667, 2016667, 3279165),
)

ARFCN_MIN = SEGMENTS[0].nref_min
ARFCN_MAX = SEGMENTS[-1].nref_max


def _segment_for_nref(nref: int) -> Optional[_RasterSegment]:
    for seg in SEGMENTS:
        if seg.nref_min <= nref <= seg.nref_max:
            return seg
    return None


def _segment_for_frequency(freq_mhz: Decimal) -> Optional[_RasterSegment]:
    # Boundaries are shared between consecutive segments (e.g. 3000 MHz);
    # the lower segment's upper bound is exclusive so each frequency maps to
    # exactly one segment, matching the NREF range split in the spec table.
    if freq_mhz < SEGMENTS[0].freq_max_mhz:
        return SEGMENTS[0] if freq_mhz >= SEGMENTS[0].freq_min_mhz else None
    if freq_mhz < SEGMENTS[1].freq_max_mhz:
        return SEGMENTS[1]
    if SEGMENTS[2].freq_min_mhz <= freq_mhz <= SEGMENTS[2].freq_max_mhz:
        return SEGMENTS[2]
    return None


def arfcn_to_frequency_mhz(nref: int) -> ArfcnLookup:
    """Compute the channel frequency (MHz) for a given NR-ARFCN (N_REF)."""
    if not isinstance(nref, int):
        return ArfcnLookup(False, reason="NR-ARFCN must be an integer.")
    seg = _segment_for_nref(nref)
    if seg is None:
        return ArfcnLookup(
            False,
            reason=(
                f"NR-ARFCN {nref} is outside the defined global frequency raster "
                f"range ({ARFCN_MIN} - {ARFCN_MAX})."
            ),
        )
    delta_mhz = seg.delta_f_global_khz / _KHZ_PER_MHZ
    freq = seg.fref_offs_mhz + delta_mhz * (nref - seg.nref_offs)
    return ArfcnLookup(True, nref=nref, frequency_mhz=freq)


def frequency_mhz_to_arfcn(freq_mhz: Decimal) -> ArfcnLookup:
    """Compute the NR-ARFCN (N_REF) for a given channel frequency (MHz).

    Returns a failed lookup (with an explanatory reason) when the frequency
    does not land exactly on the global frequency raster granularity
    (delta_F_Global) for its range.
    """
    try:
        freq_mhz = Decimal(freq_mhz)
    except (InvalidOperation, TypeError):
        return ArfcnLookup(False, reason="Invalid frequency value.")

    if freq_mhz < 0 or freq_mhz > SEGMENTS[-1].freq_max_mhz:
        return ArfcnLookup(
            False,
            reason=(
                f"Frequency {freq_mhz} MHz is outside the global frequency raster "
                f"range (0 - {SEGMENTS[-1].freq_max_mhz} MHz)."
            ),
        )

    seg = _segment_for_frequency(freq_mhz)
    if seg is None:
        return ArfcnLookup(
            False,
            reason=f"Frequency {freq_mhz} MHz is outside the global frequency raster range.",
        )

    delta_mhz = seg.delta_f_global_khz / _KHZ_PER_MHZ
    steps = (freq_mhz - seg.fref_offs_mhz) / delta_mhz
    if steps != steps.to_integral_value():
        return ArfcnLookup(
            False,
            reason=(
                f"Frequency {freq_mhz} MHz does not fall on the global frequency raster "
                f"granularity ({seg.delta_f_global_khz} kHz) for this range."
            ),
        )

    nref = seg.nref_offs + int(steps)
    if not (seg.nref_min <= nref <= seg.nref_max):
        return ArfcnLookup(
            False,
            reason=f"Frequency {freq_mhz} MHz resolves to NR-ARFCN {nref}, which is out of range.",
        )
    return ArfcnLookup(True, nref=nref, frequency_mhz=freq_mhz)
