# Native compute backend trade-off

## Decision

Phase P2 remains pure Python/NumPy. No C++, OpenMP, CUDA, GPU runtime, or heavyweight dependency is introduced.

The audited bottleneck was dispatch overhead from scalar Python loops around tiny NumPy operations, not an algorithm that inherently required native extension code. Recasting the same WGS84 and sensor equations as dense NumPy kernels reduces the 10,000-ray intersection benchmark from 576.4 ms to 3.793 ms and the 601-sample footprint series from 252.2 ms to 10.9 ms. The primary attitude-to-ground workflow is about 91.6 ms, already below the documented 200 ms ideal target.

## Why NumPy is preferred now

- It preserves the existing packaging and Python 3.9 support.
- It uses the project’s existing dependency and deployment model.
- Batch equations remain readable beside the scalar scientific reference.
- Equivalence can be tested directly without a language or ABI boundary.
- The additional peak memory is bounded and measured: about 0.31 MiB at 601 samples and 6.52 MiB at 10,000 samples.

## Revisit criteria

A native backend should only be reconsidered if validated product workloads exceed the 10,000-sample case, active-FMC correction becomes a demonstrated user-facing bottleneck, or a deployment target cannot provide performant NumPy. Any future backend must retain the NumPy path as a reference/fallback and pass the same WGS84, footprint-validity, FMC, final-attitude, and ADCS equivalence gates.
