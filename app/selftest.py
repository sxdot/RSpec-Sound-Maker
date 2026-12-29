"""What the built app checks of itself, on each system: its ffmpeg, its window, and the files it writes."""
import hashlib, io, math, struct, subprocess, time, traceback, zipfile
from pathlib import Path

import export, forza_dlc, soundpack


def tone(path, hz, seconds=0.5, rate=44100):
    n = round(rate * seconds)
    hz = round(hz * seconds) / seconds           # whole waves: it loops
    soundpack.write_wav(path, [0.5 * math.sin(2 * math.pi * hz * i / rate) for i in range(n)], rate)
    return path


def pitch(samples, rate):
    ups = sum(1 for a, b in zip(samples, samples[1:]) if a < 0 <= b)
    return ups * rate / len(samples)


def package(path, name, files):
    """A small Xbox 360 package, as Forza's DLC: a header, then 4 KB blocks with a table of their hashes before every 170."""
    listing, blocks = bytearray(), [b""]
    parents = {}
    for full, data in files.items():
        up = -1
        for part in full.split("/")[:-1]:
            if (up, part) not in parents:
                parents[up, part] = len(listing) // 64
                listing += part.encode().ljust(40, b"\0") + bytes([len(part) | 128]) + bytes(9) + struct.pack(">hIII", up, 0, 0, 0)
            up = parents[up, part]
        last, first = full.split("/")[-1], len(blocks)
        blocks += [data[i:i + 4096].ljust(4096, b"\0") for i in range(0, len(data), 4096)]
        listing += (last.encode().ljust(40, b"\0") + bytes([len(last)]) + bytes(6) + first.to_bytes(3, "little")
                    + struct.pack(">hIII", up, len(data), 0, 0))
    assert len(listing) <= 4096 and 170 < len(blocks) < 340
    blocks[0] = bytes(listing.ljust(4096, b"\0"))
    head = bytearray(0xB000)
    head[:4], head[0x340:0x344], head[0x37B] = b"LIVE", struct.pack(">I", 0xAD0E), 1
    head[0x37C:0x37E] = b"\1\0"
    head[0x411:0x411 + 2 * len(name)] = name.encode("utf-16-be")
    out = bytes(head)
    for g in range(0, len(blocks), 170):
        group = blocks[g:g + 170]
        out += bytes(4096) if g else b""         # the table of tables stands before the second group
        out += b"".join(hashlib.sha1(b).digest() + b"\x80" + (g + i + 1).to_bytes(3, "big") for i, b in enumerate(group)).ljust(4096, b"\0")
        out += b"".join(group)
    path.write_bytes(out)


def run(app, win, out):
    out.mkdir(parents=True, exist_ok=True)
    log = open(out / "self-test.log", "w", encoding="utf-8")

    def say(text):
        log.write(text + "\n"), log.flush()

    def wait():
        end = time.time() + 120
        while win.job:
            app.processEvents(), time.sleep(0.01)
            assert time.time() < end, "took over two minutes"
        app.processEvents()
        assert not win.errors, win.errors

    try:
        win.quiet = True
        say(f"ffmpeg: {soundpack.FFMPEG}")
        found = subprocess.run([soundpack.FFMPEG, "-hide_banner", "-decoders"], capture_output=True, text=True, **soundpack.QUIET).stdout
        for d in ("xma2", "flac", "vorbis", "mp3", "aac"):
            assert f" {d} " in found, f"ffmpeg has no {d}"
        src = out / "source with spaces é"
        loops = [(r, str(tone(src / f"a_{r:05d}.wav", r / 10))) for r in (1000, 3000, 6000)]
        mod = out / "my_car"
        (mod / "cars").mkdir(parents=True, exist_ok=True)
        (mod / "mod.ini").write_text("[mod]\nname = Test\n", encoding="utf-8")
        (mod / "cars" / "test_car.ini").write_text("[car]\nname = Tést\n\n[sounds]\nturbo = old.wav ; mine\n\n[tires]\ngrip_pct = 105\n", encoding="utf-8")
        win.show()
        make = win.make
        for k in ("engine", "exhaust", "exhaust_3"):
            make.banks[k].table.set_loops(loops)
        make.effects["turbo"].path.setText(str(tone(src / "spool.wav", 800)))
        make.effects["backfire"].path.setText(str(tone(src / "pop.wav", 200, 0.2)))
        make.folder.setText(str(mod))
        assert make.car.currentData(), "the car file was not found"
        app.processEvents()
        assert win.grab().save(str(out / "make.png"))
        make.save(), wait()
        ini = (mod / "cars" / "test_car.ini").read_text(encoding="utf-8")
        say(ini)
        for line in ("name = Tést", "turbo = sounds/turbo.wav ; mine", "engine = sounds/engine.engn", "exhaust_3 = sounds/exhaust_3.engn",
                     "backfire = sounds/backfire.wav", "[tires]\ngrip_pct = 105"):
            assert ini.count(line) == 1, line
        assert ini.index("backfire =") < ini.index("[tires]")
        for k in ("engine", "exhaust", "exhaust_3"):
            d, layers = soundpack.parse_bank(mod / "sounds" / f"{k}.engn")
            assert [l["rpm"] for l in layers] == [1000, 3000, 6000]
            for l in layers:                     # each loop comes back at its own pitch
                s, at = soundpack.decode(d, l["at"])
                assert at is not None and abs(pitch(s[at:], l["rate"]) - l["rpm"] / 10) < 4, l
        export.zip_mod(mod, out / "my_car.zip")

        for w in make.effects.values():
            w.path.clear()
        make.numbered.setChecked(True)
        make.folder.setText(str(out / "numbered")), make.number.setValue(61234)
        make.save(), wait()
        assert "sound_id = 61234" in win.last_saved
        assert sorted(p.parent.name for p in (out / "numbered/files/sound").rglob("61234")) == sorted(["engine"] + soundpack.VARIANTS)

        win.list.setCurrentRow(1)
        win.load.open(mod / "sounds" / "engine.engn"), wait()
        assert [r for r, _ in win.load.table.loops()] == [1000, 3000, 6000]
        app.processEvents()
        assert win.grab().save(str(out / "import.png"))
        # A DLC pack, with the sounds as files and in a ZIP
        bank, big = (mod / "sounds" / "engine.engn").read_bytes(), bytes(range(256)) * 2800
        inside = "Media/DLCZips/1/Media/audio/cars/"
        package(out / "pack", "Test Pack", {"Media/DLCZips/1.zip": big, inside + "Engines/Soundbanks/LOD1/b_Exh.fsb": bank,
                                            inside + "Engines/Soundbanks/LOD2/b_Exh.fsb": bank, inside + "Turbos/a.fsb": bank})
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("media/audio/cars/Engines/Soundbanks/LOD1/c.fsb", bank), f.writestr("big", big)
        package(out / "zipped", "Zipped", {"Media/DLCZips/1.zip": z.getvalue()})
        for pack, names in (("pack", ["a.fsb", "b_Exh.fsb"]), ("zipped", ["c.fsb"])):
            win.load.open(out / pack), wait()
            assert [win.load.inside.itemText(i) for i in range(win.load.inside.count())] == names
            win.load.inside.setCurrentIndex(len(names) - 1), wait()
            assert not win.load.inside_row.isHidden() and names[-1] in win.load.title.text(), win.load.title.text()
            assert [r for r, _ in win.load.table.loops()] == [1000, 3000, 6000]
            win.load.inside.setCurrentIndex(0), wait()
        app.processEvents()
        assert win.grab().save(str(out / "pack.png"))
        bad = bytearray((out / "pack").read_bytes())
        bad[-5000] ^= 1
        (out / "bad").write_bytes(bad)
        found = dict(forza_dlc.sounds(forza_dlc.Package(out / "bad")))
        try:
            found["a.fsb"]()
            raise AssertionError("a damaged pack was not noticed")
        except ValueError:
            pass
        win.load.open(mod / "sounds" / "engine.engn"), wait()
        assert win.load.inside_row.isHidden()
        win.load.use.setCurrentIndex(1), win.load.send()
        assert make.banks["exhaust"].table.rowCount() == 3
        make.banks["engine"].table.item(1, 0).setText("1000")
        make.save()
        while win.job:
            app.processEvents(), time.sleep(0.01)
        app.processEvents()
        assert win.errors and "both at 1000 rpm" in win.errors[0], win.errors
        for i, n in ((2, "shared"), (3, "help")):
            win.list.setCurrentRow(i), app.processEvents()
            win.grab().save(str(out / f"{n}.png"))
        say("PASS")
        return 0
    except BaseException:
        say("FAIL\n" + traceback.format_exc())
        return 1
    finally:
        log.close()
