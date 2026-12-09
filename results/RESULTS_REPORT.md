# Widar3.0 raw-CSI room-shortcut baseline — measured results

Time: 2026-12-07 (Asia/Shanghai). Device: **CPU** (`torch 2.15.0+cpu`; no GPU).  
Process: PID 558545 finished and wrote `results/results_table.csv` at 15:47:23 Asia/Shanghai. Log ends with `wrote results/results_table.csv` (no Traceback).  
Log: `logs/run_all_cpu.log`  
Unpack log: `logs/unpack.log`  
Subset: `results/subset_definition.md`

Scores are **instance-level** after majority vote over receivers (tie-break: mean logits → argmax). Numbers below are copied from the run log / CSV; none are invented.

## Unpack layout and counts

Archives unpacked into `data/CSI/` from official Tsinghua Disk share https://cloud.tsinghua.edu.cn/d/2760bb9557ca4d09a74d/ (no password). 20181130 was split by user groups and extracted into `data/CSI/20181130/`; 20181204 and 20181211 already contained dated top-level folders.

| Archive | bytes | dest |
|---|---:|---|
| `data/20181130_user5_10_11.zip` | 6,535,219,533 | `data/CSI/20181130/` (users 5,10,11) |
| `data/20181130_user12_13_14.zip` | 6,565,582,712 | `data/CSI/20181130/` (users 12,13,14) |
| `data/20181130_user15_16_17.zip` | 7,039,554,854 | `data/CSI/20181130/` (users 15,16,17) |
| `data/20181204.zip` | 2,088,049,377 | `data/CSI/20181204/` (user 1) |
| `data/20181211.zip` | 5,512,054,413 | `data/CSI/20181211/` (users 3,7,8,9) |

Full tree after unpack (gestures 1–6 only unless noted):

| Date | Room (README) | `.dat` total | empty | gesture 1–6 files | instances | users | gestures | notes |
|---|---|---:|---:|---:|---:|---|---|---|
| 20181130 | classroom (Room#1) | 60,750 | 0 | 40,500 | 6,750 | 5,10–17 | 1–6 | also gestures 7–9 present in zip; 6 RX/instance |
| 20181204 | hall (Room#2) | 6,750 | 0 | 4,500 | 750 | 1 | 1–6 | also 7–9; 6 RX/instance |
| 20181211 | office (Room#3) | 18,000 | 3 | 17,997 | 3,000 | 3,7,8,9 | 1–6 only | 2,997 instances with 6 RX, 3 with 5 RX (README empty files) |
| **Total** | 3 rooms | 85,500 | 3 | **62,997** | **10,500** | | 1–6 in all three rooms | |

Empty files skipped. The three empty office files match the official README bug list (`user8-1-1-1-1-r5.dat`, `user8-3-3-3-5-r2.dat`, `user9-1-1-1-1-r1.dat`).

Date→environment from official README Floor Plan + CSI table (verbatim): Room#1 Classroom, Room#2 Hall, Room#3 Office.

## Subset and hyperparameters actually used

Full gesture-1–6 set (62,997 files / 10,500 instances) was judged too slow on CPU without cache, so a documented subset was used while keeping **all 3 rooms and gestures 1–6** for the main leave-one-environment protocol:

- Dates: 20181130, 20181204, 20181211
- Users: classroom `{5,10}`, hall `{1}`, office `{3,7}`
- Positions 1–5, orientations 1–5
- Trials `{1,2,3}` (dropped 4–5)
- Gestures 1–6; all receivers of an instance kept together

Run log: `kept=13500` files, `n_instances=2250`, `empty=3` (tree-wide empty skip during scan), classes `[1,2,3,4,5,6]`, envs `classroom, hall, office`.

Hyperparameters: user defaults (`length=512`, `epochs=20`, `batch=32`, `lr=1e-3`, `seed=7`). Added on-disk amplitude-feature cache under `data/feature_cache/` (13,500 files, cache 0 failures after a parser fix; featurization itself unchanged). Feature cache precompute: 134.8 s.

Parser note (not a metric change): `np.squeeze` dropped the `tx=1` axis and raised `Unexpected CSI shape (3, 30)` on official files. `parse_dat` was patched to keep `[rx, tx, 30]` when `tx=1`. Verified on classroom/hall/office samples before this run was restarted (this completed PID 558545 is that restarted job).

## Measured results (instance-level)

| protocol | n_instances | accuracy | macro_f1 | n_train_files | n_test_files | device |
|---|---:|---:|---:|---:|---:|---|
| random_sample | 450 | 0.6222 | 0.5960 | 10800 | 2700 | cpu |
| leave_environment_classroom | 900 | 0.3778 | 0.3705 | 8100 | 5400 | cpu |
| leave_environment_hall | 450 | 0.4222 | 0.3662 | 10800 | 2700 | cpu |
| leave_environment_office | 900 | 0.3600 | 0.2992 | 8100 | 5400 | cpu |
| leave_position_1 | 450 | 0.5533 | 0.5268 | 10800 | 2700 | cpu |
| leave_position_2 | 450 | 0.5978 | 0.5532 | 10800 | 2700 | cpu |
| leave_position_3 | 450 | 0.6067 | 0.5970 | 10800 | 2700 | cpu |
| leave_position_4 | 450 | 0.6400 | 0.6403 | 10800 | 2700 | cpu |
| leave_position_5 | 450 | 0.6667 | 0.6480 | 10800 | 2700 | cpu |
| leave_user_1 | 450 | 0.4244 | 0.3694 | 10800 | 2700 | cpu |
| leave_user_3 | 450 | 0.6089 | 0.5553 | 10800 | 2700 | cpu |
| leave_user_5 | 450 | 0.4111 | 0.3841 | 10800 | 2700 | cpu |
| leave_user_7 | 450 | 0.4800 | 0.4344 | 10800 | 2700 | cpu |
| leave_user_10 | 450 | 0.4578 | 0.4374 | 10800 | 2700 | cpu |

All 14 scheduled splits of `--protocol all` completed. CSV path: `results/results_table.csv` (written by the training process; matches the log lines above).

## Blockers
None for this subset: every protocol ran to a measured score. The full unthinned 10,500-instance tree was not trained.
