---
title: 08. Mass, Geometry & Inertia Estimation
category: Modeling
tags: [mass, inertia, geometry, parallel axis theorem, solar array, cuboid]
summary: Detailed analytical equations and user options for spacecraft mass modeling, analytical inertia synthesis (Mode A), and direct matrix input (Mode B).
---

# 08. Mass, Geometry & Inertia Estimation

Accurate evaluation of attitude control torques and reaction wheel momentum requires a rigorous spacecraft mass and inertia model. STK Attitude Designer provides two operational modes: **Mode A (Analytical Estimation)** and **Mode B (Manual Matrix Entry)**.

---

## 1. Mode A: Analytical Estimation

Mode A computes the 3x3 inertia tensor $\mathbf{I}_{\text{sc}}$ from fundamental geometric dimensions and mass distributions, accounting for both the central bus and deployable solar arrays.

```mermaid
graph TD
    subgraph Inputs ["Geometric & Mass Inputs"]
        M[Spacecraft Dry Mass m_sc]
        DIM[Bus Box: Lx, Ly, Lz]
        SA[Solar Arrays: L_sa, W_sa, t_sa, f_sa]
        YOKE[Yoke Offset: L_yoke = 0.06m]
    end

    subgraph Calculations ["Analytical Formulations"]
        MBUS["Bus Mass: m_bus = (1 - f_sa) * m_sc"]
        MSA["Solar Arrays: m_sa = f_sa * m_sc (Each wing: m_w = m_sa / 2)"]
        IBUS["Bus Inertia Tensor (Solid Cuboid)"]
        ISA["Array Inertia + Parallel Axis Theorem"]
    end

    Inputs --> Calculations
    Calculations --> ITOT["Total Spacecraft Inertia Tensor: I_total = I_bus + I_sa_wings"]
```

### 1.1 Central Bus Inertia (Cuboid)
The central bus is modeled as a uniform solid cuboid of mass $m_{\text{bus}} = (1 - f_{\text{sa}}) m_{\text{sc}}$ and dimensions $L_x, L_y, L_z$:
$$I_{xx, \text{bus}} = \frac{1}{12} m_{\text{bus}} \left( L_y^2 + L_z^2 \right)$$
$$I_{yy, \text{bus}} = \frac{1}{12} m_{\text{bus}} \left( L_x^2 + L_z^2 \right)$$
$$I_{zz, \text{bus}} = \frac{1}{12} m_{\text{bus}} \left( L_x^2 + L_y^2 \right)$$

### 1.2 Deployable Solar Array Wings (Parallel Axis Theorem)
Dual solar wings deploy symmetrically along the body $\pm Y$ axis. The total solar array mass is $m_{\text{sa}} = f_{\text{sa}} m_{\text{sc}}$, so each wing has mass $m_w = \frac{1}{2} m_{\text{sa}}$.

Each wing has dimensions:
* Length along deployment axis ($Y$): $L_{\text{sa}}$
* Width along $X$: $W_{\text{sa}}$
* Thickness along $Z$: $t_{\text{sa}}$
* Structural deployment yoke offset: $L_{\text{yoke}} = 0.06\text{ m}$

The centroid of each wing is displaced along the $Y$ axis from the spacecraft center of mass by:
$$d_y = \pm \left( \frac{L_y}{2} + L_{\text{yoke}} + \frac{L_{\text{sa}}}{2} \right)$$

Applying the Parallel Axis Theorem ($\mathbf{I} = \mathbf{I}_{\text{cm}} + m d^2$):
$$I_{xx, w} = \frac{1}{12} m_w \left( L_{\text{sa}}^2 + t_{\text{sa}}^2 \right) + m_w d_y^2$$
$$I_{yy, w} = \frac{1}{12} m_w \left( W_{\text{sa}}^2 + t_{\text{sa}}^2 \right)$$
$$I_{zz, w} = \frac{1}{12} m_w \left( W_{\text{sa}}^2 + L_{\text{sa}}^2 \right) + m_w d_y^2$$

Summing both wings:
$$\mathbf{I}_{\text{wings}} = 2 \cdot \operatorname{diag}\left( I_{xx, w}, I_{yy, w}, I_{zz, w} \right)$$
$$\mathbf{I}_{\text{total}} = \mathbf{I}_{\text{bus}} + \mathbf{I}_{\text{wings}}$$

---

## 2. Mode B: Direct Inertia Tensor Input

When high-fidelity CAD mass properties are available:
1. In the **Inertia Panel**, select **Mode B: Manual Inertia Matrix**.
2. Enter the six independent components of the symmetric tensor:
   $$\mathbf{I} = \begin{bmatrix} I_{xx} & -I_{xy} & -I_{xz} \\ -I_{xy} & I_{yy} & -I_{yz} \\ -I_{xz} & -I_{yz} & I_{zz} \end{bmatrix}$$
3. The solver automatically checks that $\mathbf{I}$ is **positive-definite** (all eigenvalues $\lambda_i > 0$) and satisfies the physical triangle inequalities:
   $$I_{xx} + I_{yy} > I_{zz}, \quad I_{xx} + I_{zz} > I_{yy}, \quad I_{yy} + I_{zz} > I_{xx}$$

---

## 3. "Copy Estimated to Manual" Workflow

To streamline iterative design:
1. Configure approximate bus and panel dimensions in **Mode A**.
2. Click **Copy Estimated to Manual**.
3. The calculated tensor is transferred to the **Mode B** input fields.
4. You can then switch to Mode B and introduce non-zero cross-products of inertia ($I_{xy}, I_{xz}, I_{yz}$) to evaluate control cross-coupling.

