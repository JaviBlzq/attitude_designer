---
title: 18. STK 13 Attitude (.a) File Export
category: Interoperability
tags: [stk, export, attitude file, ephemeris, quaternion, validation, ansys]
summary: File format specifications for Ansys STK 13 attitude ephemeris (.a), header structures, quaternion normalization checks, and STK COM loading.
---

# 18. STK 13 Attitude (.a) File Export

STK Attitude Designer exports attitude profiles directly to **Ansys Systems Tool Kit (STK 13)** attitude ephemeris files (`.a`). These files can be loaded into STK Satellite, Aircraft, Missile, or Target objects to drive 3D visualization, sensor pointing calculations, and inter-satellite communication link budgets.

---

## 1. STK Attitude File Specification

The `.a` file is an ASCII text format defined by Analytical Graphics, Inc. (AGI / Ansys):

```mermaid
graph TD
    subgraph Header ["1. File Header"]
        H1["stk.v.13.0"]
        H2["BEGIN Attitude"]
        H3["ScenarioEpoch, CoordinateAxes, Sequence, Format"]
    end

    subgraph Ephemeris ["2. Ephemeris Data Block"]
        D1["NumberOfAttitudePoints: N"]
        D2["AttitudeTimeAngles / AttitudeTimeQuaternions"]
        D3["Time(s)   q1   q2   q3   q4"]
    end

    subgraph Footer ["3. Footer"]
        F1["END Attitude"]
    end

    Header --> Ephemeris
    Ephemeris --> Footer
```

### Typical STK Attitude Ephemeris Structure
```text
stk.v.13.0
# Written by STK Attitude Designer
# Scenario Duration: 300.000 s | Samples: 3001 | dt: 0.100 s

BEGIN Attitude
ScenarioEpoch           1 Jan 2026 12:00:00.000000000
CentralBody             Earth
CoordinateAxes          Fixed
Sequence                321
Format                  Quaternions

NumberOfAttitudePoints  3001
AttitudeTimeQuaternions
0.000000000000e+00  0.000000000000e+00  0.000000000000e+00  0.000000000000e+00  1.000000000000e+00
1.000000000000e-01  1.234567890123e-04 -5.678901234567e-05  8.901234567890e-05  9.999999991234e-01
...
3.000000000000e+02  0.000000000000e+00  0.000000000000e+00  0.000000000000e+00  1.000000000000e+00
END Attitude
```

---

## 2. Quaternion Formatting & Normalization Verification

STK requires unit quaternions transforming coordinates from the reference frame to the spacecraft body frame:

* **Component Ordering**: $[q_1, q_2, q_3, q_4]$ where $q_1, q_2, q_3$ are vector components and $q_4$ is the scalar component:
  $$\mathbf{q} = q_1 \mathbf{i} + q_2 \mathbf{j} + q_3 \mathbf{k} + q_4$$
* **Strict Normalization Check**: The exporter preserves the computed attitude and calculates:
  $$\text{Error}_{\max} = \max_k \left| \|\mathbf{q}(t_k)\|_2 - 1.0 \right|$$
  If $\text{Error}_{\max} > 1.0 \times 10^{-8}$, export is rejected. The writer does not silently repair invalid source data.
* **Hemisphere Continuity (Unwrapping)**: To prevent sign-flip chatter ($\mathbf{q}$ vs. $-\mathbf{q}$), the exporter enforces sign continuity across adjacent samples:
  $$\text{if } \mathbf{q}(t_k) \cdot \mathbf{q}(t_{k-1}) < 0 \implies \mathbf{q}(t_k) \leftarrow -\mathbf{q}(t_k)$$

---

## 3. Programmed vs. Final Mission Attitude

The pre-export dialog has two explicit modes:

* **Programmed Attitude (legacy)** is the default and writes the raw timeline
  profile. It remains compatible with v1-v3 projects and with downstream STK
  pointing/FMC logic.
* **Final Attitude (FMC-corrected)** writes the composed v4 mission attitude from
  `MissionSolution.final_attitude`. It is available only for a current Mission
  Geometry solution using the VVLH reference frame.

> [!WARNING]
> Final attitude already contains the FMC pointing correction. Do not attach or
> enable another FMC law in STK, or the correction will be applied twice.

Both modes write scalar-last reference-to-body quaternions. The final mission
solution stores body-to-VVLH internally, so the export boundary performs the
required inverse exactly once. Final-attitude J2000/ICRF/Fixed composition is
deferred; select Programmed Attitude for those export frames.

---

## 4. Pre-Export Verification Dialog

Before writing to disk, the **PreExportDialog** displays a validation checklist:
1. **Sample Count**: Total discrete time samples.
2. **Time Step ($\Delta t$)**: Discrete integration interval (e.g., $0.1\text{ s}$).
3. **Time Range**: $[t_{\text{start}}, t_{\text{end}}]$.
4. **Max Quaternion Norm Error**: Verified $\le 10^{-12}$.
5. **Constraint Warnings**: Any non-fatal physical limit warnings.
6. **FMC Status**: Mission PASS/WARNING/FAIL status when a v4 result is available.
7. **Double-FMC Warning**: Displayed whenever Final Attitude is selected.

---

## 5. Live COM Integration with STK

If STK 13 is running on the local Windows workstation with the STK Python API enabled:
1. The **File -> Send to STK…** menu action becomes active.
2. The user enters the target STK satellite path (e.g., `*/Satellite/Satellite1`).
3. The application automatically generates a temporary `.a` file and executes the STK Connect command:
   ```text
   SetAttitude */Satellite/Satellite1 External "C:/path/to/attitude.a"
   ```
4. STK immediately loads and displays the attitude profile in its 3D Globe viewport.
