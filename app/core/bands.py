"""Terrestrial and satellite NR operating band lookup (TS 38.104 and TS 38.101-5).

Band data is pre-extracted from the spec document into JSON files under
``app/data`` (see ``tools/extract_bands.py``) so the parsing logic for the
(rather irregularly formatted) Word tables stays out of the runtime app.
"""
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

from app.core.models import Band, BandMatch


def _resolve_data_dir() -> Path:
    """Locate app/data, whether running from source or a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "app" / "data"
    return Path(__file__).resolve().parent.parent / "data"


_DATA_DIR = _resolve_data_dir()


def _to_decimal(value) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def _load_band_file(filename: str) -> List[Band]:
    path = _DATA_DIR / filename
    raw = json.loads(path.read_text(encoding="utf-8"))
    bands = []
    for row in raw:
        bands.append(
            Band(
                name=row["band"],
                range_type=row["range"],
                ul_low_mhz=_to_decimal(row.get("ul_low_mhz")),
                ul_high_mhz=_to_decimal(row.get("ul_high_mhz")),
                dl_low_mhz=_to_decimal(row.get("dl_low_mhz")),
                dl_high_mhz=_to_decimal(row.get("dl_high_mhz")),
                duplex=row.get("duplex", ""),
                notes=row.get("notes", ""),
            )
        )
    return bands


_BANDS_CACHE: Optional[List[Band]] = None


def load_all_bands() -> List[Band]:
    """Load (and cache) terrestrial and NTN operating bands."""
    global _BANDS_CACHE
    if _BANDS_CACHE is None:
        _BANDS_CACHE = [
            band for filename in ("bands_fr1.json", "bands_fr2.json", "bands_ntn.json")
            for band in _load_band_file(filename)
        ]
    return _BANDS_CACHE


_BAND_NOTES_CACHE: Optional[Dict[str, Dict[str, str]]] = None

_NOTE_REF_RE = re.compile(r"Note\s+(\d+)", re.IGNORECASE)


def load_band_notes() -> Dict[str, Dict[str, str]]:
    """Load operating-band notes keyed by frequency range, then table note number."""
    global _BAND_NOTES_CACHE
    if _BAND_NOTES_CACHE is None:
        path = _DATA_DIR / "band_notes.json"
        _BAND_NOTES_CACHE = json.loads(path.read_text(encoding="utf-8"))
    return _BAND_NOTES_CACHE


def format_band_note(band: Band) -> str:
    """Expand a band's raw note reference(s) (e.g. ``"Note 10"`` or
    ``"Note 3, Note 12"``) into their full footnote text, one per line
    (e.g. ``"NOTE 10: This band is applicable to CEPT countries ..."``).

    Returns "" if the band has no notes, or the raw reference unchanged if
    it doesn't match the expected "Note <n>" format.
    """
    if not band.notes:
        return ""

    refs = _NOTE_REF_RE.findall(band.notes)
    if not refs:
        return band.notes

    notes_for_range = load_band_notes().get(band.range_type, {})
    lines = []
    for number in refs:
        text = notes_for_range.get(number)
        lines.append(f"NOTE {number}: {text}" if text else f"NOTE {number}")
    return "\n".join(lines)


_ARFCN_STEPS_CACHE: Optional[Dict[str, List[dict]]] = None
_GSCN_STEPS_CACHE: Optional[Dict[str, List[dict]]] = None


def load_arfcn_steps() -> Dict[str, List[dict]]:
    """Load (and cache) per-band NR-ARFCN raster step data extracted from
    TS 38.104 and TS 38.101-5 clause 5.4.2.3, as
    ``{band_name: [{"delta_f_raster_khz": int, "ul": {"first", "step",
    "last"} | None, "dl": {...} | None}, ...]}`` - one list entry per
    supported channel raster (some bands support more than one, e.g. both
    15 kHz and 30 kHz). Step sizes are reported in NR-ARFCN units, matching
    how the spec itself defines them (not Hz/kHz)."""
    global _ARFCN_STEPS_CACHE
    if _ARFCN_STEPS_CACHE is None:
        path = _DATA_DIR / "arfcn_steps.json"
        _ARFCN_STEPS_CACHE = json.loads(path.read_text(encoding="utf-8"))
    return _ARFCN_STEPS_CACHE


def load_gscn_steps() -> Dict[str, List[dict]]:
    """Load (and cache) per-band GSCN raster step data extracted from
    TS 38.104 and TS 38.101-5 clause 5.4.3.3 (FR1 and NTN 3 MHz rows carry
    ``bandwidth_mhz=3``), as ``{band_name: [{"scs": str, "pattern": str,
    "first": int, "step": int, "last": int}, ...]}`` - one list entry per
    supported SS Block SCS/pattern/range combination. An optional ``note``
    describes entry-specific restrictions. Step sizes are reported in
    GSCN units, matching how the spec itself defines them (not Hz/MHz)."""
    global _GSCN_STEPS_CACHE
    if _GSCN_STEPS_CACHE is None:
        path = _DATA_DIR / "gscn_steps.json"
        _GSCN_STEPS_CACHE = json.loads(path.read_text(encoding="utf-8"))
    return _GSCN_STEPS_CACHE


def get_arfcn_steps_for_band(band_name: str) -> List[dict]:
    """Shortcut for ``load_arfcn_steps().get(band_name, [])``."""
    return load_arfcn_steps().get(band_name, [])


def get_gscn_steps_for_band(band_name: str) -> List[dict]:
    """Shortcut for ``load_gscn_steps().get(band_name, [])``."""
    return load_gscn_steps().get(band_name, [])


def find_matching_bands(freq_mhz: Decimal, bands: Optional[List[Band]] = None) -> List[BandMatch]:
    """Return every operating band whose UL and/or DL range covers ``freq_mhz``."""
    if bands is None:
        bands = load_all_bands()

    matches: List[BandMatch] = []
    for band in bands:
        links: List[str] = []
        ul_hit = band.ul_low_mhz is not None and band.ul_low_mhz <= freq_mhz <= band.ul_high_mhz
        dl_hit = band.dl_low_mhz is not None and band.dl_low_mhz <= freq_mhz <= band.dl_high_mhz

        if band.duplex in ("TDD",) and ul_hit and dl_hit and band.ul_low_mhz == band.dl_low_mhz:
            # TDD bands share one range for UL and DL - report it once.
            links.append("Uplink/Downlink (TDD)")
        else:
            if ul_hit:
                links.append("Uplink")
            if dl_hit:
                links.append("Downlink")

        if links:
            matches.append(BandMatch(band=band, matched_links=links))

    return matches
