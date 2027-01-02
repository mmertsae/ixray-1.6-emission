"""Write the two 2703 update archives using a verified 2702 manifest and clean staging folders."""
import argparse
import hashlib
from pathlib import Path
import tempfile
import zipfile

from developer import check_input_abi, digest, require

BASE_SUMS = {
    "0c0f43588c482bf8637a0ff2fc8fd81b80fe5c52d6461d6c3ea321999a48161f",  # shipped 2702
    "09f2d78c5edc4bf102d2d614ede157812d58f7186b9e94159fcdba3781fb2724",  # unified guide
}
PLAYER_SUMS = "SHA256SUMS.txt"
DEV_SUMS = "SHA256SUMS_Developer.txt"


def manifest(folder, filename):
    result = {}
    for line in (folder / filename).read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ", 1)
        path = Path(name)
        require(path.as_posix() == name and not path.is_absolute() and ".." not in path.parts and
                ":" not in name and "\\" not in name and name not in result, "Invalid entry " + name)
        result[name] = value
    require(len({key.casefold() for key in result}) == len(result), "Case-insensitive collision")
    return result


def archive(folder, sums, names, output):
    paths = {"IWP_IXRay_P01/" + name: name for name in names}
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path, name in sorted(paths.items()):
            source = folder / name
            require(source.resolve().is_relative_to(folder) and not source.is_symlink(), "Invalid source " + name)
            content = source.read_bytes()
            require(hashlib.sha256(content).hexdigest() == sums[name], "Unexpected file " + name)
            entry = zipfile.ZipInfo(path)
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    with zipfile.ZipFile(output) as z:
        require(set(z.namelist()) == set(paths) and z.testzip() is None, "Archive check failed")
    print(output.name, len(names), digest(output))


def build(old, player, dev, out):
    require(not out.exists(), "Choose a new output directory")
    require(digest(old / PLAYER_SUMS) in BASE_SUMS, "Use a verified 2702 manifest")
    base = manifest(old, PLAYER_SUMS)
    release = manifest(player, PLAYER_SUMS)
    developer = manifest(dev, DEV_SUMS)
    # Existing installations can keep their historical notes. Never omit game files.
    retired = {f"CHANGELOG_{version}.md" for version in ("2601", "2602", "2603", "2701", "2702")}
    require(base.keys() - release.keys() == retired.intersection(base), "Unexpected removed files")
    check_input_abi(player / "bin")
    check_input_abi(dev / "bin_dev")
    changed = {k for k in release if k.startswith("bin/") or base.get(k) != release[k]}
    roots = {"IWP_PORT.md", "Start_IWP.cmd"}
    require(roots <= changed, "Missing launcher or port documentation")
    require(all(k.startswith(("bin/", "gamedata/")) or k in roots for k in changed), "Unexpected player files")
    require(all(k.startswith("bin_dev/") or k in {"fsgame_dev.ltx", "Start_IWP_Developer.cmd", "Developer_RU.txt"}
                for k in developer), "Unexpected developer files")
    release[PLAYER_SUMS] = digest(player / PLAYER_SUMS)
    changed.add(PLAYER_SUMS)
    developer[DEV_SUMS] = digest(dev / DEV_SUMS)
    require(not release.keys() & developer.keys(), "Overlapping packages")
    require(len(changed) == 43 and len(developer) == 42, "Unexpected 2703 file count")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "zips"
        stage.mkdir()
        archive(player, release, changed, stage / "EMISSION_2703_Player_x64.zip")
        archive(dev, developer, developer.keys(), stage / "EMISSION_2703_Developer_x64.zip")
        stage.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("old", "player", "dev", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    build(*(p.resolve() for p in (args.old, args.player, args.dev, args.out)))
