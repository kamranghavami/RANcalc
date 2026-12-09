"""Read-only band and channel details shared by the NR and LTE tabs."""
from decimal import Decimal
from html import escape
from typing import Optional, Union

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (
    QApplication, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QPushButton, QStyle, QStyleOptionViewItem,
    QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

from app.core.band_overlap import LinkOverlap
from app.core.lte.models import LteBand
from app.core.models import Band


LINK_RANGE_HEADERS = ("UL (MHz)", "DL (MHz)")


class ResultValue(QLabel):
    def __init__(self, caption: str):
        super().__init__("\u2014")
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setAccessibleName(f"Copy {caption.rstrip(':')}")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self._copy)
        self._copy_text = ""

    def set_value(self, text: str = "\u2014", copy_text: Optional[str] = None) -> None:
        self.setText(text)
        self._copy_text = copy_text or ""
        self.copy_button.setEnabled(copy_text is not None)
        self.copy_button.setText("Copy")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._copy_text)
        self.copy_button.setText("Copied")


class ResultSummary(QGroupBox):
    def __init__(self):
        super().__init__("Channel Details")
        self.form = QFormLayout(self)
        self.values: list[tuple[str, ResultValue]] = []
        self.copy_all_button = QPushButton("Copy all results")
        self.copy_all_button.setEnabled(False)
        self.form.addRow(self.copy_all_button)

    def add_value(self, caption: str) -> ResultValue:
        label = QLabel(caption)
        font = label.font()
        font.setBold(True)
        label.setFont(font)
        value = ResultValue(caption)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(value, 1)
        layout.addWidget(value.copy_button)
        self.form.insertRow(len(self.values), label, row)
        self.values.append((caption, value))
        return value

    def clear(self) -> None:
        for _, value in self.values:
            value.set_value()
        self.copy_all_button.setEnabled(False)
        self.copy_all_button.setText("Copy all results")

    def copy_all(self, table: QTableWidget, context: str, warnings: str) -> None:
        lines = [context, *(f"{caption} {value.text()}" for caption, value in self.values)]
        if warnings:
            lines.append(warnings)
        lines.extend(["", "Matching bands:"])
        if table.rowCount():
            lines.append("\t".join(table.horizontalHeaderItem(c).text() for c in range(table.columnCount())))
            for row in range(table.rowCount()):
                lines.append("\t".join(table.item(row, c).text() for c in range(table.columnCount())))
        else:
            lines.append("No matching operating bands.")
        QApplication.clipboard().setText("\n".join(lines))
        self.copy_all_button.setText("Copied all results")


class BandDetails(QTextBrowser):
    def show_fields(self, fields: list[tuple[str, str]]) -> None:
        rows = []
        for caption, value in fields:
            text = escape(value).replace("\n", "<br>")
            rows.append(f"<tr><td><b>{escape(caption)}:</b></td><td>{text}</td></tr>")
        self.setHtml('<table cellspacing="4">' + "".join(rows) + "</table>")


def format_mhz_range(
    low: Optional[Decimal], high: Optional[Decimal], *, include_unit: bool = True
) -> str:
    if low is None or high is None:
        return "N/A"
    interval = f"{low.normalize():f} - {high.normalize():f}"
    return f"{interval} MHz" if include_unit else interval


class _BandTable(QTableWidget):
    def sizeHintForColumn(self, column: int) -> int:
        width = super().sizeHintForColumn(column)
        if width <= 0:
            return width
        # Some styles (notably Windows 11) inset the painted text beyond the delegate's size hint.
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDisplay
        option.rect = QRect(0, 0, width, self.verticalHeader().defaultSectionSize())
        text_rect = self.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, option, self)
        return width + max(0, width - text_rect.width())


def band_table(headers: list[str]) -> QTableWidget:
    table = _BandTable(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(False)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    return table


def overlap_cells(
    band: Union[Band, LteBand], overlaps: list[LinkOverlap], *, include_range_unit: bool = True
) -> list[str]:
    return [
        "\n".join(f"{o.selected_link} \u2192 {o.other_link}" for o in overlaps),
        "\n".join(format_mhz_range(o.low_mhz, o.high_mhz) for o in overlaps),
        band.duplex,
        format_mhz_range(band.ul_low_mhz, band.ul_high_mhz, include_unit=include_range_unit),
        format_mhz_range(band.dl_low_mhz, band.dl_high_mhz, include_unit=include_range_unit),
    ]


class OverlappingBands(QGroupBox):
    def __init__(self, extra_headers: list[str]):
        super().__init__("Overlapping bands")
        layout = QVBoxLayout(self)
        self.table = band_table(
            ["Band", "Selected \u2192 Listed", "Shared Range", "Duplex", *LINK_RANGE_HEADERS, *extra_headers]
        )
        self.table.setWordWrap(False)
        layout.addWidget(self.table)
        self.empty_label = QLabel("No other operating bands overlap this band.")
        self.empty_label.setWordWrap(True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.empty_label.setStyleSheet("color: #555; font-style: italic;")
        layout.addWidget(self.empty_label)

    def show_rows(self, rows: list[list[str]]) -> None:
        self.table.setRowCount(len(rows))
        for row, cells in enumerate(rows):
            for column, text in enumerate(cells):
                self.table.setItem(row, column, QTableWidgetItem(text))
        self.table.resizeRowsToContents()
        self.table.setVisible(bool(rows))
        self.empty_label.setVisible(not rows)
