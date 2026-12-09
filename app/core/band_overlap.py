"""Frequency-range intersections between operating bands of one radio technology."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, TypeVar, Union

from app.core.lte.models import LteBand
from app.core.models import Band

BandT = TypeVar("BandT", Band, LteBand)


@dataclass(frozen=True)
class LinkOverlap:
    selected_link: str
    other_link: str
    low_mhz: Decimal
    high_mhz: Decimal


def _link_ranges(band: Union[Band, LteBand]) -> list[tuple[str, Decimal, Decimal]]:
    ranges = []
    if band.ul_low_mhz is not None and band.ul_high_mhz is not None:
        if (
            band.duplex == "TDD"
            and band.ul_low_mhz == band.dl_low_mhz
            and band.ul_high_mhz == band.dl_high_mhz
        ):
            return [("UL/DL", band.ul_low_mhz, band.ul_high_mhz)]
        ranges.append(("UL", band.ul_low_mhz, band.ul_high_mhz))
    if band.dl_low_mhz is not None and band.dl_high_mhz is not None:
        ranges.append(("DL", band.dl_low_mhz, band.dl_high_mhz))
    return ranges


def find_overlapping_bands(
    selected: BandT, bands: Iterable[BandT]
) -> list[tuple[BandT, list[LinkOverlap]]]:
    """Return each other band that shares positive bandwidth, in catalog order."""
    selected_ranges = _link_ranges(selected)
    matches = []
    for band in bands:
        if band.name == selected.name:
            continue
        overlaps = []
        other_ranges = _link_ranges(band)
        for selected_link, low, high in selected_ranges:
            for other_link, other_low, other_high in other_ranges:
                start, end = max(low, other_low), min(high, other_high)
                if start < end:
                    overlaps.append(LinkOverlap(selected_link, other_link, start, end))
        if overlaps:
            matches.append((band, overlaps))
    return matches
