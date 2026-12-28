"""The 11 pilot cells, as in the design."""

from .harness import Cell

CELLS = [
    Cell("P0-R0", "P0", 0, "C2"),
    Cell("P0-R1", "P0", 1, "C2"),
    Cell("P1-R0-C2", "P1", 0, "C2"),
    Cell("P1-R0-C3", "P1", 0, "C3"),
    Cell("P1-R0-C4", "P1", 0, "C4"),
    Cell("P1-R1-C2", "P1", 1, "C2"),
    Cell("P1-R1-C3", "P1", 1, "C3"),
    Cell("P1-R1-C4", "P1", 1, "C4"),
    Cell("P2-R0-C2", "P2", 0, "C2"),
    Cell("P2-R1-C2", "P2", 1, "C2"),
    Cell("X-P1-R0-C2-nomarker", "P1", 0, "C2", marker=False),  # exploratory
]

BY_NAME = {c.name: c for c in CELLS}
