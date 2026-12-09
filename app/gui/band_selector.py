"""Operating-band search, filtering and explicit result inspection."""
from typing import Sequence, Union

from PySide6.QtCore import Signal, QSignalBlocker
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QVBoxLayout, QWidget,
)

from app.core.bands import get_gscn_steps_for_band
from app.core.lte.models import LteBand
from app.core.models import Band
from app.gui.compact_combo import compact_band_combo


class BandSelector(QWidget):
    selection_changed = Signal(object)

    def __init__(self, bands: Sequence[Union[Band, LteBand]]):
        super().__init__()
        self._bands = bands
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search bands (name, range, duplex)...")
        self.search.setAccessibleName("Search operating bands")
        self.search.setClearButtonEnabled(True)
        filters.addWidget(self.search, 1)
        self.range_filter = QComboBox()
        self.range_filter.setAccessibleName("Band filter")
        self.range_filter.addItem("All ranges")
        for category in ("FR1", "FR2", "NTN"):
            self.range_filter.addItem(f"{category} band", category)
        self.range_filter.addItem("3 MHz bands", "3 MHz")
        self.range_filter.setVisible(any(isinstance(band, Band) for band in bands))
        filters.addWidget(self.range_filter)
        layout.addLayout(filters)
        self.combo = QComboBox()
        self.combo.setAccessibleName("Operating band")
        compact_band_combo(self.combo)
        layout.addWidget(self.combo)
        self.empty_label = QLabel("No bands match this search. Clear the search or change the band filter.")
        self.empty_label.setWordWrap(True)
        layout.addWidget(self.empty_label)
        self.combo.currentIndexChanged.connect(self._selection_changed)
        self.search.textChanged.connect(self._filter)
        self.range_filter.currentIndexChanged.connect(self._filter)
        self._filter()

    def _selection_changed(self) -> None:
        self.selection_changed.emit(self.combo.currentData())

    def _filter(self) -> None:
        selected = self.combo.currentData()
        query = self.search.text().strip().casefold()
        category = self.range_filter.currentData()
        with QSignalBlocker(self.combo):
            self.combo.clear()
            for band in self._bands:
                range_type = band.range_type if isinstance(band, Band) else ""
                label = f"{band.name} ({range_type})" if range_type else band.name
                in_range = category is None or range_type == category or (
                    category == "NTN" and range_type.endswith("-NTN")
                )
                if category == "3 MHz":
                    in_range = isinstance(band, Band) and any(
                        entry.get("bandwidth_mhz") == 3
                        for entry in get_gscn_steps_for_band(band.name)
                    )
                if in_range and query in f"{label} {band.duplex}".casefold():
                    self.combo.addItem(label, band)
            if selected is not None:
                for index in range(self.combo.count()):
                    if self.combo.itemData(index).name == selected.name:
                        self.combo.setCurrentIndex(index)
                        break
        self.combo.setEnabled(self.combo.count() > 0)
        self.empty_label.setVisible(self.combo.count() == 0)
        self._selection_changed()

    def select_band(self, name: str) -> None:
        with QSignalBlocker(self.search), QSignalBlocker(self.range_filter):
            self.search.clear()
            self.range_filter.setCurrentIndex(0)
        self._filter()
        for index in range(self.combo.count()):
            if self.combo.itemData(index).name == name:
                self.combo.setCurrentIndex(index)
                self.combo.setFocus()
                return
        raise ValueError(f"Cannot inspect unknown operating band {name}.")


def inspect_band_button(table: QTableWidget, selector: BandSelector) -> QPushButton:
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    button = QPushButton("Inspect selected band")
    button.setToolTip("Show this band's details on the left without changing the calculated channel.")
    button.setEnabled(False)
    table.itemSelectionChanged.connect(lambda: button.setEnabled(bool(table.selectedItems())))

    def inspect() -> None:
        item = table.item(table.currentRow(), 0)
        if item is not None:
            selector.select_band(item.text())

    button.clicked.connect(inspect)
    table.cellDoubleClicked.connect(lambda _row, _column: inspect())
    return button
