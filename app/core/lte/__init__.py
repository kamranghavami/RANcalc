"""LTE (E-UTRA) core logic, per 3GPP TS 36.104.

Mirrors ``app.core`` (the NR equivalent) but for LTE: EARFCN <-> frequency
conversion (``earfcn.py``), E-UTRA operating band lookup (``bands.py``),
and the calculator that ties them together (``calculator.py``).
"""
