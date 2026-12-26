"""Select a bounded, reproducible sample from the local macOS MIDI collection."""
import collections
import itertools
import json
import os
from pathlib import Path
import random
import re
import stat
import sys


def scopes():
    for root in ("5万Loop节奏/Midi", "75204个鼓软音源的节奏MIDI工程文件"):
        for child in sorted((ROOT / root).iterdir()):
            if child.is_symlink() or not child.is_dir():
                continue
            if re.search(r"funk", child.name, re.I):
                yield child, "funk", "Toontrack/" + child.name.split("@")[-1], False
            elif re.search(r"jazz", child.name, re.I):
                yield child, "jazz", "Toontrack/" + child.name.split("@")[-1], False

    for role in ("Grooves", "Fills"):
        root = ROOT / "【鼓类】 BFD Drums Midi" / role
        for child in sorted(root.iterdir()):
            if child.is_symlink() or not child.is_dir():
                continue
            style = "funk" if "funk" in child.name.lower() else "jazz" if re.search(
                r"jazz|bebop", child.name, re.I
            ) else "control"
            yield child, style, "BFD", False
    for path, style, source, label_files in (
        ("117首爵士JAZZ音乐", "jazz", "Jazz songs", False),
        ("121首blues音乐", "blues", "Blues templates", False),
        ("118389首出自国外大师的midi音乐/CountryMusic/Blues", "blues", "Blues songs", False),
        ("150000个MIDI文件/CountryMusic/Blues", "blues", "Blues songs", False),
        ("1364个midi节奏模板", "control", "Rhythm templates", True),
        ("【鼓类】 1350个风格多样的鼓loop", "control", "Rhythm templates", True),
        ("【鼓类】电鼓Battery Library_MIDI files", "control", "Battery", True),
    ):
        yield ROOT / path, style, source, label_files


def electronic_scopes():
    packs = ROOT / "75204个鼓软音源的节奏MIDI工程文件"
    bfd = ROOT / "【鼓类】 BFD Drums Midi" / "Grooves"
    return (
        (packs / "910@DRUM N BASS MODULAR", "drumAndBass", "Toontrack/DnB", 10),
        (bfd / "d+b_A", "drumAndBass", "BFD", 10),
        (bfd / "d+b_B", "drumAndBass", "BFD", 10),
        (packs / "910@SPEED GARAGE", "speedGarage", "Toontrack/SpeedGarage", 30),
        (packs / "910@BREAKBEATS", "breakbeatHouse", "Toontrack/Breakbeats", 10),
        (packs / "910@BREAKBEAT HOUSE", "breakbeatHouse", "Toontrack/BreakbeatHouse", 10),
        (bfd / "retrobreaks", "breakbeatHouse", "BFD", 10),
    )


def candidates(selected_scopes):
    for base, default_style, source, label_files in selected_scopes:
        for folder, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and
                             not (Path(folder) / d).is_symlink())
            for name in sorted(files):
                if name.startswith(".") or Path(name).suffix.lower() not in (".mid", ".midi"):
                    continue
                path = Path(folder) / name
                relative = str(path.relative_to(ROOT))
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    continue
                style = default_style
                if label_files and re.search(r"funk", name, re.I):
                    style = "funk"
                elif label_files and re.search(r"jazz|bebop", name, re.I):
                    style = "jazz"
                role = "fill" if re.search(r"fill", str(path.relative_to(base.parent)), re.I) else "regular"
                if re.search(r"template|song", source, re.I):
                    role = "arrangement"
                available = not info.st_flags & 0x40000000 and bool(info.st_blocks)
                if info.st_size == 0:
                    available = False
                yield dict(path=relative, style=style, source=source, role=role,
                           size=info.st_size, mtime=info.st_mtime_ns, available=available)


def variation_bucket(row):
    parts = Path(row["path"]).parts
    stem = Path(parts[-1]).stem.lower()
    if row["source"] == "Blues templates":
        stem = re.sub(r"-\d+-[a-g][b#]?$", "", stem, flags=re.I)
    elif row["source"] != "Blues songs":
        stem = re.sub(r"[ _-]*\d+$", "", stem)
    return row["source"], row["role"], "/".join(parts[1:-1]), stem


def select(rows, cap, rng):
    by_source = collections.defaultdict(lambda: collections.defaultdict(list))
    for row in rows:
        by_source[row["source"]][variation_bucket(row)].append(row)
    queues = {}
    for source, groups in sorted(by_source.items()):
        buckets = list(groups.values())
        rng.shuffle(buckets)
        for bucket in buckets:
            rng.shuffle(bucket)
        queues[source] = collections.deque(
            row for level in itertools.zip_longest(*buckets) for row in level if row
        )
    while queues and cap:
        for source in list(queues):
            yield queues[source].popleft()
            cap -= 1
            if not queues[source]:
                del queues[source]
            if not cap:
                return


if __name__ == "__main__":
    ROOT = Path(sys.argv[1]).resolve()
    if not ROOT.is_dir():
        raise SystemExit("MIDI root is unavailable")
    rng = random.Random(42)
    if len(sys.argv) > 2 and sys.argv[2] == "--electronic-spot-check":
        records = []
        sample = []
        for base, style, source, cap in electronic_scopes():
            rows = list(candidates([(base, style, source, False)]))
            records.extend(rows)
            pool = [row for row in rows if row["available"] and row["size"] <= 2097152]
            sample.extend(rng.sample(pool, min(cap, len(pool))))
        json.dump(dict(root=str(ROOT), seed=42, inventory=records, sample=sample),
                  sys.stdout, ensure_ascii=False)
        sys.exit(0)
    records = sorted(candidates(scopes()), key=lambda row: row["path"])
    sample = []
    for style, cap in (("funk", 800), ("jazz", 800), ("blues", 200), ("control", 200)):
        pool = [row for row in records if row["style"] == style and row["available"] and row["size"] <= 2097152]
        sample.extend(select(pool, cap, rng))
    # Backfill an undersubscribed style with controls up to the total budget.
    shortfall = 2000 - len(sample)
    if shortfall:
        chosen = {row["path"] for row in sample}
        sample.extend(select(
            [row for row in records if row["style"] == "control" and row["available"]
             and row["size"] <= 2097152 and row["path"] not in chosen], shortfall, rng
        ))
    json.dump(dict(root=str(ROOT), seed=42, inventory=records, sample=sample), sys.stdout, ensure_ascii=False)
