RAN Calculator (NR / LTE) - Standalone Builds
==============================================

This folder contains single-file, standalone builds of the app for two
platforms:

    RanCalc.exe   - Windows (64-bit)
    RanCalc       - Linux (64-bit, x86_64)

Each is built with PyInstaller in "onefile" mode, so the Python
interpreter, all Python packages (including PySide6/Qt) and the app's
data files (NR and LTE band/channel-number tables) are already bundled
inside. Pick the file that matches the target PC's operating system - the
two are independent builds and neither one runs on the other OS.

The app opens with two tabs: "NR" (3GPP TS 38.104 and TS 38.101-5 - NR-ARFCN/GSCN/
Frequency/Band cross-conversion) and "LTE" (3GPP TS 36.104 - EARFCN/
Frequency/Band cross-conversion). In either tab, use the left panel to
browse operating bands and their details. The Overlapping bands table
lists other bands in the same tab that share spectrum with the selected
band, including uplink-to-downlink overlaps but not edge-only contact.
In the "Input Channel" panel on the right, the input controls are followed
by "Channel Details" and "Matching bands for this channel".
The status bar shows the 3GPP reference for the selected tab.
In NR, satellite bands are labelled FR1-NTN or FR2-NTN. For example,
NR-ARFCN 438000 gives 2190 MHz, in the downlink of n252 and n256.
Band details show the applicable channel and synchronization rasters.
Terrestrial FR1 3 MHz entries (TS 38.104 Table 5.4.3.3-4) are also shown for
n5, n12, n26, n28, n31, n72, n85, n87, n88, n100, n106 and n110.
For example, n5 lists GSCN 30987-31100; GSCN 30987 gives 870.35 MHz with
automatic 3 MHz raster selection. Band n100 has separate ranges 31240-31242
and 31244-31253, plus GSCN 41637 (920.73 MHz; 3 MHz, 12 PRB, punctured PBCH)
and GSCN 41638 (921.45 MHz; 5 MHz, 20 PRB, unpunctured PBCH). The other
3 MHz entries use the 15-PRB configuration.
GSCN input selects its raster automatically; frequency and NR-ARFCN inputs
show both applicable raster results. 3 MHz candidates are checked against
the per-band synchronization entries. NTN 3 MHz entries for n254, n255 and
n256 follow TS 38.101-5 Table 5.4.3.3-1a.

Band navigation and copying results
-----------------------------------
- Search bands by name, range or duplex mode. In the NR "All ranges" dropdown,
  choose "FR1 band" or "FR2 band" for terrestrial bands, or "NTN band" for satellite bands.
  Its "3 MHz bands" option lists bands with a specified 3 MHz synchronization
  raster, including FR1 and NTN. Filtering does not change the calculated
  channel or its matching bands.
- Press Enter or Calculate to convert. Copy buttons copy numeric values
  without units. "Copy all results" includes units, warnings, the reference,
  and a tab-separated matching-band table.
- Select a matching row and choose "Inspect selected band", or double-click
  it, to browse that band without changing the calculation. This clears the
  band search/filter to reveal the inspected band.
- Copy actions use the displayed results, not uncalculated input edits.
  Reset / Clear clears results and disables copying without changing band
  browsing.

=====================================================================
Windows (RanCalc.exe)
=====================================================================

Requirements to run on another PC
----------------------------------
- Windows 10 or later, 64-bit.
- No Python installation needed.
- No manual installation of PySide6/Qt or any other library needed -
  everything required is embedded in the .exe.
- Microsoft Visual C++ Redistributable (x64) - most Windows 10/11 PCs
  already have this installed. If the app fails to start with an error
  about a missing "VCRUNTIME*.dll" or "MSVCP*.dll", install the latest
  "Visual C++ Redistributable for Visual Studio" (x64) from Microsoft
  and try again.

How to run it
--------------
1. Copy the entire RanCalc.exe file to the target PC (a USB
   drive or network share works fine - no installer is required).
2. Double-click RanCalc.exe to launch the app.
3. On first launch, Windows SmartScreen or your antivirus may show a
   warning because the .exe is unsigned. Choose "More info" -> "Run
   anyway" (SmartScreen) or add an exception in your antivirus if
   needed - this is expected for an unsigned, locally built executable
   and does not indicate a problem with the app itself.
4. The first launch may take a few seconds longer than usual while the
   bundled runtime unpacks itself into a temporary folder; subsequent
   launches are faster.

=====================================================================
Linux (RanCalc)
=====================================================================

Requirements to run on another PC
----------------------------------
- A 64-bit (x86_64) Linux desktop distribution (Ubuntu, Debian, Fedora,
  etc.) with a graphical desktop session (X11 or XWayland). This is a
  GUI app, so it will not run on a headless/no-display server as-is.
- glibc 2.34 or newer (this is what bundled Qt/PySide6 requires - the
  binding constraint for this build). Covers Ubuntu 22.04 LTS and newer,
  Debian 12 and newer, Fedora 36 and newer, RHEL/AlmaLinux/Rocky 9 and
  newer. It will NOT run on Ubuntu 20.04, Debian 11, or other distros
  with an older glibc - you'll see an error like "GLIBC_2.3x not found"
  if you try. Let us know if you need to target an older distro; the
  build can be redone against an older glibc baseline if so.
- No Python installation needed.
- No manual installation of PySide6/Qt itself needed - the Qt libraries
  are bundled. However, Qt's "xcb" platform plugin links against a
  handful of common system X11 libraries that are NOT bundled (they are
  part of the base X11 stack almost every Linux desktop already has
  installed): libxcb-cursor0, libxcb-xkb1, libxcb-keysyms1,
  libxcb-util1, libxcb-image0, libxcb-icccm4, libxkbcommon-x11-0,
  libxcb-shape0, libxcb-render-util0. If the app fails to start with an
  error such as "could not load the Qt platform plugin xcb" or
  "libxcb-cursor.so.0: cannot open shared object file" (CONFIRMED to
  happen on a stock Ubuntu machine without these packages - this is not
  just a theoretical warning), install them, e.g. on Debian/Ubuntu:
      sudo apt install libxcb-cursor0 libxcb-xkb1 libxcb-keysyms1 \
          libxcb-util1 libxcb-image0 libxcb-icccm4 libxkbcommon-x11-0 \
          libxcb-shape0 libxcb-render-util0
  then run the app again - this has been verified to fix it.

How to run it
--------------
1. Copy the RanCalc file to the target PC.
2. Make it executable and run it from a terminal (or double-click it in
   a file manager that supports launching executables):
      chmod +x RanCalc
      ./RanCalc
3. The first launch may take a few seconds longer than usual while the
   bundled runtime unpacks itself into a temporary folder; subsequent
   launches are faster.

=====================================================================
Notes (both platforms)
=====================================================================
- Neither build requires network access, and neither writes any files
  outside of its own temporary runtime folder.
- If you need to rebuild these executables from source, see the main
  project README.md ("Build the standalone executables" section).
