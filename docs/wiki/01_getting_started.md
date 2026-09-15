---
title: 01. Getting Started & Installation
category: User Guide
tags: [setup, installation, quickstart, virtualenv, execution]
summary: How to set up Python virtual environment, install dependencies, launch STK Attitude Designer, and run the first 5-minute mission workflow.
---

# 01. Getting Started & Installation

This guide walks you through setting up the runtime environment, launching the application, and creating your first verified spacecraft attitude profile in under five minutes.

---

## 1. System Requirements

* **Operating System**: Windows 10/11 x64 for the supported standalone release and locked work-PC environment.
* **Python Runtime**: CPython 3.9.4 or a later compatible version (64-bit required by the Windows lock).
* **Graphics**: Hardware OpenGL 3.3+ capable GPU (Intel Iris Xe, NVIDIA GeForce/RTX, AMD Radeon, or Apple Silicon).
* **Display**: Minimum $1280 \times 800$ resolution ($1920 \times 1080$ recommended).

---

## 2. Environment Setup

It is strongly recommended to install the project inside an isolated Python virtual environment:

```powershell
# 1. Clone or open the repository directory
cd C:\path\to\STK-Attitude-Designer

# 2. Create a virtual environment with Python 3.9.4
python -m venv .venv

# 3. Activate the virtual environment
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Windows Command Prompt:
# .\.venv\Scripts\activate.bat
# 4. Upgrade pip to the supported line
python -m pip install -U "pip<26"

# 5. Install the tested lock and then this source tree
python -m pip install -r requirements-py39.txt
python -m pip install -e . --no-deps
```

To verify that the installation succeeded and all core dependencies are satisfied, run the test suite:

```powershell
pytest -q
```
Validated release result: `186 passed, 2 skipped`. The skips are the optional local STK API
connector and the VTK renderer in headless Qt mode; native VTK startup is validated separately.

---

## 3. Launching the Application

You can launch the desktop application either via the installed console entrypoint or directly with Python:

```powershell
# Via entrypoint script:
stk-attitude-designer

# Or directly via Python module:
python -m stk_attitude_designer
```

Upon launching, the main window displays the default 120-second **Nominal Hold** scenario in the **Basic Analysis** workspace.

---

## 4. The 5-Minute Quickstart Tutorial

Follow these steps to create an Earth-observation scanning maneuver, inspect the generated kinematics, and verify compliance:

```mermaid
sequenceDiagram
    autonumber
    actor Engineer as Mission Engineer
    participant App as STK Attitude Designer
    participant Solver as Kinematics Engine
    participant Viewer as 3D Viewer / Plots

    Engineer->>App: Load Preset "Realistic Pendulum"
    App->>Solver: Compute SO(3) Attitude & Derivatives
    Solver-->>Viewer: Update Quaternions & Body Rates
    Engineer->>App: Scrub Time Slider (t = 60s)
    Viewer-->>Engineer: Render Spacecraft Boresight Sweep
    Engineer->>App: Click "STK .a Export"
    App-->>Engineer: Writes Validated .a Ephemeris
```

### Step 1: Load a Built-in Mission Preset
1. From the top toolbar, click **Load Preset ▾**.
2. Select **Realistic Pendulum (Roll ±30° S-Curve, Entire Sim)**.
3. The timeline automatically updates to an S-Curve roll sweep from $-30^\circ$ to $+30^\circ$.

### Step 2: Inspect Kinematic Plots
1. In the central plots panel, select the **Rates** tab.
2. Toggle between **Commanded YPR Rates** and **Physical Body Rates (p/q/r)** using the Rate combo box.
3. Observe how the smooth S-curve acceleration profile eliminates step discontinuities in angular acceleration and jerk.

### Step 3: Scrub and Play the 3D Spacecraft Viewer
1. In the bottom playback bar, click the **Play** button ($\blacktriangleright$) or press the **Spacebar**.
2. Observe the 3D spacecraft model rotating smoothly relative to the inertial reference frame.
3. Drag the time slider to $t = 60.0\text{ s}$ to inspect the maximum scan rate orientation.

### Step 4: Validate Constraints
1. Look at the status badge in the bottom-right control strip.
2. A green **✓ ALL CONSTRAINTS VALID** badge confirms that the body rates, accelerations, and wheel momentum limits are within acceptable thresholds.
3. If an input violates limits, the badge immediately switches to amber or red with a breakdown of the limiting factor.

### Step 5: Export to STK 13
1. Click **STK .a Export…** on the top toolbar.
2. A pre-export verification dialog displays the sample count, time step, quaternion norm accuracy, and duration.
3. Click **Proceed to Save** and choose a target file name (e.g., `realistic_pendulum.a`).
4. The generated file is ready for direct loading into any Ansys STK Satellite attitude tool.
