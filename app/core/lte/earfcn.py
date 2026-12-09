"""EARFCN <-> frequency conversion per TS 36.104 clause 5.7.3.

Unlike NR's global frequency raster (one shared formula split by three
nominal frequency segments), each E-UTRA operating band owns its own
disjoint block of EARFCN numbers for downlink (NDL) and, where the band
has an uplink, a separate disjoint block for uplink (NUL):

    FDL = FDL_low + 0.1 * (NDL - NOffs-DL)      NDL in [NDL_first, NDL_last]
    FUL = FUL_low + 0.1 * (NUL - NOffs-UL)      NUL in [NUL_first, NUL_last]

(TDD bands reuse the same frequency range and same NDL/NUL block for both
directions.) The channel raster is a uniform 100 kHz for every band
(clause 5.7.2) - there is no NR-style per-segment/per-band raster-step
table to layer on top.

Per-band parameters are pre-extracted from the spec document into
``app/data/lte_earfcn.json`` (see ``tools/extract_lte_bands.py``).
"""
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, Optional

from app.core.lte.models import EarfcnLookup

EARFCN_MIN, EARFCN_MAX = 0, 262143
_STEP_MHZ = Decimal("0.1")


def _resolve_data_dir() -> Path:
    """Locate app/data, whether running from source or a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "app" / "data"
    return Path(__file__).resolve().parent.parent.parent / "data"


_DATA_DIR = _resolve_data_dir()
_EARFCN_CACHE: Optional[Dict[str, dict]] = None


def load_earfcn_table() -> Dict[str, dict]:
    """Load (and cache) the per-band EARFCN parameters extracted from
    TS 36.104 Table 5.7.3-1, as ``{band_name: {"fdl_low", "noffs_dl",
    "ndl_first", "ndl_last", "ful_low", "noffs_ul", "nul_first",
    "nul_last"}}`` (the ``ful_*``/``nul_*`` fields are ``None`` for
    downlink-only bands)."""
    global _EARFCN_CACHE
    if _EARFCN_CACHE is None:
        path = _DATA_DIR / "lte_earfcn.json"
        _EARFCN_CACHE = json.loads(path.read_text(encoding="utf-8"))
    return _EARFCN_CACHE


def earfcn_to_frequency_mhz(earfcn: int) -> EarfcnLookup:
    """Find which E-UTRA band's NDL or NUL range contains ``earfcn`` and
    compute its carrier frequency (MHz)."""
    if not isinstance(earfcn, int):
        return EarfcnLookup(False, reason="EARFCN must be an integer.")
    if not (EARFCN_MIN <= earfcn <= EARFCN_MAX):
        return EarfcnLookup(
            False,
            reason=f"EARFCN {earfcn} is outside the defined range ({EARFCN_MIN} - {EARFCN_MAX}).",
        )

    for band, entry in load_earfcn_table().items():
        if entry["ndl_first"] <= earfcn <= entry["ndl_last"]:
            freq = Decimal(str(entry["fdl_low"])) + _STEP_MHZ * (earfcn - entry["noffs_dl"])
            return EarfcnLookup(True, earfcn=earfcn, frequency_mhz=freq, direction="Downlink", band=band)
        if entry["nul_first"] is not None and entry["nul_first"] <= earfcn <= entry["nul_last"]:
            freq = Decimal(str(entry["ful_low"])) + _STEP_MHZ * (earfcn - entry["noffs_ul"])
            return EarfcnLookup(True, earfcn=earfcn, frequency_mhz=freq, direction="Uplink", band=band)

    return EarfcnLookup(
        False,
        reason=f"EARFCN {earfcn} does not fall within any defined E-UTRA band's channel number range.",
    )


def frequency_mhz_to_earfcn_for_band(freq_mhz: Decimal, band: str, direction: str) -> EarfcnLookup:
    """Compute the EARFCN for ``freq_mhz`` against one specific band and
    link direction ("Downlink" or "Uplink")."""
    entry = load_earfcn_table().get(band)
    if entry is None:
        return EarfcnLookup(False, band=band, direction=direction, reason=f"No EARFCN data for band {band}.")

    if direction == "Downlink":
        low, first, last, noffs = entry["fdl_low"], entry["ndl_first"], entry["ndl_last"], entry["noffs_dl"]
    else:
        if entry["ful_low"] is None:
            return EarfcnLookup(
                False, band=band, direction=direction, reason=f"Band {band} has no uplink operating range."
            )
        low, first, last, noffs = entry["ful_low"], entry["nul_first"], entry["nul_last"], entry["noffs_ul"]

    low = Decimal(str(low))
    steps = (freq_mhz - low) / _STEP_MHZ
    if steps != steps.to_integral_value():
        return EarfcnLookup(
            False,
            band=band,
            direction=direction,
            reason=(
                f"Frequency {freq_mhz} MHz does not fall on the 100 kHz channel raster "
                f"for band {band} {direction}."
            ),
        )
    n = noffs + int(steps)
    if not (first <= n <= last):
        return EarfcnLookup(
            False,
            band=band,
            direction=direction,
            reason=f"Frequency {freq_mhz} MHz resolves to EARFCN {n}, which is out of range for band {band} {direction}.",
        )
    return EarfcnLookup(True, earfcn=n, frequency_mhz=freq_mhz, direction=direction, band=band)


def frequency_mhz_to_earfcn(freq_mhz: Decimal) -> EarfcnLookup:
    """Find a band whose uplink or downlink range covers ``freq_mhz`` and
    compute its EARFCN, preferring downlink and the lowest-numbered band
    when more than one matches."""
    try:
        freq_mhz = Decimal(str(freq_mhz))
    except (InvalidOperation, TypeError):
        return EarfcnLookup(False, reason="Invalid frequency value.")

    for band, entry in load_earfcn_table().items():
        fdl_low = Decimal(str(entry["fdl_low"]))
        dl_span = Decimal(entry["ndl_last"] - entry["ndl_first"]) * _STEP_MHZ
        if fdl_low <= freq_mhz <= fdl_low + dl_span:
            result = frequency_mhz_to_earfcn_for_band(freq_mhz, band, "Downlink")
            if result.success:
                return result
        if entry["ful_low"] is not None:
            ful_low = Decimal(str(entry["ful_low"]))
            ul_span = Decimal(entry["nul_last"] - entry["nul_first"]) * _STEP_MHZ
            if ful_low <= freq_mhz <= ful_low + ul_span:
                result = frequency_mhz_to_earfcn_for_band(freq_mhz, band, "Uplink")
                if result.success:
                    return result

    return EarfcnLookup(
        False,
        reason=f"Frequency {freq_mhz} MHz does not fall on the 100 kHz channel raster of any defined E-UTRA band.",
    )
