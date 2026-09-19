# 34 — External Input Integrity Analysis
**Document ID**: DES-V4-34
**Status**: v4.0 mitigation implemented
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

## Problem Statement

Phase 6 implementation documented:
> "Configuration digest does not include external CSV file contents."

The pipeline computes a SHA-256 digest of the canonical project JSON to detect when parameters change and results become stale. However, Custom CSV attitude profiles are referenced by FILE PATH only. The digest hashes the path string (e.g., `"csv_path": "/home/user/my_attitude.csv"`), NOT the file contents.

## Risk Analysis

### Scenario 1: File Content Change
- User creates project with custom CSV attitude profile
- Pipeline solves, producing MissionSolution with digest D1
- User edits the CSV file on disk (changes angles)
- User reopens project or triggers recalculation
- Pipeline computes digest D2 = D1 (path unchanged)
- Pipeline returns CACHED/CURRENT solution instead of recalculating
- **Result: Stale MissionSolution with incorrect attitude data**
- **Severity: P1 (High)** — silent correctness failure

### Scenario 2: File Path Change (Same Content)
- User moves CSV to new directory
- Pipeline detects digest change (path differs)
- Recalculation happens correctly
- **Result: Correct behavior** (overly conservative but safe)

### Scenario 3: File Deletion
- User deletes or renames the referenced CSV
- Pipeline attempts to read the file at load time
- `_read_custom()` in `engine/timeline.py` will raise FileNotFoundError
- **Result: Error correctly surfaced** (safe)

### Scenario 4: Reproducibility
- User shares project file with colleague
- Colleague doesn't have the CSV at the same path
- Project loads but custom maneuver fails to evaluate
- **Result: Non-portable projects with external dependencies**
- **Severity: P2 (Medium)** — poor user experience for collaboration

## Technical Details

Relevant code:
- `pipeline/mission_pipeline.py`: `_configuration_digest()` serializes Project to canonical JSON and computes SHA-256. The Project JSON contains `csv_path` as a string, not the file content.
- `engine/timeline.py`: `_read_custom(m: CustomManeuver)` opens `m.csv_path` with `csv.DictReader`, demands strictly increasing `time_s` starting at 0, and reads roll_deg/pitch_deg/yaw_deg columns.

## Proposed Options

### Option A: Hash File Content
- **How**: When computing configuration digest, read CSV file and include its SHA-256 in the project digest
- **Pros**: Accurate staleness detection; no false negatives
- **Cons**: I/O on every digest computation; large CSVs slow down digest; file may not exist at digest time
- **Complexity**: Low
- **Recommendation**: ⭐ RECOMMENDED for v4.1

### Option B: Hash File Metadata
- **How**: Include file modification time and size in digest
- **Pros**: Fast (stat() call only); detects most edits
- **Cons**: Unreliable (metadata can be wrong, copies may have same mtime); platform-dependent
- **Complexity**: Low
- **Recommendation**: Not recommended (unreliable)

### Option C: Embed CSV Content in Project
- **How**: When saving project, read CSV and embed all rows in project JSON under a `csv_embedded_data` field
- **Pros**: Full reproducibility; self-contained project; digest automatically covers content
- **Cons**: Large project files; data duplication; user may not expect embedded behavior
- **Complexity**: Medium
- **Recommendation**: Consider for v4.2 as opt-in feature

### Option D: Copy CSV into Project Directory
- **How**: When a custom CSV is first referenced, copy it into a `data/` subdirectory alongside the .attproj.json file
- **Pros**: Project portability; clear ownership; digest can hash relative path + copied content
- **Cons**: Disk duplication; user confusion about which file is authoritative; sync issues
- **Complexity**: Medium
- **Recommendation**: Acceptable but not optimal

### Option E: User Warning
- **How**: On project load, compare CSV file mtime/size with a stored baseline. If different, show warning badge.
- **Pros**: Simple; non-intrusive; minimal code change
- **Cons**: Doesn't fix the digest staleness; relies on user vigilance
- **Complexity**: Very Low
- **Recommendation**: Implement as IMMEDIATE mitigation alongside Option A

## Technical Recommendation

### Short-term (v4.0):
Implement **Option E** (user warning) with minimal code change:
1. When saving project, store `csv_mtime` and `csv_size` in project JSON
2. When loading project, check current file mtime/size against stored values
3. If mismatch, show amber warning: "External CSV file may have been modified since last save"
4. Mark solution state as STALE

### Medium-term (v4.1):
Implement **Option A** (hash file content):
1. In `_configuration_digest()`, when project contains custom CSV maneuvers:
   - Read each CSV file
   - Compute SHA-256 of file content
   - Include in digest computation
2. Handle FileNotFoundError gracefully (warn + exclude from digest)
3. Cache file hash to avoid re-reading on every edit

### Long-term (v4.2+):
Consider **Option C** (embed CSV) as opt-in:
1. Add project setting: `embed_external_data: true/false`
2. When true, CSV content is stored inside project JSON
3. Embedded data is authoritative; original file becomes reference-only

## Impact on Current Behavior

| Aspect | Current Behavior | With Option E | With Option A |
|:---|:---|:---|:---|
| Digest accuracy | Path only | Path only + warning | Path + content hash |
| False negatives | YES (silent) | YES (but warned) | NO |
| Performance | Fast | Fast | Slightly slower |
| Portability | Poor | Poor (but warned) | Poor |
| Code changes | None | ~20 lines | ~40 lines |

## Conclusion

The CSV digest limitation is a **known, documented risk** that can lead to silently stale results. The recommended approach is a layered mitigation:
1. **v4.0**: Warning badge (Option E) — immediate, low-cost
2. **v4.1**: Content hash (Option A) — correct, minimal complexity
3. **v4.2**: Embedded data (Option C) — full portability, opt-in

## Phase 8 implementation outcome (2026-09-19)

Option E is implemented in `exporters/project_serializer.py`. Saving captures
`csv_mtime_ns` and `csv_size_bytes` on each Custom maneuver. Loading compares the
stored baseline, reports changed or missing inputs through
`Project.external_input_warnings`, and the GUI remains stale/export-disabled until
the operator explicitly recalculates. Tests cover unchanged, modified and deleted
files.

The configuration digest still does not hash CSV bytes. This is intentionally not
advertised as full reproducibility; Option A remains v4.1 scope and Option C remains
v4.2+ scope.
