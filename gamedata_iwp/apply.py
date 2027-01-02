"""Build a separate IWP gamedata overlay from a clean P01 directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

def digest(path):
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(base, out):
    files = json.loads((HERE / "files.json").read_text(encoding="utf-8"))
    if out.exists() or out.is_relative_to(base):
        raise SystemExit("Use a new output directory outside the source installation")
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        for name, (before, _) in files.items():
            path = Path(name)
            if path.is_absolute() or not name.startswith("gamedata/") or ".." in path.parts:
                raise SystemExit("Invalid relative file name")
            if digest(base / path) != before:
                raise SystemExit(f"Expected unmodified IWP P01 file state for {name}")
            if before is not None:
                (stage / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(base / path, stage / path)
        git = ["git", "-c", "core.autocrlf=false", "-c", "core.whitespace=cr-at-eol"]
        subprocess.run(git + ["init", "-q"], cwd=stage, check=True)
        for version in [*("P01" + letter for letter in "abcdefg"), "2601", "2602", "2603", "2701", "2702", "2703"]:
            patch = HERE / "patches" / f"{version}.patch"
            subprocess.run(git + ["apply", "--whitespace=nowarn", str(patch)], cwd=stage, check=True)
        for name, (_, after) in files.items():
            if digest(stage / name) != after:
                raise SystemExit(f"Unexpected file after applying patches: {name}")
        generated = {f.relative_to(stage).as_posix() for f in (stage / "gamedata").rglob("*") if f.is_file()}
        if generated != set(files):
            raise SystemExit("Unexpected files in output")
        out.mkdir(parents=True)
        shutil.copytree(stage / "gamedata", out / "gamedata")
        print(f"Verified {len(files)} 2703 files in {out}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Directory containing the original P01 gamedata")
    parser.add_argument("out", type=Path, help="New destination directory")
    args = parser.parse_args()
    build(args.base.resolve(), args.out.resolve())
