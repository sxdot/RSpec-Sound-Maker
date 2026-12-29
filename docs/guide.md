# R-Spec Sound Maker guide

This guide goes from an empty folder to a car with its own engine, exhaust and turbo sound in GT4 R-Spec. The sounds come from
your own recordings, or from your own copies of the Xbox 360 Forza games: the discs and their DLC.

1. [Install the app](#install-the-app)
2. [Get the sounds off a Forza disc](#get-the-sounds-off-a-forza-disc)
3. [Get the sounds out of Forza DLC](#get-the-sounds-out-of-forza-dlc)
4. [Find the right file](#find-the-right-file)
5. [Import the loops](#import-the-loops)
6. [Finish the sound](#finish-the-sound)
7. [Save it](#save-it)
8. [Install and test it](#install-and-test-it)
9. [Change a sound for every car](#change-a-sound-for-every-car)
10. [Fix problems](#fix-problems)

## Install the app

Download the file for your system from the [releases page](https://github.com/sxdot/RSpec-Sound-Maker/releases) and unpack it.
You don't need Python or ffmpeg for the app itself.

| System | File | Start it |
|---|---|---|
| Linux | `rspec-sound-maker-linux-x86_64.tar.gz` | run `R-Spec Sound Maker` in the unpacked folder |
| Windows | `rspec-sound-maker-windows-x64.zip` | open `R-Spec Sound Maker.exe`; if Windows warns you, **More info → Run anyway** |
| Mac, Apple Silicon | `rspec-sound-maker-macos-apple-silicon.zip` | open the app once, then **System Settings → Privacy & Security → Open Anyway** |
| Mac, Intel | `rspec-sound-maker-macos-intel.zip` | the same |

Keep the unpacked folder together: the app needs the files beside it.

## Get the sounds off a Forza disc

You need an image (`.iso`) of your own disc. Forza Motorsport 2, 3 and 4 and Forza Horizon 1 and 2 for the Xbox 360 all work. For
a game with two discs, use disc 1, the play disc. Disc 2 of Motorsport 3 holds car packs instead: unpack it with `extract-xiso`, then
treat its `Content` folder as [DLC](#get-the-sounds-out-of-forza-dlc).

An ordinary ZIP or ISO program shows only a small video on these discs, so use one of these free tools.

**extract-xiso** (Windows, Linux, macOS) unpacks the whole disc. Get it from
[its releases page](https://github.com/XboxDev/extract-xiso/releases), put it beside the image, open a terminal there and run:

```bash
extract-xiso -x forza4.iso -d forza4
```

On Linux and macOS you may have to write `./extract-xiso`. Leave as much free space as the image takes.

**xdvdfs** (Windows, Linux) copies only the car sounds, which takes seconds and under 100 MB for Motorsport 4. Get it from
[its releases page](https://github.com/antangelo/xdvdfs/releases):

```bash
xdvdfs copy-out forza4.iso /media/audio/cars forza4_sounds
```

The car sounds are in `media/audio/cars`:

| Folder in `media/audio/cars` | What it has |
|---|---|
| `Engines/Soundbanks/LOD1` | engines and exhausts |
| `Engines/Soundbanks/Burbles` | exhaust pops, for backfires (not in Motorsport 2) |
| `Turbos` | turbo spool and blow-off valves |
| `SuperChargers` | supercharger whine |
| `Transmissions` | gear whine and shifts |

Motorsport 2 also has a `LOD2` folder. Those are shorter copies: use `LOD1`.

## Get the sounds out of Forza DLC

Opening DLC packs in the app needs Sound Maker 1.1.0 or later.

Car packs often bring engines that are not on the disc, such as the Audi R15 diesel in Motorsport 3's Stig's Garage pack.

**Find the packages.** A DLC pack is one large file, usually with a long name of letters and digits and no ending. It sits in a
folder like this:

```
Content/0000000000000000/4D530910/00000002/
```

The third folder is the game:

| Game | Folder |
|---|---|
| Motorsport 2 | `4D5307EA` |
| Motorsport 3 | `4D53084D` |
| Motorsport 4 | `4D530910` |

If your download is a ZIP or RAR, unpack that first.

**Open a pack in the app.**

1. Open **Import**, press **Open a file…** and choose the pack.
2. Pick a file in **Sound file in this pack**. Each opens by itself in a few seconds.
3. Go on as with a file from a disc, under [Import the loops](#import-the-loops).

![The Import page with a Motorsport 4 DLC pack open](images/dlc.png)

Packs are only read, never changed. Track packs have no car sounds, and the app tells you so.

**Copy the sounds out of many packs at once.** This is optional. The script
[`forza_dlc.py`](https://raw.githubusercontent.com/sxdot/RSpec-Sound-Maker/main/forza_dlc.py) (right-click, **Save link as**) needs
[Python](https://www.python.org/downloads/) 3.9 or later:

```bash
python3 forza_dlc.py "My DLC folder" dlc_sounds
```

On Windows, write `py` instead of `python3`. `dlc_sounds` then has a folder for each pack, with its `.fsb` files inside.

Horizon 1 and 2 DLC has not been tried.

## Find the right file

**Motorsport 2** has one file per car, with the engine and exhaust together. `HON_S2000_00_112205_4S2.fsb` is the Honda S2000.

**Motorsport 3 and 4 and Horizon** have files per engine, and several cars can share one:

| File ends in | What it is | Use it for |
|---|---|---|
| `_Exh` | exhaust | Exhaust |
| `_EngAmb` | engine, from outside | Engine |
| `_Int` | engine, from inside the car | Engine, if you like it better than `_EngAmb` |

The name starts with the number of cylinders, then usually `N` for no turbo or `T` for turbo, then the engine or car:

- `8T1_F40_Exh` is the exhaust of a turbo V8, the Ferrari F40's.
- `4N0_K20_Exh` is Honda's K20 four-cylinder.
- `2RN2_RX8_Exh` is the RX-8's two-rotor engine.

If your car has no file of its own, pick one with the same number of cylinders and the same kind of engine.

## Import the loops

Forza's sounds are ready to use: each file holds short loops, each recorded at steady revs.

![The Import page with an F40 exhaust open](images/import.png)

1. Open **Import** and press **Open a file…**. Choose the `_Exh` file.
2. In **Show**, pick one set of loops:

   | Set | What it is |
   |---|---|
   | `ExhL` or `Exh0` | the exhaust |
   | `ExhR` | the exhaust's right side; the game plays one side, so choose `ExhL` or `ExhR` |
   | `EngB`, `EngA` | the engine |
   | `IntakeChuff` | one extra intake noise; leave it out |

3. Leave **Correct the revs in the names** as the app sets it. Motorsport 3, 4 and Horizon loops play 8% lower than their names
   say. Motorsport 2's don't.
4. Select a row and press **Play** to hear it.
5. Set **Use as** to **Exhaust** and press **Use**. With no rows selected, it takes the whole set.
6. Do the same with the `_EngAmb` file, used as **Engine**. With a Motorsport 2 file, choose the other set from the same file.

For a turbo, blow-off, gear whine or backfire, open that file, select **one** row, choose what it is for and press **Use**.

**Save as WAV files…** keeps the loops, so you can edit them in a program such as Audacity.

### Your own recordings

Skip Import and use **Add files…** under **Make a sound**, or drop the files on the list. Record the engine at steady revs, not while
revving up, and cut one loop of 0.7 to 2 seconds for each speed. Put the revs last in the name, such as `exhaust_03000.wav`, and the
app fills them in.

## Finish the sound

![The exhaust's loops under Make a sound](images/make.png)

1. Open **Make a sound** and look at **Engine** and **Exhaust**. Each needs loops from idle to about the rev limit; 6 to 15 sound
   best.
2. Check the revs. Double-click a number to change it. A wrong number makes the car sound too high or too low there.
3. Press **Play from idle to top** to hear the whole range.
4. Set the volume. Forza's loops can be louder than the game's own cars, so start near 14000 for the engine and 17000 for the exhaust.
5. If a loop clicks each time it repeats, set **Smooth the loop's join** to 40 ms. Forza's loops don't need it.

**The exhaust carries the car's character.** It follows the throttle and almost disappears when you lift off, while the engine sound stays.

The next tab has the other sounds. All are optional, and one left empty keeps the car's usual sound.

![The turbo, gear, blow-off and backfire sounds](images/effects.png)

| Sound | Good Forza source | Good to know |
|---|---|---|
| Turbo spool | a `turbo1_loop` or `turbo2mod_loop` in `Turbos` | only for a car with a turbo |
| Gear whine | a sound with `Trans_gear2` in its name, in `Transmissions` | works with any gearbox |
| Blow-off valve | a sound with `BlowOff`, `Blowoff` or `bov` in its name, in `Turbos` | only for a car with a turbo |
| Backfire | the pops in `Burbles` | the game decides when it pops; a weak car never does |

**Other mufflers** can hold a different exhaust for the sports, semi-racing and racing muffler. Leave them empty to use the same
exhaust for all.

## Save it

Choose how the car gets the sound:

| | One car's own sounds | A numbered sound |
|---|---|---|
| Game version | GT4 R-Spec 1.2.0 or later | every version |
| Sounds | all of them | engine and exhaust only |
| Good for | a sound inside one car mod | a sound pack that several cars share |
| Online | other players on 1.2.0 or later hear it | other players must install it too |

### Into a car mod

1. Choose **One car's own sounds**.
2. For **Mod folder**, choose the car mod's folder, the one with `mod.ini` in it.
3. For **Car file to change**, choose the car. The app adds the sounds to that file and keeps the old one as `.bak`.
4. If the mod has several cars, type a short **Subfolder** name for each, or their sounds replace each other.
5. Press **Save the sounds**.

### As a sound pack

1. Choose **A numbered sound**.
2. For **Mod folder**, choose a new, empty folder named after your pack. The app makes the `mod.ini` for you.
3. Pick a **Sound number** from 61000 to 65000. Two packs with the same number replace each other, so avoid easy ones like 61000.
4. Press **Save the sounds**.
5. Add the two lines the app shows to the file of each car that should use the sound, `cars/<label>.ini` in its mod:

   ```ini
   [powertrain]
   sound_id = 61234
   ```

   If the file already has a `[powertrain]` section, add only the second line there.

Using a number from the game's disc instead changes that sound for every car that has it. The RX-8's is 60008.

You can open `mod.ini` in a text editor to fill in the author and description.

## Install and test it

1. Press **Pack the mod as a ZIP…**.
2. Drop the ZIP on the game's window, or use **Settings → Mods → Install a mod**.
3. Drive the car once in the chase view and once from inside. **Your own turbo and blow-off are heard only from inside the car.**

Sounds from other games are copyrighted. Keep them for your own use, or publish them at your own risk.

## Change a sound for every car

The turbo, gear whine, blow-off, backfire and nitrous sounds can also be replaced for all cars at once. This works in every version.

1. Copy the game's file off your own disc with the tool that comes with the game. Some installs name it `gt4tool-specii`.

   ```bash
   gt4tool extract game.iso sound/gt4race2.ins work
   ```

   `gt4race2.ins` has the turbo spool, gear whine and backfires. `gt4race.ins` has the blow-off and nitrous.
2. In the app, open **Every car's effects** and choose that file, the sound to replace and your sound.
3. Press **Save the changed file…** and save it as `files/sound/gt4race2.ins` in your mod's folder, under the same name as the original.
4. To change a second sound in the same file, open the file you just saved, or the first change is lost.

If two mods bring the same file, the one higher in the game's Mods list wins.

## Fix problems

| Problem | Try this |
|---|---|
| The ISO shows only a video or a few files | Use `extract-xiso` or `xdvdfs`, not a ZIP or ISO program |
| The app says a pack "is not an Xbox 360 Forza .fsb, a Forza DLC pack…" | Unpack the ZIP or RAR first, and choose the large file with the long name |
| "damaged at block…" | The package is incomplete; copy or download it again |
| Loops are called `unnamed` and have no revs | A few Motorsport 3 files lost their names. Use the same engine from Motorsport 4 or Horizon |
| "are both at … rpm" when saving | Two loops have the same revs, often from mixing `ExhL` and `ExhR`. Remove one set |
| The car has its old sounds | `[sounds]` needs GT4 R-Spec 1.2.0 or later. Also check that the mod is on |
| The car has no engine sound | The number in `sound_id` has no files: turn the sound pack on, or check the number |
| A repeating click | Set **Smooth the loop's join** to 40 ms |
| The pitch jumps while accelerating | A loop has wrong revs, or there are too few loops |
| No turbo or blow-off | Switch to a view from inside the car, and check that the car has a turbo |
| The car is too loud | Lower both volumes by the same share. Times 0.7 is 3 dB quieter |

The game's log, `gt4r.log` in its data folder, names any sound file it could not read.

For how the sound files work inside, and for the command-line tool, see
[Making soundpacks for SpecII Revisited](https://claude.ai/artifact/DM8MzkyoHPdngNjKDS5peU).
