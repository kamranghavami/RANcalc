"""High-level calculator that ties the raster, GSCN and band-lookup modules
together into a single ``ConversionResult`` for each of the three supported
input kinds (NR-ARFCN, GSCN, frequency).
"""
from decimal import Decimal

from app.core import bands as bands_module
from app.core import gscn as gscn_module
from app.core import gscn_3mhz as gscn_3mhz_module
from app.core import raster as raster_module
from app.core.models import ArfcnLookup, BandMatch, ConversionResult, GscnLookup


def _gscn_3mhz_band_applicability(
    gscn: int, matches: list[BandMatch]
) -> tuple[list[str], list[str]]:
    listed_bands = []
    unlisted_bands = []
    for match in matches:
        is_listed = any(
            entry.get("bandwidth_mhz") == 3
            and entry["first"] <= gscn <= entry["last"]
            and (gscn - entry["first"]) % entry["step"] == 0
            for entry in bands_module.get_gscn_steps_for_band(match.band.name)
        )
        (listed_bands if is_listed else unlisted_bands).append(match.band.name)
    return listed_bands, unlisted_bands


def _gscn_applicability_warning(gscn: GscnLookup, matches: list[BandMatch]) -> str:
    if not gscn.success or not gscn.three_mhz or gscn.gscn is None or not matches:
        return ""
    listed_bands, unlisted_bands = _gscn_3mhz_band_applicability(gscn.gscn, matches)
    if not unlisted_bands:
        return ""
    unlisted = ", ".join(unlisted_bands)
    if listed_bands:
        listed = ", ".join(listed_bands)
        return f"GSCN {gscn.gscn} is listed for {listed} but not for {unlisted}."
    return (
        f"GSCN {gscn.gscn} is on the global 3 MHz raster but is not listed "
        f"for the matching band(s): {unlisted}."
    )


def _gscn_3mhz_for_frequency(
    freq: Decimal, matches: list[BandMatch]
) -> GscnLookup:
    lookup = gscn_3mhz_module.frequency_mhz_to_gscn(freq)
    if (
        lookup.success
        and lookup.gscn is not None
        and matches
    ):
        listed_bands, unlisted_bands = _gscn_3mhz_band_applicability(
            lookup.gscn, matches
        )
        if not listed_bands:
            bands = ", ".join(unlisted_bands)
            return GscnLookup(
                False,
                gscn=lookup.gscn,
                frequency_mhz=lookup.frequency_mhz,
                reason=(
                    f"GSCN {lookup.gscn} is on the global 3 MHz raster but is not "
                    f"listed for the matching band(s): {bands}."
                ),
                three_mhz=True,
            )
    return lookup


def from_arfcn(nref: int) -> ConversionResult:
    arfcn_lookup = raster_module.arfcn_to_frequency_mhz(nref)
    if not arfcn_lookup.success:
        raise ValueError(arfcn_lookup.reason)

    freq = arfcn_lookup.frequency_mhz
    matches = bands_module.find_matching_bands(freq)
    gscn_lookup = gscn_module.frequency_mhz_to_gscn(freq)
    gscn_3mhz_lookup = _gscn_3mhz_for_frequency(freq, matches)
    return ConversionResult(
        input_kind="arfcn",
        frequency_mhz=freq,
        arfcn=arfcn_lookup,
        gscn=gscn_lookup,
        matching_bands=matches,
        gscn_3mhz=gscn_3mhz_lookup,
        gscn_applicability_warning=_gscn_applicability_warning(
            gscn_3mhz_lookup, matches
        ),
    )


def from_gscn(gscn: int) -> ConversionResult:
    three_mhz = gscn_3mhz_module.is_3mhz_gscn(gscn)
    module = gscn_3mhz_module if three_mhz else gscn_module
    gscn_lookup = module.gscn_to_frequency_mhz(gscn)
    if not gscn_lookup.success:
        raise ValueError(gscn_lookup.reason)

    freq = gscn_lookup.frequency_mhz
    arfcn_lookup = raster_module.frequency_mhz_to_arfcn(freq)
    matches = bands_module.find_matching_bands(freq)
    applicability_warning = _gscn_applicability_warning(gscn_lookup, matches)
    return ConversionResult(
        input_kind="gscn",
        frequency_mhz=freq,
        arfcn=arfcn_lookup,
        gscn=gscn_lookup,
        matching_bands=matches,
        gscn_applicability_warning=applicability_warning,
    )


def from_frequency(freq_mhz: Decimal) -> ConversionResult:
    if freq_mhz < 0 or freq_mhz > raster_module.SEGMENTS[-1].freq_max_mhz:
        raise ValueError(
            f"Frequency {freq_mhz} MHz is outside the supported range "
            f"(0 - {raster_module.SEGMENTS[-1].freq_max_mhz} MHz)."
        )

    arfcn_lookup = raster_module.frequency_mhz_to_arfcn(freq_mhz)
    matches = bands_module.find_matching_bands(freq_mhz)
    gscn_lookup = gscn_module.frequency_mhz_to_gscn(freq_mhz)
    gscn_3mhz_lookup = _gscn_3mhz_for_frequency(freq_mhz, matches)
    return ConversionResult(
        input_kind="frequency",
        frequency_mhz=freq_mhz,
        arfcn=arfcn_lookup,
        gscn=gscn_lookup,
        matching_bands=matches,
        gscn_3mhz=gscn_3mhz_lookup,
        gscn_applicability_warning=_gscn_applicability_warning(
            gscn_3mhz_lookup, matches
        ),
    )
