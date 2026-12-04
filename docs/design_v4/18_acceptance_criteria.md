# 18 — Acceptance Criteria & Validation Scenarios

## 1. Overview & Verification Protocol

To formally validate `STK Attitude Designer v4.0`, this document specifies the **Definitive Acceptance Criteria**. Every release candidate must pass all 5 test scenarios quantitatively against the stated numerical thresholds before the version is certified.

---

## 2. Definitive Acceptance Test Scenarios

### Scenario 1: Nominal Mission Baseline (SSO Nadir Hold)
- **Orbit**: Sun-synchronous circular orbit at $h = 561.0\text{ km}$, inclination $i = 97.60^\circ$, RAAN $\Omega = 120.0^\circ$.
- **Sensor**: Rectangular pushbroom, $\text{FOV}_x = 1.50^\circ$, $\text{FOV}_y = 0.50^\circ$, mounting offset zero.
- **Attitude**: Nominal Nadir Hold ($\phi = 0^\circ, \theta = 0^\circ, \psi = 0^\circ$).
- **FMC**: `Off` ($s = 0.0$).
- **Duration**: $60.0\text{ s}$ with $\Delta t = 0.1\text{ s}$ ($601$ steps).

#### Quantitative Acceptance Metrics:
| Metric | Expected Value | Acceptance Tolerance | Status |
|:---|:---|:---|:---|
| **Swath Width** | $14.69\text{ km}$ | $\pm 0.10\text{ km}$ | REQUIRED |
| **Footprint Length** | $4.90\text{ km}$ | $\pm 0.05\text{ km}$ | REQUIRED |
| **Sub-Satellite Speed** | $7.02\text{ km/s}$ | $\pm 0.05\text{ km/s}$ | REQUIRED |
| **Footprint Ground Speed** | $7.02\text{ km/s}$ | $\pm 0.05\text{ km/s}$ | REQUIRED |
| **Boresight Off-Nadir Angle** | $0.000^\circ$ | $< 10^{-4\circ}$ | REQUIRED |
| **Spacecraft Control Torque** | $0.000\text{ N}\cdot\text{m}$ | $< 10^{-6}\text{ N}\cdot\text{m}$ | REQUIRED |
| **ADCS Feasibility Status** | `FEASIBLE` | Margin $> 95\%$ | REQUIRED |

---

### Scenario 2: Roll Pendulum Scan + FMC Slowdown 70% (Flagship Test)
- **Orbit**: SSO $561\text{ km}$ circular ($i = 97.60^\circ$).
- **Sensor**: Rectangular pushbroom ($\text{FOV}_x = 1.50^\circ, \text{FOV}_y = 0.50^\circ$).
- **Programmed Attitude**: Roll sinusoidal scan $\pm 6.0^\circ$ at $0.10\text{ Hz}$ ($T_{\text{period}} = 10.0\text{ s}$).
- **FMC Configuration**:
  - Mode: `Slowdown Factor`
  - Parameter: $s = 0.70$ ($70\%$ ground speed reduction)
  - Window: $t_{\text{start}} = 15.0\text{ s}$, $t_{\text{end}} = 45.0\text{ s}$ (hold steady: $18.0\text{ s}$ to $42.0\text{ s}$)
  - Transition Ramp: $t_{\text{ramp}} = 3.0\text{ s}$ (quintic S-curve)
- **Spacecraft Inertia**: $\mathbf{I}_{\text{sat}} = \operatorname{diag}(4.0, 5.0, 3.0)\text{ kg}\cdot\text{m}^2$.
- **Reaction Wheels**: 4-wheel symmetric pyramid ($\beta = 54.74^\circ$), $\tau_{\max} = 0.050\text{ N}\cdot\text{m}$, $h_{\max} = 1.00\text{ N}\cdot\text{m}\cdot\text{s}$.

#### Original quantitative acceptance metrics

The original table is retained for traceability. Its final four actuator rows
explicitly intended interpretation **A**: the 0.050 N·m wheels were expected to
execute the maneuver successfully. Phase 5/6 validation proved that expectation
physically inconsistent; those four rows are superseded by the formal disposition
below, not silently reinterpreted or achieved by changing the model.

| Metric | Theoretical Target | Acceptance Criteria | Status |
|:---|:---|:---|:---|
| **Ground Speed during FMC** | $v = (1 - 0.70) \times 7020 = 2106\text{ m/s}$ | $2080\text{ m/s} \le v \le 2130\text{ m/s}$ | REQUIRED |
| **Roll Scan Preservation** | Peak roll amplitude $\phi_{\max} = 6.00^\circ$ | $5.95^\circ \le \phi_{\max} \le 6.05^\circ$ | REQUIRED |
| **FMC Pitch Rate** | $q_{\text{fmc}} \approx -0.542^\circ/\text{s}$ (at nadir) | $-0.560^\circ/\text{s} \le q \le -0.525^\circ/\text{s}$ | REQUIRED |
| **Ramp Acceleration** | Peak $\dot{q} \approx 0.34^\circ/\text{s}^2 \approx 0.0059\text{ rad/s}^2$ | $\dot{q}_{\max} \le 0.0075\text{ rad/s}^2$ | REQUIRED |
| **Peak Wheel Torque** | $T_{\max} \approx 29.5\text{ mN}\cdot\text{m}$ | $25\text{ mN}\cdot\text{m} \le T_{\max} \le 35\text{ mN}\cdot\text{m}$ | SUPERSEDED |
| **Torque Margin** | $M_\tau = \frac{50 - 29.5}{50} \times 100 \approx 41\%$ | $M_\tau \ge 25.0\%$ | SUPERSEDED |
| **Wheel Saturation Check** | No wheel exceeds $1.0\text{ N}\cdot\text{m}\cdot\text{s}$ or $6000\text{ RPM}$ | Zero saturation flags | SUPERSEDED |
| **Overall ADCS Status** | `FEASIBLE` | Margin $\ge 20.0\%$ | SUPERSEDED |

#### Formal Scenario 2 disposition

Acceptance now distinguishes software verification from physical mission
feasibility. No inertia, scan, FMC, torque equation or actuator limit is changed.

| Case | Wheel torque limit | Verification result | Mission feasibility | Expected evidence |
|:---|:---:|:---:|:---:|:---|
| **2A — original undersized wheels** | 0.050 N·m | **PASS** | **FAIL** | Geometry PASS; final attitude and ADCS produced; RW-2 torque limits; peak wheel torque ≈0.083901 N·m; usage ≈167.803%; combined FMC/ADCS FAIL; deterministic completed solve. |
| **2B — actuator trade control** | 0.300 N·m | **PASS** | **PASS** | Same orbit, attitude, FMC and geometry; Geometry/ADCS/FMC PASS; torque usage ≈27.967%. |

Scenario 2A passes software acceptance only when the application reports the
physical infeasibility correctly. Reporting FEASIBLE for the original actuator set
would be a software failure. Scenario 2B demonstrates that changing only actuator
capability changes feasibility while leaving mission geometry unchanged.

---

### Scenario 3: FMC Ground Lock ($s = 1.0$)
- **Orbit**: SSO $561\text{ km}$ circular ($i = 97.60^\circ$).
- **Sensor**: Square framing camera ($5.0^\circ \times 5.0^\circ$).
- **FMC Configuration**: Mode `Ground Lock` ($s = 1.0$), $t_{\text{start}} = 10.0\text{ s}, t_{\text{end}} = 30.0\text{ s}, t_{\text{ramp}} = 2.5\text{ s}$.

#### Quantitative Acceptance Metrics:
| Metric | Theoretical Target | Acceptance Criteria | Status |
|:---|:---|:---|:---|
| **Ground Intercept Stationarity** | Geographic position $\mathbf{p}_{\text{ground}}(t) = \mathbf{p}_0$ | Total drift $< 0.10\text{ m}$ over $15\text{ s}$ dwell | REQUIRED |
| **Footprint Ground Velocity** | $v_{\text{ground}} \equiv 0.000\text{ m/s}$ | $|v_{\text{ground}}| < 0.010\text{ m/s}$ | REQUIRED |
| **Nadir Pitch Rate** | $q_{\text{nadir}} \approx -0.774^\circ/\text{s}$ | $-0.790^\circ/\text{s} \le q \le -0.755^\circ/\text{s}$ | REQUIRED |

---

### Scenario 4: STK 13 File Syntax & Export Integrity
- Export Scenario 2 profile to STK 13 attitude file (`scenario_2.a`).
- **Validation Rules**:
  1. Header matches official STK syntax: `stk.v.13.0`, `AttitudeTimeRate`, `ScenarioEpoch`.
  2. Timestamps are strictly monotonic increasing with uniform step $\Delta t = 0.1\text{ s}$.
  3. Quaternions maintain unit norm: $|\|\mathbf{q}\| - 1.0| < 1.0\times 10^{-6}$ for all records.
  4. File loads successfully in STK 13 without syntax errors.

---

### Scenario 5: Regression & Backward Compatibility
- **Existing Tests**: Execute `pytest tests/ -v`. All 184 existing tests must PASS with zero regressions.
- **Legacy Projects**: Open sample v1.0, v2.0, and v3.0 `.attproj.json` files. Verify successful migration to v4.0.0 schema with zero missing fields and zero corruption of original timeline segments.
