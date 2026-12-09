"""Expanded Widar3.0 raw-CSI evaluation protocols (multi-seed, room probe, balanced).

Reuses parser/instance keys/majority-vote from widar3_baseline.py.
Does not invent metrics; writes measured CSVs under results/expanded/.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit
import torch
from torch import nn
from torch.utils.data import DataLoader

# Import shared helpers from the existing baseline module.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from widar3_baseline import (  # noqa: E402
    FeatSet,
    Net,
    Sample,
    cache_path_for,
    group_holdout,
    grouped_random,
    load_metadata,
    precompute_cache,
    _parse_str_set,
)


def instance_majority_predict(logits_by, true_by):
    yp, yt, ids = [], [], []
    for iid, logit_list in logits_by.items():
        preds = [int(np.argmax(z)) for z in logit_list]
        maj = Counter(preds).most_common()
        if len(maj) == 1 or (len(maj) > 1 and maj[0][1] > maj[1][1]):
            pred = maj[0][0]
        else:
            pred = int(np.argmax(np.mean(np.stack(logit_list), axis=0)))
        yp.append(pred)
        yt.append(true_by[iid])
        ids.append(iid)
    return yp, yt, ids


def train_eval(
    name: str,
    train: list[Sample],
    test: list[Sample],
    args,
    class_to_idx: dict,
    out_dir: Path,
    seed: int,
    label_field: str = "gesture",
):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(seed)
    np.random.seed(seed)

    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    # FeatSet expects gesture labels; for room probe we temporarily remap.
    if label_field == "gesture":
        c2i = class_to_idx
        get_y = lambda s: c2i[s.gesture]
    elif label_field == "environment":
        c2i = class_to_idx
        get_y = lambda s: c2i[s.environment]
    else:
        raise ValueError(label_field)

    class _DS(torch.utils.data.Dataset):
        def __init__(self, samples):
            self.samples = samples
            # Always index by gesture for FeatSet cache path; override label below.
            gmap = {g: i for i, g in enumerate(sorted({s.gesture for s in samples}))}
            self.inner = FeatSet(samples, args.length, gmap, cache_dir)

        def __len__(self):
            return len(self.samples)

        def __getitem__(self, i):
            feat, _ = self.inner[i]
            return feat, get_y(self.samples[i])

    tr = DataLoader(_DS(train), batch_size=args.batch, shuffle=True, num_workers=0)
    te = DataLoader(_DS(test), batch_size=args.batch, shuffle=False, num_workers=0)
    n_classes = len(class_to_idx)
    model = Net(next(iter(tr))[0].shape[1], classes=n_classes).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr)
    lossfn = nn.CrossEntropyLoss()
    t0 = time.time()
    for epoch in range(args.epochs):
        model.train()
        total_loss = 0.0
        n = 0
        for x, y in tr:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            loss = lossfn(model(x), y)
            loss.backward()
            opt.step()
            total_loss += float(loss.item()) * len(y)
            n += len(y)
        if (epoch + 1) % 5 == 0 or epoch == 0:
            print(
                f"  {name} seed={seed} epoch {epoch+1}/{args.epochs} "
                f"loss={total_loss/max(n,1):.4f} elapsed={time.time()-t0:.1f}s",
                flush=True,
            )
    model.eval()
    logits_by = defaultdict(list)
    true_by = {}
    with torch.no_grad():
        offset = 0
        for x, y in te:
            logits = model(x.to(device)).cpu().numpy()
            for i in range(len(y)):
                s = test[offset + i]
                logits_by[s.instance].append(logits[i])
                true_by[s.instance] = int(y[i])
            offset += len(y)
    yp, yt, ids = instance_majority_predict(logits_by, true_by)
    acc = accuracy_score(yt, yp)
    f1 = f1_score(yt, yp, average="macro", zero_division=0)
    # per-class accuracy
    per_class = {}
    idx_to_class = {v: k for k, v in class_to_idx.items()}
    for ci in sorted(idx_to_class):
        mask = [t == ci for t in yt]
        if not any(mask):
            per_class[str(idx_to_class[ci])] = None
        else:
            correct = sum(1 for m, p, t in zip(mask, yp, yt) if m and p == t)
            total = sum(mask)
            per_class[str(idx_to_class[ci])] = correct / total
    labels_sorted = sorted(idx_to_class)
    cm = confusion_matrix(yt, yp, labels=labels_sorted)
    elapsed = time.time() - t0
    row = {
        "protocol": name,
        "seed": seed,
        "n_instances": len(yt),
        "accuracy": f"{acc:.4f}",
        "macro_f1": f"{f1:.4f}",
        "n_train_files": len(train),
        "n_test_files": len(test),
        "device": device,
        "time_s": f"{elapsed:.1f}",
        "label_field": label_field,
        "n_classes": n_classes,
    }
    print(
        f"{name}: seed={seed} n_instances={len(yt)} accuracy={acc:.4f} "
        f"macro_f1={f1:.4f} n_train_files={len(train)} n_test_files={len(test)} "
        f"device={device} time={elapsed:.1f}s",
        flush=True,
    )
    # write confusion + per-class
    safe = name.replace("/", "_")
    cm_path = out_dir / f"cm_{safe}_seed{seed}.csv"
    with cm_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        header = ["true\\pred"] + [str(idx_to_class[i]) for i in labels_sorted]
        w.writerow(header)
        for i, row_cm in zip(labels_sorted, cm):
            w.writerow([str(idx_to_class[i])] + list(map(int, row_cm)))
    pc_path = out_dir / f"per_class_{safe}_seed{seed}.csv"
    with pc_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class", "accuracy"])
        for k, v in per_class.items():
            w.writerow([k, "" if v is None else f"{v:.4f}"])
    return row, yp, yt, ids, per_class, cm


def count_table(samples: list[Sample], out_path: Path):
    # by room, user, gesture at instance level
    inst = {}
    for s in samples:
        if s.instance not in inst:
            inst[s.instance] = s
    rows = []
    for iid, s in sorted(inst.items()):
        rows.append(
            {
                "instance": iid,
                "date": s.date,
                "environment": s.environment,
                "user": s.user,
                "gesture": s.gesture,
                "position": s.position,
                "orientation": s.orientation,
                "trial": s.trial,
            }
        )
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "instance",
                "date",
                "environment",
                "user",
                "gesture",
                "position",
                "orientation",
                "trial",
            ],
        )
        w.writeheader()
        w.writerows(rows)
    # summaries
    by_env = Counter(s.environment for s in inst.values())
    by_user = Counter((s.environment, s.user) for s in inst.values())
    by_gest = Counter((s.environment, s.gesture) for s in inst.values())
    by_date = Counter((s.environment, s.date) for s in inst.values())
    summary = {
        "n_files": len(samples),
        "n_instances": len(inst),
        "by_environment": dict(by_env),
        "by_environment_user": {f"{e}/user{u}": c for (e, u), c in sorted(by_user.items())},
        "by_environment_gesture": {
            f"{e}/g{g}": c for (e, g), c in sorted(by_gest.items())
        },
        "by_environment_date": {f"{e}/{d}": c for (e, d), c in sorted(by_date.items())},
    }
    return summary


def balance_by_env_gesture(samples: list[Sample], seed: int) -> list[Sample]:
    """Subsample instances so each (environment, gesture) has the same count =
    min over environments of that gesture's instance count."""
    rng = np.random.RandomState(seed)
    by_key: dict[tuple[str, int], list[str]] = defaultdict(list)
    inst_to_samples: dict[str, list[Sample]] = defaultdict(list)
    for s in samples:
        inst_to_samples[s.instance].append(s)
    seen = set()
    for s in samples:
        if s.instance in seen:
            continue
        seen.add(s.instance)
        by_key[(s.environment, s.gesture)].append(s.instance)

    gestures = sorted({s.gesture for s in samples})
    envs = sorted({s.environment for s in samples})
    keep_ids = []
    caps = {}
    for g in gestures:
        counts = [len(by_key[(e, g)]) for e in envs]
        cap = min(counts)
        caps[g] = cap
        for e in envs:
            ids = list(by_key[(e, g)])
            rng.shuffle(ids)
            keep_ids.extend(ids[:cap])
    print(f"balance caps per gesture={caps} kept_instances={len(keep_ids)}", flush=True)
    keep = set(keep_ids)
    return [s for s in samples if s.instance in keep]


def within_room_leave_user(samples: list[Sample], environment: str, user: str):
    room = [s for s in samples if s.environment == environment]
    test = [s for s in room if s.user == user]
    train = [s for s in room if s.user != user]
    if not test or not train:
        raise ValueError(f"Empty within-room split env={environment} user={user}")
    return train, test


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--date-map", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, default=Path("results/expanded"))
    ap.add_argument("--gestures", type=str, default="1,2,3,4,5,6")
    ap.add_argument("--dates", type=str, default="20181130,20181204,20181211,20181209")
    ap.add_argument("--length", type=int, default=512)
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seeds", type=str, default="7,11,13")
    ap.add_argument("--cache-dir", type=Path, default=Path("data/feature_cache"))
    ap.add_argument("--precompute-cache", action="store_true")
    ap.add_argument(
        "--stage",
        choices=[
            "counts",
            "cache",
            "pilot",
            "main",
            "probe",
            "balanced",
            "within_user",
            "all",
        ],
        default="all",
    )
    ap.add_argument("--pilot-only-random", action="store_true")
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    gestures = {int(x) for x in args.gestures.split(",") if x.strip()}
    dates = _parse_str_set(args.dates)
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]

    samples = load_metadata(
        args.data_root, args.date_map, gestures, dates=dates
    )
    # Drop any accidental non-compatible users on 20181209 (only user6 on disk).
    # README: user2 on 20181209 is Push&Pull only — exclude if present.
    filtered = []
    for s in samples:
        if s.date == "20181209" and s.user != "6":
            continue
        filtered.append(s)
    if len(filtered) != len(samples):
        print(
            f"filtered 20181209 non-user6: {len(samples)-len(filtered)} files",
            flush=True,
        )
        samples = filtered

    summary = count_table(samples, args.out_dir / "instance_table.csv")
    with (args.out_dir / "counts_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True)
    print("COUNTS", json.dumps(summary, sort_keys=True), flush=True)
    if args.stage == "counts":
        return

    if args.precompute_cache or args.stage in ("cache", "all"):
        fails = precompute_cache(samples, args.length, args.cache_dir)
        if fails:
            good = []
            for sample in samples:
                if cache_path_for(sample, args.cache_dir, args.length).exists():
                    good.append(sample)
            print(f"dropping {len(samples)-len(good)} files without cache", flush=True)
            samples = good
            summary = count_table(samples, args.out_dir / "instance_table.csv")
            with (args.out_dir / "counts_summary.json").open("w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2, sort_keys=True)
        if args.stage == "cache":
            return

    gesture_classes = sorted({s.gesture for s in samples})
    gesture_c2i = {g: i for i, g in enumerate(gesture_classes)}
    env_classes = sorted({s.environment for s in samples})
    env_c2i = {e: i for i, e in enumerate(env_classes)}
    print(
        f"gesture_classes={gesture_classes} env_classes={env_classes} "
        f"n_files={len(samples)} n_instances={len({s.instance for s in samples})}",
        flush=True,
    )

    rows = []

    def run_protocol_set(tag_samples, seed_list, include_main=True, include_probe=False,
                         prefix=""):
        nonlocal rows
        for seed in seed_list:
            if include_main:
                train, test = grouped_random(tag_samples, seed)
                row, *_ = train_eval(
                    f"{prefix}random_sample",
                    train,
                    test,
                    args,
                    gesture_c2i,
                    args.out_dir,
                    seed,
                )
                rows.append(row)
                if args.pilot_only_random:
                    continue
                for e in env_classes:
                    train, test = group_holdout(tag_samples, "environment", e)
                    row, *_ = train_eval(
                        f"{prefix}leave_environment_{e}",
                        train,
                        test,
                        args,
                        gesture_c2i,
                        args.out_dir,
                        seed,
                    )
                    rows.append(row)
            if include_probe:
                train, test = grouped_random(tag_samples, seed)
                row, *_ = train_eval(
                    f"{prefix}room_probe",
                    train,
                    test,
                    args,
                    env_c2i,
                    args.out_dir,
                    seed,
                    label_field="environment",
                )
                rows.append(row)

    stage = args.stage
    if stage in ("pilot", "all"):
        print("=== PILOT / MAIN gesture protocols ===", flush=True)
        seed_list = seeds[:1] if stage == "pilot" else seeds
        run_protocol_set(samples, seed_list, include_main=True, include_probe=False)
        _flush_rows(rows, args.out_dir / "seedwise_results.csv")

    if stage in ("main",) and stage != "all":
        # already handled when all; for main alone:
        pass

    if stage == "main":
        run_protocol_set(samples, seeds, include_main=True, include_probe=False)
        _flush_rows(rows, args.out_dir / "seedwise_results.csv")

    if stage in ("probe", "all"):
        print("=== ROOM PROBE ===", flush=True)
        run_protocol_set(samples, seeds, include_main=False, include_probe=True)
        _flush_rows(rows, args.out_dir / "seedwise_results.csv")

    if stage in ("balanced", "all"):
        print("=== BALANCED CONTROL ===", flush=True)
        for seed in seeds:
            bal = balance_by_env_gesture(samples, seed)
            # write balance summary once per seed
            bal_sum = count_table(bal, args.out_dir / f"balanced_instances_seed{seed}.csv")
            with (args.out_dir / f"balanced_counts_seed{seed}.json").open(
                "w", encoding="utf-8"
            ) as f:
                json.dump(bal_sum, f, indent=2, sort_keys=True)
            train, test = grouped_random(bal, seed)
            row, *_ = train_eval(
                "balanced_random_sample",
                train,
                test,
                args,
                gesture_c2i,
                args.out_dir,
                seed,
            )
            rows.append(row)
            for e in env_classes:
                train, test = group_holdout(bal, "environment", e)
                row, *_ = train_eval(
                    f"balanced_leave_environment_{e}",
                    train,
                    test,
                    args,
                    gesture_c2i,
                    args.out_dir,
                    seed,
                )
                rows.append(row)
        _flush_rows(rows, args.out_dir / "seedwise_results.csv")

    if stage in ("within_user", "all"):
        print("=== WITHIN-ROOM LEAVE-ONE-USER ===", flush=True)
        # Classroom and office: multiple users, same date — cleaner user holdouts.
        # Hall: users 1 and 6 live on different dates — date+user confound; still run, name clearly.
        # CPU thinning: within-room LOUO uses 1 seed (first), because 15 user-holdouts
        # times multi-seed would dominate wall-clock after measured ~72 s/epoch on full tree.
        within_seeds = seeds[:1]
        print(f"within_user seeds={within_seeds} (thinned from {seeds}; see TIME_ESTIMATE.md)", flush=True)
        targets = []
        for env in env_classes:
            users = sorted({s.user for s in samples if s.environment == env}, key=int)
            for u in users:
                targets.append((env, u, users))
        for seed in within_seeds:
            for env, u, users in targets:
                if len(users) < 2:
                    print(
                        f"skip within_room_{env}_leave_user_{u}: only one user in room",
                        flush=True,
                    )
                    continue
                train, test = within_room_leave_user(samples, env, u)
                # annotate hall confound in protocol name
                dates_u = sorted({s.date for s in samples if s.environment == env and s.user == u})
                dates_other = sorted(
                    {s.date for s in samples if s.environment == env and s.user != u}
                )
                tag = f"within_{env}_leave_user_{u}"
                if env == "hall" and dates_u != dates_other:
                    tag += "_dateconfounded"
                row, *_ = train_eval(
                    tag, train, test, args, gesture_c2i, args.out_dir, seed
                )
                rows.append(row)
        _flush_rows(rows, args.out_dir / "seedwise_results.csv")

    _flush_rows(rows, args.out_dir / "seedwise_results.csv")
    _write_aggregate(rows, args.out_dir / "aggregate_mean_range.csv")
    print("DONE", flush=True)


def _flush_rows(rows, path: Path):
    if not rows:
        return
    keys = [
        "protocol",
        "seed",
        "n_instances",
        "accuracy",
        "macro_f1",
        "n_train_files",
        "n_test_files",
        "device",
        "time_s",
        "label_field",
        "n_classes",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})
    print(f"wrote {path} ({len(rows)} rows)", flush=True)


def _write_aggregate(rows, path: Path):
    by = defaultdict(list)
    for r in rows:
        by[r["protocol"]].append(r)
    out = []
    for proto, rs in sorted(by.items()):
        accs = [float(r["accuracy"]) for r in rs]
        f1s = [float(r["macro_f1"]) for r in rs]
        out.append(
            {
                "protocol": proto,
                "n_seeds": len(rs),
                "accuracy_mean": f"{sum(accs)/len(accs):.4f}",
                "accuracy_min": f"{min(accs):.4f}",
                "accuracy_max": f"{max(accs):.4f}",
                "macro_f1_mean": f"{sum(f1s)/len(f1s):.4f}",
                "macro_f1_min": f"{min(f1s):.4f}",
                "macro_f1_max": f"{max(f1s):.4f}",
                "seeds": ",".join(str(r["seed"]) for r in rs),
            }
        )
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "protocol",
                "n_seeds",
                "accuracy_mean",
                "accuracy_min",
                "accuracy_max",
                "macro_f1_mean",
                "macro_f1_min",
                "macro_f1_max",
                "seeds",
            ],
        )
        w.writeheader()
        w.writerows(out)
    print(f"wrote {path}", flush=True)


if __name__ == "__main__":
    main()
