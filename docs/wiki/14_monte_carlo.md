---
title: 14. Monte Carlo Uncertainty Propagation
category: Design Studies
tags: [monte carlo, uncertainty, statistics, dispersion, confidence bounds, yield]
summary: Statistical methodology, perturbation distributions, and confidence bound calculations for Monte Carlo ADCS robustness analysis.
---

# 14. Monte Carlo Uncertainty Propagation

Deterministic simulations assume nominal mass, exact alignment, and ideal actuators. In flight, actual hardware values deviate due to manufacturing tolerances, fuel consumption, launch vehicle thermal cycles, and bearing friction wear. The **Monte Carlo Engine** evaluates the statistical robustness of the attitude design.

---

## 1. Perturbation Models & Statistical Distributions

The engine perturbs mission parameters across multiple random realizations ($N = 10$ to $N = 500$) using reproducible pseudorandom seeds:

```mermaid
graph TD
    SEED["Random Seed (Reproducible)"] --> MC["Monte Carlo Generator"]
    
    subgraph Perturbations ["Physical Parameter Perturbations"]
        P1["Spacecraft Dry Mass: +/- 5% to 15% (Gaussian)"]
        P2["Inertia Tensor Diagonals: +/- 10% (Gaussian)"]
        P3["Inertia Cross-Products: +/- 0.05 kg*m^2 (Uniform)"]
        P4["Reaction Wheel Alignment: +/- 0.2 deg (Rayleigh)"]
        P5["Wheel Friction & Motor Constant: +/- 10% (Gaussian)"]
        P6["Residual Magnetic Dipole: +/- 50% (Uniform)"]
    end

    MC --> Perturbations
    Perturbations --> RUN["Evaluate Realization k in [1, N]"]
    RUN --> STATS["Aggregate Distributions & Yield"]
```

### Supported Distribution Types
* **Gaussian (Normal)**:
  $$x_k = x_{\text{nom}} \cdot \left( 1 + \sigma \cdot \mathcal{N}(0, 1) \right)$$
  Where $\sigma$ is the fractional standard deviation (e.g., $3\sigma = 10\%$).
* **Uniform**:
  $$x_k \sim \mathcal{U}\left( x_{\text{nom}} (1 - \delta), x_{\text{nom}} (1 + \delta) \right)$$
* **Rayleigh / Directional**:
  Used for 3D alignment vector jitter around the nominal spin axis $\mathbf{a}_i$.

---

## 2. Statistical Aggregation & Percentiles

Across the $N$ independent runs, the solver tracks peak values and calculates percentile boundaries:

* **Mean ($\mu$) & Standard Deviation ($\sigma$)**:
  $$\mu = \frac{1}{N} \sum_{k=1}^N x_k, \quad \sigma = \sqrt{\frac{1}{N-1} \sum_{k=1}^N (x_k - \mu)^2}$$
* **Percentile Metrics ($p_{50}, p_{95}, p_{99}$)**:
  * **$p_{50}$ (Median)**: Expected operational value under typical perturbations.
  * **$p_{95}$ (Design Baseline)**: Value encompassing $95\%$ of flight conditions ($2\sigma$ equivalent).
  * **$p_{99}$ (Extreme Boundary)**: Worst-case flight condition ($3\sigma$ equivalent).
* **Mission Feasibility Yield**:
  $$\text{Yield} = \frac{N_{\text{pass}}}{N} \times 100\%$$
  Where $N_{\text{pass}}$ is the count of realizations that suffered zero actuator torque saturation or momentum violations.

---

## 3. Interpreting Results in the GUI

Upon completing a Monte Carlo study, the **Monte Carlo Panel** presents:

1. **Statistical Summary Table**:
   * Peak Body Rate ($p, q, r$).
   * Peak Required Body Torque ($\tau_x, \tau_y, \tau_z$).
   * Peak Reaction Wheel Torque ($\max_i |\tau_{w,i}|$).
   * Peak Stored Momentum ($\max_i |h_{w,i}|$).
   * Payload Usability Duty Cycle ($\%$).
2. **Yield Badge**:
   * **100% (Green)**: Design is fully robust to modeled tolerances.
   * **90% - 99% (Amber)**: Minor risk of saturation under worst-case 3-sigma dispersions.
   * **< 90% (Red)**: Infeasible; requires lowering slew rate or upsizing reaction wheels.

