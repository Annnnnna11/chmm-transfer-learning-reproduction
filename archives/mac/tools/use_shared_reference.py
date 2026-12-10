"""Materialize the existing GitHub reference under the Mac archive layout."""
from pathlib import Path
import shutil

from chmm_repro.config import sha256

EXPECTED = "a8ed258ec320f6b4aeb2c6d3d556702605fa9e8ca4c0aee1f55528c52a801f4b"

if __name__ == "__main__":
    archive=Path(__file__).resolve().parents[1]
    relative=Path("results/chmm/data/reference.npz")
    shared=archive.parents[1]/relative
    destination=archive/relative
    if sha256(shared)!=EXPECTED:
        raise ValueError("shared reference data hash mismatch")
    if not destination.exists():
        shutil.copyfile(shared,destination)
    if sha256(destination)!=EXPECTED:
        raise ValueError("restored reference does not match the manuscript's archived data")
    print(f"Verified: {relative}")
