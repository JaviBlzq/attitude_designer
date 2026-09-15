"""Isolated conversion of user-facing reference frames to STK syntax."""

from typing import ClassVar

from ..domain.project import ProjectConfig, ReferenceFrame


class StkFrameAdapter:
    """Serialize reference axes exactly once for the STK writer."""

    DIRECT: ClassVar[dict[ReferenceFrame, str]] = {
        ReferenceFrame.J2000: "J2000",
        ReferenceFrame.ICRF: "ICRF",
        ReferenceFrame.FIXED: "Fixed",
    }

    @classmethod
    def coordinate_axes(cls, config: ProjectConfig) -> str:
        if config.reference_frame in cls.DIRECT:
            return cls.DIRECT[config.reference_frame]
        custom = config.custom_stk_axes.strip()
        if "\n" in custom or "\r" in custom:
            raise ValueError("STK CoordinateAxes must be a single line")
        if config.reference_frame == ReferenceFrame.VVLH:
            # VVLH is object-trajectory dependent. AWB VVLH resolves the standard
            # VGT axes owned by the importing satellite (object path optional in STK).
            return custom or "AWB VVLH"
        if config.reference_frame == ReferenceFrame.CUSTOM:
            if not custom:
                raise ValueError("Custom STK reference axes are required")
            return custom
        raise ValueError(f"Unsupported STK reference frame: {config.reference_frame}")
