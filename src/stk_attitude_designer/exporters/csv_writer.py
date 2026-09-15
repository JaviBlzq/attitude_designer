"""CSV export from the canonical solution."""

import csv
from pathlib import Path
from typing import Union

from ..domain.solution import AttitudeSolution

HEADERS = [
    "time_s",
    "roll_deg",
    "pitch_deg",
    "yaw_deg",
    "q1",
    "q2",
    "q3",
    "q4",
    "roll_rate_deg_s",
    "pitch_rate_deg_s",
    "yaw_rate_deg_s",
    "p_deg_s",
    "q_deg_s",
    "r_deg_s",
    "p_dot_deg_s2",
    "q_dot_deg_s2",
    "r_dot_deg_s2",
    "p_jerk_deg_s3",
    "q_jerk_deg_s3",
    "r_jerk_deg_s3",
]


def write_csv(path: Union[str, Path], solution: AttitudeSolution) -> Path:
    solution.validate_arrays()
    output = Path(path)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADERS)
        for i, t in enumerate(solution.time_s):
            writer.writerow(
                [
                    t,
                    solution.roll_deg[i],
                    solution.pitch_deg[i],
                    solution.yaw_deg[i],
                    *solution.quaternion_stk[i],
                    *solution.ypr_rate_deg_s[i],
                    *solution.body_rate_deg_s[i],
                    *solution.body_accel_deg_s2[i],
                    *solution.body_jerk_deg_s3[i],
                ]
            )
    return output
