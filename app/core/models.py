"""Shared data structures used across the core conversion/lookup modules.

Keeping these in one place lets the 3 MHz raster and Phase 3
(SCS / channel bandwidth) extend the result objects without having to touch
the Phase 1 conversion logic.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional


@dataclass(frozen=True)
class ArfcnLookup:
    """Result of an ARFCN <-> frequency conversion attempt."""

    success: bool
    nref: Optional[int] = None
    frequency_mhz: Optional[Decimal] = None
    reason: str = ""


@dataclass(frozen=True)
class GscnLookup:
    """Result of a GSCN <-> frequency conversion attempt."""

    success: bool
    gscn: Optional[int] = None
    frequency_mhz: Optional[Decimal] = None
    reason: str = ""
    # True when the result comes from the special band-n100 SSREF table
    # (TS 38.104 Table 5.4.3.1-3) rather than the generic global raster.
    special_n100: bool = False
    # True when the result comes from the 3 MHz channel bandwidth raster
    # (TS 38.104 Table 5.4.3.1-2, see app.core.gscn_3mhz).
    three_mhz: bool = False


@dataclass(frozen=True)
class Band:
    """A terrestrial or NTN operating band from TS 38.104 or TS 38.101-5."""

    name: str
    range_type: str  # FR1, FR2, FR1-NTN or FR2-NTN
    ul_low_mhz: Optional[Decimal]
    ul_high_mhz: Optional[Decimal]
    dl_low_mhz: Optional[Decimal]
    dl_high_mhz: Optional[Decimal]
    duplex: str
    notes: str = ""


@dataclass(frozen=True)
class BandMatch:
    """A Band that covers a specific frequency, plus which link(s) matched."""

    band: Band
    matched_links: List[str] = field(default_factory=list)  # "Uplink"/"Downlink"


@dataclass(frozen=True)
class ConversionResult:
    """Aggregate result returned by the calculator for one user query."""

    input_kind: str  # "arfcn" | "gscn" | "frequency"
    frequency_mhz: Decimal
    arfcn: ArfcnLookup
    gscn: GscnLookup
    matching_bands: List[BandMatch]
    gscn_3mhz: Optional[GscnLookup] = None
    gscn_applicability_warning: str = ""
