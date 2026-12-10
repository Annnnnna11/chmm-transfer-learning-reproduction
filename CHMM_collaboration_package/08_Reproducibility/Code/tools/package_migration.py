"""Package an existing run using ZIP64, with member and archive SHA-256 digests."""
import argparse
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STATE = ["results/chmm"]
CODE = ["AGENTS.md","README.md","README_WINDOWS.md","requirements.txt","requirements.lock",
        ".python-version","chmm_repro","configs","docs","tests","tools","references",
        "PhysRevLett.134.177301.pdf","setup_windows.ps1","setup_wsl.sh","resume_windows.ps1","resume_wsl.sh"]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("part",choices=["Code","Experiment_State"])
    args=parser.parse_args()
    out=ROOT/"deliverables"/f"CHMM_Windows_{args.part}.zip"
    temp=out.with_suffix(".tmp")
    selected=[]
    for name in CODE if args.part=="Code" else STATE:
        path=ROOT/name
        if not path.exists():
            raise FileNotFoundError(path)
        members=sorted(path.rglob("*")) if path.is_dir() else [path]
        selected.extend(p for p in members if p.is_file() and not p.is_symlink() and
                        not any(x in ("__pycache__", ".DS_Store", "runner.lock") for x in p.relative_to(ROOT).parts))
    digests=[]
    with zipfile.ZipFile(temp,"w",allowZip64=True,compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for path in selected:
            name=path.relative_to(ROOT).as_posix()
            if path.suffix in (".npz",".png",".pdf",".zip",".npy"):
                compression=zipfile.ZIP_STORED
            else:
                compression=zipfile.ZIP_DEFLATED
            info=zipfile.ZipInfo.from_file(path,name)
            info.compress_type=compression
            checksum=hashlib.sha256()
            with path.open("rb") as src, archive.open(info,"w",force_zip64=True) as dst:
                for chunk in iter(lambda:src.read(2**20),b""):
                    checksum.update(chunk)
                    dst.write(chunk)
            digests.append(f"{checksum.hexdigest()}  {name}")
        archive.writestr(f"SHA256SUMS_{args.part}.txt","\n".join(digests)+"\n")
    with zipfile.ZipFile(temp) as archive:
        for member in digests:
            expected,name=member.split("  ",1)
            with archive.open(name) as handle:
                if hashlib.file_digest(handle,"sha256").hexdigest()!=expected:
                    raise ValueError(name)
    temp.replace(out)
    with out.open("rb") as handle:
        digest=hashlib.file_digest(handle,"sha256").hexdigest()
    out.with_suffix(".zip.sha256").write_text(f"{digest}  {out.name}\n",encoding="ascii")
    print(f"{out.name}: {out.stat().st_size} bytes, {len(selected)} verified files, SHA-256 {digest}")


if __name__=="__main__":
    main()
