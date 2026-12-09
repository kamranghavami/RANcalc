"""Extension point reserved for Phase 3.

This module intentionally contains no Phase 1 or Phase 2 logic. The 3 MHz
channel raster is implemented in ``app.core.gscn_3mhz``
and wired into ``app.core.calculator`` / ``app/gui/main_window.py`` via the
automatic GSCN raster selection. This module documents *where* Phase 3 plugs
into the existing architecture so it can be added without reworking ``raster.py``,
``gscn.py``, ``gscn_3mhz.py``, ``bands.py`` or ``calculator.py``.

Phase 3 - SCS & channel bandwidth
----------------------------------
* TS 38.104 Tables 5.4.2.3-1/-2 (applicable NR-ARFCN per operating band) and
  5.4.3.3-1/-2 (applicable SS raster entries per operating band) describe,
  per matched band, which subcarrier spacings / channel bandwidths are
  valid for a given frequency.
* Implementation plan: extend ``app.core.models.BandMatch`` with optional
  ``supported_scs`` / ``supported_bandwidths_mhz`` fields, populate them in
  ``app.core.bands.find_matching_bands`` from new JSON data files (extracted
  with a ``tools/extract_scs_bandwidth.py`` script analogous to
  ``tools/extract_bands.py``), and render them in the GUI results table.
* GUI hook: the results table in ``app/gui/main_window.py`` is built with
  named columns so adding "SCS" / "Bandwidth" columns is a local change.
"""
