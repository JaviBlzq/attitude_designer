"""Display-only model alignment."""

import numpy as np
from scipy.spatial.transform import Rotation


def display_matrix(attitude: Rotation, alignment_ypr_deg: list[float]) -> np.ndarray:
    """Return homogeneous mesh transform; never modifies physical attitude data."""
    offset = Rotation.from_euler("zyx", alignment_ypr_deg, degrees=True)
    matrix = np.eye(4)
    matrix[:3, :3] = (attitude * offset).as_matrix()
    return matrix
