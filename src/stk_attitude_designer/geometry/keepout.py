"""Sampled exclusion-cone margins in a common reference frame."""

import numpy as np


def evaluate_keepout_cones(
    time_s,
    boresight,
    directions,
    exclusion_angles_deg,
    *,
    body_to_inertial=None,
    earth_angular_radius_deg=0.0,
):
    """Check one boresight against named Sun, Earth and Moon direction series.

    Directions share the boresight frame unless body_to_inertial rotates the
    body boresight into their inertial frame. Earth angles are above the limb.
    Intervals include the first and last violating samples.
    """
    time = np.asarray(time_s, float)
    if (
        time.ndim != 1
        or not time.size
        or not np.all(np.isfinite(time))
        or np.any(np.diff(time) <= 0)
    ):
        raise ValueError("Expected increasing finite sample times")

    def unit(v):
        v = np.broadcast_to(np.asarray(v, float), (len(time), 3))
        norm = np.linalg.norm(v, axis=1, keepdims=True)
        if not np.all(np.isfinite(norm) & (norm > 0)):
            raise ValueError("Invalid direction vector")
        return v / norm

    axis = unit(boresight)
    if body_to_inertial is not None:
        axis = unit((np.asarray(body_to_inertial) @ axis[..., None])[..., 0])
    result = {}
    for name, angle in exclusion_angles_deg.items():
        direction = unit(directions[name])
        separation = np.rad2deg(
            np.arctan2(
                np.linalg.norm(np.cross(axis, direction), axis=1), np.sum(axis * direction, axis=1)
            )
        )
        margin = separation - angle
        if name.lower() in ("earth", "earth_limb"):
            margin = margin - earth_angular_radius_deg
        mask = margin < 0
        starts = time[mask & ~np.r_[False, mask[:-1]]]
        ends = time[mask & ~np.r_[mask[1:], False]]
        result[name] = {
            "minimum_margin_deg": float(margin.min()),
            "margin_deg": margin,
            "violation_intervals": list(zip(starts, ends)),
        }
    return result
