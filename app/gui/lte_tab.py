"""LTE (E-UTRA) tab: EARFCN / Frequency / Band cross-conversion per TS 36.104.

Deliberately simpler than the NR tab: LTE has no GSCN/SSB-raster concept and
a single uniform 100 kHz channel raster for every band (clause 5.7.2), so
there's no per-band step-size table to show -
just the band's own NDL/NUL channel-number range (see TS 36.104 Table
5.7.3-1), which IS the applicable step (every integer in range, 100 kHz
apart).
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
    QPushButton,
    QRadioButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.band_overlap import find_overlapping_bands
from app.core.lte import bands as bands_module
from app.core.lte import calculator
from app.core.lte import earfcn as earfcn_module
from app.core.lte.models import LteBand
from app.core.validation import InputValidationError, parse_positive_decimal, parse_positive_int
from app.gui.details import (
    LINK_RANGE_HEADERS, BandDetails, OverlappingBands, ResultSummary, band_table,
    format_mhz_range, overlap_cells,
)
from app.gui.band_selector import BandSelector, inspect_band_button

INPUT_EARFCN = "earfcn"
INPUT_FREQUENCY = "frequency"

MODE_LABELS = {
    INPUT_EARFCN: "EARFCN",
    INPUT_FREQUENCY: "Channel Frequency (MHz)",
}
MODE_PLACEHOLDERS = {
    INPUT_EARFCN: "e.g. 0 (range 0 - 262143)",
    INPUT_FREQUENCY: "e.g. 2110 (MHz)",
}


def _band_sort_key(band):
    """Sort E-UTRA operating bands numerically."""
    return int(band.name)


def _format_decimal(value: Decimal) -> str:
    """Render a Decimal without insignificant trailing zeros."""
    return format(value.normalize(), "f")


def _format_mhz(value: Decimal) -> str:
    """Format a frequency for display, trimming insignificant trailing zeros."""
    return f"{_format_decimal(value)} MHz"


def _format_earfcn_range(first, last) -> str:
    if first is None or last is None:
        return "N/A"
    return f"{first} - {last}"


def _band_earfcn_ranges(band: LteBand) -> tuple[str, str]:
    entry = earfcn_module.load_earfcn_table().get(band.name)
    if entry is None:
        return "N/A", "N/A"
    return (
        _format_earfcn_range(entry["nul_first"], entry["nul_last"]),
        _format_earfcn_range(entry["ndl_first"], entry["ndl_last"]),
    )


class LteTab(QWidget):
    reference = (
        "Reference: 3GPP TS 36.104 V19.2.0, clauses 5.5 (operating bands) "
        "and 5.7 (channel arrangement / EARFCN)."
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
        title = QLabel("LTE (E-UTRA) Channel Calculator")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)

        subtitle = QLabel("3GPP TS 36.104 V19.2.0 \u2014 EARFCN / Frequency / Band cross-conversion")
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
        for key in (INPUT_EARFCN, INPUT_FREQUENCY):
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
        self.earfcn_value_label = group.add_value("EARFCN (link, band):")
        self.earfcn_warning_label = QLabel("")
        self.earfcn_warning_label.setWordWrap(True)
        self.earfcn_warning_label.setStyleSheet(
            "color: #8a6100; background-color: #fff6e0; border: 1px solid #f0d890; "
            "border-radius: 4px; padding: 6px;"
        )
        self.earfcn_warning_label.setVisible(False)
        group.form.addRow(self.earfcn_warning_label)
        group.copy_all_button.clicked.connect(self._copy_results)
        return group

    def _build_bands_group(self) -> QWidget:
        group = QGroupBox("E-UTRA Operating Bands")
        layout = QVBoxLayout(group)
        self._bands = sorted(bands_module.load_all_bands(), key=_band_sort_key)
        self.band_selector = BandSelector(self._bands)
        self.band_combo = self.band_selector.combo
        layout.addWidget(self.band_selector)

        self.band_details = BandDetails()
        layout.addWidget(self.band_details, stretch=1)
        self.overlapping_bands = OverlappingBands(["UL EARFCN Range", "DL EARFCN Range"])
        layout.addWidget(self.overlapping_bands, stretch=1)
        self.band_selector.selection_changed.connect(self._display_band)
        self._display_band(self.band_combo.currentData())

        return group

    def _build_matching_bands_group(self) -> QWidget:
        group = QGroupBox("Matching bands for this channel")
        layout = QVBoxLayout(group)

        self.bands_table = band_table(
            ["Band", "Duplex", "Matched Link", *LINK_RANGE_HEADERS, "EARFCN"]
        )
        layout.addWidget(self.bands_table, stretch=1)
        self.inspect_button = inspect_band_button(self.bands_table, self.band_selector)
        layout.addWidget(self.inspect_button)

        self.no_bands_label = QLabel("No matching E-UTRA operating bands for this frequency.")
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
        if mode == INPUT_EARFCN:
            return str(result.earfcn.earfcn) if result.earfcn.success else ""
        return ""

    def _on_reset(self) -> None:
        self._last_result = None
        self.value_edit.clear()
        self.mode_buttons[INPUT_FREQUENCY].setChecked(True)
        self.error_label.setText("")
        self.results_group.clear()
        self.earfcn_warning_label.setVisible(False)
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
            if mode == INPUT_EARFCN:
                earfcn_value = parse_positive_int(text, MODE_LABELS[INPUT_EARFCN])
                result = calculator.from_earfcn(earfcn_value)
            else:
                freq = parse_positive_decimal(text, MODE_LABELS[INPUT_FREQUENCY])
                result = calculator.from_frequency(freq)
        except (InputValidationError, ValueError) as exc:
            self.error_label.setText(str(exc))
            return

        self._last_result = result
        self._display_result(result)

    def _display_band(self, band: Optional[LteBand]) -> None:
        self.band_details.setVisible(band is not None)
        self.overlapping_bands.setVisible(band is not None)
        if band is None:
            return
        uplink, downlink = _band_earfcn_ranges(band)
        self.band_details.show_fields([
            ("Band", band.name),
            ("Duplex Mode", band.duplex or "N/A"),
            ("Uplink Range", format_mhz_range(band.ul_low_mhz, band.ul_high_mhz)),
            ("Uplink EARFCN Range (NUL)", uplink),
            ("Downlink Range", format_mhz_range(band.dl_low_mhz, band.dl_high_mhz)),
            ("Downlink EARFCN Range (NDL)", downlink),
            ("Notes", bands_module.format_band_note(band) or "\u2014"),
        ])
        self.overlapping_bands.show_rows([
            [
                other.name,
                *overlap_cells(other, overlaps, include_range_unit=False),
                *_band_earfcn_ranges(other),
            ]
            for other, overlaps in find_overlapping_bands(band, self._bands)
        ])

    def _display_result(self, result) -> None:
        self.freq_value_label.set_value(_format_mhz(result.frequency_mhz), _format_decimal(result.frequency_mhz))

        if result.earfcn.success:
            suffix = f" ({result.earfcn.direction}, {result.earfcn.band})"
            self.earfcn_value_label.set_value(f"{result.earfcn.earfcn}{suffix}", str(result.earfcn.earfcn))
            self.earfcn_warning_label.setVisible(False)
        else:
            self.earfcn_value_label.set_value("No valid EARFCN")
            self.earfcn_warning_label.setText("No valid EARFCN exists: " + result.earfcn.reason)
            self.earfcn_warning_label.setVisible(True)

        self.results_group.copy_all_button.setText("Copy all results")
        self.results_group.copy_all_button.setEnabled(True)
        self._populate_bands_table(result.frequency_mhz, result.matching_bands)

    def _copy_results(self) -> None:
        if self._last_result is not None:
            self.results_group.copy_all(
                self.bands_table, self.reference,
                self.earfcn_warning_label.text() if not self._last_result.earfcn.success else "",
            )

    def _populate_bands_table(self, freq_mhz, matches) -> None:
        self.bands_table.setRowCount(len(matches))
        for row, match in enumerate(matches):
            band = match.band
            self.bands_table.setItem(row, 0, QTableWidgetItem(band.name))
            self.bands_table.setItem(row, 1, QTableWidgetItem(band.duplex))
            self.bands_table.setItem(row, 2, QTableWidgetItem(", ".join(match.matched_links)))
            uplink = format_mhz_range(band.ul_low_mhz, band.ul_high_mhz, include_unit=False)
            downlink = format_mhz_range(band.dl_low_mhz, band.dl_high_mhz, include_unit=False)
            self.bands_table.setItem(row, 3, QTableWidgetItem(uplink))
            self.bands_table.setItem(row, 4, QTableWidgetItem(downlink))
            direction = "Uplink" if match.matched_links == ["Uplink"] else "Downlink"
            lookup = earfcn_module.frequency_mhz_to_earfcn_for_band(freq_mhz, band.name, direction)
            earfcn_text = str(lookup.earfcn) if lookup.success else "N/A"
            self.bands_table.setItem(row, 5, QTableWidgetItem(earfcn_text))

        self.no_bands_label.setVisible(len(matches) == 0)
        self.bands_table.setVisible(len(matches) > 0)
