"""UI-facing validity state for calculated results.

The scientific solution objects remain the source of numerical results.  This
small state machine only records whether those objects belong to the current
editable project revision.
"""

from __future__ import annotations

from enum import Enum


class SolutionState(str, Enum):
    NO_SOLUTION = "no_solution"
    CURRENT = "current"
    STALE = "stale"
    CALCULATING = "calculating"
    ERROR = "error"

