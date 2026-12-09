# Expanded Widar3.0 raw-CSI evaluation — results report

Time zone: Asia/Shanghai. Device: CPU only (no GPU). Code: `expanded_experiments.py` + `widar3_baseline.py` parser/majority vote.

## Verified facts (data)
- Official README gesture codes 1–6 mean Push&Pull, Sweep, Clap, Slide, Draw-O (Horizontal), Draw-Zigzag (Horizontal) on dates **20181130** (classroom), **20181204** (hall), **20181211** (office).
- **20181209** (hall): README assigns those same 1–6 meanings to **user6**; user2 is Push&Pull only and was **not** used. Zip newly downloaded from Tsinghua Disk `https://cloud.tsinghua.edu.cn/d/2760bb9557ca4d09a74d/` on 2026-12-07; unpacked `user6` only. One empty file matches README bug list (`user6-3-1-1-5-r5.dat`).
- Other hall/classroom dates were **not** pooled: their gesture-code meanings differ (vertical variants, remapped Slide=1 sets, incomplete gesture sets). Verified against `data/README_IEEE_DataPort.txt`.
- Office has a **single** official date (20181211) in the README table.
- Expanded tree: see `counts_summary.json` — **67,496 files / 11,250 instances** (classroom 6,750; hall 1,500 on two dates/two users; office 3,000). Four empty files skipped (3 office + 1 hall user6).

## Confounds that remain (cannot be removed by more official downloads under shared labels)
- Leave-one-environment still changes **date** and **user sets** with the room: users do not appear in two rooms on these dates; each room’s compatible dates are nested with different people.
- Hall leave-one-user (user1 vs user6) is also leave-one-date (20181204 vs 20181209).
- Within-room leave-one-date is unsupported for classroom/office (one compatible date each).
- Therefore the paper claim is limited to a drop under **cross-capture-domain** shifts (room+date+user nested), **not** a pure room-only causal effect.
- Room-identity probe: users are nested in rooms, so high room accuracy may partly reflect user-group separation; stated as a confound.

## Design / thinning decisions (CPU)
See `TIME_ESTIMATE.md`. Measured pilot ≈72 s/epoch on full-tree random training (~24 min/protocol). Chose **3 seeds (7,11,13)** for main/probe/balanced; **1 seed (7)** for within-room leave-one-user. Did **not** thin instances/gestures/rooms/trials on the shared-label tree.

## Results
Training finished. `logs/expanded_all.log` ends with `DONE`. Result files written 2026-12-09 00:36 (Asia/Shanghai). Numbers below are copied from `aggregate_mean_range.csv` only.

The SPL manuscript PDF (`paper/main.pdf`, 2026-12-07 16:07) was **not** rewritten after this run.

### Aggregate mean / min–max

| protocol | seeds | accuracy mean | acc min–max | macro-F1 mean | F1 min–max |
|---|---:|---:|---|---:|---|
| random_sample | 3 | 0.7206 | 0.7098–0.7302 | 0.7118 | 0.6990–0.7234 |
| leave_environment_classroom | 3 | 0.5991 | 0.5883–0.6056 | 0.5711 | 0.5616–0.5860 |
| leave_environment_hall | 3 | 0.6693 | 0.6427–0.6993 | 0.6519 | 0.6282–0.6921 |
| leave_environment_office | 3 | 0.6534 | 0.6450–0.6603 | 0.6192 | 0.6123–0.6298 |
| balanced_random_sample | 3 | 0.6637 | 0.6589–0.6711 | 0.6397 | 0.6370–0.6415 |
| balanced_leave_environment_classroom | 3 | 0.5453 | 0.5020–0.5893 | 0.5185 | 0.4624–0.5478 |
| balanced_leave_environment_hall | 3 | 0.5646 | 0.5393–0.5993 | 0.5376 | 0.4974–0.5773 |
| balanced_leave_environment_office | 3 | 0.5849 | 0.5767–0.5947 | 0.5559 | 0.5462–0.5704 |
| room_probe | 3 | 0.9999 | 0.9996–1.0000 | 0.9998 | 0.9993–1.0000 |

Room probe predicts environment (3 classes), so its chance level is 1/3, not the gesture chance 1/6 drawn on the comparison figure.

### Within-room leave-one-user (seed 7 only)

| protocol | accuracy | macro-F1 |
|---|---:|---:|
| within_classroom_leave_user_5 | 0.7453 | 0.7405 |
| within_classroom_leave_user_10 | 0.6813 | 0.6628 |
| within_classroom_leave_user_11 | 0.7000 | 0.6950 |
| within_classroom_leave_user_12 | 0.6893 | 0.6493 |
| within_classroom_leave_user_13 | 0.7507 | 0.7355 |
| within_classroom_leave_user_14 | 0.6880 | 0.6663 |
| within_classroom_leave_user_15 | 0.6800 | 0.6719 |
| within_classroom_leave_user_16 | 0.7213 | 0.7136 |
| within_classroom_leave_user_17 | 0.3947 | 0.3834 |
| within_hall_leave_user_1_dateconfounded | 0.3507 | 0.3055 |
| within_hall_leave_user_6_dateconfounded | 0.3827 | 0.3612 |
| within_office_leave_user_3 | 0.6027 | 0.5811 |
| within_office_leave_user_7 | 0.3787 | 0.3797 |
| within_office_leave_user_8 | 0.5507 | 0.5530 |
| within_office_leave_user_9 | 0.5173 | 0.5034 |

### Figures
- `figs/expanded_protocol_comparison.png` / `.pdf`
- `figs/within_room_leave_user.png` / `.pdf`

### Seed-wise / confusion / balanced
- Seed-wise: `seedwise_results.csv` (42 rows)
- Confusion matrices: `cm_*.csv`
- Per-class: `per_class_*.csv`
- Balanced control counts: `balanced_counts_seed*.json`, `balanced_instances_seed*.csv`

## Limitations
- No GPU; multi-seed count reduced as above.
- No BVP/DFS; amplitude CNN audit only.
- No email to dataset authors; no invented dates/users.
