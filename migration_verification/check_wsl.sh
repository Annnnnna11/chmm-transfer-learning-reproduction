#!/usr/bin/env bash
set -euo pipefail
project="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
work="$HOME/.local/share/chmm-windows-takeover"
python="$work/.venv31216/bin/python"
export PATH="$HOME/.local/bin:$PATH"
cd -- "$project"

if [[ "$1" == setup ]]; then
    tag=20261026
    asset="cpython-3.12.16+$tag-x86_64-unknown-linux-gnu-install_only.tar.gz"
    mkdir -p "$work/runtime"
    if [[ ! -x "$work/runtime/python/bin/python3.12" ]]; then
        curl -fLsS --max-time 45 "https://api.github.com/repos/astral-sh/python-build-standalone/releases/tags/$tag" > "$work/runtime/release.json"
        read -r url digest < <(python3 -c '
import json
import sys
with open(sys.argv[1]) as stream:
    asset = next(a for a in json.load(stream)["assets"] if a["name"] == sys.argv[2])
assert asset["digest"].startswith("sha256:")
print(asset["browser_download_url"], asset["digest"].removeprefix("sha256:"))
' "$work/runtime/release.json" "$asset")
        curl -fLsS --retry 1 --max-time 100 "$url" -o "$work/runtime/$asset"
        printf '%s  %s\n' "$digest" "$work/runtime/$asset" | sha256sum -c -
        tar -xzf "$work/runtime/$asset" -C "$work/runtime"
    fi
    "$work/runtime/python/bin/python3.12" -VV
    uv venv --python "$work/runtime/python/bin/python3.12" "$work/.venv31216"
    uv pip sync --python "$python" --only-binary :all: requirements.lock
    exit
fi

export PYTHONUTF8=1 MPLCONFIGDIR="$work/mpl-cache"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ "$1" == prepare-resume ]]; then
    launch="$work/run"
    mkdir -p "$launch"
    for entry in chmm_repro configs docs results requirements.lock; do
        if [[ ! -L "$launch/$entry" ]]; then
            ln -sT -- "$project/$entry" "$launch/$entry"
        fi
        test "$(readlink -- "$launch/$entry")" = "$project/$entry"
    done
    if [[ ! -L "$launch/.venv" ]]; then
        ln -sT -- "$work/.venv31216" "$launch/.venv"
    fi
    test "$(readlink -- "$launch/.venv")" = "$work/.venv31216"
    if [[ ! -e "$launch/resume_wsl.sh" ]]; then
        cp -- resume_wsl.sh "$launch/resume_wsl.sh"
    fi
    cmp -- resume_wsl.sh "$launch/resume_wsl.sh"
    cd -- "$launch"
    bash -n resume_wsl.sh
    bash resume_wsl.sh --help
    "$python" -c '
from chmm_repro.formal import CONFIG, DATA, OUTPUT, FormalRun
assert (OUTPUT / "manifest.json").is_file()
FormalRun(OUTPUT, CONFIG, DATA).initialize()
print("Existing formal manifest verified through WSL launch directory")
'
    exit
fi
if [[ "$1" == verify ]]; then
    "$python" -VV
    uv pip check --python "$python"
    "$python" -u -m unittest discover -s tests -v 2>&1 | tee migration_verification/tests_wsl.log
    "$python" -u -m chmm_repro.migration --output migration_verification/checkpoint_wsl.json
elif [[ "$1" == benchmark ]]; then
    OPENBLAS_NUM_THREADS=1 "$python" -u -m chmm_repro.migration_benchmark --steps 300 --output migration_verification/benchmark_wsl.json
    "$python" -u -m migration_verification.probe --label wsl --native-dir "$work"
else
    echo "Usage: $0 {setup|verify|benchmark|prepare-resume}" >&2
    exit 2
fi
