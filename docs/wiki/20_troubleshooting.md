---
title: 20. Troubleshooting & Common Pitfalls
category: Reference
tags: [troubleshooting, bugs, errors, singular, saturation, underactuated, log]
summary: Practical guide to diagnosing and fixing common operational issues, solver errors, actuator saturation, and rank loss.
---

# 20. Troubleshooting & Common Pitfalls

This chapter outlines common modeling issues, solver errors, and physical violations encountered during attitude design, along with their diagnostic steps and recommended resolutions.

---

## 1. Diagnostic Checklist

```mermaid
graph TD
    PROB["Issue Detected"] --> Q1{"Is Status Badge Red or Amber?"}
    Q1 -->|Yes| D1["Click Status Badge to view exact Violation Timestamp & Reason"]
    Q1 -->|No| Q2{"Are Plots or 3D not updating?"}
    Q2 -->|Yes| D2["Check if calculation is running or Solution State is STALE"]
    Q2 -->|No| D3["Check Help -> Open Log File for internal warnings"]
```

---

## 2. Common Issues & Solutions

### Issue 1: "Kinematic Infeasibility: S-Curve duration too short"
* **Symptom**: Solver fails with error: `ValueError: Minimum half-leg duration (XX s) exceeds requested duration`.
* **Root Cause**: An S-Curve requires time to ramp acceleration up and down based on the jerk limit $j_{\max}$. A large angular scan excursion cannot physically complete within the requested time without exceeding acceleration or jerk bounds.
* **Solution**:
  1. Increase the maneuver duration or period.
  2. Alternatively, increase the allowed jerk limit ($j_{\max}$) or acceleration limit ($a_{\max}$) in the Maneuver Editor.

---

### Issue 2: "Underactuated Reaction Wheel Cluster (Rank < 3)"
* **Symptom**: Wheel panel shows: `⚠ 3-Axis Controllable: NO (Only 2 enabled wheels — minimum 3 required)`.
* **Root Cause**: Two or more reaction wheels have been disabled, or the wheel mounting spin vectors $\mathbf{a}_i$ are coplanar, causing the wheel allocation matrix $\mathbf{W}$ to lose rank ($\operatorname{rank}(\mathbf{W}) < 3$).
* **Solution**:
  1. Re-enable offline wheels in the Reaction Wheels table.
  2. If using custom geometry, ensure the wheel vectors span 3-dimensional space (i.e., non-zero determinant for any $3 \times 3$ submatrix).

---

### Issue 3: "Actuator Torque Saturation Violation"
* **Symptom**: Status badge displays constraint violations during aggressive slew turnarounds.
* **Root Cause**: Required body torque $\boldsymbol{\tau}_{\text{body}} \approx \mathbf{I} \ddot{\boldsymbol{\omega}}$ demands more torque than the wheel motors can supply ($\tau_{w,i} > \tau_{\max}$).
* **Solution**:
  1. Increase the maneuver duration to lower angular acceleration $\ddot{\theta}$.
  2. Switch from a high-acceleration profile (Linear or Bang-Bang) to an **S-Curve** or **Quintic** profile.
  3. Run **Studies -> Optimization** with objective `Minimize Slew Time` to find the exact boundary of feasible torque.
  4. Upsize reaction wheel motor hardware in the ADCS configuration.

---

### Issue 4: "Reaction Wheel Momentum Saturation"
* **Symptom**: Wheel speed climbs steadily until reaching $\Omega_{\max}$ or $H_{\max}$.
* **Root Cause**: Secular environmental disturbance torques (gravity gradient or aerodynamic drag) or asymmetric back-and-forth scanning deposit uncompensated angular momentum in the wheel cluster.
* **Solution**:
  1. Schedule a momentum dumping or desaturation phase using magnetorquers or thrusters.
  2. For periodic scanning, verify that scan turnaround sweeps are symmetric ($\theta_{\min} = -\theta_{\max}$).

---

### Issue 5: Inspecting Application Logs
* If unexpected behavior occurs, access the persistent log file:
  1. Go to the menu bar: **Help -> Open Log File**.
  2. The active log file (`logs/stk_attitude_designer.log`) opens in your default text editor.
  3. Search for `[ERROR]` or `[WARNING]` entries with timestamps corresponding to the event.

