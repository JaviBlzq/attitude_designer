"""Reaction-wheel torque allocation and configuration diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import typing

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linprog

from .wheel import ReactionWheel


@dataclass(frozen=True)
class AllocationDiagnostics:
    rank: int
    condition_number: float
    enabled_count: int
    redundancy: int
    axis_torque_envelope_Nm: NDArray[np.float64]
    controllable: bool = True


@dataclass(frozen=True)
class PreparedWheelAllocation:
    """Wheel-geometry terms that are invariant across torque histories."""

    matrix: NDArray[np.float64]
    indices: tuple[int, ...]
    rank: int
    condition_number: float
    allocator: typing.Optional[NDArray[np.float64]]
    signature: tuple[tuple[object, ...], ...]


def allocation_matrix(
    wheels: list[ReactionWheel], strict: bool = False
) -> tuple[NDArray[np.float64], list[int]]:
    enabled = [i for i, wheel in enumerate(wheels) if wheel.enabled]
    if len(enabled) < 3 and strict:
        raise ValueError("At least three enabled reaction wheels are required")
    if not enabled:
        return np.zeros((3, 0), dtype=float), []
    return np.column_stack([wheels[i].unit_axis for i in enabled]), enabled


def _axis_envelope(matrix: NDArray[np.float64], limits: NDArray[np.float64]) -> NDArray[np.float64]:
    # Independent wheel bounds form a zonotope. Its support along body axis j is
    # sum_i |A[j,i]| limit_i and is symmetric for +/- commands.
    if matrix.shape[1] == 0 or len(limits) == 0:
        return np.zeros((3, 2), dtype=float)
    positive = np.sum(np.abs(matrix) * limits[None, :], axis=1)
    return np.column_stack((positive, positive))


def _wheel_geometry_signature(wheels: list[ReactionWheel]) -> tuple[tuple[object, ...], ...]:
    return tuple((wheel.enabled, *wheel.axis, wheel.allocation_weight) for wheel in wheels)


def prepare_wheel_allocation(
    wheels: list[ReactionWheel], strict: bool = False
) -> PreparedWheelAllocation:
    """Factor the constant wheel allocation geometry once for repeated analyses."""
    matrix, enabled = allocation_matrix(wheels, strict=strict)
    indices = tuple(enabled)
    rank = int(np.linalg.matrix_rank(matrix, tol=1e-10)) if matrix.shape[1] > 0 else 0
    condition = float(np.linalg.cond(matrix)) if rank == 3 else float("inf")
    if rank < 3:
        if strict:
            raise ValueError(f"Reaction-wheel allocation matrix is rank deficient (rank {rank}/3)")
        allocator = None
    else:
        weights = np.asarray([wheels[i].allocation_weight for i in indices], dtype=float)
        if matrix.shape == (3, 3) and condition < 1e8 and np.allclose(weights, weights[0]):
            allocator = np.linalg.inv(matrix)
        else:
            # Let z=W*tau_w. Minimize ||z|| subject to A*W^-1*z=-tau_body.
            inv_w = np.diag(1.0 / weights)
            allocator = inv_w @ np.linalg.pinv(matrix @ inv_w, rcond=1e-10)
    return PreparedWheelAllocation(
        matrix,
        indices,
        rank,
        condition,
        allocator,
        _wheel_geometry_signature(wheels),
    )


def allocate_wheel_torque(
    body_torque_Nm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    strict: bool = False,
    prepared: typing.Optional[PreparedWheelAllocation] = None,
) -> tuple[NDArray[np.float64], AllocationDiagnostics]:
    """Allocate requested spacecraft torque with exact/weighted minimum norm.

    Positive wheel torque increases wheel momentum along its positive axis. The
    spacecraft receives the equal-and-opposite torque, so ``tau_w = -A+ tau_body``.
    """
    requested = np.asarray(body_torque_Nm, dtype=float)
    if requested.ndim != 2 or requested.shape[1] != 3:
        raise ValueError("Body torque must be N x 3")
    terms = prepared or prepare_wheel_allocation(wheels, strict=strict)
    if terms.signature != _wheel_geometry_signature(wheels):
        raise ValueError("Prepared wheel allocation does not match the wheel geometry")
    matrix = terms.matrix
    indices = terms.indices
    rank = terms.rank
    if rank < 3:
        if strict:
            raise ValueError(f"Reaction-wheel allocation matrix is rank deficient (rank {rank}/3)")
        condition = terms.condition_number
        limits = (
            np.asarray([wheels[i].effective_max_torque_Nm for i in indices])
            if indices
            else np.array([], dtype=float)
        )
        diagnostics = AllocationDiagnostics(
            rank=rank,
            condition_number=condition,
            enabled_count=len(indices),
            redundancy=max(0, len(indices) - rank),
            axis_torque_envelope_Nm=_axis_envelope(matrix, limits),
            controllable=False,
        )
        result = np.zeros((len(requested), len(wheels)), dtype=float)
        return result, diagnostics

    condition = terms.condition_number
    allocator = terms.allocator
    assert allocator is not None
    enabled_torque = -requested @ allocator.T
    result = np.zeros((len(requested), len(wheels)), dtype=float)
    result[:, indices] = enabled_torque
    limits = np.asarray([wheels[i].effective_max_torque_Nm for i in indices])
    diagnostics = AllocationDiagnostics(
        rank=rank,
        condition_number=condition,
        enabled_count=len(indices),
        redundancy=len(indices) - rank,
        axis_torque_envelope_Nm=_axis_envelope(matrix, limits),
        controllable=True,
    )
    return result, diagnostics


@lru_cache(maxsize=128)
def _pure_axis_authority(axes, limits):
    """Maximize lambda with -A*tau=lambda*e_j and independent rotor bounds.

    Three LPs suffice because bipolar wheel torque bounds are symmetric. Units
    are scaled by the largest wheel capability for stable small-torque solves.
    """
    matrix = np.asarray(axes, dtype=float).T
    if not limits:
        return ((0.0, 0.0),) * 3
    scale = max(limits)
    bounds = [(-limit / scale, limit / scale) for limit in limits] + [(0, None)]
    objective = np.r_[np.zeros(len(limits)), -1.0]
    authority = []
    for direction in np.eye(3):
        result = linprog(
            objective,
            A_eq=np.column_stack((-matrix, -direction)),
            b_eq=np.zeros(3),
            bounds=bounds,
            method="highs",
        )
        if not result.success:
            raise ValueError(f"Body torque authority solve failed: {result.message}")
        value = max(0.0, float(result.x[-1]) * scale)
        authority.append((value, value))
    return tuple(authority)


def wheel_configuration_metrics(wheels: list[ReactionWheel]) -> dict[str, object]:
    """Expose active A, controllability, physical and allocator pure-axis authority.

    Authority rows are X/Y/Z; columns are positive/negative magnitudes. Physical
    authority permits any bounded distribution. Allocator authority is the more
    conservative value delivered by the configured weighted minimum-norm policy.
    The legacy support envelope can contain transverse torque and is kept separate.
    """
    terms = prepare_wheel_allocation(wheels)
    limits = tuple(wheels[i].effective_max_torque_Nm for i in terms.indices)
    axes = tuple(tuple(terms.matrix[:, j]) for j in range(len(terms.indices)))
    authority = np.asarray(_pure_axis_authority(axes, limits))
    allocated = np.zeros((3, 2))
    if terms.allocator is not None:
        for axis in range(3):
            column = np.abs(terms.allocator[:, axis])
            nonzero = column > 1e-14
            value = np.min(np.asarray(limits)[nonzero] / column[nonzero])
            allocated[axis] = value
    return {
        "wheel_axis_matrix": terms.matrix.tolist(),
        "active_wheel_indices": terms.indices,
        "active_wheel_count": len(terms.indices),
        "rank": terms.rank,
        "condition_number": terms.condition_number,
        "controllable": terms.rank == 3,
        "body_torque_authority_Nm": authority.tolist(),
        "allocator_body_torque_authority_Nm": allocated.tolist(),
    }
