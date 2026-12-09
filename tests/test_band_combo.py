"""Tests for the NR and LTE operating-band panels."""
import os
from pathlib import Path
import re
import sys

import pytest

from app.core.bands import get_gscn_steps_for_band, load_gscn_steps
from app.main import QApplication, MainWindow
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QStyle, QStyleOptionViewItem


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication(["band-combo-tests", "-platform", "offscreen"])
    # Qt's Windows offscreen plugin does not discover system fonts.
    if sys.platform == "win32" and not QFontDatabase.families():
        fonts = Path(os.environ["SystemRoot"]) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(fonts / name)) >= 0
        app.setFont(QFont("Segoe UI", 9))
    yield app


def test_reference_moves_to_status_bar_and_follows_active_tab(qt_app):
    window = MainWindow()
    window.show()
    try:
        tabs = window.centralWidget()
        for index, standard in ((0, "38.104"), (1, "36.104"), (0, "38.104")):
            tabs.setCurrentIndex(index)
            qt_app.processEvents()
            prefix = "Reference: 3GPP"
            references = [label for label in window.findChildren(QLabel) if label.text().startswith(prefix)]
            assert len(references) == 1
            reference = references[0]
            assert window.statusBar().isAncestorOf(reference) and reference.isVisible()
            assert f"TS {standard}" in reference.text()
            assert reference.toolTip() == reference.text()
            assert window.statusBar().findChild(QLabel, "versionLabel").isVisible()
    finally:
        window.close()


@pytest.mark.parametrize("tab_index", [0, 1], ids=["NR", "LTE"])
def test_band_popup_rows_are_compact_without_changing_options(qt_app, tab_index):
    window = MainWindow()
    window.show()
    try:
        tabs = window.centralWidget()
        tabs.setCurrentIndex(tab_index)
        combo = tabs.widget(tab_index).band_combo
        original_options = [combo.itemText(index) for index in range(combo.count())]
        original_selection = combo.currentText()

        combo.showPopup()
        qt_app.processEvents()

        view = combo.view()
        visible_rows = min(combo.maxVisibleItems(), combo.count())
        heights = [
            view.visualRect(view.model().index(index, 0)).height()
            for index in range(visible_rows)
        ]
        assert combo.maxVisibleItems() == 12
        assert len(heights) == visible_rows
        assert all(height == view.fontMetrics().height() + 2 for height in heights)
        assert [combo.itemText(index) for index in range(combo.count())] == original_options
        assert combo.currentText() == original_selection
    finally:
        window.close()
        qt_app.processEvents()


@pytest.mark.parametrize("tab_index, band", [(0, "n2"), (1, "2")], ids=["NR", "LTE"])
def test_band_browser_and_channel_results_remain_side_by_side(qt_app, tab_index, band):
    window = MainWindow()
    window.show()
    try:
        tabs = window.centralWidget()
        tabs.setCurrentIndex(tab_index)
        tab = tabs.currentWidget()
        tab.value_edit.setText("2110")
        tab.calculate_button.click()
        tab.band_combo.setCurrentIndex(1)
        qt_app.processEvents()

        assert tab.freq_value_label.text() == "2110 MHz"
        assert tab.bands_table.rowCount() > 0
        details = tab.band_details.toPlainText()
        assert band in details.splitlines() and "1850 - 1910 MHz" in details
        channel_details = tab.results_group
        input_group = tab.value_edit.parentWidget()
        assert input_group.title() == "Input Channel"
        assert channel_details.parentWidget() is input_group
        assert tab.bands_table.parentWidget().parentWidget() is input_group
        assert channel_details.y() > tab.calculate_button.geometry().bottom()
        channel_bottom_left = channel_details.mapTo(tab, QPoint(0, channel_details.height()))
        for widget in (tab.band_combo, tab.band_details, tab.overlapping_bands.table):
            assert widget.isVisible()
            assert widget.mapTo(tab, QPoint(widget.width(), 0)).x() <= channel_bottom_left.x()

        assert tab.bands_table.isVisible()
        table_top_left = tab.bands_table.mapTo(tab, QPoint())
        assert table_top_left.x() >= channel_bottom_left.x()
        assert table_top_left.y() >= channel_bottom_left.y()

        tab.reset_button.click()
        assert tab.bands_table.rowCount() == 0
        assert tab.freq_value_label.text() == "\u2014"
        assert tab.band_details.toPlainText() == details
    finally:
        window.close()
        qt_app.processEvents()


@pytest.mark.parametrize(
    "tab_index, other, band_details, isolated",
    [(0, "n2", ["1850 - 1910", "1930 - 1990", "FR1"], "n46 (FR1)"),
     (1, "2", ["1850 - 1910", "1930 - 1990", "18600 - 19199", "600 - 1199"], "46")],
    ids=["NR", "LTE"],
)
def test_band_overlap_table_follows_band_not_channel(qt_app, tab_index, other, band_details, isolated):
    window = MainWindow()
    window.show()
    try:
        tabs = window.centralWidget()
        tabs.setCurrentIndex(tab_index)
        tab = tabs.currentWidget()
        overlaps = tab.overlapping_bands
        table = overlaps.table
        assert tab.bands_table.rowCount() == 0
        assert [table.item(0, c).text() for c in range(table.columnCount())] == [
            other, "UL \u2192 DL", "1930 - 1980 MHz", "FDD", *band_details,
        ]

        tab.value_edit.setText("2110")
        tab.calculate_button.click()
        channel_matches = [tab.bands_table.item(r, 0).text() for r in range(tab.bands_table.rowCount())]
        assert channel_matches
        tab.band_combo.setCurrentText(isolated)
        assert overlaps.empty_label.isVisible() and not table.isVisible()
        assert table.rowCount() == 0
        assert [tab.bands_table.item(r, 0).text() for r in range(tab.bands_table.rowCount())] == channel_matches

        tab.band_combo.setCurrentIndex(0)
        assert table.isVisible() and not overlaps.empty_label.isVisible()
        assert table.item(0, 0).text() == other
    finally:
        window.close()
        qt_app.processEvents()


def test_lte_channel_results_use_numeric_band_names(qt_app):
    window = MainWindow()
    try:
        tab = window.centralWidget().widget(1)
        tab.value_edit.setText("2110")
        tab.calculate_button.click()

        assert tab.earfcn_value_label.text() == "0 (Downlink, 1)"
        names = [tab.bands_table.item(row, 0).text() for row in range(tab.bands_table.rowCount())]
        assert "1" in names and all(name.isdecimal() for name in names)
    finally:
        window.close()


def test_ntn_band_details_and_channel_matches(qt_app):
    window = MainWindow()
    try:
        tab = window.centralWidget().widget(0)
        tab.band_combo.setCurrentText("n256 (FR1-NTN)")
        details = tab.band_details.toPlainText()
        assert "10 kHz (enhanced)" in details and "DL 434000-440000 (step 2)" in details
        assert (
            "3 MHz channel (TS 38.101-5 Table 5.4.3.3-1a): "
            "SCS 15 kHz (Case A): GSCN 37492-37629"
        ) in details
        for name in ("n254", "n255", "n256"):
            tab.band_combo.setCurrentText(f"{name} (FR1-NTN)")
            assert "3 MHz channel (TS 38.101-5 Table 5.4.3.3-1a):" in tab.band_details.toPlainText()

        tab.band_combo.setCurrentText("n512 (FR2-NTN)")
        details = tab.band_details.toPlainText()
        assert "UL 2070833-2112499 (step 2)" in details and "DL 1553336-1746664 (step 8)" in details
        assert "GSCN 17472-19416 (step 24)" in details

        tab.mode_buttons["arfcn"].setChecked(True)
        tab.value_edit.setText("438000")
        tab.calculate_button.click()
        assert tab.freq_value_label.text() == "2190 MHz"
        matches = {tuple(tab.bands_table.item(row, col).text() for col in range(4))
                   for row in range(tab.bands_table.rowCount())}
        assert {("n252", "FR1-NTN", "FDD", "Downlink"), ("n256", "FR1-NTN", "FDD", "Downlink")} <= matches
    finally:
        window.close()


def test_fr1_3mhz_band_details_and_special_n100_conversion(qt_app):
    window = MainWindow()
    try:
        tab = window.centralWidget().widget(0)
        assert not hasattr(tab, "redcap_checkbox")
        for name, span in (("n5", "30987-31100 (step 1)"), ("n110", "33802-33804 (step 1)")):
            tab.band_combo.setCurrentText(f"{name} (FR1)")
            assert f"3 MHz channel: SCS 15 kHz (Case A): GSCN {span}" in tab.band_details.toPlainText()
        tab.band_combo.setCurrentText("n100 (FR1)")
        details = tab.band_details.toPlainText()
        assert "31240-31242 (step 1)" in details
        assert "31244-31253 (step 1)" in details
        assert "GSCN 41637" in details and "12 PRB" in details
        assert "GSCN 41638" in details and "20 PRB" in details
        tab.mode_buttons["gscn"].setChecked(True)
        tab.value_edit.setText("41637")
        tab.calculate_button.click()
        assert tab.freq_value_label.text() == "920.73 MHz"
        assert tab.gscn_value_label.text() == "41637 (n100 special entry, 3 MHz / 12 PRB)"
        assert "n100" in [tab.bands_table.item(r, 0).text() for r in range(tab.bands_table.rowCount())]
        tab.value_edit.setText("41638")
        tab.calculate_button.click()
        assert tab.freq_value_label.text() == "921.45 MHz"
        assert tab.gscn_value_label.text() == "41638 (n100 special entry, 5 MHz / 20 PRB)"
    finally:
        window.close()


def test_gscn_raster_selection_is_automatic_and_band_checked(qt_app):
    window = MainWindow()
    window.show()
    try:
        tab = window.centralWidget().widget(0)
        assert not hasattr(tab, "redcap_checkbox")

        tab.mode_buttons["gscn"].setChecked(True)
        tab.value_edit.setText("30987")
        tab.calculate_button.click()
        assert tab.freq_value_label.text() == "870.35 MHz"
        assert tab.gscn_value_label.text() == "30987 (3 MHz raster; 15 PRB with punctured PBCH)"
        assert tab.gscn_warning_label.isVisible()
        assert tab.gscn_warning_label.text() == (
            "GSCN 30987 is listed for n5, n26 but not for n18."
        )

        tab.mode_buttons["frequency"].setChecked(True)
        tab.value_edit.setText("850.55")
        tab.calculate_button.click()
        assert tab.gscn_value_label.text().endswith(
            "3 MHz raster: 30888 (not listed for the matching band(s): n20, n82, n91, n92.)"
        )
        assert tab.gscn_warning_label.text().startswith(
            "No band-applicable GSCN candidate exists:"
        )

        tab.mode_buttons["frequency"].setChecked(True)
        tab.value_edit.setText("921.45")
        tab.calculate_button.click()
        assert tab.gscn_value_label.text() == (
            "Above-3-MHz raster: 41638 (n100 special entry, 5 MHz / 20 PRB)\n"
            "3 MHz raster: 31243 (not listed for the matching band(s): n100.)"
        )

        tab.mode_buttons["gscn"].setChecked(True)
        tab.value_edit.setText("31243")
        tab.calculate_button.click()
        assert tab.gscn_value_label.text().startswith("31243 (3 MHz raster;")
        assert tab.gscn_warning_label.isVisible()
        assert "not listed for the matching band(s): n100" in tab.gscn_warning_label.text()
    finally:
        window.close()


def _assert_mode_switch_keeps_displayed_values(tab, mode, text):
    tab.mode_buttons[mode].setChecked(True)
    tab.value_edit.setText(text)
    tab.calculate_button.click()
    assert tab.error_label.text() == ""
    result = tab._last_result
    shown_gscns = re.findall(r"^(?:[^:\n]*: )?(\d+)(?: \(|$)", tab.gscn_value_label.text(), re.M)
    for target in ("frequency", "arfcn", "gscn"):
        if target == mode:
            continue
        tab.mode_buttons[target].setChecked(True)
        prefilled = tab.value_edit.text()
        if target == "gscn":
            expected = shown_gscns[0] if shown_gscns else ""
        elif target == "arfcn":
            expected = str(result.arfcn.nref) if result.arfcn.success else ""
        else:
            expected = prefilled
        assert prefilled == expected, (mode, text, target, tab.gscn_value_label.text())
        if prefilled:
            tab.calculate_button.click()
            assert tab.error_label.text() == "", (mode, text, target, prefilled)
            assert tab._last_result.frequency_mhz == result.frequency_mhz
        tab._last_result = result
        tab._display_result(result)
        tab.mode_buttons[mode].setChecked(True)


@pytest.mark.parametrize("mode,text", [
    ("frequency", "870.35"),   # 3 MHz raster only
    ("frequency", "850.55"),   # 3 MHz GSCN not listed for matching bands
    ("frequency", "921.45"),   # both rasters, n100 special above-3-MHz entry
    ("frequency", "920.73"),   # n100 special 3 MHz entry
    ("frequency", "3300"),     # above-3-MHz raster only
    ("frequency", "3300.01"),  # no GSCN at all
    ("arfcn", "174070"),
    ("gscn", "30987"),
    ("gscn", "31243"),
    ("gscn", "41637"),
    ("gscn", "37492"),
])
def test_nr_mode_switch_prefills_the_displayed_values(qt_app, mode, text):
    window = MainWindow()
    try:
        _assert_mode_switch_keeps_displayed_values(window.centralWidget().widget(0), mode, text)
    finally:
        window.close()


def test_nr_mode_switch_prefills_every_3mhz_band_gscn(qt_app):
    from app.core import calculator

    window = MainWindow()
    try:
        tab = window.centralWidget().widget(0)
        values = sorted({
            value
            for rows in load_gscn_steps().values()
            for row in rows if row.get("bandwidth_mhz") == 3
            for value in (row["first"], row["last"])
        })
        for value in values:
            freq = calculator.from_gscn(value).frequency_mhz
            _assert_mode_switch_keeps_displayed_values(tab, "frequency", str(freq))
    finally:
        window.close()


def _assert_cell_text_fits(table, row, col):
    index = table.model().index(row, col)
    option = QStyleOptionViewItem()
    table.initViewItemOption(option)
    table.itemDelegateForIndex(index).initStyleOption(option, index)
    option.rect = table.visualRect(index)
    style = table.style()
    rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, option, table)
    margin = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, option, table) + 1
    for line in index.data().splitlines():
        assert option.fontMetrics.horizontalAdvance(line) <= rect.width() - 2 * margin, line


def test_lte_tables_show_full_ranges_with_mhz_headers(qt_app):
    window = MainWindow()
    window.centralWidget().setCurrentIndex(1)
    window.show()
    try:
        tab = window.centralWidget().currentWidget()
        tab.value_edit.setText("2110")
        tab.calculate_button.click()
        qt_app.processEvents()

        assert [tab.bands_table.horizontalHeaderItem(i).text() for i in (3, 4)] == [
            "UL (MHz)", "DL (MHz)"
        ]
        assert tab.bands_table.item(0, 3).text() == "1920 - 1980"
        assert tab.bands_table.item(0, 4).text() == "2110 - 2170"

        overlap_table = tab.overlapping_bands.table
        assert [overlap_table.horizontalHeaderItem(i).text() for i in (4, 5)] == [
            "UL (MHz)", "DL (MHz)"
        ]
        assert overlap_table.item(0, 4).text() == "1850 - 1910"
        assert overlap_table.item(0, 5).text() == "1930 - 1990"
        assert overlap_table.item(0, 2).text() == "1930 - 1980 MHz"
        for table in (tab.bands_table, overlap_table):
            for row in range(table.rowCount()):
                for col in range(table.columnCount()):
                    _assert_cell_text_fits(table, row, col)
    finally:
        window.close()
        qt_app.processEvents()


def test_three_digit_nr_name_and_full_ranges_fit_both_tables(qt_app):
    window = MainWindow()
    window.show()
    try:
        tab = window.centralWidget().currentWidget()
        tab.band_combo.setCurrentText("n261 (FR2)")
        tab.value_edit.setText("28000")
        tab.calculate_button.click()
        qt_app.processEvents()

        for table in (tab.overlapping_bands.table, tab.bands_table):
            for col, text in ((0, "n257"), (4, "26500 - 29500"), (5, "26500 - 29500")):
                index = table.model().index(0, col)
                assert index.data() == text
                _assert_cell_text_fits(table, 0, col)
                if col in (4, 5):
                    assert "MHz" in table.horizontalHeaderItem(col).text()
                    assert table.columnWidth(col) < table.fontMetrics().horizontalAdvance(text + " MHz")
    finally:
        window.close()
        qt_app.processEvents()


@pytest.mark.parametrize("tab_index, query", [(0, "n78"), (1, "46")], ids=["NR", "LTE"])
def test_search_and_explicit_inspection_preserve_channel(qt_app, tab_index, query):
    window = MainWindow()
    window.show()
    try:
        tabs = window.centralWidget()
        tabs.setCurrentIndex(tab_index)
        tab = tabs.currentWidget()
        tab.value_edit.setText("2110")
        tab.calculate_button.click()
        result = tab._last_result
        selector = tab.band_selector
        selector.search.setText(query)
        assert tab.band_combo.count() == 1
        assert tab.band_combo.currentData().name == query

        selector.search.setText("not-a-band")
        assert selector.empty_label.isVisible()
        assert not tab.band_details.isVisible()
        assert not tab.overlapping_bands.isVisible()
        assert not tab.band_combo.isEnabled()
        assert tab._last_result is result

        tab.bands_table.selectRow(0)
        name = tab.bands_table.item(0, 0).text()
        assert tab.inspect_button.isEnabled()
        tab.inspect_button.click()
        assert selector.search.text() == ""
        assert tab.band_combo.currentData().name == name
        assert tab.band_details.isVisible()
        assert tab._last_result is result
        assert tab.freq_value_label.text() == "2110 MHz"

        selector.search.setText(query)
        qt_app.processEvents()
        item_rect = tab.bands_table.visualItemRect(tab.bands_table.item(1, 0))
        QTest.mouseClick(tab.bands_table.viewport(), Qt.MouseButton.LeftButton, pos=item_rect.center())
        QTest.mouseDClick(tab.bands_table.viewport(), Qt.MouseButton.LeftButton, pos=item_rect.center())
        assert tab.band_combo.currentData().name == tab.bands_table.item(1, 0).text()
        assert tab._last_result is result
    finally:
        window.close()


def test_nr_range_filters_preserve_channel_and_inspection_clears_filter(qt_app):
    window = MainWindow()
    window.show()
    try:
        tab = window.centralWidget().widget(0)
        selector = tab.band_selector
        assert tab.band_combo.currentText() == "n1 (FR1)"
        tab.value_edit.setText("2110")
        tab.calculate_button.click()
        result = tab._last_result
        for category in ("FR1", "FR2", "NTN"):
            selector.range_filter.setCurrentText(f"{category} band")
            ranges = [tab.band_combo.itemData(i).range_type for i in range(tab.band_combo.count())]
            assert ranges
            assert all(r.endswith("-NTN") if category == "NTN" else r == category for r in ranges)
        selector.range_filter.setCurrentText("3 MHz bands")
        three_mhz_bands = {
            tab.band_combo.itemData(i).name for i in range(tab.band_combo.count())
        }
        assert three_mhz_bands == {
            "n5", "n12", "n26", "n28", "n31", "n72", "n85", "n87", "n88",
            "n100", "n106", "n110", "n254", "n255", "n256",
        }
        assert all(
            any(entry.get("bandwidth_mhz") == 3 for entry in
                get_gscn_steps_for_band(tab.band_combo.itemData(i).name))
            for i in range(tab.band_combo.count())
        )
        selector.search.setText("n256")
        assert tab.band_combo.currentData().name == "n256"
        selector.range_filter.setCurrentText("3 MHz bands")
        assert tab.band_combo.currentData().name == "n256"
        assert tab._last_result is result
        tab.bands_table.selectRow(0)
        tab.inspect_button.click()
        assert selector.range_filter.currentText() == "All ranges"
        assert selector.search.text() == ""
        assert tab.band_combo.currentData().name == "n1"
        assert tab._last_result is result
        selector.range_filter.setCurrentText("NTN band")
        selector.search.setText("n256")
        tab.reset_button.click()
        assert tab.band_combo.currentData().name == "n256"
    finally:
        window.close()


@pytest.mark.parametrize("tab_index", [0, 1], ids=["NR", "LTE"])
def test_copy_values_and_results_preserve_original_error_behavior(qt_app, tab_index):
    window = MainWindow()
    window.show()
    clipboard = qt_app.clipboard()
    original_text = clipboard.text()
    try:
        tabs = window.centralWidget()
        tabs.setCurrentIndex(tab_index)
        tab = tabs.currentWidget()
        assert not tab.results_group.copy_all_button.isEnabled()
        tab.value_edit.setText("2110.001")
        QTest.keyClick(tab.value_edit, Qt.Key.Key_Return)
        assert tab.error_label.text() == ""
        assert tab.bands_table.rowCount() > 0
        channel = tab.arfcn_value_label if tab_index == 0 else tab.earfcn_value_label
        warning = tab.gscn_warning_label if tab_index == 0 else tab.earfcn_warning_label
        assert channel.text().startswith("No valid NR-ARFCN" if tab_index == 0 else "No valid EARFCN")
        assert not channel.copy_button.isEnabled()
        assert warning.isVisible() and "No valid" in warning.text()
        tab.freq_value_label.copy_button.click()
        assert clipboard.text() == "2110.001"
        tab.results_group.copy_all_button.click()
        text = clipboard.text()
        assert "Channel Frequency: 2110.001 MHz" in text
        assert warning.text() in text and "Matching bands:" in text
        assert "UL (MHz)\tDL (MHz)" in text
        assert tab.reference in text

        tab.value_edit.setText("2112.0")
        tab.calculate_button.click()
        assert channel.copy_button.isEnabled()
        channel.copy_button.click()
        assert clipboard.text() == ("422400" if tab_index == 0 else "20")
        result = tab._last_result
        rows = tab.bands_table.rowCount()

        tab.value_edit.setText("bad input")
        tab.calculate_button.click()
        assert tab.error_label.text() == "Channel Frequency (MHz) must be a valid number."
        assert tab.bands_table.rowCount() == rows
        assert tab._last_result is result
        assert tab.freq_value_label.text() == "2112 MHz"
        tab.freq_value_label.copy_button.click()
        assert clipboard.text() == "2112"
        tab.results_group.copy_all_button.click()
        assert "Channel Frequency: 2112 MHz" in clipboard.text()

        if tab_index == 0:
            tab.value_edit.setText("100")
            tab.calculate_button.click()
            assert tab.error_label.text() == ""
            assert tab.no_bands_label.isVisible()
            assert "No matching NR" in tab.no_bands_label.text()
            assert tab.freq_value_label.text() == "100 MHz"
        tab.reset_button.click()
        assert tab.error_label.text() == ""
        assert tab.freq_value_label.text() == "\u2014"
        assert not tab.results_group.copy_all_button.isEnabled()
        assert not tab.freq_value_label.copy_button.isEnabled()
        assert not tab.inspect_button.isEnabled()
    finally:
        clipboard.setText(original_text)
        window.close()


def test_nr_copy_all_drops_old_warning_after_valid_conversion(qt_app):
    window = MainWindow()
    window.show()
    clipboard = qt_app.clipboard()
    original_text = clipboard.text()
    try:
        tab = window.centralWidget().widget(0)
        tab.value_edit.setText("2110.001")
        tab.calculate_button.click()
        tab.results_group.copy_all_button.click()
        assert "No valid GSCN exists:" in clipboard.text()
        tab.value_edit.setText("2112.05")
        tab.calculate_button.click()
        assert tab.results_group.copy_all_button.text() == "Copy all results"
        tab.gscn_value_label.copy_button.click()
        assert clipboard.text() == "5279"
        tab.results_group.copy_all_button.click()
        assert "GSCN: Above-3-MHz raster: 5279" in clipboard.text()
        assert "No valid" not in clipboard.text()
    finally:
        clipboard.setText(original_text)
        window.close()
