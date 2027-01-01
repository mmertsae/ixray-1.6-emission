"""Read-only regression check for the separate IWP HUD model and animation archives."""
from io import BytesIO
from math import dist, isclose
from pathlib import Path
import argparse
import struct


def chunks(data):
    pos = 0
    while pos < len(data):
        key, size = struct.unpack_from("<II", data, pos)
        pos += 8
        if pos + size > len(data):
            raise ValueError("Truncated chunk %d" % key)
        yield key, data[pos:pos+size]
        pos += size


def read(stream, fmt):
    return struct.unpack("<"+fmt, stream.read(struct.calcsize("<"+fmt)))


def name(stream):
    buffer = bytearray()
    while True:
        c = stream.read(1)
        if not c:
            raise ValueError("Unterminated string")
        if c == b"\x00":
            return buffer.decode("latin1").lower()
        buffer.extend(c)


def model(path):
    data = dict(chunks(path.read_bytes()))
    s = BytesIO(data[13])
    bones = set()
    for _ in range(read(s, "I")[0]):
        bones.add(name(s))
        name(s)
        read(s, "15f")
    s = BytesIO(data[24])
    refs = [name(s).split("\\")[-1] for _ in range(read(s, "I")[0])]
    return bones, refs


def motions(path):
    data = dict(chunks(path.read_bytes()))
    s = BytesIO(data[15])
    blocks = dict(chunks(data[14]))
    version, count = read(s, "HH")
    assert version == 4, path
    bones = {}
    for _ in range(count):
        name(s)
        for _ in range(read(s, "H")[0]):
            label = name(s)
            bones[read(s, "I")[0]] = label
    order = [bones[i] for i in range(len(bones))]
    for _ in range(read(s, "H")[0]):
        clip = name(s)
        _, _, index, speed, *_ = read(s, "IHH4f")
        marks = {}
        for _ in range(read(s, "I")[0]):
            key = s.readline().strip().decode("latin1")
            marks[key] = [read(s, "ff") for _ in range(read(s, "I")[0])]
        motion = BytesIO(blocks[index+1])
        name(motion)
        frames = read(motion, "I")[0]
        assert frames > 0 and speed > 0, (path, clip)
        yield order, clip, marks, frames, speed, motion
    assert not s.read(), path


def translations(stream, bones, count):
    for bone in bones:
        flags = read(stream, "B")[0]
        stream.seek(8 if flags & 2 else 4+count*8, 1)
        if flags & 1:
            stream.seek(4, 1)
            packed = [read(stream, "3h" if flags & 4 else "3b") for _ in range(count)]
            scale, mean = read(stream, "3f"), read(stream, "3f")
            yield bone, [tuple(x*s+m for x,s,m in zip(row, scale, mean)) for row in packed]
        else:
            yield bone, [read(stream, "3f")] * count


def verify(animations, models):
    skeletons = {}
    shots = set()
    releases = {}
    clips = 0
    pkm_reload = False
    attacks = {}
    for path in sorted(animations.rglob("*.omf")):
        key = path.stem.lower()
        assert key not in skeletons, path
        for bones, clip, marks, frames, speed, stream in motions(path):
            skeletons[key] = set(bones)
            clips += 1
            if key == "wpn_pkm_hud_animation" and clip.startswith("pkm_shoot"):
                tracks = dict(translations(stream, bones, frames))
                case = tracks["gilza"][1]
                link = tracks["holder"][1]
                assert dist(case, (-.028,.015,-.091)) < .001, (clip, case)
                assert dist(link, (-.018,.062,-.023)) < .001, (clip, link)
                assert isclose(1 / (30*speed), .017, abs_tol=.0005)
                shots.add(clip)
            if key == "wpn_hand_pkm_hud_animation" and clip == "pkm_reload":
                assert isclose(marks["Right"][0][0]/speed, 7.044, abs_tol=.001)
                pkm_reload = True
            if clip in ("knife_kick1", "knife_kick2") and "l_clavicle" in bones:
                contact = marks["Left"][0][0]
                recovery = marks["Right"][0][0]
                assert 0 < contact < recovery < frames/30 and isclose(speed, 1.1, abs_tol=.001)
                attacks[clip] = (round(contact, 2), round(recovery, 2))
            if clip.endswith("_hand_holster"):
                assert not marks.get("Left"), clip
                arm = dict(translations(stream, bones, frames))["l_clavicle"]
                frame = next(i for i, point in enumerate(arm) if dist(point, arm[-1]) < .005)
                releases[clip.split("_")[0]] = frame
    assert len(shots) == 8 and pkm_reload, shots
    assert attacks == {"knife_kick1": (.26, .55), "knife_kick2": (.48, .85)}, attacks
    assert {"wpn_body", "bolt", "bolt1", "shell"} <= skeletons["wpn_mdr_hud_animation"]
    expected = dict(beretta=11, deagle=11, hpsa=11, taurus=11, rsh12=14, knife=0)
    assert len(releases) == 18 and expected.keys() <= releases.keys()
    for key, frame in releases.items():
        assert frame == expected.get(key, 9), (key, frame)
    files = sorted(models.rglob("*.ogf"))
    assert files, "Provide the separate HUD models folder"
    for path in files:
        bones, refs = model(path)
        assert refs, path
        for ref in refs:
            assert ref in skeletons and skeletons[ref] <= bones, (path, ref)
    print(f"PASS {len(files)} OGF, {len(skeletons)} OMF, {clips} clips, "
          f"{len(shots)} PKM shots, MDR bones, PKM reload, both knife attacks and {len(releases)} detector clips")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("animations", type=Path)
    parser.add_argument("models", type=Path)
    args = parser.parse_args()
    verify(args.animations, args.models)
