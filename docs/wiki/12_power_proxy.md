---
title: 12. Solar Power Proxy & Energy Storage
category: Mission Sizing
tags: [power, solar panels, battery, state of charge, soc, energy, cosine efficiency]
summary: Formulations for solar panel cosine collection efficiency, solar power generation estimation, and battery State-of-Charge (SoC) proxy tracking.
---

# 12. Solar Power Proxy & Energy Storage

Attitude maneuvers often require pointing instruments away from the Sun, causing solar array collection efficiency to drop. STK Attitude Designer includes a **Power Proxy** module that couples attitude kinematics with solar power generation and battery energy storage.

---

## 1. Solar Array Orientation & Illumination Geometry

Let $\mathbf{n}_{\text{sa}} \in \mathbb{R}^3$ be the outward unit normal vector of the primary photovoltaic solar array in spacecraft body coordinates (e.g., $[0, 1, 0]^T$ for wing panels or $[0, 0, -1]^T$ for top-deck cells).

```mermaid
graph LR
    SUN["Inertial Sun Vector: s_sun"] --> TRANS["Transform to Body: s_body = R(t) * s_sun"]
    SA["Solar Array Normal: n_sa"] --> DOT["Cosine Efficiency: eta_cos = max(0, n_sa . s_body)"]
    DOT --> GEN["Generated Power: P_gen = P_max * eta_cos"]
    GEN --> NET["Net Power: P_net = P_gen - P_base - P_wheels"]
    NET --> SOC["Integrate Battery Energy & State-of-Charge (SoC)"]
```

Let $\mathbf{s}_{\text{ref}}$ be the unit vector pointing from the spacecraft toward the Sun in the reference frame. At time $t$, the Sun vector projected into spacecraft body axes is:
$$\mathbf{s}_{\text{body}}(t) = \mathbf{R}_{\text{b2r}}^T(t) \cdot \mathbf{s}_{\text{ref}}$$

### Cosine Collection Efficiency
Planar solar cells generate electrical power proportional to the cosine of the solar incidence angle $\theta_{\text{inc}}$:
$$\cos\theta_{\text{inc}}(t) = \mathbf{n}_{\text{sa}} \cdot \mathbf{s}_{\text{body}}(t)$$
$$\eta_{\cos}(t) = \max\left( 0.0, \cos\theta_{\text{inc}}(t) \right)$$
*(If the Sun is behind the panel, $\mathbf{n}_{\text{sa}} \cdot \mathbf{s} < 0$, yielding $\eta_{\cos} = 0$).*

---

## 2. Power Balance & Actuator Dissipation

The total electrical power balance is modeled as:
$$P_{\text{net}}(t) = P_{\text{gen}}(t) - P_{\text{load}}(t)$$

Where:
* **Solar Generation**:
  $$P_{\text{gen}}(t) = P_{\text{peak}} \cdot \eta_{\cos}(t)$$
  Where $P_{\text{peak}} = G_{\text{solar}} \cdot A_{\text{sa}} \cdot \eta_{\text{cell}} \cdot \eta_{\text{mppt}}$ is the peak normal generation capacity in Watts.
* **Platform Base Load ($P_{\text{base}}$)**: Constant avionics, thermal heaters, and payload housekeeping consumption in Watts.
* **Reaction Wheel Motor Power ($P_{\text{wheels}}$)**: The electrical power drawn by the reaction wheels during torque slews:
  $$P_{\text{wheels}}(t) = \sum_{i=1}^N \left( |\tau_{w,i}(t) \cdot \Omega_{w,i}(t)| + I_{\text{quiescent}}^2 R_{\text{motor}} \right)$$

---

## 3. Battery State-of-Charge (SoC) Integration

The energy stored in the onboard battery $E_{\text{batt}}(t)$ [Watt-hours] evolves according to:
$$E_{\text{batt}}(t) = E_{\text{batt}}(0) + \frac{1}{3600} \int_0^t \left( \eta_{\text{chg}} \cdot P_{\text{net}}^+(\tau) - \frac{P_{\text{net}}^-(\tau)}{\eta_{\text{dis}}} \right) d\tau$$

Where:
* $P_{\text{net}}^+ = \max(0, P_{\text{net}})$ represents net charging power.
* $P_{\text{net}}^- = \max(0, -P_{\text{net}})$ represents net battery discharge power.
* $\eta_{\text{chg}}, \eta_{\text{dis}} \approx 0.95$ are charge/discharge coulombic efficiencies.

The **Battery State-of-Charge (SoC)** is expressed as a normalized percentage:
$$\text{SoC}(t) = \frac{E_{\text{batt}}(t)}{C_{\text{batt}}} \times 100\%$$
Where $C_{\text{batt}}$ is the total usable battery capacity in Watt-hours.

### Depth-of-Discharge (DoD) Constraints
If the attitude profile keeps the spacecraft oriented away from the Sun for too long, $\text{SoC}(t)$ may violate the mission maximum depth-of-discharge threshold (e.g., $\text{SoC} < 70\%$). When this occurs, the engine flags a **BATTERY_SOC_LOW** violation, indicating that a sun-pointing recharge hold must be scheduled.

