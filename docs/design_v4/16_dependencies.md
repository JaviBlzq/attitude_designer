# 16 — Dependency Evaluation & Environment Compatibility

## 1. Architectural Principle: Minimal Footprint & Offline Autonomy

`STK Attitude Designer v4.0` adheres to a strict architectural rule:
> **Maximum scientific capability with minimum dependency overhead, zero network dependency, and 100% offline reliability.**

Many scientific Python packages for astrodynamics and GIS (such as `astropy`, `skyfield`, `cartopy`, `geopandas`) introduce heavy binary dependencies, brittle C-library linkages (GDAL, GEOS, PROJ), large ephemeris file downloads, or network calls to remote tile servers. In air-gapped, defense, or high-security aerospace environments, such requirements are unacceptable failure modes.

---

## 2. Evaluation Matrix of Candidate Packages

| Candidate Library | Proposed Role | Weight / Install Size | C/Binary Dependencies | Python 3.9+ Compatibility | Offline Autonomous | Recommendation & Rationale |
|:---|:---|:---|:---|:---|:---|:---|
| **`sgp4`** (Brandon Rhodes) | TLE / SGP4 Orbit Propagation | ~250 KB | Pure C++ (pre-built wheels) | Yes (3.9 – 3.13) | Yes (zero data downloads) | **APPROVED**. The standard reference implementation of Vallado AIAA 2006-6753. Zero sub-dependencies. |
| **`pyproj`** | Geodetic coordinate transformations | ~40 MB | PROJ C library | Yes | Partial (requires datum grid files) | **REJECTED**. Bowring's method implemented in pure NumPy provides sub-micrometer accuracy with zero overhead. |
| **`shapely`** | Polygon clipping & Boolean ops | ~3 MB | GEOS C library | Yes | Yes | **DEFERRED / OPTIONAL**. NumPy vector clipping handles dateline splits and quad ribbons faster with zero extra dependencies. |
| **`astropy`** | Coordinate frames & celestial bodies | >120 MB | Complex C-extensions | Yes | No (frequent IERS data downloads) | **REJECTED**. Tremendous overhead for simple GMST sidereal rotation. |
| **`skyfield`** | High-precision ephemeris | ~15 MB | Pure Python (depends on `jplephem`, `sgp4`) | Yes | No (requires JPL BSP kernel downloads) | **REJECTED**. Unreliable in offline / air-gapped setups. |
| **`cartopy`** | 2D Cartographic Basemaps | >60 MB | GEOS, PROJ, Cython | Painful on Windows | No (downloads tiles dynamically) | **REJECTED**. Pre-packaged Natural Earth vector coastlines rendered in pure Matplotlib are 100% reliable offline. |

---

## 3. Approved Core Dependency Set for v4.0

The v4.0 upgrade adds **exactly one new external runtime package** to the repository: `sgp4`.

```toml
# pyproject.toml / requirements.txt
python = ">=3.9.4, <3.13"

# Existing Dependencies (Preserved)
numpy = ">=1.22.0, <2.0.0"
scipy = ">=1.9.0"
matplotlib = ">=3.6.0"
PySide6 = ">=6.5.0"
pyvista = ">=0.40.0"
pyvistaqt = ">=0.11.0"

# NEW Single Dependency for v4.0
sgp4 = ">=2.20, <3.0"

# Development & Test Dependencies
pytest = ">=7.0.0"
pytest-qt = ">=4.0.0"
```

---

## 4. Python 3.9.4 Compatibility Audit

The existing application runtime is configured with Python 3.9.4 (`.\.venv\Scripts\python.exe`).
All proposed v4 code must strictly maintain Python 3.9 compatibility:

1. **Typing Syntax**:
   - In Python 3.9, native union syntax `float | None` requires `from __future__ import annotations` or `Optional[float]`.
   - All v4 modules must include `from __future__ import annotations` at the top of every file to support modern type hints cleanly.
2. **Dataclasses**:
   - Standard `@dataclass` with `kw_only` is only available in Python 3.10+.
   - In v4, avoid `kw_only=True` on dataclasses; use standard default arguments.
3. **Pattern Matching (`match/case`)**:
   - `match/case` syntax was introduced in Python 3.10.
   - In v4, use standard `if/elif/else` or enumeration lookups to guarantee 100% execution on Python 3.9.4.

---

## 5. Offline Data Packaging

To enable instant offline 2D map rendering without network requests:
- Natural Earth 1:110m coastline and boundary vectors are serialized into a single compact binary file:
  `src/attitude_designer/gui/resources/basemap/coastlines_110m.npz` (~350 KB).
- The file is loaded at startup into memory in $< 10\text{ ms}$ and cached.
- Zero network requests, zero WMS queries, zero SSL certificate failures.

