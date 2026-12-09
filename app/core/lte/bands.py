"""E-UTRA (LTE) operating band lookup per TS 36.104 Table 5.5-1.

Band data is pre-extracted from the spec document into JSON files under
``app/data`` (see ``tools/extract_lte_bands.py``) so the parsing logic for
the (irregularly formatted) Word tables stays out of the runtime app.
"""
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional

from app.core.lte.models import LteBand, LteBandMatch


def _resolve_data_dir() -> Path:
    """Locate app/data, whether running from source or a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "app" / "data"
    return Path(__file__).resolve().parent.parent.parent / "data"


_DATA_DIR = _resolve_data_dir()


def _to_decimal(value) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


_BANDS_CACHE: Optional[List[LteBand]] = None


def load_all_bands() -> List[LteBand]:
    """Load (and cache) all E-UTRA operating bands."""
    global _BANDS_CACHE
    if _BANDS_CACHE is None:
        path = _DATA_DIR / "lte_bands.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        _BANDS_CACHE = [
            LteBand(
                name=row["band"],
                ul_low_mhz=_to_decimal(row.get("ul_low_mhz")),
                ul_high_mhz=_to_decimal(row.get("ul_high_mhz")),
                dl_low_mhz=_to_decimal(row.get("dl_low_mhz")),
                dl_high_mhz=_to_decimal(row.get("dl_high_mhz")),
                duplex=row.get("duplex", ""),
                notes=row.get("notes", ""),
            )
            for row in raw
        ]
    return _BANDS_CACHE


_BAND_NOTES_CACHE: Optional[Dict[str, str]] = None

_NOTE_REF_RE = re.compile(r"Note\s+(\d+)", re.IGNORECASE)


def load_band_notes() -> Dict[str, str]:
    """Load (and cache) the full footnote text for Table 5.5-1 notes, as
    ``{"1": "...", ...}``."""
    global _BAND_NOTES_CACHE
    if _BAND_NOTES_CACHE is None:
        path = _DATA_DIR / "lte_band_notes.json"
        _BAND_NOTES_CACHE = json.loads(path.read_text(encoding="utf-8"))
    return _BAND_NOTES_CACHE


def format_band_note(band: LteBand) -> str:
    """Expand a band's raw note reference(s) (e.g. ``"Note 1"`` or
    ``"Note 3, Note 4"``) into their full footnote text, one per line.

    Returns "" if the band has no notes, or the raw reference unchanged if
    it doesn't match the expected "Note <n>" format.
    """
    if not band.notes:
        return ""

    refs = _NOTE_REF_RE.findall(band.notes)
    if not refs:
        return band.notes

    notes = load_band_notes()
    lines = []
    for number in refs:
        text = notes.get(number)
        lines.append(f"NOTE {number}: {text}" if text else f"NOTE {number}")
    return "\n".join(lines)


def find_matching_bands(freq_mhz: Decimal, bands: Optional[List[LteBand]] = None) -> List[LteBandMatch]:
    """Return every operating band whose UL and/or DL range covers ``freq_mhz``."""
    if bands is None:
        bands = load_all_bands()

    matches: List[LteBandMatch] = []
    for band in bands:
        links: List[str] = []
        ul_hit = band.ul_low_mhz is not None and band.ul_low_mhz <= freq_mhz <= band.ul_high_mhz
        dl_hit = band.dl_low_mhz is not None and band.dl_low_mhz <= freq_mhz <= band.dl_high_mhz

        if band.duplex == "TDD" and ul_hit and dl_hit and band.ul_low_mhz == band.dl_low_mhz:
            # TDD bands share one range for UL and DL - report it once.
            links.append("Uplink/Downlink (TDD)")
        else:
            if ul_hit:
                links.append("Uplink")
            if dl_hit:
                links.append("Downlink")

        if links:
            matches.append(LteBandMatch(band=band, matched_links=links))

    return matches
