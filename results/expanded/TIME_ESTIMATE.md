# CPU time estimate (Asia/Shanghai, 2026-12-07)

Device: no GPU (`torch` CPU). 8 cores, ~16 GiB RAM.

## Measured baseline (old 2,250-instance subset)
From `logs/run_all_cpu.log`: random_sample with 10,800 train files took 132.8 s for 20 epochs.
Feature cache for 13,500 files took 134.8 s.

## Scaled estimate for full shared-label tree (62,997 files / 10,500 instances)
Linear scale vs 10,800 train files:

| protocol (one seed) | approx train files | est. minutes |
|---|---:|---:|
| random_sample | ~50,400 | 10.3 |
| leave_environment_classroom | ~22,500 | 4.6 |
| leave_environment_hall | ~58,500 | 12.0 |
| leave_environment_office | ~45,000 | 9.2 |
| room_probe (3-way) | ~50,400 | ~10 |
| 4 key gesture protocols | — | ~36 |
| ×5 seeds | — | ~3.0 h |
| ×3 seeds | — | ~1.8 h |

Balanced control is capped by hall size (~750 instances/room → ~13,500 files), similar to the old subset (~8–15 min/seed for random + 3 leave-env).

Within-classroom leave-one-user (9 users) ≈ 66 min/seed if all users are held out; within-office (4 users) ≈ 11 min/seed.

## Chosen design (honest, largest feasible on CPU)
- Expand to **all usable instances** on dates with shared gesture codes 1–6 (Push&Pull … Draw-Zigzag Horizontal): 20181130, 20181204, 20181211, plus 20181209 **user6 only** if download succeeds (README: user6 shares those six labels; user2 does not).
- **Do not thin gestures, rooms, or trials** on those dates.
- Seeds: **5** (7, 11, 13, 17, 19). If wall-clock forces a cut after a timed pilot, drop to 3 seeds and document why.
- Protocols first: random, leave-each-environment, room-identity probe, balanced-control (random + leave-each-env), within-room leave-one-user for classroom and office (not hall-only user when hall has a single user on a date).
- Skip leave-position in the expanded campaign (not required by the five strengthening points) to save CPU.
- Within-room leave-one-date is **not supported** under shared labels: classroom and office each have one compatible date; hall dates (if both 20181204 and 20181209) also change the only user on that date.

Cache precompute for ~50k new files ≈ 8–10 min (reuse existing 13,500 cache entries).

## Measured pilot (2026-12-07 Asia/Shanghai)
Full tree random_sample seed=7: epoch 1 = 78.1 s, epoch 10 elapsed = 718.1 s → ≈72 s/epoch → ≈24 min/protocol for ~54k train files.
Extrapolated 4 key protocols/seed ≈ 80 min; ×5 seeds ≈ 6.7 h before probe/balanced/within-user.

## Revised design after pilot
- Seeds for main / room-probe / balanced: **3** (7, 11, 13). Five seeds abandoned because measured CPU epoch time makes a 5-seed full-tree campaign exceed a practical single-session wall-clock; documented here rather than silently thinning instances.
- Within-room leave-one-user: office + hall with 3 seeds; classroom (9 users) with **1 seed (7)** because 9×3×~16 min would dominate the budget.
- Feature preload per protocol added to cut repeated `.npy` open cost (same features/model/hyperparameters).
- No instance thinning on the shared-label tree (67,496 files / 11,250 instances including 20181209 user6).

### Within-room LOUO seed thinning
After measuring ≈72 s/epoch, within-room leave-one-user uses **1 seed** (7) for all eligible users (classroom 9, office 4, hall 2 date-confounded). Main / probe / balanced keep **3 seeds** (7, 11, 13).
