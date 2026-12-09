"""High-level calculator that ties the EARFCN and band-lookup modules
together into a single ``LteConversionResult`` for each of the two
supported input kinds (EARFCN, frequency). As in the NR tab, the GUI
handles independent band browsing without going through this module.
"""
from decimal import Decimal

from app.core.lte import bands as bands_module
from app.core.lte import earfcn as earfcn_module
from app.core.lte.models import LteConversionResult


def from_earfcn(earfcn: int) -> LteConversionResult:
    lookup = earfcn_module.earfcn_to_frequency_mhz(earfcn)
    if not lookup.success:
        raise ValueError(lookup.reason)

    freq = lookup.frequency_mhz
    matches = bands_module.find_matching_bands(freq)
    return LteConversionResult(
        input_kind="earfcn",
        frequency_mhz=freq,
        earfcn=lookup,
        matching_bands=matches,
    )


def from_frequency(freq_mhz: Decimal) -> LteConversionResult:
    matches = bands_module.find_matching_bands(freq_mhz)
    if not matches:
        raise ValueError(
            f"Frequency {freq_mhz} MHz does not fall within any defined E-UTRA operating band."
        )

    lookup = earfcn_module.frequency_mhz_to_earfcn(freq_mhz)
    return LteConversionResult(
        input_kind="frequency",
        frequency_mhz=freq_mhz,
        earfcn=lookup,
        matching_bands=matches,
    )
