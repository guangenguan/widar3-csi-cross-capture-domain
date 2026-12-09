"""Intel 5300 Linux CSI Tool (.dat / bfee) reader via csiread.

Exposes read_bf_file(path) -> list[dict] with complex 'csi' arrays.
Each record is shaped [rx, tx, 30] to match the baseline normalizer.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

try:
    import csiread
except ImportError as e:  # pragma: no cover
    raise ImportError("Install csiread: pip install csiread") from e


def read_bf_file(path: str | Path, nrxnum: int = 3, ntxnum: int = 3) -> list[dict[str, Any]]:
    """Parse one Intel 5300 CSI .dat file into per-packet records.

    Tries (nrxnum, ntxnum)=(3,3) then (3,1) because Widar receivers are typically
    3 rx antennas with 1 tx stream in practice, while some dumps allocate 3 tx.
    """
    path = str(path)
    last_err: Exception | None = None
    csi = None
    for nrx, ntx in ((3, 1), (nrxnum, ntxnum), (3, 3)):
        try:
            csidata = csiread.Intel(path, nrxnum=nrx, ntxnum=ntx, pl_size=10, if_report=False)
            csidata.read()
            arr = np.asarray(csidata.csi)
            if arr.size == 0 or arr.ndim != 4:
                continue
            # csiread: [packet, subcarrier=30, rx, tx]
            if arr.shape[1] != 30:
                continue
            csi = arr
            break
        except Exception as e:  # noqa: BLE001 - try next config
            last_err = e
            continue
    if csi is None:
        raise ValueError(f"csiread failed to parse {path}: {last_err}")

    # Convert to list of [rx, tx, 30]
    out: list[dict[str, Any]] = []
    for i in range(csi.shape[0]):
        pkt = np.moveaxis(csi[i], 0, -1).astype(np.complex64, copy=False)  # [rx,tx,30]
        out.append({"csi": pkt})
    return out
