"""Widar3.0 raw Intel 5300 CSI baseline (metadata-corrected).

Official README_IEEE_DataPort.pdf filename:
  id-a-b-c-d-Rx.dat
  a = gesture type, b = torso location, c = face orientation,
  d = repetition, Rx = receiver id.
Environment comes from the capture-date folder via the official Room# map
(Room#1 Classroom, Room#2 Hall, Room#3 Office), NOT from the second filename field.

Requires: numpy scipy scikit-learn torch csiread
  export CSI_PARSER_MODULE=intel5300_csiread_parser
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import os
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupShuffleSplit
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

NAME = re.compile(
    r"^user(?P<user>\d+)-(?P<gesture>\d+)-(?P<position>\d+)-"
    r"(?P<orientation>\d+)-(?P<trial>\d+)-r(?P<rx>\d+)\.dat$",
    re.IGNORECASE,
)


@dataclass
class Sample:
    path: Path
    date: str
    user: str
    gesture: int
    position: str
    orientation: str
    trial: str
    instance: str
    environment: str


def _find_date_part(path: Path, root: Path) -> str:
    rel = path.relative_to(root)
    for part in rel.parts:
        if re.fullmatch(r"20\d{6}", part):
            return part
    raise ValueError(f"No YYYYMMDD date folder in path {path} under {root}")


def _parse_int_set(spec: str | None) -> set[int] | None:
    if spec is None or spec.strip() == "" or spec.strip().lower() == "all":
        return None
    return {int(x) for x in spec.split(",") if x.strip()}


def _parse_str_set(spec: str | None) -> set[str] | None:
    if spec is None or spec.strip() == "" or spec.strip().lower() == "all":
        return None
    return {x.strip() for x in spec.split(",") if x.strip()}


def load_metadata(
    root: Path,
    map_csv: Path,
    gestures: set[int],
    users: set[str] | None = None,
    positions: set[str] | None = None,
    orientations: set[str] | None = None,
    trials: set[str] | None = None,
    dates: set[str] | None = None,
) -> list[Sample]:
    date_map: dict[str, tuple[str, str]] = {}
    with map_csv.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            date_map[row["date"]] = (row["room_id"], row["environment"])

    out: list[Sample] = []
    skipped_empty = skipped_gesture = skipped_name = skipped_filter = 0
    for path in sorted(root.rglob("*.dat")):
        if path.stat().st_size == 0:
            skipped_empty += 1
            continue
        m = NAME.match(path.name)
        if not m:
            skipped_name += 1
            continue
        d = m.groupdict()
        gesture = int(d["gesture"])
        if gesture not in gestures:
            skipped_gesture += 1
            continue
        date = _find_date_part(path, root)
        if dates is not None and date not in dates:
            skipped_filter += 1
            continue
        if date not in date_map:
            raise ValueError(
                f"No README-verified date mapping for {date}; add it to {map_csv}"
            )
        if users is not None and d["user"] not in users:
            skipped_filter += 1
            continue
        if positions is not None and d["position"] not in positions:
            skipped_filter += 1
            continue
        if orientations is not None and d["orientation"] not in orientations:
            skipped_filter += 1
            continue
        if trials is not None and d["trial"] not in trials:
            skipped_filter += 1
            continue
        _room_id, env = date_map[date]
        iid = (
            f"{date}/user{d['user']}/{gesture}/"
            f"{d['position']}/{d['orientation']}/{d['trial']}"
        )
        out.append(
            Sample(
                path=path,
                date=date,
                user=d["user"],
                gesture=gesture,
                position=d["position"],
                orientation=d["orientation"],
                trial=d["trial"],
                instance=iid,
                environment=env,
            )
        )
    print(
        f"load_metadata: kept={len(out)} empty={skipped_empty} badname={skipped_name} "
        f"gesture_filtered={skipped_gesture} other_filter={skipped_filter}",
        flush=True,
    )
    if not out:
        raise ValueError(f"No matching non-empty .dat files under {root}")
    return out


def parse_dat(path: Path) -> np.ndarray:
    modname = os.environ.get("CSI_PARSER_MODULE")
    if not modname:
        raise RuntimeError(
            "Set CSI_PARSER_MODULE to a Python Intel-5300 bfee parser "
            "exposing read_bf_file(path)."
        )
    src = Path(__file__).resolve().parent / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    parser = importlib.import_module(modname)
    records = parser.read_bf_file(str(path))
    csi = [
        np.asarray(rec["csi"], dtype=np.complex64)
        for rec in records
        if rec and rec.get("csi") is not None
    ]
    if not csi:
        raise ValueError(f"No CSI records in {path}")
    fixed = []
    for x in csi:
        x = np.asarray(x)
        # Normalize to [rx, tx, 30]. Do not squeeze away tx=1.
        if x.ndim == 4:
            x = np.squeeze(x)
        if x.ndim == 2:
            # [rx, 30] or [30, rx]
            if x.shape[-1] == 30:
                x = x[:, None, :]
            elif x.shape[0] == 30:
                x = np.moveaxis(x, 0, -1)[:, None, :]
            else:
                raise ValueError(f"Unexpected 2D CSI shape {x.shape} in {path}")
        elif x.ndim == 3:
            if x.shape[-1] == 30:
                pass
            elif x.shape[0] == 30:
                x = np.moveaxis(x, 0, -1)
            else:
                raise ValueError(f"Expected 30 subcarriers, got {x.shape} in {path}")
        else:
            raise ValueError(f"Unexpected CSI ndim={x.ndim} shape={x.shape} in {path}")
        if x.shape[-1] != 30:
            raise ValueError(f"Expected 30 subcarriers, got {x.shape} in {path}")
        fixed.append(x.astype(np.complex64, copy=False))
    # Pad tx/rx to common shape within the file if needed
    max_rx = max(x.shape[0] for x in fixed)
    max_tx = max(x.shape[1] for x in fixed)
    padded = []
    for x in fixed:
        if x.shape[0] != max_rx or x.shape[1] != max_tx:
            y = np.zeros((max_rx, max_tx, 30), dtype=np.complex64)
            y[: x.shape[0], : x.shape[1]] = x
            padded.append(y)
        else:
            padded.append(x)
    return np.stack(padded)


def featurize(path: Path, length: int) -> np.ndarray:
    x = np.abs(parse_dat(path)).astype(np.float32)
    x = x.reshape(x.shape[0], -1)
    if len(x) > length:
        idx = np.linspace(0, len(x) - 1, length).round().astype(int)
        x = x[idx]
    elif len(x) < length:
        x = np.pad(x, ((0, length - len(x)), (0, 0)), mode="edge")
    med = np.median(x, axis=0, keepdims=True)
    scale = np.median(np.abs(x - med), axis=0, keepdims=True) + 1e-5
    return np.clip((x - med) / scale, -8, 8).T


def cache_path_for(sample: Sample, cache_dir: Path, length: int) -> Path:
    rel = f"{sample.date}_{sample.path.name}_L{length}.npy"
    # avoid collisions across identical basenames in theory; include short path hash
    h = hashlib.md5(str(sample.path.resolve()).encode()).hexdigest()[:8]
    return cache_dir / f"{sample.date}_{sample.path.stem}_{h}_L{length}.npy"


class Net(nn.Module):
    def __init__(self, channels, classes=6):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(channels, 64, 7, padding=3),
            nn.BatchNorm1d(64),
            nn.GELU(),
            nn.MaxPool1d(2),
            nn.Conv1d(64, 96, 5, padding=2),
            nn.BatchNorm1d(96),
            nn.GELU(),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Linear(96, classes),
        )

    def forward(self, x):
        return self.net(x)


class FeatSet(Dataset):
    def __init__(self, samples, length, class_to_idx: dict[int, int], cache_dir: Path | None):
        self.samples = samples
        self.length = length
        self.class_to_idx = class_to_idx
        self.cache_dir = cache_dir
        if cache_dir is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)

    def __len__(self):
        return len(self.samples)

    def _load_feat(self, s: Sample) -> np.ndarray:
        if self.cache_dir is None:
            return featurize(s.path, self.length)
        cp = cache_path_for(s, self.cache_dir, self.length)
        if cp.exists():
            return np.load(cp)
        feat = featurize(s.path, self.length)
        np.save(cp, feat)
        return feat

    def __getitem__(self, i):
        s = self.samples[i]
        return torch.from_numpy(self._load_feat(s)), self.class_to_idx[s.gesture]


def grouped_random(samples, seed):
    groups = np.array([s.instance for s in samples])
    ids = np.arange(len(samples))
    tr, te = next(
        GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed).split(
            ids, groups=groups
        )
    )
    return [samples[i] for i in tr], [samples[i] for i in te]


def group_holdout(samples, field, value):
    test = [s for s in samples if getattr(s, field) == value]
    train = [s for s in samples if getattr(s, field) != value]
    if not test or not train:
        raise ValueError(f"Empty split for {field}={value}")
    return train, test


def precompute_cache(samples, length, cache_dir: Path):
    cache_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    ok = skip = fail = 0
    for i, s in enumerate(samples):
        cp = cache_path_for(s, cache_dir, length)
        if cp.exists():
            skip += 1
        else:
            try:
                feat = featurize(s.path, length)
                np.save(cp, feat)
                ok += 1
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"CACHE_FAIL {s.path}: {e}", flush=True)
        if (i + 1) % 200 == 0 or i + 1 == len(samples):
            print(
                f"cache progress {i+1}/{len(samples)} new={ok} cached={skip} fail={fail} "
                f"elapsed={time.time()-t0:.1f}s",
                flush=True,
            )
    print(f"cache done new={ok} cached={skip} fail={fail} elapsed={time.time()-t0:.1f}s", flush=True)
    return fail


def run(name, train, test, args, class_to_idx, results_rows):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    tr = DataLoader(
        FeatSet(train, args.length, class_to_idx, cache_dir),
        batch_size=args.batch,
        shuffle=True,
        num_workers=0,
    )
    te = DataLoader(
        FeatSet(test, args.length, class_to_idx, cache_dir),
        batch_size=args.batch,
        shuffle=False,
        num_workers=0,
    )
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
                f"  {name} epoch {epoch+1}/{args.epochs} loss={total_loss/max(n,1):.4f} "
                f"elapsed={time.time()-t0:.1f}s",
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

    yp, yt = [], []
    for iid, logit_list in logits_by.items():
        preds = [int(np.argmax(z)) for z in logit_list]
        maj = Counter(preds).most_common()
        if len(maj) == 1 or (len(maj) > 1 and maj[0][1] > maj[1][1]):
            pred = maj[0][0]
        else:
            pred = int(np.argmax(np.mean(np.stack(logit_list), axis=0)))
        yp.append(pred)
        yt.append(true_by[iid])

    acc = accuracy_score(yt, yp)
    f1 = f1_score(yt, yp, average="macro", zero_division=0)
    line = (
        f"{name}: n_instances={len(yt)} accuracy={acc:.4f} macro_f1={f1:.4f} "
        f"n_train_files={len(train)} n_test_files={len(test)} device={device} "
        f"time={time.time()-t0:.1f}s"
    )
    print(line, flush=True)
    results_rows.append(
        {
            "protocol": name,
            "n_instances": len(yt),
            "accuracy": f"{acc:.4f}",
            "macro_f1": f"{f1:.4f}",
            "n_train_files": len(train),
            "n_test_files": len(test),
            "device": device,
        }
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--date-map", type=Path, required=True)
    ap.add_argument(
        "--protocol",
        choices=["all", "random", "environment", "position", "user"],
        default="all",
    )
    ap.add_argument("--gestures", type=str, default="1,2,3,4,5,6")
    ap.add_argument("--users", type=str, default="all")
    ap.add_argument("--positions", type=str, default="all")
    ap.add_argument("--orientations", type=str, default="all")
    ap.add_argument("--trials", type=str, default="all")
    ap.add_argument("--dates", type=str, default="20181130,20181204,20181211")
    ap.add_argument("--length", type=int, default=512)
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--cache-dir", type=Path, default=Path("data/feature_cache"))
    ap.add_argument("--precompute-cache", action="store_true")
    ap.add_argument("--results-csv", type=Path, default=Path("results/results_table.csv"))
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)

    gestures = {int(x) for x in a.gestures.split(",") if x.strip()}
    users = _parse_str_set(a.users)
    positions = _parse_str_set(a.positions)
    orientations = _parse_str_set(a.orientations)
    trials = _parse_str_set(a.trials)
    dates = _parse_str_set(a.dates)

    s = load_metadata(
        a.data_root,
        a.date_map,
        gestures,
        users=users,
        positions=positions,
        orientations=orientations,
        trials=trials,
        dates=dates,
    )
    classes = sorted({x.gesture for x in s})
    class_to_idx = {g: i for i, g in enumerate(classes)}
    print(
        f"classes={classes} envs={sorted({x.environment for x in s})} "
        f"users={sorted({x.user for x in s}, key=lambda u: int(u))} "
        f"dates={sorted({x.date for x in s})} "
        f"n_files={len(s)} n_instances={len({x.instance for x in s})}",
        flush=True,
    )

    if a.precompute_cache:
        fails = precompute_cache(s, a.length, a.cache_dir)
        if fails:
            # drop failed paths
            good = []
            for sample in s:
                cp = cache_path_for(sample, a.cache_dir, a.length)
                if cp.exists():
                    good.append(sample)
            print(f"dropping {len(s)-len(good)} files without cache", flush=True)
            s = good

    rows = []
    if a.protocol in ("all", "random"):
        run("random_sample", *grouped_random(s, a.seed), a, class_to_idx, rows)
    if a.protocol in ("all", "environment"):
        envs = sorted({x.environment for x in s})
        if len(envs) != 3:
            raise ValueError(f"Expected 3 README-mapped environments, found {envs}")
        for e in envs:
            run(
                f"leave_environment_{e}",
                *group_holdout(s, "environment", e),
                a,
                class_to_idx,
                rows,
            )
    if a.protocol in ("all", "position"):
        for p in sorted({x.position for x in s}, key=lambda x: int(x)):
            run(
                f"leave_position_{p}",
                *group_holdout(s, "position", p),
                a,
                class_to_idx,
                rows,
            )
    if a.protocol in ("all", "user"):
        for u in sorted({x.user for x in s}, key=lambda x: int(x)):
            run(f"leave_user_{u}", *group_holdout(s, "user", u), a, class_to_idx, rows)

    a.results_csv.parent.mkdir(parents=True, exist_ok=True)
    with a.results_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "protocol",
                "n_instances",
                "accuracy",
                "macro_f1",
                "n_train_files",
                "n_test_files",
                "device",
            ],
        )
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.results_csv}", flush=True)


if __name__ == "__main__":
    main()
