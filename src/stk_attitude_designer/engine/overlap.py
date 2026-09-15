"""Same-axis command overlap validation."""

from dataclasses import dataclass

from .._compat import pairwise


@dataclass(frozen=True)
class AxisInterval:
    axis: str
    start_s: float
    end_s: float
    name: str


def find_overlaps(intervals: list[AxisInterval]) -> list[tuple[AxisInterval, AxisInterval]]:
    overlaps: list[tuple[AxisInterval, AxisInterval]] = []
    for axis in ("Roll", "Pitch", "Yaw"):
        entries = sorted((x for x in intervals if x.axis == axis), key=lambda x: x.start_s)
        for previous, current in pairwise(entries):
            # Touching endpoints are legal and useful for chained commands.
            if current.start_s < previous.end_s - 1e-10:
                overlaps.append((previous, current))
    return overlaps
