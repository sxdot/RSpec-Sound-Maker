# R-Spec Sound Maker

Makes car sounds for [GT4 R-Spec (GT4 SpecII Revisited)](https://github.com/sxdot/GT4-SpecII-Revisited), on Linux, Windows
and macOS. The built app needs neither Python nor ffmpeg.

**[Download](https://github.com/sxdot/RSpec-Sound-Maker/releases)** · **[Guide](docs/guide.md)**: from Forza discs and DLC to a finished sound pack

- **Make a sound**: loops with their revs for the engine, the exhaust and each muffler, and the turbo, gear, blow-off and
  backfire recordings. Saves one car's `[sounds]` (GT4 R-Spec 1.2.0 or later), into the car's file if you like, or a numbered
  `sound_id` for every version. Packs the mod as a ZIP.
- **Import**: loops out of Xbox 360 Forza `.fsb` files and DLC packs, and the game's own banks.
- **Every car's effects**: replaces a sound in `gt4race.ins` or `gt4race2.ins`.

The builds are not signed. Windows: **More info → Run anyway**. macOS: open it once, then **System Settings → Privacy &
Security → Open Anyway**.

## From source

`pip install -r app/requirements.txt`, then `python app/app.py`.

`soundpack.py` does the same work on the command line. It needs Python 3.9 or later and ffmpeg; `python soundpack.py -h` lists
its commands. `forza_dlc.py` copies the car sounds out of Xbox 360 Forza DLC packages.

`.github/workflows/build.yml` builds the app on each system. Each build runs `--self-test DIR`, which makes sounds, reads them
back and leaves a log and pictures of the window in `DIR`.

## License

MIT, see [LICENSE](LICENSE). The built app also contains [programs and libraries of others](app/LICENSES.txt).
