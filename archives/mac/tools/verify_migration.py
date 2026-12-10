"""Verify both extracted ZIP64 parts against their member checksums."""
import hashlib
from pathlib import Path

root=Path(__file__).resolve().parents[1]
for part in ("Code","Experiment_State"):
    checks=(root/f"SHA256SUMS_{part}.txt").read_text(encoding="utf-8").splitlines()
    for line in checks:
        expected,name=line.split("  ",1)
        with (root/name).open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest()!=expected:
                raise SystemExit(f"SHA-256 mismatch: {name}")
    print(f"{part}: {len(checks)} members verified")
