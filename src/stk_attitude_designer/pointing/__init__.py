"""Composable programmed and Forward Motion Compensation pointing laws."""

from .base import PointingLaw
from .fmc_law import FMCLaw
from .programmed_law import ProgrammedAttitudeLaw

__all__ = ["FMCLaw", "PointingLaw", "ProgrammedAttitudeLaw"]

from .target_law import GeodeticTargetPointingLaw, SunPointingLaw

__all__ += ["GeodeticTargetPointingLaw", "SunPointingLaw"]
