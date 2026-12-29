"""What the app writes: a car's own [sounds] files, or a numbered sound pack. No window code here."""
import re, shutil, struct
from pathlib import Path

import soundpack

BANKS = {"engine": "Engine", "exhaust": "Exhaust", "exhaust_1": "Exhaust, sports muffler",
         "exhaust_2": "Exhaust, semi-racing muffler", "exhaust_3": "Exhaust, racing muffler"}
# key: (name, does it loop)
EFFECTS = {"turbo": ("Turbo spool", True), "gear_whine": ("Gear whine", True), "blow_off": ("Blow-off valve", False),
           "backfire": ("Backfire", False), "backfire_2": ("Backfire, second pop", False)}
KEYS = list(BANKS) + list(EFFECTS)
GAME_READS = (".wav", ".flac", ".ogg", ".mp3")
MOST_SECONDS, MOST_BYTES = 20, 8 << 20
# (file, program) -> name: the effects all cars share
SHARED = {"gt4race2.ins": {11: "Turbo spool", 12: "Gear whine", 0: "Backfire", 5: "Backfire, second pop"},
          "gt4race.ins": {1: "Blow-off valve", 33: "Nitrous"}}


class Bank:
    """A slot of loops: [(revs, file)], its volume and its crossfade."""
    def __init__(self, loops=(), volume=24000, fade=0):
        self.loops, self.volume, self.fade = list(loops), volume, fade

    def files(self):
        files = {}
        for rpm, path in self.loops:
            if not rpm:
                soundpack.die(f"{Path(path).name}: type the revs it was recorded at")
            if rpm in files:
                soundpack.die(f"{Path(path).name} and {files[rpm].name} are both at {rpm} rpm")
            files[rpm] = Path(path)
        return files

    def build(self):
        return soundpack.build_bank(self.files(), self.volume, self.fade)


def ini_with_sounds(text, sounds):
    """A car file's text with these [sounds] keys set; everything else stays as it is."""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines, left, inside, end = text.splitlines(), dict(sounds), False, None
    for i, line in enumerate(lines):
        head = re.match(r"\s*\[([^\]]*)\]", line)
        if head:
            inside = head[1].strip().lower() == "sounds"
            if inside:
                end = i + 1
            continue
        if not inside:
            continue
        if line.strip():
            end = i + 1
        key = re.match(r"\s*(\w+)\s*=", line)
        if key and key[1].lower() in sounds:
            k = key[1].lower()
            left.pop(k, None)
            note = re.search(r"\s+;.*$", line)
            lines[i] = f"{k} = {sounds[k]}{note[0] if note else ''}"
    new = [f"{k} = {v}" for k, v in left.items()]
    if end is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines += ["[sounds]"] + new
    else:
        lines[end:end] = new
    return newline.join(lines) + newline


def write_effect(source, folder, key, fade):
    """Copy a recording the game reads as it is; make a WAV of any other. -> its file name"""
    source, loop = Path(source), EFFECTS[key][1]
    samples, rate = soundpack.read_audio(source)
    if len(samples) / rate > MOST_SECONDS:
        soundpack.die(f"{source.name} lasts {len(samples) / rate:.0f} seconds; the game takes up to {MOST_SECONDS}")
    fade = fade if loop else 0
    if source.suffix.lower() in GAME_READS and source.stat().st_size <= MOST_BYTES and not fade:
        out = folder / (key + source.suffix.lower())
        if not (out.exists() and out.samefile(source)):
            shutil.copyfile(source, out)
    else:
        out = folder / (key + ".wav")
        if fade:
            samples = soundpack.join_ends(samples, int(rate * fade / 1000))
        soundpack.write_wav(out, samples, rate)
    return out.name


def write_car(mod, banks, effects, car_file=None, prefix=""):
    """banks {key: Bank}, effects {key: (file, fade)} -> the [sounds] text. Nothing is written when a bank is wrong."""
    built = {}
    for key, bank in banks.items():
        print(f"{BANKS[key]}:")
        built[key] = bank.build()
    where = f"sounds/{prefix}" if prefix else "sounds"
    folder = Path(mod) / where
    folder.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for key, data in built.items():
        (folder / f"{key}.engn").write_bytes(data)
        sounds[key] = f"{where}/{key}.engn"
    for key, (source, fade) in effects.items():
        sounds[key] = f"{where}/{write_effect(source, folder, key, fade)}"
    sounds = {k: sounds[k] for k in KEYS if k in sounds}
    if car_file:
        car_file = Path(car_file)
        old = car_file.read_bytes()
        new = ini_with_sounds(old.decode("utf-8"), sounds).encode("utf-8")
        backup = car_file.with_name(car_file.name + ".bak")
        if not backup.exists():
            backup.write_bytes(old)
        car_file.write_bytes(new)
    return "[sounds]\n" + "".join(f"{k} = {v}\n" for k, v in sounds.items())


def write_numbered(mod, number, banks, name):
    """The files of a sound_id: the engine's, and the exhaust's for each muffler with and without a turbo."""
    if not 1 <= number <= 65535:
        soundpack.die("the sound number must be 1 to 65535")
    built = {}
    for key, bank in banks.items():
        print(f"{BANKS[key]}:")
        built[key] = bank.build()
    if any(k.startswith("exhaust_") for k in built) and "exhaust" not in built:
        soundpack.die("a muffler's exhaust also needs the plain Exhaust, for the cars without that muffler")
    mod, files = Path(mod), {}
    if "engine" in built:
        files["engine"] = built["engine"]
    if "exhaust" in built:
        for n in range(4):
            data = built.get(f"exhaust_{n}", built["exhaust"])
            files[f"normal{n}"] = files[f"turbo{n}"] = data
    for folder, data in files.items():
        out = mod / "files" / "sound" / folder / f"{number:05d}"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    ini = mod / "mod.ini"
    if not ini.exists():
        clean = " ".join(name.split()) or mod.name
        ini.write_text(f"[mod]\nname = {clean}\nversion = 1.0\nauthor = \ndescription = \npriority = 10\n", encoding="utf-8")
    return f"[powertrain]\nsound_id = {number}\n"


def programs(path):
    """The shared effects of a .ins bank this app can replace -> {program: name}"""
    d = Path(path).read_bytes()
    if d[:4] != b"INST" or d[0x2C:0x30] != b"SShd":
        soundpack.die(f"{Path(path).name} is not an effect bank of the game")
    known = SHARED.get(Path(path).name.lower())
    if not known:
        soundpack.die("open gt4race.ins or gt4race2.ins, with its name as the disc has it")
    return known


def zip_mod(mod, out):
    """The mod's folder as one ZIP with the folder at its top, as the game installs it."""
    import zipfile
    mod, out = Path(mod), Path(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(mod.rglob("*")):
            if p.is_file() and p.resolve() != out.resolve() and p.suffix != ".bak":
                z.write(p, Path(mod.name) / p.relative_to(mod))
    return out
