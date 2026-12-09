"""Compact popup rows for operating-band selectors."""
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QComboBox, QStyledItemDelegate


class _CompactItemDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:
        size = super().sizeHint(option, index)
        return QSize(size.width(), option.fontMetrics.height() + 2)


def compact_band_combo(combo: QComboBox) -> None:
    combo.setItemDelegate(_CompactItemDelegate(combo))
    combo.setMaxVisibleItems(12)
