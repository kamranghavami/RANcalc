# RAN Calculator (NR / LTE)

A standalone Windows/Linux desktop application that computes and looks up
5G NR and LTE (E-UTRA) channel parameters strictly according to **3GPP
TS 38.104 V19.6.0** (terrestrial NR), **TS 38.101-5 V19.6.0** (satellite NR)
and **TS 36.104 V19.2.0** (LTE). The [3GPP reference documents](docs/3gpp/)
are the source of truth for the formulas and tables used here. The
app has an **NR** tab and an **LTE** tab. Each tab has an operating-band
panel on the left. In the **Input Channel** panel on the right, the input
controls are followed by **Channel Details** and **Matching bands for this channel**. You can browse band
details on the left without changing the channel calculation. The status bar
shows the 3GPP reference for the selected tab.

### Band navigation and copying results

- Search operating bands by name, range or duplex mode. In the **All ranges**
  dropdown, select **FR1 band** or **FR2 band** for terrestrial bands, or
  **NTN band** for satellite bands.
  Its **3 MHz bands** option lists every band with a specified 3 MHz synchronization
  raster, including the FR1 and NTN entries.
  Search and filters affect band browsing only, not channel matching.
- Press **Enter** or **Calculate** to convert a channel. **Copy** beside a
  valid result copies its numeric value without units; **Copy all results**
  includes labelled values, units, raster warnings, the 3GPP reference and
  a tab-separated matching-band table.
- Select a matching row and choose **Inspect selected band**, or double-click
  the row, to display its band on the left without changing the calculation.
  Inspection clears any search/range filter so the selected band is visible.
- Copy actions use the displayed results, not uncalculated input edits.
  **Reset / Clear** clears the results and disables copying without changing
  band browsing.

Select a band to see **Overlapping bands** beneath its details. Each row
lists another band in the same tab, the shared frequency interval(s), and
the corresponding links (selected band → listed band). For example, n1
uplink overlaps n2 downlink from 1930 to 1980 MHz. Bands that only touch
at an endpoint are not included. In both tabs, the matching and overlapping
band tables show the full frequency ranges under **UL (MHz)** and **DL (MHz)**.
Scroll horizontally if the window is too narrow to show every column.

### NR tab (TS 38.104 and TS 38.101-5)

Phase 1 (implemented): enter any one of **NR-ARFCN**, **GSCN** (SS/PBCH
block ARFCN) or **Channel Frequency (MHz)** and get the other two values,
plus the list of NR operating bands whose frequency range covers the
result. Select any band from the **NR Operating Bands** dropdown to see its uplink/downlink
frequency ranges, NR-ARFCN and GSCN raster entries, and notes.

Satellite bands are labelled **FR1-NTN** (n247, n248, n250–n256) or
**FR2-NTN** (n508–n512). For example, enter NR-ARFCN **438000**:
**2190 MHz** matches the downlink of both n252 and n256. A match means
the frequency is inside the band, not that every carrier bandwidth or raster
is valid there. The band details list the applicable uplink and downlink
channel numbers separately, including the enhanced 10 kHz raster where specified.
Frequencies are nominal RF references; the optional signalled 7.5 kHz uplink
shift is not applied.

GSCN input selects its raster automatically: **26640-31634** and
**33802-33804** use the 3 MHz channel bandwidth synchronization raster
(TS 38.104 Table 5.4.3.1-2); other GSCNs use the above-3-MHz raster
(Table 5.4.3.1-1) when defined. For frequency and NR-ARFCN inputs, the app
reports both raster results, marking a 3 MHz GSCN that is not listed for a
matching band as inapplicable. The band details include the terrestrial
FR1 **3 MHz channel** entries from Table 5.4.3.3-4 for **n5, n12, n26, n28,
n31, n72, n85, n87, n88, n100, n106 and n110**, alongside the existing
above-3-MHz entries. For example, n5 lists GSCN **30987-31100**; entering
**30987** automatically converts to **870.35 MHz** on the 3 MHz raster.
Band n100 keeps its two disjoint ranges (**31240-31242** and **31244-31253**)
and special entries **41637 / 920.73 MHz** (3 MHz, 12 PRB with punctured
PBCH) and **41638 / 921.45 MHz** (5 MHz, 20 PRB with unpunctured PBCH),
from Table 5.4.3.1-3. Their applicability notes are shown with those entries;
the other 3 MHz entries use the 15-PRB configuration.

The 3 MHz raster also supports satellite entries for n254, n255 and n256
(TS 38.101-5 Table 5.4.3.3-1a); for example, GSCN **37492** corresponds to
**2171.25 MHz** on n256. When entering frequency or NR-ARFCN, both candidate
GSCNs are shown when available; the 3 MHz candidate is checked against the
per-band raster entries.

### LTE tab (TS 36.104)

Enter any one of **EARFCN** or **Channel Frequency (MHz)** and get the
other value plus the list of E-UTRA operating bands whose frequency range
covers the result (with the corresponding EARFCN computed per matching
band/link direction). LTE bands are shown by number only (for example,
`1` or `46`). The **E-UTRA Operating Bands** panel lets you browse any
band's uplink/downlink frequency and NDL/NUL
EARFCN ranges (TS 36.104 Table 5.7.3-1). Simpler than NR by design: LTE
has no GSCN/SSB-raster equivalent, and its channel raster is a uniform
100 kHz for every band (clause 5.7.2), so there's no per-band raster-step
table needed.

## Running the standalone builds

Pre-built binaries live in `dist/` (see "Build the standalone
executables" below for how to produce them). `docs/README-dist.txt` is the
full end-user-facing copy of this (copy it next to the binaries when
distributing them); the short version:

- **Windows (`RanCalc.exe`):** just double-click it. Needs
  the Microsoft Visual C++ Redistributable (x64), already present on
  most Windows 10/11 PCs.
- **Linux (`RanCalc`):** needs glibc 2.34+ (Ubuntu 22.04+,
  Debian 12+, Fedora 36+, RHEL/AlmaLinux/Rocky 9+) and a desktop session
  (X11/XWayland). **Confirmed requirement (field-tested on Ubuntu):** the
  target machine must have a handful of small `libxcb-*`/
  `libxkbcommon-x11` system packages installed for Qt's `xcb` platform
  plugin to load - these are **not** bundled in the executable. If you
  see an error such as:
  ```
  qt.qpa.plugin: From 6.5.0, xcb-cursor0 or libxcb-cursor0 is needed to load the Qt xcb platform plugin.
  qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in "" even though it was found.
  ```
  install them and re-run:
  ```bash
  sudo apt update
  sudo apt install -y libxcb-cursor0 libxcb-xkb1 libxcb-keysyms1 \
      libxcb-util1 libxcb-image0 libxcb-icccm4 libxkbcommon-x11-0 \
      libxcb-shape0 libxcb-render-util0
  ```
  (`libxcb-cursor0` specifically is the one that's actually been hit in
  practice - it's a relatively recent requirement added in Qt 6.5+; the
  rest are listed alongside it since they're the same category of
  dependency and commonly missing together.)

## Project layout

```
app/
  core/                 UI-independent NR logic (fully unit tested)
    models.py            Shared dataclasses (ArfcnLookup, GscnLookup, Band, ...)
    raster.py             NR-ARFCN <-> frequency (TS 38.104 Table 5.4.2.1-1)
    gscn.py                GSCN <-> frequency (TS 38.104 Table 5.4.3.1-1 / -3)
    gscn_3mhz.py            GSCN <-> frequency, 3 MHz channel raster (Table 5.4.3.1-2)
    bands.py                NR operating band lookup (Table 5.2-1 / 5.2-2), notes, ARFCN/GSCN step tables
    calculator.py            Ties raster + gscn + bands into one result per input kind
    validation.py             Input parsing/validation helpers
    future.py                  Phase 3 extension points (no logic yet)
    lte/                      UI-independent LTE logic (fully unit tested), mirrors the above
      models.py                 Shared dataclasses (EarfcnLookup, LteBand, ...)
      earfcn.py                  EARFCN <-> frequency (TS 36.104 clause 5.7.3 / Table 5.7.3-1)
      bands.py                    E-UTRA operating band lookup (Table 5.5-1), notes
      calculator.py                Ties earfcn + bands into one result per input kind
  gui/
    main_window.py        Top-level window (QTabWidget: NR tab + LTE tab) + the NR tab itself
    lte_tab.py              The LTE tab
    band_selector.py        Shared band search/filtering and explicit result inspection
    details.py              Copyable results, band details and tables
  data/
    bands_fr1.json, bands_fr2.json, bands_ntn.json, band_notes.json,
    arfcn_steps.json, gscn_steps.json                 NR data (see tools/extract_bands.py)
    lte_bands.json, lte_band_notes.json, lte_earfcn.json  LTE data (see tools/extract_lte_bands.py)
  assets/
    icon.png, icon.ico     App icon (see tools/generate_icon.py)
  main.py                 Entry point (python -m app.main)
tests/                   pytest unit tests for every core module (NR and LTE)
tools/
  extract_bands.py        Re-extracts terrestrial and satellite NR band/note/step tables
  extract_lte_bands.py     Re-extracts LTE band/note/EARFCN tables
  generate_icon.py          Regenerates app/assets/icon.{png,ico} if the icon design changes
ran_calc.spec  PyInstaller build spec
```

## App icon

`app/assets/icon.png` / `icon.ico` ("Channel Comb Tower": a radio mast next
to a rising bar-chart "comb" representing discrete ARFCN/EARFCN/GSCN
channel numbers, blue bars for LTE and violet for NR) are generated by
`tools/generate_icon.py` (requires `Pillow`, in `requirements-dev.txt`).
Re-run it if the design needs to change:

```powershell
.\.venv\Scripts\python.exe tools\generate_icon.py
```

The Windows `.exe` gets `icon.ico` embedded directly by PyInstaller
(`icon=` in `ran_calc.spec`, set only for Windows and macOS builds, so Linux
builds do not print an "Ignoring icon" warning); Linux ELF binaries can't embed
an icon resource the same way, so there `icon.png` is only used as the
in-app window icon (bundled as app data, set via
`QApplication.setWindowIcon` in `app/main.py`) - the taskbar/file-manager
icon for the standalone Linux binary itself stays generic, same as any
other icon-less ELF executable.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
```

## Run from source

```powershell
.\.venv\Scripts\python.exe -m app.main
```

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests\ -v
```

## Build the standalone executables

On Windows 11 with WSL installed, run [build_all.bat](build_all.bat)
(from a terminal) to build both `dist\RanCalc.exe` and
`dist/RanCalc` in one step. On a fresh clone it creates the `.venv` and
installs or repairs missing build dependencies automatically. Python 3 must
be on PATH. The Linux step downloads the portable CPython into WSL on first
use (see `tools/build_linux_portable.sh`). By default the script does not wait
for a key; pass `--pause` to keep the console open after the build. The
sections below describe each build individually.

PyInstaller cannot cross-compile: each executable must be built *on* the
target OS. This project is built from two separate environments - a
Windows Python venv for `RanCalc.exe`, and a Linux Python
environment (e.g. WSL) for the Linux `RanCalc` binary - but
both read the same `ran_calc.spec` and can write into the
same `dist\` folder, since the output filenames differ.

### Windows

Run [build_windows.bat](build_windows.bat) from a terminal to build only
`dist\RanCalc.exe`. It creates the `.venv` on a fresh clone and installs or
repairs build dependencies when needed. By default it does not wait for a key;
pass `--pause` to keep the console open after the build. It runs:

```powershell
.\.venv\Scripts\python.exe -m PyInstaller ran_calc.spec --noconfirm
```

(Use `python -m PyInstaller` rather than `pyinstaller.exe` directly - the
console-script launcher has been observed to exit silently with no output
in some environments; the module form is equivalent and reliable.)

The executable is produced at `dist\RanCalc.exe` (single file,
no console window, bundles `app/data/*.json`).

### Linux (native or WSL)

From the repository root on **x86_64 Linux**, run:

```bash
./build_linux.sh
```

The [Linux build script](build_linux.sh) produces `dist/RanCalc`. It needs
Bash, `tar`, `binutils`, and internet access to install build dependencies;
no system Python or Windows installation is required. The first build uses
`curl` or `wget` to download portable CPython. If neither is installed, run
`sudo apt install curl` on Debian/Ubuntu, then retry.
To launch the result from a Linux desktop, run `./dist/RanCalc`.

**Important: do not just use the Linux distro's system Python.** Its
`libpython3.x.so` is dynamically linked against whatever glibc version
that distro currently ships, and a very new build distro (e.g. the
latest Ubuntu release) produces a binary that **fails on older/other
target machines** with an error such as:

```
Failed to load Python shared library '.../libpythonX.Y.so.1.0':
/lib/x86_64-linux-gnu/libm.so.6: version `GLIBC_2.38' not found
```

Instead, build with a portable, relocatable CPython from
[python-build-standalone](https://github.com/astral-sh/python-build-standalone),
whose Linux builds target an old glibc baseline (~2.17) for portability.
[tools/build_linux_portable.sh](tools/build_linux_portable.sh) automates
this - it downloads the portable interpreter once (cached under
`~/portable-cpython-3.12`), creates/reuses a venv at
`~/nr-channel-build-portable/.venv`, installs `requirements.txt` /
`requirements-dev.txt`, and runs PyInstaller with `--distpath dist
--workpath build/linux` so the output lands at `dist/RanCalc`
next to the Windows `.exe`, if present. The script clears `PYTHONPATH`
first, so modules from other tools on your `PYTHONPATH` cannot replace the
standard library or build dependencies in the executable.

If the build machine lacks the X11 libraries listed in
`docs/README-dist.txt`, PyInstaller prints `Library not found: could not
resolve 'libxcb-...'` warnings. They do not change the executable: `ran_calc.spec`
leaves those libraries to the target system either way (see the known
issue below).

With this approach, the actual minimum-glibc constraint on the final
binary comes from the bundled PySide6/Qt shared libraries (currently
`manylinux_2_34`, i.e. **glibc 2.34+**: Ubuntu 22.04+, Debian 12+, Fedora
36+, RHEL/AlmaLinux/Rocky 9+), not from the Python interpreter itself.
If you need to support an older distro, pin an older PySide6 version
with a lower `manylinux_*` tag in `requirements.txt` and rebuild.

The target Linux machine also needs a desktop session (X11/XWayland) and
the handful of system X11 libraries Qt's `xcb` platform plugin links
against (already present on virtually every Linux desktop - see
`docs/README-dist.txt` for the exact package list and the `apt install`
command if one is missing).

#### Known issue: PyInstaller bundling the *build host's* system libraries

Even with the portable interpreter above, PyInstaller's dependency scanner
also walks the native library dependencies of PySide6/Qt's optional
plugins (GTK3 theming, Wayland integration, etc.) and - if those
dependencies happen to resolve to libraries already installed on the
*build machine* (GTK3, X11, cairo, pango, dbus, kerberos, systemd,
OpenSSL, and more) - bundles whatever version the build host has. If the
build host is newer than the glibc target above, this silently raises the
real minimum-glibc requirement far higher than intended (we hit
`GLIBC_2.43 not found` errors this way, from libraries that have nothing
to do with Python or PySide6 itself). `ran_calc.spec` works
around this on Linux by filtering `a.binaries` down to only what's
actually sourced from the pinned PySide6/shiboken6 wheels and the Python
interpreter, so everything else is left for the *target* system to
provide (which is normal and expected - see `docs/README-dist.txt`). If you
add new dependencies and rebuild, re-check with a command like:

```bash
objdump -T dist/RanCalc | grep -o 'GLIBC_[0-9.]*' | sort -V -u | tail
```

(or inspect each bundled `.so` the same way) to confirm nothing exceeds
the glibc floor you intend to support.

### Known issue: build/run paths containing a comma (Windows only)

Qt's internal `QLibraryInfo`/`qt.conf` path resolution uses the Windows INI
file format, which treats an **unquoted comma in a path as a list
separator**. If your virtual environment lives under a path containing a
comma (e.g. a corporate `OneDrive - Company, Inc` folder), Qt silently
truncates the Qt plugins directory path at the first comma and the app (or
PyInstaller's Qt analysis) fails with errors such as:

* `This application failed to start because no Qt platform plugin could be
  initialized.`
* `Exception: Qt plugin directory '...' does not exist!` (during
  `pyinstaller` build)

`app/main.py` works around this for **running from source** by setting
`QT_PLUGIN_PATH` explicitly before creating `QApplication`. This does **not**
help the `pyinstaller` build step itself (it queries `QLibraryInfo` directly
via a different code path). If `pyinstaller ran_calc.spec`
fails with the "Qt plugin directory ... does not exist" error, create your
virtual environment and run the build from a path without a comma (e.g.
`C:\build\ran_calc`), then copy the resulting
`dist\RanCalc.exe` wherever you need it - the built executable
itself is unaffected by this bug once packaged (it bundles its own Qt
plugins and does not depend on `QLibraryInfo`).

## Architecture notes for Phase 2 / Phase 3

The core modules are deliberately split so later phases can be added
without reworking Phase 1:

* **Automatic 3 MHz raster selection - implemented:**
  `app/core/gscn_3mhz.py` implements TS 38.104 Table 5.4.3.1-2 (GSCN
  parameters for the 3 MHz channel bandwidth raster) the same way
  `app/core/gscn.py` implements Table 5.4.3.1-1/-3 (exact `Decimal`
  arithmetic, same `GscnLookup` result type with a `three_mhz` flag).
  `app/core/calculator.from_gscn` selects the 3 MHz raster for its defined
  GSCN ranges; `from_arfcn` and `from_frequency` return candidates from both
  rasters and verify 3 MHz band applicability.
* **Phase 3 (SCS & channel bandwidth):** `app/core/models.BandMatch` and
  the results table in `app/gui/main_window.py` are structured so adding
  supported SCS / bandwidth columns per matched band (from TS 38.104
  Tables 5.4.2.3-x / 5.4.3.3-x) is a local, additive change - see
  `app/core/future.py` for the planned data flow.

## Regenerating NR band data

If the spec document is updated, re-run:

```powershell
.\.venv\Scripts\python.exe tools\extract_bands.py
```

This re-parses several tables out of [38104-j60.docx](docs/3gpp/38104-j60.docx) into `app/data/*.json`:

* Table 5.2-1 (FR1) / 5.2-2 (FR2) -> `bands_fr1.json` / `bands_fr2.json`.
* The "NOTE n: ..." footnote text under each table above -> `band_notes.json`
  (FR1 and FR2 note numbers are independent, e.g. both define their own
  "Note 1" with different text - the GUI looks up a band's note(s) by its
  `range_type` plus the referenced number(s) and expands them to full text,
  e.g. band n100's "Note 10" becomes "NOTE 10: This band is applicable to
  CEPT countries subject to ECC Decision (20)02 [21], for the RMR
  application.").
* Table 5.4.2.3-1 (FR1) / 5.4.2.3-2 (FR2) "Applicable NR-ARFCN per
  operating band" -> `arfcn_steps.json` (per-band NR-ARFCN raster step
  size(s) in NR-ARFCN units - some bands support more than one channel
  raster, e.g. both 15 kHz and 30 kHz, each with its own step).
* Table 5.4.3.3-1 (FR1, above 3 MHz) / 5.4.3.3-2 (FR2) "Applicable SS
  raster entries per operating band" -> `gscn_steps.json` (per-band GSCN
  raster step size(s) in GSCN units, one entry per supported SS Block
  SCS/pattern).
  The n100 special GSCN 41638 / 921.45 MHz entry from Table 5.4.3.1-3 is
  also included with its 20-PRB applicability note.
* Table 5.4.3.3-4 (FR1, 3 MHz) appends entries with `bandwidth_mhz=3` to
  `gscn_steps.json`. Disjoint ranges remain separate, and n100's special
  GSCN 41637 entry includes its 12-PRB applicability note. These entries
  do not replace the above-3-MHz data.

The same command reads [38101-5-j60.docx](docs/3gpp/38101-5-j60.docx): Tables 5.2.2-1 and 5.2.3-1
produce `bands_ntn.json` and the NTN entries in `band_notes.json`.
Tables 5.4.2.3-1/-2/-3 supply the NTN entries in `arfcn_steps.json`;
Tables 5.4.3.3-1/-1a/-2 supply those in `gscn_steps.json`.

These last two are the spec's own authoritative per-band applicability
data (including the real-world constraint that a channel needs enough
raster steps' clearance from the exact band edge - which is why, for some
stepped bands, the applicable NR-ARFCN/GSCN range is one step narrower
than what a naive "every raster point within the band's frequency range"
calculation would produce), so the GUI uses them directly rather than
re-deriving ARFCN/GSCN ranges from the band's frequency edges.

The source tables have a couple of known quirks that `tools/extract_bands.py`
works around and documents inline: python-docx concatenates superscript
footnote reference numbers directly onto adjacent text with no separator
(contaminating some band names and numeric values, e.g. a table cell's
`...<1> - 8880` paired with footnote 7 reads as `...<1> - 88807`), and one
table has a vertical-merge quirk that mislabels one of band n90's rows as
n89. Extraction validates each parsed numeric range (step must evenly
divide the span, and values must stay within the known ARFCN/GSCN bounds)
and silently drops/corrects rows that fail rather than reporting
corrupted data as fact; `extract_bands.py`'s own output lists how many
bands ended up with usable data for each table.

If you add a new data file here, remember it also needs to be listed in
`ran_calc.spec`'s `datas` so it gets bundled into the
standalone executables.

## Regenerating LTE band data

If [36104-j20.docx](docs/3gpp/36104-j20.docx) is updated, re-run:

```powershell
.\.venv\Scripts\python.exe tools\extract_lte_bands.py
```

This re-parses three tables out of `36104-j20.docx` into `app/data/lte_*.json`:

* Table 5.5-1 "E-UTRA frequency bands" -> `lte_bands.json` (band number,
  UL/DL ranges, duplex mode, notes). "Reserved" bands (15, 16) are
  excluded - they aren't real usable bands.
* The "NOTE n: ..." footnote text under that table -> `lte_band_notes.json`,
  expanded the same way as NR's `band_notes.json`.
* Table 5.7.3-1 "E-UTRA channel numbers" -> `lte_earfcn.json` (per-band
  FDL_low/NOffs-DL/Range of NDL and FUL_low/NOffs-UL/Range of NUL - LTE's
  channel raster is a uniform 100 kHz for every band, clause 5.7.2, so
  unlike NR there's no separate per-band raster-step table needed; the
  EARFCN range itself already encodes the applicable channel numbers).

This document mixes footnote-reference conventions even within the same
table: some use a literal "(NOTE n)" (or "(NOTE n, NOTE m)") parenthetical,
others use a superscript digit glued directly onto the preceding band
number or duplex-mode text with no separator (e.g. band 23's row reads as
"231" via plain-text extraction - superscript footnote "1" glued onto
"23"). `tools/extract_lte_bands.py` detects and strips superscript runs
via python-docx's `run.font.superscript` (rather than guessing from digit
patterns, which would risk misreading a genuine multi-digit band number),
and separately parses out any literal "(NOTE n)" text - more robust than
NR extraction's validation-based approach, since it identifies footnote
markers directly instead of inferring them from implausible-looking
numbers. One further document quirk it works around: a merged-cell column
in Table 5.7.3-1 meant to duplicate FUL_low has a data-entry error on one
row (band 111) instead of holding the duplicate - extraction simply never
reads that duplicate column, sidestepping the issue entirely rather than
needing a special case for that one row.
