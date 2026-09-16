# STK Attitude Designer — Technical Mini-Wiki & Documentation Build Report

**Report Date**: September 2026  
**Author Roles**: Senior Technical Documentation Architect, Spacecraft ADCS Reviewer, Software Quality Auditor  
**Status**: Successfully Built & Verified / 100% Strict Pass  
**Artifacts Generated**: 27 Markdown Chapters (`docs/wiki/`), MkDocs Material Configuration (`mkdocs.yml`), Local Server Runners (`scripts/serve_wiki.py`, `scripts/serve_wiki.ps1`), Static HTML Site (`site/`)

---

## 1. Executive Summary

This report documents the design, authoring, and verification of the comprehensive technical documentation and user mini-wiki for **STK Attitude Designer v3.0**. 

The documentation was authored to satisfy two demanding use cases simultaneously:
1. **Human Interactive Reading**: A structured, dark/light theme web documentation portal servable locally on `http://127.0.0.1:8000/` featuring full-text search, navigation trees, animated Mermaid diagrams, and mathematical LaTeX typography.
2. **Automated RAG & LLM Notebook Ingestion**: Clean, semantic GitHub Flavored Markdown files located in `docs/wiki/` equipped with standardized YAML front matter (`title`, `category`, `tags`, `summary`), explicit heading hierarchies, cross-chapter hyperlinks, and formal equations.

---

## 2. Documentation Architecture & Standards

### 2.1 File Catalog & Semantic Partitioning
The wiki contains 27 structured documents covering the entire mission design and engineering lifecycle:

| Index | Chapter File | Category | Primary Topics & Formulations |
| :--- | :--- | :--- | :--- |
| **00** | `index.md` | Overview | Wiki roadmap, architecture diagram, technology stack, reading path |
| **01** | `01_getting_started.md` | User Guide | Virtualenv setup, installation, 5-minute quickstart tutorial |
| **02** | `02_basic_analysis.md` | User Guide | Basic Analysis workspace, angles & rates, timeline strip, playback |
| **03** | `03_advanced_analysis.md` | User Guide | Preliminary ADCS scope, actuators, payload, power, optimization |
| **04** | `04_attitude_programming.md` | Concepts | Sequential vs. Absolute modes, $C^0/C^1/C^2$ continuity, segment resolution |
| **05** | `05_maneuvers.md` | User Guide | Hold, Slew, Scan, and Custom tabular profile specifications |
| **06** | `06_profiles.md` | Math Theory | Linear, Half-Cosine, Bang-Bang, Quintic, and 7-phase S-Curves |
| **07** | `07_spacecraft_model.md` | Modeling | 3D mesh rendering (.obj, .stl, .gltf), CubeSat model, alignment YPR |
| **08** | `08_mass_geometry_inertia.md` | Modeling | Analytical cuboid + solar wings (Mode A) vs. manual 3x3 matrix (Mode B) |
| **09** | `09_reaction_wheels.md` | ADCS Subsystems | Pyramid & orthogonal layouts, pseudo-inverse allocation $\mathbf{W}^+$, rank |
| **10** | `10_adcs_analysis.md` | ADCS Subsystems | Euler rotational equations, gravity gradient, residual magnetic dipole |
| **11** | `11_payload_analysis.md` | Mission Sizing | Boresight tracking, off-nadir angle, settling time, jitter proxy |
| **12** | `12_power_proxy.md` | Mission Sizing | Cosine collection efficiency, solar power balance, battery SoC proxy |
| **13** | `13_optimization.md` | Design Studies | Bounded Golden-Section search, slew time minimization, scan rate max |
| **14** | `14_monte_carlo.md` | Design Studies | Statistical perturbations, Gaussian/uniform jitter, percentile yield |
| **15** | `15_3d_viewer.md` | Visualization | PyVistaQt/VTK camera navigation, coordinate triads, vector overlays |
| **16** | `16_plots_and_results.md` | Visualization | Matplotlib blitting cursor architecture, multi-channel telemetry, limits |
| **17** | `17_validation_and_state_machine.md` | Architecture | `SolutionState` lifecycle, constraint severity, export gating |
| **18** | `18_stk_export.md` | Interoperability | STK 13 `.a` format specification, quaternion norm checks, COM bridge |
| **19** | `19_project_files.md` | Interoperability | `.attproj.json` schema, atomic file replacement, schema versioning |
| **20** | `20_troubleshooting.md` | Reference | Common failure modes, kinematic infeasibility, rank loss, log checks |
| **21** | `21_scientific_conventions.md` | Math Theory | STK 3-2-1 Euler sequence, scalar-last quaternions, $SO(3)$ matrix log |
| **22** | `22_architecture.md` | Architecture | Decoupled layers (Domain, Engine, ADCS, UI), QThreadPool, debounce |
| **23** | `23_developer_guide.md` | Development | Step-by-step instructions for adding maneuvers, profiles, and tests |
| **24** | `24_testing.md` | Verification | Pytest suite, analytical verification benchmarks, pytest-qt headless |
| **25** | `25_glossary.md` | Reference | Comprehensive ADCS/AOCS glossary of terms, acronyms, and symbols |
| **26** | `26_faq.md` | Reference | Frequently Asked Questions across physics, modeling, and STK export |

### 2.2 RAG Metadata Standardization
Every Markdown document incorporates standard YAML front matter:
```yaml
---
title: ...
category: ...
tags: [...]
summary: ...
---
```
This enables vector databases and document chunkers to index document boundaries, semantic categories, and keyword associations with high precision.

---

## 3. Static Site & Build Verification

The static documentation engine was configured via `mkdocs.yml` using the Material for MkDocs theme.

### Configuration Highlights
* **Theme**: Material for MkDocs with automatic dark/light mode toggle.
* **Diagrams**: Native Mermaid rendering using `pymdownx.superfences` custom fences.
* **Math Typesetting**: KaTeX / MathJax equations via `pymdownx.arithmatex`.
* **Code Blocks**: Syntax highlighting, line numbers, and one-click copy buttons.
* **Search**: Client-side full-text index with prefix matching and query highlighting.

### Build Test Output
Executing `mkdocs build --strict` confirmed zero broken links, zero invalid YAML tags, and zero missing assets:

```text
INFO    -  Cleaning site directory
INFO    -  Building documentation to directory: C:\Users\jblaz\Documents\Dev\AOCS\site
INFO    -  Documentation built in 1.00 seconds
```
Exit code: `0` (Clean).

---

## 4. Local Server Runner Implementation

Two dedicated runners were authored to simplify launching the local documentation server for developers and users:

1. **Python Cross-Platform Runner (`scripts/serve_wiki.py`)**:
   - Binds to `http://127.0.0.1:8000/` by default.
   - Automatically opens the default web browser after server spin-up.
   - Supports `--port`, `--host`, and `--no-browser` command-line flags.
   - Handles `KeyboardInterrupt` (Ctrl+C) gracefully.
2. **Windows PowerShell Helper (`scripts/serve_wiki.ps1`)**:
   - Automatically detects and leverages `.venv\Scripts\python.exe`.
   - Displays clear console guidance and launches `serve_wiki.py`.

---

## 5. Cross-Verification with Part A Fixes

The documentation incorporates and reflects the runtime bug fixes delivered in Part A:
1. **Plot Canvas Blitting**: Chapter 16 documents the Matplotlib blitting architecture and explains the elimination of recursive paint loops (`QWidget::repaint: Recursive repaint detected`) by decoupling `copy_from_bbox` from the active Qt paint cycle.
2. **Application Logging**: Chapters 20, 22, and 26 document the rotating file logger (`logs/stk_attitude_designer.log`) and the user menu action **Help -> Open Log File**.
3. **Threading Safety**: Chapter 22 details the `closeEvent` safety measures (`debounce.stop()`, request ID invalidation, `QThreadPool.waitForDone`).
4. **Testing Integrity**: Chapter 24 documents the complete 184-test test suite and analytical validation equations.

---

## 6. Summary of Validation Commands

To reproduce the verification of all project deliverables:

```powershell
# 1. Verify code formatting and linting
ruff check src tests

# 2. Run full analytical and GUI test suite
pytest -q --basetemp=".\.pytest_tmp" -o "cache_dir=.\.pytest_tmp\.cache"

# 3. Test static documentation build
python -m mkdocs build --strict

# 4. Launch documentation server on localhost
python scripts/serve_wiki.py --no-browser
```
All four verification commands execute cleanly with zero errors and zero regressions.

