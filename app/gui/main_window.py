"""Main window for the 5G NR / LTE Channel Parameter Calculator.

The top-level ``MainWindow`` hosts two tabs: ``NrTab`` (TS 38.104 / TS 38.101-5, this
module - NR-ARFCN / GSCN / Frequency / Band cross-conversion with automatic
3 MHz channel bandwidth raster selection) and ``LteTab``
(TS 36.104, ``app/gui/lte_tab.py`` - EARFCN / Frequency / Band
cross-conversion). Phase 3 (SCS / channel bandwidth) will extend the NR
results table with additional columns.
"""
from decimal import Decimal
from typing import Optional

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QTabWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.core import bands as bands_module
from app.core import calculator
from app.core.band_overlap import find_overlapping_bands
from app.core.models import Band, GscnLookup
from app.core.validation import InputValidationError, parse_positive_decimal, parse_positive_int
from app.gui.details import (
    LINK_RANGE_HEADERS, BandDetails, OverlappingBands, ResultSummary, band_table,
    format_mhz_range, overlap_cells,
)
from app.gui.lte_tab import LteTab
from app.gui.band_selector import BandSelector, inspect_band_button

INPUT_ARFCN = "arfcn"
INPUT_GSCN = "gscn"
INPUT_FREQUENCY = "frequency"

MODE_LABELS = {
    INPUT_ARFCN: "NR-ARFCN",
    INPUT_GSCN: "GSCN",
    INPUT_FREQUENCY: "Channel Frequency (MHz)",
}
MODE_PLACEHOLDERS = {
    INPUT_ARFCN: "e.g. 620000 (range 0 - 3279165)",
    INPUT_GSCN: "e.g. 7599 or 37492 (3 MHz, n256)",
    INPUT_FREQUENCY: "e.g. 3300 (range 0 - 100000 MHz)",
}


def _band_sort_key(band):
    """Sort NR operating bands numerically by their "n<N>" suffix."""
    digits = "".join(ch for ch in band.name if ch.isdigit())
    return int(digits) if digits else 0


def _format_decimal(value: Decimal) -> str:
    """Render a Decimal without insignificant trailing zeros."""
    return format(value.normalize(), "f")


def _format_mhz(value: Decimal) -> str:
    """Format a frequency for display, trimming insignificant trailing zeros."""
    return f"{_format_decimal(value)} MHz"


def _format_arfcn_steps(variants) -> str:
    """Format a band's Table 5.4.2.3-1/-2 NR-ARFCN raster step entries.

    One line per supported channel raster (delta_F_Raster), e.g.:
        "delta_F_Raster 100 kHz: UL 384000-396000 (step 20)  DL 422000-434000 (step 20)"
    Step sizes are reported in NR-ARFCN units, as the spec itself defines them.
    """
    if not variants:
        return "N/A (not listed in TS 38.104 Table 5.4.2.3-1/-2 for this band)"

    lines = []
    for variant in variants:
        kind = " (enhanced)" if variant.get("enhanced") else ""
        parts = [f"\u0394F_Raster {variant['delta_f_raster_khz']} kHz{kind}:"]
        for label in ("ul", "dl"):
            entry = variant.get(label)
            if entry:
                parts.append(f"{label.upper()} {entry['first']}-{entry['last']} (step {entry['step']})")
            else:
                parts.append(f"{label.upper()} N/A")
        lines.append("  ".join(parts))
    return "\n".join(lines)


def _format_gscn_steps(variants, range_type: str = "") -> str:
    """Format a band's GSCN raster entries, including their source table.

    One line per supported SS Block SCS/pattern, e.g.:
        "SCS 15 kHz (Case A): GSCN 5279-5419 (step 1)"
    The 3 MHz NTN entry cites TS 38.101-5 Table 5.4.3.3-1a.
    Step sizes are reported in GSCN units, as the spec itself defines them.
    """
    if not variants:
        return "N/A (not listed in TS 38.104 Table 5.4.3.3-1/-2 for this band)"

    lines = []
    for variant in variants:
        bandwidth = ""
        if variant.get("bandwidth_mhz") == 3:
            table = " (TS 38.101-5 Table 5.4.3.3-1a)" if range_type.endswith("-NTN") else ""
            bandwidth = f"3 MHz channel{table}: "
        span = str(variant["first"]) if variant["first"] == variant["last"] else (
            f"{variant['first']}-{variant['last']} (step {variant['step']})"
        )
        note = f" \u2014 {variant['note']}" if variant.get("note") else ""
        lines.append(
            f"{bandwidth}SCS {variant['scs']} ({variant['pattern']}): GSCN {span}{note}"
        )
    return "\n".join(lines)


def _format_gscn_lookup(lookup: GscnLookup, *, include_raster: bool = False) -> str:
    if not lookup.success or lookup.gscn is None:
        return "No valid GSCN"
    if lookup.special_n100:
        if lookup.three_mhz:
            return f"{lookup.gscn} (n100 special entry, 3 MHz / 12 PRB)"
        return f"{lookup.gscn} (n100 special entry, 5 MHz / 20 PRB)"
    if lookup.three_mhz:
        raster = "3 MHz raster; " if include_raster else ""
        return f"{lookup.gscn} ({raster}15 PRB with punctured PBCH)"
    raster = " (above-3-MHz raster)" if include_raster else ""
    return f"{lookup.gscn}{raster}"


def _gscn_rows(result) -> list[tuple[str, GscnLookup]]:
    """(raster label, lookup) pairs shown in the GSCN result row."""
    if result.input_kind == INPUT_GSCN:
        return [("", result.gscn)]
    return [
        (label, lookup)
        for label, lookup in (("Above-3-MHz raster", result.gscn), ("3 MHz raster", result.gscn_3mhz))
        if lookup is not None
    ]


def _shows_gscn(lookup: GscnLookup) -> bool:
    """Whether the result row displays a GSCN number for ``lookup``."""
    return lookup.gscn is not None and (lookup.success or lookup.three_mhz)


def _displayed_gscns(result) -> list[int]:
    return [lookup.gscn for _, lookup in _gscn_rows(result) if _shows_gscn(lookup)]


class NrTab(QWidget):
    """NR terrestrial and satellite channel calculator."""

    reference = (
        "Reference: 3GPP TS 38.104 (terrestrial) and TS 38.101-5 (NTN), "
        "both V19.6.0, clauses 5.2 (operating bands), "
        "5.4.2 (NR-ARFCN / global frequency raster) and 5.4.3 (GSCN / "
        "global synchronization raster)."
    )

    def __init__(self):
        super().__init__()
        self._last_result = None
        self._build_ui()
        self.mode_buttons[INPUT_FREQUENCY].setChecked(True)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(16, 16, 16, 16)

        root.addWidget(self._build_header())
        panels = QHBoxLayout()
        panels.addWidget(self._build_bands_group(), stretch=1)
        panels.addWidget(self._build_input_group(), stretch=1)
        root.addLayout(panels, stretch=1)

    def _build_header(self) -> QWidget:
        title = QLabel("5G NR Channel Calculator")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)

        subtitle = QLabel("Terrestrial NR (TS 38.104) and satellite NR (TS 38.101-5)")
        subtitle.setStyleSheet("color: #555;")

        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        return box

    def _build_input_group(self) -> QWidget:
        group = QGroupBox("Input Channel")
        outer = QVBoxLayout(group)

        mode_row = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        self.mode_buttons = {}
        for key in (INPUT_ARFCN, INPUT_GSCN, INPUT_FREQUENCY):
            radio = QRadioButton(MODE_LABELS[key])
            radio.toggled.connect(self._on_mode_changed)
            self.mode_group.addButton(radio)
            self.mode_buttons[key] = radio
            mode_row.addWidget(radio)
        mode_row.addStretch(1)
        outer.addLayout(mode_row)

        value_row = QHBoxLayout()
        self.value_label = QLabel(MODE_LABELS[INPUT_FREQUENCY] + ":")
        self.value_edit = QLineEdit()
        self.value_edit.returnPressed.connect(self._on_calculate)
        value_row.addWidget(self.value_label)
        value_row.addWidget(self.value_edit, stretch=1)
        outer.addLayout(value_row)

        button_row = QHBoxLayout()
        self.calculate_button = QPushButton("Calculate")
        self.calculate_button.setDefault(True)
        self.calculate_button.clicked.connect(self._on_calculate)
        self.reset_button = QPushButton("Reset / Clear")
        self.reset_button.clicked.connect(self._on_reset)
        button_row.addWidget(self.calculate_button)
        button_row.addWidget(self.reset_button)
        button_row.addStretch(1)
        outer.addLayout(button_row)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #b00020; font-weight: bold;")
        self.error_label.setWordWrap(True)
        outer.addWidget(self.error_label)
        outer.addWidget(self._build_results_group())
        outer.addWidget(self._build_matching_bands_group(), stretch=1)

        return group

    def _build_results_group(self) -> QWidget:
        group = self.results_group = ResultSummary()
        self.freq_value_label = group.add_value("Channel Frequency:")
        self.arfcn_value_label = group.add_value("NR-ARFCN:")
        self.gscn_value_label = group.add_value("GSCN:")
        self.gscn_warning_label = QLabel("")
        self.gscn_warning_label.setWordWrap(True)
        self.gscn_warning_label.setStyleSheet(
            "color: #8a6100; background-color: #fff6e0; border: 1px solid #f0d890; "
            "border-radius: 4px; padding: 6px;"
        )
        self.gscn_warning_label.setVisible(False)
        group.form.addRow(self.gscn_warning_label)
        group.copy_all_button.clicked.connect(self._copy_results)
        return group

    def _build_bands_group(self) -> QWidget:
        group = QGroupBox("NR Operating Bands")
        layout = QVBoxLayout(group)
        self._bands = sorted(bands_module.load_all_bands(), key=_band_sort_key)
        self.band_selector = BandSelector(self._bands)
        self.band_combo = self.band_selector.combo
        layout.addWidget(self.band_selector)

        self.band_details = BandDetails()
        layout.addWidget(self.band_details, stretch=1)
        self.overlapping_bands = OverlappingBands(["Range"])
        layout.addWidget(self.overlapping_bands, stretch=1)
        self.band_selector.selection_changed.connect(self._display_band)
        self._display_band(self.band_combo.currentData())

        return group

    def _build_matching_bands_group(self) -> QWidget:
        group = QGroupBox("Matching bands for this channel")
        layout = QVBoxLayout(group)

        self.bands_table = band_table(
            ["Band", "Range", "Duplex", "Matched Link", *LINK_RANGE_HEADERS]
        )
        layout.addWidget(self.bands_table, stretch=1)
        self.inspect_button = inspect_band_button(self.bands_table, self.band_selector)
        layout.addWidget(self.inspect_button)

        self.no_bands_label = QLabel("No matching NR operating bands for this frequency.")
        self.no_bands_label.setWordWrap(True)
        self.no_bands_label.setStyleSheet("color: #555; font-style: italic;")
        self.no_bands_label.setVisible(False)
        layout.addWidget(self.no_bands_label)

        return group

    # ------------------------------------------------------------- actions
    def _current_mode(self) -> str:
        for key, radio in self.mode_buttons.items():
            if radio.isChecked():
                return key
        return INPUT_FREQUENCY

    def _on_mode_changed(self) -> None:
        mode = self._current_mode()
        self.value_label.setText(MODE_LABELS[mode] + ":")
        self.error_label.setText("")
        self.value_edit.setPlaceholderText(MODE_PLACEHOLDERS[mode])
        self.value_edit.setText(self._value_for_mode(mode))

    def _value_for_mode(self, mode: str) -> str:
        """The last calculated value for ``mode``, or "" if none/invalid."""
        result = self._last_result
        if result is None:
            return ""
        if mode == INPUT_FREQUENCY:
            return _format_decimal(result.frequency_mhz)
        if mode == INPUT_ARFCN:
            return str(result.arfcn.nref) if result.arfcn.success else ""
        if mode == INPUT_GSCN:
            # Same candidate order as the GSCN result row, so the input always
            # shows the first GSCN displayed for this channel.
            gscns = _displayed_gscns(result)
            return str(gscns[0]) if gscns else ""
        return ""

    def _on_reset(self) -> None:
        self._last_result = None
        self.value_edit.clear()
        self.mode_buttons[INPUT_FREQUENCY].setChecked(True)
        self.error_label.setText("")
        self.results_group.clear()
        self.gscn_warning_label.setVisible(False)
        self.bands_table.setRowCount(0)
        self.bands_table.setVisible(True)
        self.inspect_button.setEnabled(False)
        self.no_bands_label.setVisible(False)
        self.value_edit.setFocus()

    def _on_calculate(self) -> None:
        self.error_label.setText("")
        mode = self._current_mode()

        text = self.value_edit.text()
        try:
            if mode == INPUT_ARFCN:
                nref = parse_positive_int(text, MODE_LABELS[INPUT_ARFCN])
                result = calculator.from_arfcn(nref)
            elif mode == INPUT_GSCN:
                gscn_value = parse_positive_int(text, MODE_LABELS[INPUT_GSCN])
                result = calculator.from_gscn(gscn_value)
            else:
                freq = parse_positive_decimal(text, MODE_LABELS[INPUT_FREQUENCY])
                result = calculator.from_frequency(freq)
        except (InputValidationError, ValueError) as exc:
            self.error_label.setText(str(exc))
            return

        self._last_result = result
        self._display_result(result)

    def _display_band(self, band: Optional[Band]) -> None:
        self.band_details.setVisible(band is not None)
        self.overlapping_bands.setVisible(band is not None)
        if band is None:
            return
        self.band_details.show_fields([
            ("Band", band.name),
            ("Frequency Range", band.range_type),
            ("Duplex Mode", band.duplex or "N/A"),
            ("Uplink Range", format_mhz_range(band.ul_low_mhz, band.ul_high_mhz)),
            ("Downlink Range", format_mhz_range(band.dl_low_mhz, band.dl_high_mhz)),
            ("NR-ARFCN Raster", _format_arfcn_steps(bands_module.get_arfcn_steps_for_band(band.name))),
            ("GSCN / SS Raster", _format_gscn_steps(
                bands_module.get_gscn_steps_for_band(band.name), band.range_type
            )),
            ("Notes", bands_module.format_band_note(band) or "\u2014"),
        ])
        self.overlapping_bands.show_rows([
            [other.name, *overlap_cells(other, overlaps, include_range_unit=False), other.range_type]
            for other, overlaps in find_overlapping_bands(band, self._bands)
        ])

    def _display_result(self, result) -> None:
        self.freq_value_label.set_value(_format_mhz(result.frequency_mhz), _format_decimal(result.frequency_mhz))

        if result.arfcn.success:
            self.arfcn_value_label.set_value(str(result.arfcn.nref), str(result.arfcn.nref))
        else:
            self.arfcn_value_label.set_value(f"No valid NR-ARFCN \u2014 {result.arfcn.reason}")

        rows = _gscn_rows(result)
        gscn_lookups = [lookup for _, lookup in rows]
        display_lines = []
        copy_values = []
        for label, lookup in rows:
            if lookup.success and _shows_gscn(lookup):
                formatted = _format_gscn_lookup(lookup, include_raster=not label)
                display_lines.append(f"{label}: {formatted}" if label else formatted)
                copy_values.append(str(lookup.gscn))
            elif _shows_gscn(lookup):
                prefix = f"GSCN {lookup.gscn} is on the global 3 MHz raster but is "
                reason = lookup.reason.removeprefix(prefix)
                display_lines.append(f"{label}: {lookup.gscn} ({reason})")
            elif result.input_kind != INPUT_GSCN:
                display_lines.append(f"{label}: no valid GSCN")

        self.gscn_value_label.set_value(
            "\n".join(display_lines) if display_lines else "No valid GSCN",
            ",".join(copy_values) if copy_values else None,
        )
        warning = result.gscn_applicability_warning
        if not copy_values:
            reasons = [lookup.reason for lookup in gscn_lookups if lookup is not None and lookup.reason]
            has_unlisted_3mhz_candidate = any(
                lookup is not None
                and lookup.three_mhz
                and lookup.gscn is not None
                and not lookup.success
                for lookup in gscn_lookups
            )
            prefix = (
                "No band-applicable GSCN candidate exists: "
                if has_unlisted_3mhz_candidate
                else "No valid GSCN exists: "
            )
            warning = prefix + " ".join(reasons)
        if warning:
            self.gscn_warning_label.setText(warning)
            self.gscn_warning_label.setVisible(True)
        else:
            self.gscn_warning_label.setVisible(False)

        if not display_lines:
            self.gscn_value_label.set_value("No valid GSCN")

        self.results_group.copy_all_button.setText("Copy all results")
        self.results_group.copy_all_button.setEnabled(True)
        self._populate_bands_table(result.matching_bands)

    def _copy_results(self) -> None:
        if self._last_result is not None:
            self.results_group.copy_all(
                self.bands_table, self.reference,
                self.gscn_warning_label.text() if self.gscn_warning_label.isVisible() else "",
            )

    def _populate_bands_table(self, matches) -> None:
        self.bands_table.setRowCount(len(matches))
        for row, match in enumerate(matches):
            band = match.band
            self.bands_table.setItem(row, 0, QTableWidgetItem(band.name))
            self.bands_table.setItem(row, 1, QTableWidgetItem(band.range_type))
            self.bands_table.setItem(row, 2, QTableWidgetItem(band.duplex))
            self.bands_table.setItem(row, 3, QTableWidgetItem(", ".join(match.matched_links)))
            uplink = format_mhz_range(band.ul_low_mhz, band.ul_high_mhz, include_unit=False)
            downlink = format_mhz_range(band.dl_low_mhz, band.dl_high_mhz, include_unit=False)
            self.bands_table.setItem(row, 4, QTableWidgetItem(uplink))
            self.bands_table.setItem(row, 5, QTableWidgetItem(downlink))

        self.no_bands_label.setVisible(len(matches) == 0)
        self.bands_table.setVisible(len(matches) > 0)


class MainWindow(QMainWindow):
    """Top-level window: a tab per supported radio technology."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"RAN Calculator v{__version__} - 3GPP Release 19")
        self.resize(1100, 760)

        tabs = QTabWidget()
        for title, tab in (("NR", NrTab()), ("LTE", LteTab())):
            index = tabs.addTab(tab, title)
            tabs.tabBar().setTabData(index, tab.reference)
        self.setCentralWidget(tabs)

        reference_label = QLabel()
        reference_label.setStyleSheet("color: #888; font-size: 11px;")
        reference_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.statusBar().addWidget(reference_label, 1)

        def update_reference(index: int) -> None:
            text = tabs.tabBar().tabData(index)
            reference_label.setText(text)
            reference_label.setToolTip(text)

        tabs.currentChanged.connect(update_reference)
        update_reference(tabs.currentIndex())

        version_label = QLabel("K.G.")
        version_label.setObjectName("versionLabel")
        self.statusBar().addPermanentWidget(version_label)
