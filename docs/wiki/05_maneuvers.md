---
title: 05. Maneuvers Guide
category: User Guide
tags: [maneuvers, hold, slew, scan, custom, profiles]
summary: Detailed specification of all spacecraft maneuver types available in STK Attitude Designer, including Hold, Slew, Scan, and Custom tabular motions.
---

# 05. Maneuvers Guide

STK Attitude Designer categorizes all spacecraft attitude motions into four core maneuver archetypes: **Hold**, **Slew**, **Scan**, and **Custom**.

```mermaid
classDiagram
    class Maneuver {
        +str name
        +float start_time_s
        +float duration_s
    }
    class HoldManeuver {
        +float roll_deg
        +float pitch_deg
        +float yaw_deg
        +HoldAttitudeSource source
    }
    class SlewManeuver {
        +Axis axis
        +float start_angle_deg
        +float target_angle_deg
        +ProfileKind profile
        +TimingMode timing_mode
    }
    class ScanManeuver {
        +Axis axis
        +float min_angle_deg
        +float max_angle_deg
        +float period_s
        +RepeatMode repeat_mode
        +ProfileKind profile
    }
    class CustomManeuver {
        +list[float] times_s
        +list[float] roll_deg
        +list[float] pitch_deg
        +list[float] yaw_deg
    }

    Maneuver <|-- HoldManeuver
    Maneuver <|-- SlewManeuver
    Maneuver <|-- ScanManeuver
    Maneuver <|-- CustomManeuver
```

---

## 1. Hold Maneuvers (`HoldManeuver`)

A **Hold** maneuver maintains a constant, stationary attitude relative to the reference frame throughout its duration:

### Configuration Options
* **Name**: Descriptive label (e.g., `Nadir Stare`, `Inertial Sun Hold`).
* **Duration ($T$)**: Duration in seconds ($T > 0$).
* **Target Angles**: Explicit constant values for Roll ($\phi$), Pitch ($\theta$), and Yaw ($\psi$) in degrees.
* **Attitude Source (`HoldAttitudeSource`)**:
  * `MANUAL`: Uses explicitly entered angle fields.
  * `PREVIOUS_FINAL`: Automatically adopts the terminal attitude of the preceding maneuver (ideal for settling after a slew).
  * `SUN_POINTING`: Aligns the designated solar array vector with the sun line.
  * `NADIR_POINTING`: Aligns the payload boresight with local nadir.

---

## 2. Slew Maneuvers (`SlewManeuver`)

A **Slew** maneuver reorients the spacecraft from an initial orientation to a target orientation about a designated rotational axis:

### Configuration Options
* **Rotation Axis**: Choose `ROLL` (X), `PITCH` (Y), or `YAW` (Z). Multi-axis slews can be constructed sequentially or synthesized through combined profiles.
* **Initial & Target Angles**:
  * `Start Angle ($\theta_0$)`: Starting angle in degrees. In sequential mode, this defaults to the prior segment's final orientation.
  * `Target Angle ($\theta_1$)`: Desired final orientation in degrees. Total angular displacement is $\Delta \theta = \theta_1 - \theta_0$.
* **Kinematic Profile (`ProfileKind`)**:
  * `LINEAR`: Constant velocity profile with instantaneous velocity steps at start and finish.
  * `HALF_COSINE`: Smooth harmonic profile with zero velocity at endpoints ($C^1$ continuous).
  * `BANG_BANG`: Maximum constant acceleration followed immediately by maximum constant deceleration.
  * `BANG_COAST_BANG`: Constant acceleration, constant-rate coast phase, and constant deceleration.
  * `QUINTIC`: 5th-degree polynomial guaranteeing zero velocity and zero acceleration at both boundaries ($C^2$ continuous).
  * `S_CURVE`: Jerk-limited profile (7 distinct kinematic phases) eliminating torque shocks.
* **Timing Mode (`TimingMode`)**:
  * `DURATION`: You specify total slew time; the solver computes the required acceleration and jerk.
  * `RATE_LIMITED`: You specify maximum allowable angular rate ($\dot{\theta}_{\max}$); the solver computes the duration.
  * `ACCEL_LIMITED`: You specify maximum angular acceleration ($\ddot{\theta}_{\max}$); the solver computes the duration.

---

## 3. Scan Maneuvers (`ScanManeuver`)

A **Scan** maneuver executes continuous, periodic sweeping motions across a defined angular sector, typical of imaging payloads, radar mappers, and spectrometers:

### Configuration Options
* **Scan Axis**: Choose `ROLL`, `PITCH`, or `YAW`.
* **Angular Extents**:
  * `Minimum Angle ($\theta_{\min}$)`: Negative excursion boundary in degrees.
  * `Maximum Angle ($\theta_{\max}$)`: Positive excursion boundary in degrees.
  * *Peak-to-peak excursion*: $A = \theta_{\max} - \theta_{\min}$.
* **Temporal Definition (`DefineBy`)**:
  * `PERIOD`: Specify the duration of a single full back-and-forth oscillation ($T_{\text{period}}$).
  * `RATE`: Specify the desired constant scanning velocity during the imaging sweep ($\dot{\theta}_{\text{scan}}$). The solver computes the turnaround time and period.
* **Repetition Mode (`RepeatMode`)**:
  * `CYCLES`: Specify the integer or fractional number of complete cycles ($N$). Total duration is $T = N \cdot T_{\text{period}}$.
  * `DURATION`: Specify the total duration; the solver fits complete or truncated cycles into the window.
* **Scan Profiles**:
  * `TRIANGULAR`: Constant-rate sweep with instantaneous velocity reversal (idealized).
  * `SINUSOIDAL`: Pure harmonic motion $\theta(t) = \theta_0 + \frac{A}{2} \sin(\omega t)$.
  * `S_CURVE`: Constant-rate imaging sweep in the central region combined with smooth, jerk-limited turnaround phases at both ends.

---

## 4. Custom Maneuvers (`CustomManeuver`)

For arbitrary trajectories generated by external trajectory optimizers, mission simulators, or flight telemetry, the **Custom Maneuver** imports tabular data:

* **Time Array ($t_k$)**: Strictly monotonically increasing timestamps in seconds.
* **Angle Arrays ($\phi_k, \theta_k, \psi_k$)**: Corresponding Euler angles in degrees.
* **Interpolation**: The engine applies cubic spline interpolation ($C^2$) or Akima piecewise cubic interpolation to guarantee continuous derivatives across custom points.
* **CSV Import**: Easily imported from standard two-column or four-column CSV files.

