"""Shared data structures for the LTE (E-UTRA) core modules.

Mirrors ``app.core.models`` (the NR equivalent); kept as a separate set of
dataclasses rather than reusing the NR ones since LTE has no GSCN/SSB-raster
concept and EARFCN lookups carry a link direction and owning band that
NR-ARFCN lookups don't need.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional


@dataclass(frozen=True)
class EarfcnLookup:
    """Result of an EARFCN <-> frequency conversion attempt."""

    success: bool
    earfcn: Optional[int] = None
    frequency_mhz: Optional[Decimal] = None
    # "Downlink" or "Uplink" - which link direction this EARFCN belongs to.
    direction: str = ""
    # The E-UTRA operating band (e.g. "1") this EARFCN was resolved against.
    band: str = ""
    reason: str = ""


@dataclass(frozen=True)
class LteBand:
    """A single row from TS 36.104 Table 5.5-1 "E-UTRA frequency bands"."""

    name: str
    ul_low_mhz: Optional[Decimal]
    ul_high_mhz: Optional[Decimal]
    dl_low_mhz: Optional[Decimal]
    dl_high_mhz: Optional[Decimal]
    duplex: str
    notes: str = ""


@dataclass(frozen=True)
class LteBandMatch:
    """An LteBand that covers a specific frequency, plus which link(s) matched."""

    band: LteBand
    matched_links: List[str] = field(default_factory=list)  # "Uplink"/"Downlink"


@dataclass(frozen=True)
class LteConversionResult:
    """Aggregate result returned by the LTE calculator for one user query."""

    input_kind: str  # "earfcn" | "frequency" | "band"
    frequency_mhz: Decimal
    earfcn: EarfcnLookup
    matching_bands: List[LteBandMatch]
