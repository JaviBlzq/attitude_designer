"""Actuator plant models: Reaction Wheels, Magnetorquers, and RCS Thrusters."""

from __future__ import annotations

import math
import typing
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from ..wheel import ReactionWheel


@dataclass
class ReactionWheelBankPlant:
    """Multi-wheel reaction wheel plant with torque/momentum limits and bearing friction.

    Sign convention matches ``stk_attitude_designer.adcs.allocation``:
    - Positive wheel torque ``h_w_dot > 0`` increases wheel angular momentum along its
      body-frame spin axis ``A[:, i]``.
    - The spacecraft body experiences the exact equal-and-opposite reaction torque
      ``tau_rw_body = -A @ h_w_dot``.
    """

    axes: NDArray[np.float64] = field(default_factory=lambda: np.eye(3, dtype=float))
    max_torque_Nm: NDArray[np.float64] = field(
        default_factory=lambda: np.full(3, 0.08, dtype=float)
    )
    max_momentum_Nms: NDArray[np.float64] = field(
        default_factory=lambda: np.full(3, 4.0, dtype=float)
    )
    wheel_inertia_kgm2: NDArray[np.float64] = field(
        default_factory=lambda: np.full(3, 0.001, dtype=float)
    )
    viscous_friction_Nms_rad: NDArray[np.float64] = field(
        default_factory=lambda: np.full(3, 1.0e-6, dtype=float)
    )
    coulomb_friction_Nm: NDArray[np.float64] = field(
        default_factory=lambda: np.full(3, 2.0e-4, dtype=float)
    )
    stiction_speed_rad_s: float = 0.5
    allocation_weights: NDArray[np.float64] | None = None
    enabled: bool = True

    _allocator: NDArray[np.float64] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.axes = np.asarray(self.axes, dtype=float)
        if self.axes.ndim != 2 or self.axes.shape[0] != 3 or self.axes.shape[1] < 1:
            raise ValueError("axes must have shape (3, n_wheels) with n_wheels >= 1")
        n = self.axes.shape[1]
        # Normalize spin axes column-wise
        norms = np.linalg.norm(self.axes, axis=0)
        if np.any(norms < 1e-12):
            raise ValueError("Reaction wheel spin axes must be non-zero")
        self.axes = self.axes / norms[None, :]

        self.max_torque_Nm = np.broadcast_to(
            np.asarray(self.max_torque_Nm, dtype=float), (n,)
        ).copy()
        self.max_momentum_Nms = np.broadcast_to(
            np.asarray(self.max_momentum_Nms, dtype=float), (n,)
        ).copy()
        self.wheel_inertia_kgm2 = np.broadcast_to(
            np.asarray(self.wheel_inertia_kgm2, dtype=float), (n,)
        ).copy()
        self.viscous_friction_Nms_rad = np.broadcast_to(
            np.asarray(self.viscous_friction_Nms_rad, dtype=float), (n,)
        ).copy()
        self.coulomb_friction_Nm = np.broadcast_to(
            np.asarray(self.coulomb_friction_Nm, dtype=float), (n,)
        ).copy()

        if np.any(self.max_torque_Nm <= 0.0) or np.any(self.max_momentum_Nms <= 0.0):
            raise ValueError("Wheel torque and momentum limits must be positive")
        if np.any(self.wheel_inertia_kgm2 <= 0.0):
            raise ValueError("Wheel inertias must be positive")

        if self.allocation_weights is None:
            weights = np.ones(n, dtype=float)
        else:
            weights = np.broadcast_to(
                np.asarray(self.allocation_weights, dtype=float), (n,)
            ).copy()
            if np.any(weights <= 0.0):
                raise ValueError("allocation_weights must be positive")
        self.allocation_weights = weights

        inv_w = np.diag(1.0 / weights)
        self._allocator = inv_w @ np.linalg.pinv(self.axes @ inv_w, rcond=1e-10)

    @classmethod
    def from_wheels(
        cls,
        wheels: typing.Sequence[ReactionWheel],
        viscous_friction_Nms_rad: float = 1.0e-6,
        coulomb_friction_Nm: float = 2.0e-4,
    ) -> ReactionWheelBankPlant:
        """Build a closed-loop wheel bank from existing ``ReactionWheel`` definitions."""
        active = [w for w in wheels if w.enabled]
        if not active:
            raise ValueError("At least one enabled ReactionWheel is required")
        axes = np.column_stack([w.unit_axis for w in active])
        return cls(
            axes=axes,
            max_torque_Nm=np.asarray([w.effective_max_torque_Nm for w in active], dtype=float),
            max_momentum_Nms=np.asarray([w.max_momentum_Nms for w in active], dtype=float),
            wheel_inertia_kgm2=np.asarray([w.wheel_inertia_kgm2 for w in active], dtype=float),
            viscous_friction_Nms_rad=np.full(len(active), viscous_friction_Nms_rad, dtype=float),
            coulomb_friction_Nm=np.full(len(active), coulomb_friction_Nm, dtype=float),
            allocation_weights=np.asarray([w.allocation_weight for w in active], dtype=float),
        )

    @property
    def n_wheels(self) -> int:
        return int(self.axes.shape[1])

    def body_momentum(self, h_w_Nms: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return total wheel angular momentum vector ``A @ h_w`` in body frame."""
        return self.axes @ np.asarray(h_w_Nms, dtype=float).reshape(self.n_wheels)

    def max_saturation_fraction(self, h_w_Nms: NDArray[np.float64]) -> float:
        """Return the highest ``|h_w_i| / h_max_i`` across all wheels."""
        hw = np.asarray(h_w_Nms, dtype=float).reshape(self.n_wheels)
        return float(np.max(np.abs(hw) / self.max_momentum_Nms))

    def allocate_motor_torque(self, tau_body_cmd_Nm: NDArray[np.float64]) -> NDArray[np.float64]:
        """Allocate desired spacecraft body torque into clipped per-wheel motor torques."""
        if not self.enabled:
            return np.zeros(self.n_wheels, dtype=float)
        cmd = np.asarray(tau_body_cmd_Nm, dtype=float).reshape(3)
        raw_wheel_cmd = -self._allocator @ cmd
        return np.clip(raw_wheel_cmd, -self.max_torque_Nm, self.max_torque_Nm)

    def friction_torque(self, h_w_Nms: NDArray[np.float64]) -> NDArray[np.float64]:
        """Return per-wheel viscous + regularized Coulomb friction opposing rotor spin."""
        hw = np.asarray(h_w_Nms, dtype=float).reshape(self.n_wheels)
        omega_w = hw / self.wheel_inertia_kgm2
        viscous = self.viscous_friction_Nms_rad * omega_w
        if self.stiction_speed_rad_s > 0.0:
            coulomb = self.coulomb_friction_Nm * np.tanh(omega_w / self.stiction_speed_rad_s)
        else:
            coulomb = self.coulomb_friction_Nm * np.sign(omega_w)
        return viscous + coulomb

    def compute_wheel_derivatives(
        self,
        tau_body_cmd_Nm: NDArray[np.float64],
        h_w_Nms: NDArray[np.float64],
        *,
        include_friction: bool = True,
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """Evaluate wheel dynamics and achieved reaction torque on the spacecraft.

        Returns ``(tau_rw_body_Nm, h_w_dot_Nm, tau_motor_Nm)``.
        Because rotor bearing friction is internal to the spacecraft+wheel system,
        the net rotor acceleration ``h_w_dot`` produces exact reaction torque
        ``tau_rw_body = -A @ h_w_dot``, conserving total angular momentum.
        """
        hw = np.asarray(h_w_Nms, dtype=float).reshape(self.n_wheels)
        if not self.enabled:
            zeros_w = np.zeros(self.n_wheels, dtype=float)
            return np.zeros(3, dtype=float), zeros_w, zeros_w

        tau_motor = self.allocate_motor_torque(tau_body_cmd_Nm)
        tau_fric = self.friction_torque(hw) if include_friction else np.zeros(self.n_wheels)
        h_w_dot = tau_motor - tau_fric

        # Enforce hard momentum saturation limits
        at_pos_limit = (hw >= self.max_momentum_Nms) & (h_w_dot > 0.0)
        at_neg_limit = (hw <= -self.max_momentum_Nms) & (h_w_dot < 0.0)
        h_w_dot = np.where(at_pos_limit | at_neg_limit, 0.0, h_w_dot)

        tau_rw_body = -(self.axes @ h_w_dot)
        return tau_rw_body, h_w_dot, tau_motor


@dataclass
class MagnetorquerBank:
    """3-axis magnetic torquer assembly with dipole saturation and ``m x B`` torque."""

    max_dipole_Am2: float | tuple[float, float, float] | NDArray[np.float64] = (
        10.0,
        10.0,
        10.0,
    )
    enabled: bool = True

    def __post_init__(self) -> None:
        self.max_dipole_Am2 = np.broadcast_to(
            np.asarray(self.max_dipole_Am2, dtype=float), (3,)
        ).copy()
        if np.any(self.max_dipole_Am2 < 0.0):
            raise ValueError("max_dipole_Am2 must be non-negative")

    def command(
        self,
        dipole_cmd_Am2: NDArray[np.float64],
        b_body_T: NDArray[np.float64],
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Clip dipole command and return ``(tau_mtq_body_Nm, dipole_achieved_Am2)``."""
        if not self.enabled:
            return np.zeros(3, dtype=float), np.zeros(3, dtype=float)
        cmd = np.asarray(dipole_cmd_Am2, dtype=float).reshape(3)
        b_vec = np.asarray(b_body_T, dtype=float).reshape(3)
        m_achieved = np.clip(cmd, -self.max_dipole_Am2, self.max_dipole_Am2)
        tau_mtq = np.cross(m_achieved, b_vec)
        return tau_mtq, m_achieved


@dataclass
class RCSThrusterBank:
    """3-axis reaction control thruster bank with MIB, Isp, and propellant depletion."""

    max_torque_Nm: float | tuple[float, float, float] | NDArray[np.float64] = (
        0.5,
        0.5,
        0.5,
    )
    min_impulse_bit_Nms: float = 0.005
    isp_s: float = 220.0
    moment_arm_m: float = 0.5
    g0_m_s2: float = 9.80665
    enabled: bool = True

    def __post_init__(self) -> None:
        self.max_torque_Nm = np.broadcast_to(
            np.asarray(self.max_torque_Nm, dtype=float), (3,)
        ).copy()
        if np.any(self.max_torque_Nm < 0.0):
            raise ValueError("max_torque_Nm must be non-negative")
        if self.min_impulse_bit_Nms < 0.0 or self.isp_s <= 0.0 or self.moment_arm_m <= 0.0:
            raise ValueError("RCS MIB must be >= 0 and Isp, moment_arm must be > 0")

    def command(
        self,
        tau_cmd_Nm: NDArray[np.float64],
        dt_s: float,
        propellant_kg: float,
    ) -> tuple[NDArray[np.float64], float]:
        """Compute MIB-quantized RCS torque and mass flow rate ``(tau_rcs_Nm, mdot_kg_s)``."""
        if not self.enabled or propellant_kg <= 0.0 or dt_s <= 0.0:
            return np.zeros(3, dtype=float), 0.0

        cmd = np.asarray(tau_cmd_Nm, dtype=float).reshape(3)
        tau_out = np.zeros(3, dtype=float)
        mib = self.min_impulse_bit_Nms

        for i in range(3):
            req_impulse = abs(float(cmd[i])) * dt_s
            if req_impulse < 0.5 * mib:
                tau_out[i] = 0.0
            elif req_impulse < mib:
                mib_torque = min(mib / dt_s, float(self.max_torque_Nm[i]))
                tau_out[i] = math.copysign(mib_torque, float(cmd[i]))
            else:
                tau_out[i] = float(
                    np.clip(cmd[i], -self.max_torque_Nm[i], self.max_torque_Nm[i])
                )

        total_force_N = float(np.sum(np.abs(tau_out))) / self.moment_arm_m
        mdot_kg_s = total_force_N / (self.isp_s * self.g0_m_s2)
        dm_kg = mdot_kg_s * dt_s

        if dm_kg > propellant_kg and dm_kg > 0.0:
            scale = propellant_kg / dm_kg
            tau_out = tau_out * scale
            mdot_kg_s = propellant_kg / dt_s

        return tau_out, mdot_kg_s
