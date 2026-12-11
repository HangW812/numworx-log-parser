# Numworx Interaction Data Toolkit

A modular Python toolkit for processing touchscreen interaction logs exported from Numworx digital learning environments. It supports single-point and dual-point tracking in one-dimensional and two-dimensional task spaces, providing standardized trajectories and movement features for task-specific research.

## Processing modes

| Mode | Position | Typical application |
| --- | --- | --- |
| `single_1d` | X or Y of one point over time | Number line, slider, height control |
| `single_2d` | XY of one point over time | Planar dragging, area tasks |
| `dual_1d` | X or Y of two points over time | Dual number lines, coordination |
| `dual_2d` | XY of two points over time | Two-point planar interactions |

A point is a user-defined stream, not necessarily an anatomical hand. All four modes share a processing pipeline. The toolkit does not implement task-specific exploration–fluency detection, target deviations, or learning-outcome statistics. For a related research workflow, see [Bimanual Coordination Analysis](https://github.com/HangW812/bimanual-coordination-analysis).

## Installation

Python 3.10 or later. From the repository root:

```bash
python -m pip install .
```

For development and tests:

```bash
python -m pip install -e ".[test]"
python -m pytest
```

## Quick start

### Single-point 2D

```python
from numworx_parser import process_workbook

result = process_workbook(
    "participant.xlsx", "outputs/participant",
    mode="single_2d",
    coordinate_source="event",
    point_ids=["Touch1"],
    canvas_height=600,  # example only; omit to retain the original orientation
    generate_plots=True,
    export_excel=True,
)
print(result.quality)
```

### Two-point 1D (object positions)

```python
result = process_workbook(
    "participant.xlsx", "outputs/dual",
    mode="dual_1d", axis="y",
    coordinate_source="object",
    split_by="object", point_ids=["Lpoint", "Rpoint"],
    sheets=["1.1", "1.2", "1.3", "1.4", "1.5"],
    synchronize=True, tolerance_ms=20,
    export_excel=True,
)
```

The sheet selection above is a task-design example. A workbook can include tasks of different types. Select the appropriate sheets or supply per-sheet trajectory options via `sheet_options`, for example `{"1.1": {"point_ids": ["head"]}, "1.4": {"point_ids": ["p2"]}}`. Use separate calls for workflows with different export or synchronization requirements. An empty or unrecognized sheet will be reported.

The `scripts/` directory provides four command-line entry points, one for each processing mode. Each accepts a user-provided local input workbook and an output directory. Set the object names, axis, coordinate system and other parameters to match your task. From the repository root, for example:

```bash
python scripts/single_point_2d.py input.xlsx outputs/ --points Touch1
```

## Input and workflow

The input is a Numworx-exported `.xlsx` workbook. The reader searches the first 50 rows of each sheet for the fields `arg`, `name`, `dragging`, `timestamp`, unless a zero-based header index is provided. Columns are identified by their names rather than their position. Extra columns are retained; recognized time and coordinate fields are converted to numeric values. `timestamp_unit="ms"` is the default; use `"s"` for second-based inputs.

```mermaid
flowchart TD
    A[Exported Excel workbooks] --> B[Read and standardize events]
    B --> C[Task time and object drag episodes]
    C --> D[Select point streams and coordinate fields]
    D --> E[Single or dual point; 1D or 2D]
    E --> F[Movement features within segments]
    F --> G[Trajectory tables and optional plots]
    F --> H[Optional dual-point timestamp matching]
    C --> I[Quality report]
```

### Coordinate sources and identity

The three coordinate pairs are kept separate. The source labels below are practical interpretations of the exported field names and observed task behavior, not an official Numworx specification.

| `coordinate_source` | Columns | Intended use |
| --- | --- | --- |
| `event` | `evx`, `evy` | Touch/event position |
| `object` | `x`, `y` | Logged task-object position |
| `world` | `wx`, `wy` | Alternative task/world coordinate system |

Use `split_by="object"` with explicit object names for object motion. `split_by="contact"` accepts a list of contact IDs or a dictionary mapping contact IDs to point labels. A contact ID may change or be reused; it is not automatically a permanent left/right-hand identity. Establish the mapping from the task design or independent evidence. For dual-point tasks with known spatial regions, `split_by="position", x_boundary=100` is an alternative: event X below/above the boundary is labeled `left_region`/`right_region`; equality is excluded. It is not a universal Numworx threshold. Crossing a boundary while holding the same object may invalidate that interpretation.

## Task time and drag episodes

Each worksheet is treated as one continuous task exploration. The first `start` event provides the time origin; if its timestamp is missing or there is no start event, relative session time remains missing while original timestamps are preserved. Additional start events are reported in the quality table, but do not split the worksheet or restart the time axis. For tasks containing multiple attempts, prepare separate worksheets before processing if separate attempt-level results are needed.

Rows are processed in original export order for event segmentation. `dragging=true` starts or continues an object episode, `dragging=false` closes the corresponding object episode, and unknown/null status is not a release. Episodes without a release are flagged at the end of the worksheet. Contact changes alone do not close object episodes. Event-coordinate movement segments additionally break at contact changes to avoid connecting different contacts. An exploration can contain multiple drag episodes.

## Output and movement features

`process_workbook()` returns a `Result` with dictionaries `events`, `trajectories`, `episodes`, `synchronized` (keyed by sheet name) and a pandas `quality` table. Without `output_dir`, no output files are written. A supplied output directory receives per-sheet trajectory/episode CSVs and `quality_report.csv`; optional flags export standardized events (`export_events`), an Excel trajectory workbook (`export_excel`), plots (`generate_plots`) and legacy bimanual tables (`export_legacy`). 

Key fields:

- `point_id`, `object_id`, `contact_id`, `episode_id`, `segment_id`: grouping and segmentation.
- `dx`, `dy`, `dt_ms`, `vx`, `vy`, `distance`, `speed`: within-segment movement. In 1D, distance is absolute displacement on the chosen axis and `velocity` is signed. In 2D, distance is Euclidean. Velocity/speed are coordinate units per second; duplicate or nonpositive time differences yield missing velocity/speed. No spatial calibration is implied.
- `episode_elapsed_ms`, `segment_elapsed_ms`, `drag_elapsed_ms`, `cumulative_drag_ms`: observed timing. Cumulative duration sums within-segment sample intervals; it excludes gaps between segments and does not infer time up to release. It is not a measure of continuous physical contact when intermediate data are missing.

### Dual-point synchronization

`synchronize=True` uses nearest-neighbor timestamp matching (default tolerance ±20 ms), within observed overlapping segments in the same worksheet. It preserves both timestamps, source rows, segment IDs and match differences, and reports right-sample reuse. 

`export_legacy=True` writes independent point streams side-by-side as `lx`, `ly`, `ltime`, `rx`, `ry`, `rtime` for compatible two-point sheets. The first and second configured labels map to L and R, respectively. 

## Quality and validation

Inspect the quality report before using the results: selected/available points, original and retained record counts, multiple start events, timestamp reversals, unclosed episodes, mixed contact labels, repeated object-state records and matched-sample reuse. 

The processing functions have been exercised with local Numworx exports for single-point 1D, single-point 2D and dual-point 1D tasks. Automated tests exercise all four modes, header detection, empty worksheets, event/object ambiguity, single-exploration timing, missing start times, and nearest matching. Real dual-point 2D logs and official field semantics have not been independently validated. 

## Citation and data access

Please cite the software using `CITATION.cff` and the specific software version when available. Cite the associated research publication separately when using its methods. This repository contains source code, documentation, usage scripts, and automated tests. Users must provide their own authorized data.

## Related software

This toolkit is independently developed for processing interaction data exported from Numworx. The source code of the Numworx platform is available through the [Numworx DWO project](https://github.com/UtrechtUniversity/numworx-dwo-project).

## License

Copyright © 2026 Utrecht University.

Developed by Hang Wei at the Freudenthal Institute, Utrecht University.

This software is released under the MIT License. See the [LICENSE](LICENSE) file for details.
