---
title: 13. Maneuver Parameter Optimization
category: Design Studies
tags: [optimization, golden-section, search, slew time, scan rate, actuator constraints]
summary: Algorithms, objective functions, and constraints used in the automated maneuver parameter optimization engine.
---

# 13. Maneuver Parameter Optimization

Tuning maneuver durations, turnaround accelerations, or scan frequencies by hand can be tedious and prone to suboptimal performance. STK Attitude Designer provides an automated **1D Bounded Optimization Engine** to maximize mission performance while strictly respecting actuator physical limits.

---

## 1. Supported Optimization Objectives

Under the **Studies -> Optimization** tab, engineers can choose between three core objective functions:

```mermaid
graph TD
    OBJ["Select Objective"] --> O1["Minimize Slew Time"]
    OBJ --> O2["Maximize Scan Rate"]
    OBJ --> O3["Maximize Number of Cycles"]

    O1 --> OPT["Bounded Golden-Section Search"]
    O2 --> OPT
    O3 --> OPT

    OPT --> CONS{"Evaluate Feasibility: tau <= tau_max, H <= H_max"}
    CONS -->|Feasible| EV["Update Best Value"]
    CONS -->|Infeasible| PEN["Reject / Shrink Bracket"]
```

### 1. `MINIMIZE_SLEW_TIME`
* **Target Maneuver**: `SlewManeuver`.
* **Parameter Optimized**: Maneuver duration $T_{\text{slew}}$.
* **Goal**: Find the minimum duration $T^* > 0$ that reorients the satellite between two target attitudes without causing reaction wheel torque saturation ($\tau_{w,i} \le \tau_{\max}$) or exceeding the maximum body rate limit.

### 2. `MAXIMIZE_SCAN_RATE`
* **Target Maneuver**: `ScanManeuver`.
* **Parameter Optimized**: Scan angular velocity $\dot{\theta}_{\text{scan}}$ or period $T_{\text{period}}$.
* **Goal**: Maximize the ground imaging sweep speed to increase sensor ground coverage or swath area without exceeding peak reaction wheel torque or angular momentum storage.

### 3. `MAXIMIZE_NUMBER_CYCLES`
* **Target Maneuver**: `ScanManeuver`.
* **Parameter Optimized**: Number of scan cycles $N$ within an allocated payload observation window.

---

## 2. Optimization Algorithm: Bounded Golden-Section Search

The solver implements a robust **Golden-Section Search** across a bracketed parameter domain $[a_0, b_0]$:

1. Let $\phi = \frac{\sqrt{5} - 1}{2} \approx 0.6180339887$ be the golden ratio conjugate.
2. Initialize two interior probe points:
   $$x_1 = b_0 - \phi (b_0 - a_0), \quad x_2 = a_0 + \phi (b_0 - a_0)$$
3. At each probe point $x_k$:
   * A candidate `Project` clone is synthesized with the parameter set to $x_k$.
   * The complete timeline and ADCS pipeline are evaluated.
   * Feasibility is verified:
     $$\text{Feasible}(x_k) = \begin{cases} \text{True} & \text{if } \max_i |\tau_{w,i}| \le \tau_{\max} \text{ and } \max_i |h_{w,i}| \le H_{\max} \\ \text{False} & \text{otherwise} \end{cases}$$
4. If feasible, the cost function $f(x_k)$ is evaluated; if infeasible, an infinite penalty $f(x_k) = +\infty$ is assigned.
5. The bracket $[a_k, b_k]$ shrinks by factor $\phi$ on each iteration until the convergence tolerance $\epsilon_{\text{tol}} \le 10^{-3}$ or the iteration limit $K_{\max} = 30$ is reached.

---

## 3. Workflow & Committing Results

1. In the **Studies** panel, select the **Optimization** sub-tab.
2. Choose the desired **Objective** and select the target maneuver from the dropdown.
3. Click **Run Optimization**.
4. The calculation runs asynchronously in a background `QRunnable` worker thread, keeping the GUI fully responsive.
5. Upon completion, the panel displays:
   * **Initial Parameter Value** vs. **Optimized Parameter Value**.
   * Percentage improvement (e.g., *Slew duration reduced by 28.4%*).
   * Peak torque and momentum margins at the optimal operating point.
6. Click **Apply Optimization** to commit the optimized parameter directly into the active project document, triggering a fresh recalculation.

---

## 4. FMC maximum feasible slowdown (`s_max`)

The FMC panel provides a separate background feasibility study for the maximum
slowdown supported by the current reaction-wheel configuration. `s_max` is not
part of every mission solve and never replaces the requested slowdown silently.
Review the returned limiting constraint and margin, then click **Apply** explicitly
if the study value should become the project request.
