#!/usr/bin/env python3
"""R-Spec Sound Maker: soundpack.py with a window. `app.py --self-test DIR` checks itself and leaves a log and pictures there."""
import array, contextlib, io, os, re, sys, tempfile, traceback
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import soundpack
import forza_dlc
import export

from PySide6.QtCore import QBuffer, QIODevice, QObject, QRunnable, QSettings, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink, QMediaDevices
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QRadioButton, QScrollArea, QSlider, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

NAME, VERSION = "R-Spec Sound Maker", "1.1.0"
GUIDE = "https://github.com/sxdot/RSpec-Sound-Maker/blob/main/docs/guide.md"
AUDIO = (".wav", ".flac", ".ogg", ".mp3", ".aif", ".aiff", ".m4a", ".opus")
AUDIO_FILTER = "Sounds (" + " ".join("*" + e for e in AUDIO) + ")"
FORZA = 0.91875      # an Xbox 360 Forza loop's true revs / the revs in its name (44.1 / 48 kHz)


def find_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


# ---- Work off the window's thread ----------------------------------------------------------------

class Job(QRunnable):
    class Signals(QObject):
        done = Signal(object, str)
        failed = Signal(str)

    def __init__(self, call):
        super().__init__()
        self.setAutoDelete(False)
        self.call, self.signals = call, Job.Signals()

    def run(self):
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                result = self.call()
        except SystemExit as e:                  # soundpack.die
            self.signals.failed.emit(re.sub("^error: ", "", str(e)))
        except OSError as e:
            self.signals.failed.emit(f"{e.strerror or e}: {e.filename or ''}")
        except Exception:
            self.signals.failed.emit("This file could not be used.\n\n" + traceback.format_exc(limit=-3))
        else:
            self.signals.done.emit(result, said.getvalue())


class Player(QObject):
    """Plays samples; a loop goes round for four seconds, so that a click at its join is heard."""
    stopped = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.sink = self.buffer = None

    def play(self, samples, rate, loop):
        self.stop()
        device = QMediaDevices.defaultAudioOutput()
        if device.isNull():
            raise SystemExit("this computer has no sound output")
        fmt = QAudioFormat()
        fmt.setSampleRate(48000), fmt.setChannelCount(2), fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        count = int((4 if loop else len(samples) / rate) * 48000)
        step, n, pcm = rate / 48000, len(samples), array.array("h")
        for i in range(count):
            x = i * step
            k = int(x)
            a, b = samples[k % n], samples[(k + 1) % n] if loop or k + 1 < n else 0.0
            v = max(-32768, min(32767, round((a + (b - a) * (x - k)) * 32767)))
            pcm.append(v), pcm.append(v)
        self.buffer = QBuffer(self)
        self.buffer.setData(pcm.tobytes())
        self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.sink = QAudioSink(device, fmt, self)
        self.sink.stateChanged.connect(self.changed)
        self.sink.start(self.buffer)

    def changed(self, state):
        if state == QAudio.State.IdleState:
            self.stop()

    def stop(self):
        if self.sink:
            sink, self.sink = self.sink, None
            sink.stateChanged.disconnect(self.changed)
            sink.stop(), sink.deleteLater(), self.buffer.deleteLater()
        self.stopped.emit()


# ---- Pieces of the window ------------------------------------------------------------------------

def note(text):
    l = QLabel(text)
    l.setWordWrap(True)
    l.setTextFormat(Qt.TextFormat.RichText)
    l.setOpenExternalLinks(True)
    return l


def button(text, call, tip=""):
    b = QPushButton(text)
    b.clicked.connect(lambda: call())
    b.setToolTip(tip)
    return b


def row(*items):
    h = QHBoxLayout()
    for i in items:
        h.addStretch() if i is None else h.addWidget(i)
    return h


def dropped(event):
    out = []
    for u in event.mimeData().urls():
        p = Path(u.toLocalFile())
        out += sorted(p.iterdir()) if p.is_dir() else [p]
    return [p for p in out if p.suffix.lower() in AUDIO]


class LoopTable(QTableWidget):
    """Loops with the revs of each; files can be dropped on it."""
    def __init__(self, drop=True):
        super().__init__(0, 2)
        self.setHorizontalHeaderLabels(["Revs (rpm)", "File"])
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().hide()
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setAcceptDrops(drop)
        self.drops = drop

    def add(self, path, rpm=None):
        path = Path(path)
        if rpm is None:
            numbers = re.findall(r"\d+", path.stem)
            rpm = int(numbers[-1]) if numbers and 200 <= int(numbers[-1]) <= 32000 else 0
        r = self.rowCount()
        self.insertRow(r)
        revs = QTableWidgetItem()
        revs.setData(Qt.ItemDataRole.EditRole, str(rpm) if rpm else "")
        name = QTableWidgetItem(path.name)
        name.setData(Qt.ItemDataRole.UserRole, str(path))
        name.setToolTip(str(path))
        name.setFlags(name.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.setItem(r, 0, revs), self.setItem(r, 1, name)

    def loops(self, rows=None):
        out = []
        for r in range(self.rowCount()) if rows is None else rows:
            text = self.item(r, 0).text().strip()
            out.append((int(text) if text.isdecimal() else 0, self.item(r, 1).data(Qt.ItemDataRole.UserRole)))
        return out

    def set_loops(self, loops):
        self.setRowCount(0)
        for rpm, path in sorted(loops):
            self.add(path, rpm)

    def picked(self):
        return sorted({i.row() for i in self.selectedIndexes()})

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if self.drops and e.mimeData().hasUrls() else e.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        for p in dropped(e):
            self.add(p)
        e.acceptProposedAction()


class BankPanel(QWidget):
    def __init__(self, win, key):
        super().__init__()
        self.win, self.key = win, key
        self.table = LoopTable()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 32767)
        self.volume_box = QSpinBox()
        self.volume_box.setRange(0, 32767)
        self.volume.valueChanged.connect(self.volume_box.setValue)
        self.volume_box.valueChanged.connect(self.volume.setValue)
        self.volume.setValue(20000 if key == "engine" else 24000)
        self.fade = QSpinBox()
        self.fade.setRange(0, 200), self.fade.setSuffix(" ms")
        self.fade.setToolTip("Blends each loop's end into its start. 40 ms removes the click from a rough cut; 0 for clean loops.")
        v = QVBoxLayout(self)
        extra = "" if not key.startswith("exhaust_") else " Leave this empty to use the plain exhaust with this muffler too."
        v.addWidget(note("Add short loops, each recorded at steady revs, or drop them on the list. 6 to 15 loops sound best." + extra))
        v.addWidget(self.table, 1)
        v.addLayout(row(button("Add files…", self.add_files), button("Remove", self.remove), button("Clear", lambda: self.table.setRowCount(0)),
                        None, button("Play loop", self.play), button("Play from idle to top", self.sweep), button("Stop", win.player.stop)))
        f = QFormLayout()
        h = QHBoxLayout()
        h.addWidget(self.volume, 1), h.addWidget(self.volume_box)
        f.addRow("Volume", h), f.addRow("Smooth the loop's join", self.fade)
        v.addLayout(f)

    def bank(self):
        return export.Bank(self.table.loops(), self.volume.value(), self.fade.value())

    def add_files(self):
        for p in self.win.ask_files("Add loops", AUDIO_FILTER):
            self.table.add(p)

    def remove(self):
        for r in reversed(self.table.picked()):
            self.table.removeRow(r)

    def play(self):
        self.win.play_row(self.table, True, self.fade.value())

    def sweep(self):
        bank = self.bank()

        def work():
            loops = soundpack.read_loops(bank.files(), bank.fade)
            layers = [dict(rpm=r, volume=bank.volume, rate=rate, pcm=s) for r, (s, rate) in loops.items()]
            return soundpack.sweep(layers, 8)[0], soundpack.UNITY
        self.win.work("Making the preview", work, lambda r, _: self.win.play(r[0], r[1], False))


class EffectRow(QWidget):
    def __init__(self, win, key):
        super().__init__()
        self.win, self.key = win, key
        self.loop = export.EFFECTS[key][1]
        self.setAcceptDrops(True)
        self.path = QLineEdit()
        self.path.setPlaceholderText("not changed: drop a sound here, or choose one")
        self.fade = QSpinBox()
        self.fade.setRange(0, 200), self.fade.setSuffix(" ms join")
        self.fade.setToolTip("Blends the loop's end into its start")
        self.fade.setVisible(self.loop)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.path, 1), h.addWidget(self.fade)
        h.addWidget(button("Choose…", self.choose)), h.addWidget(button("Play", self.play)), h.addWidget(button("Clear", self.path.clear))

    def choose(self):
        for p in self.win.ask_files("Choose a sound", AUDIO_FILTER, one=True):
            self.path.setText(p)

    def play(self):
        if self.path.text().strip():
            self.win.play_file(self.path.text().strip(), self.loop, self.fade.value())

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

    def dropEvent(self, e):
        for p in dropped(e)[:1]:
            self.path.setText(str(p))


# ---- The pages -----------------------------------------------------------------------------------

class MakePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.banks = {k: BankPanel(win, k) for k in export.BANKS}
        for k in ("engine", "exhaust"):
            self.tabs.addTab(self.banks[k], export.BANKS[k])
        fx, g = QWidget(), QVBoxLayout()
        g.addWidget(note("Each is optional. The turbo and the gear whine should be loops; the others play once. "
                         "<b>They need GT4 R-Spec 1.2.0 or later</b> and go with “One car's own sounds” below."))
        form = QFormLayout()
        self.effects = {k: EffectRow(win, k) for k in export.EFFECTS}
        for k, w in self.effects.items():
            form.addRow(export.EFFECTS[k][0], w)
        g.addLayout(form), g.addStretch()
        fx.setLayout(g)
        self.tabs.addTab(fx, "Turbo, gears, blow-off, backfire")
        muf = QTabWidget()
        for k in ("exhaust_1", "exhaust_2", "exhaust_3"):
            muf.addTab(self.banks[k], export.BANKS[k].split(", ")[1].capitalize())
        self.tabs.addTab(muf, "Other mufflers")
        v.addWidget(self.tabs, 1)

        box = QGroupBox("Save")
        b = QGridLayout(box)
        self.per_car = QRadioButton("One car's own sounds (GT4 R-Spec 1.2.0 or later)")
        self.numbered = QRadioButton("A numbered sound: engine and exhaust only, works in every version")
        self.per_car.setChecked(True)
        self.per_car.toggled.connect(self.mode)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("the mod's folder, the one with mod.ini in it")
        self.folder.textChanged.connect(self.cars)
        self.car = QComboBox()
        self.sub = QLineEdit()
        self.sub.setPlaceholderText("only for a mod with several cars: a short name for this car's files")
        self.number = QSpinBox()
        self.number.setRange(1, 65535), self.number.setValue(61234)
        self.number.setToolTip("61000 to 65000 for a new sound. A number of the disc replaces that sound for every car using it.")
        b.addWidget(self.per_car, 0, 0, 1, 3), b.addWidget(self.numbered, 1, 0, 1, 3)
        b.addWidget(QLabel("Mod folder"), 2, 0), b.addWidget(self.folder, 2, 1), b.addWidget(button("Choose…", self.choose), 2, 2)
        self.car_label, self.sub_label, self.number_label = QLabel("Car file to change"), QLabel("Subfolder"), QLabel("Sound number")
        b.addWidget(self.car_label, 3, 0), b.addWidget(self.car, 3, 1, 1, 2)
        b.addWidget(self.sub_label, 4, 0), b.addWidget(self.sub, 4, 1, 1, 2)
        b.addWidget(self.number_label, 5, 0), b.addWidget(self.number, 5, 1)
        b.addLayout(row(None, button("Pack the mod as a ZIP…", self.zip), button("Save the sounds", self.save)), 6, 0, 1, 3)
        v.addWidget(box)
        self.cars(), self.mode()

    def mode(self):
        one = self.per_car.isChecked()
        for w in (self.car_label, self.car, self.sub_label, self.sub):
            w.setVisible(one)
        self.number_label.setVisible(not one), self.number.setVisible(not one)

    def choose(self):
        d = self.win.ask_folder("Choose the mod's folder")
        if d:
            self.folder.setText(d)

    def cars(self):
        self.car.clear()
        self.car.addItem("none: show me the lines to add", None)
        text = self.folder.text().strip()
        cars = Path(text) / "cars"
        if text and cars.is_dir():
            for p in sorted(cars.glob("*.ini")):
                self.car.addItem(f"cars/{p.name}", str(p))
            if self.car.count() == 2:
                self.car.setCurrentIndex(1)

    def save(self):
        mod = self.folder.text().strip()
        if not mod:
            return self.win.tell("Choose the mod's folder first.")
        banks = {k: p.bank() for k, p in self.banks.items() if p.table.rowCount()}
        effects = {k: (w.path.text().strip(), w.fade.value()) for k, w in self.effects.items() if w.path.text().strip()}
        if self.per_car.isChecked():
            if not banks and not effects:
                return self.win.tell("Add at least one sound first.")
            car, sub = self.car.currentData(), self.sub.text().strip()
            if sub and not re.fullmatch(r"[\w-]+", sub, re.ASCII):
                return self.win.tell("The subfolder's name takes letters, digits, - and _ only.")
            call = lambda: export.write_car(mod, banks, effects, car, sub)
            after = (f"These lines are now in {Path(car).name}. The file as it was before is kept as {Path(car).name}.bak."
                     if car else "Add these lines to the car's file, cars/<label>.ini:")
        else:
            if not banks:
                return self.win.tell("A numbered sound needs engine or exhaust loops.")
            if effects:
                return self.win.tell("A numbered sound has only an engine and an exhaust. Clear the turbo, gear, blow-off and backfire "
                                     "sounds, or save them as one car's own sounds.")
            number = self.number.value()
            call = lambda: export.write_numbered(mod, number, banks, Path(mod).name)
            after = "Add these lines to the file of each car that should use the sound:"
        self.win.work("Saving the sounds", call, lambda text, log: self.win.saved(after, text, log, mod))

    def zip(self):
        mod = self.folder.text().strip()
        if not mod or not (Path(mod) / "mod.ini").is_file():
            return self.win.tell("Choose a mod's folder with a mod.ini in it first.")
        out = self.win.ask_save("Save the ZIP", str(Path(mod).parent / (Path(mod).name + ".zip")), "ZIP (*.zip)")
        if out:
            self.win.work("Packing the ZIP", lambda: export.zip_mod(mod, out), lambda r, _: self.win.tell(f"Saved {r}\n\nDrop it on the game's window to install it."))


class ImportPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win, self.sounds, self.forza, self.pack = win, [], False, []
        v = QVBoxLayout(self)
        v.addWidget(note("Take the loops out of an Xbox 360 Forza sound file (<b>.fsb</b>: Motorsport 2 to 4, Horizon 1 and 2), of a Forza DLC pack, or of a bank of the "
                         "game (<b>.engn</b>, or a disc file such as sound/engine/60008). Then listen to them and use them in your own sound."))
        self.title = QLabel("Nothing opened")
        v.addLayout(row(button("Open a file…", self.choose), self.title, None))
        self.inside = QComboBox()                # the sound files of an open DLC pack
        self.inside.setMinimumWidth(320)
        self.inside.setMaxVisibleItems(25)
        self.inside.currentIndexChanged.connect(self.open_inside)
        self.inside_row = QWidget()
        self.inside_row.setLayout(row(QLabel("Sound file in this pack"), self.inside, None))
        self.inside_row.layout().setContentsMargins(0, 0, 0, 0)
        self.inside_row.hide()
        v.addWidget(self.inside_row)
        self.set = QComboBox()
        self.set.setMinimumWidth(220)
        self.set.currentIndexChanged.connect(self.show_set)
        self.fix = QCheckBox("Correct the revs in the names (8% too high in Motorsport 3, 4 and Horizon)")
        self.fix.setChecked(True)
        self.fix.toggled.connect(self.show_set)
        v.addLayout(row(QLabel("Show"), self.set, None))
        v.addWidget(self.fix)
        self.table = LoopTable(drop=False)
        v.addWidget(self.table, 1)
        self.use = QComboBox()
        for k, n in export.BANKS.items():
            self.use.addItem(n, k)
        for k, (n, _) in export.EFFECTS.items():
            self.use.addItem(n, k)
        v.addLayout(row(button("Play", lambda: win.play_row(self.table, True)), button("Stop", win.player.stop),
                        button("Save as WAV files…", self.save), None, QLabel("Use as"), self.use, button("Use", self.send)))
        v.addWidget(note("“Use” takes the selected rows, or all rows shown when none is selected, and replaces what that sound had. "
                         "In Forza files, <b>ExhL</b> or <b>Exh0</b> is the exhaust and <b>EngB</b> or <b>EngA</b> the engine."))

    def choose(self):
        for p in self.win.ask_files("Open a sound file", "All files (*)", one=True):
            self.open(p)

    def open(self, path):
        path = Path(path)
        with open(path, "rb") as f:
            if f.read(4) in (b"LIVE", b"PIRS", b"CON "):
                return self.open_pack(path)
        self.inside_row.hide()
        self.convert(path, lambda: None)

    def open_pack(self, path):
        def work():
            try:
                pack = forza_dlc.Package(path)
                return pack.name or path.name, forza_dlc.sounds(pack)
            except (ValueError, IndexError, NotImplementedError, forza_dlc.zipfile.BadZipFile) as e:
                soundpack.die(f"{path.name} could not be read: {e}")

        def then(result, _):
            name, files = result
            if not files:
                return self.win.tell(f"{name} has no car sounds. Track packs and some small packs have none.")
            self.pack = files
            self.inside.blockSignals(True)
            self.inside.clear()
            self.inside.addItems([n for n, _ in files])
            self.inside.blockSignals(False)
            self.inside_row.show()
            self.pack_name = name
            self.open_inside(0)
        self.win.work("Reading " + path.name, work, then)

    def open_inside(self, i):
        if i < 0:
            return
        name, read = self.pack[i]
        path = self.win.temp() / name

        def fetch():
            try:
                path.write_bytes(read())
            except ValueError as e:
                soundpack.die(f"{name} could not be read: {e}")
        self.convert(path, lambda: self.title.setText(f"{self.pack_name}: {len(self.pack)} sound files. {self.title.text()}"), fetch)

    def convert(self, path, after, fetch=None):
        out = self.win.temp()
        self.sounds = []                         # nothing of the last file stays when this one fails
        self.set.clear(), self.table.setRowCount(0), self.title.setText("Nothing opened")

        def work():
            if fetch:
                fetch()
            with open(path, "rb") as f:
                kind = f.read(4)
            if kind in (b"FSB3", b"FSB4"):
                soundpack.cmd_fsb(SimpleNamespace(fsb=path, outdir=out, verbose=False))
            elif kind == b"ENGN":
                soundpack.cmd_unpack(SimpleNamespace(bank=path, outdir=out))
            else:
                soundpack.die(f"{path.name} is not an Xbox 360 Forza .fsb, a Forza DLC pack or an engine bank of the game")
            files = sorted(out.glob("*.wav"))
            if not files:
                soundpack.die(f"{path.name} has no sound this app can read")
            return kind, files
        self.win.work("Reading " + path.name, work, lambda r, log: (self.opened(path, r, log), after()))

    def opened(self, path, result, log):
        kind, self.sounds = result
        self.forza = kind != b"ENGN"
        # Measured: Motorsport 2, whose files hold engine and exhaust together, has no such difference.
        self.fix.setChecked(bool(re.search(r"_(exh|engamb|int)$", path.stem, re.I)))
        self.title.setText(f"{path.name}: {len(self.sounds)} sounds")
        self.fix.setVisible(self.forza)
        sets = {}
        for p in self.sounds:
            sets.setdefault(re.sub(r"_?\d+(_b)*$", "", p.stem) or p.stem, []).append(p)
        self.set.blockSignals(True)
        self.set.clear()
        for n, files in sets.items():
            if len(files) > 3:                   # a set of loops, not two takes of one effect
                self.set.addItem(f"{n} ({len(files)})", files)
        self.set.addItem(f"Everything ({len(self.sounds)})", self.sounds)
        self.set.blockSignals(False)
        self.show_set()
        if "WARNING" in log or "no name" in log:
            self.win.tell("Some sounds need a check: listen to them, and type the revs of those without.\n\n" +
                          "\n".join(l.strip() for l in log.splitlines() if "WARNING" in l or "no name" in l or "came out short" in l)[:1500])

    def show_set(self):
        self.table.setRowCount(0)
        for p in self.set.currentData() or []:
            m = re.search(r"_(\d{3,5})(_b)*$", str(Path(p).stem))
            rpm = int(m[1]) if m and 200 <= int(m[1]) <= 32000 else 0
            self.table.add(p, round(rpm * FORZA) if self.forza and self.fix.isChecked() else rpm)

    def save(self):
        if not self.table.rowCount():
            return self.win.tell("Open a file first.")
        d = self.win.ask_folder("Save the WAV files in")
        if not d:
            return
        loops = self.table.loops(self.table.picked() or None)

        def work():
            import shutil
            for rpm, p in loops:
                stem = re.sub(r"_?\d+(_b)*$", "", Path(p).stem) or "loop"
                name = f"{stem}_{rpm:05d}.wav" if rpm else Path(p).name
                if (Path(d) / name).exists():
                    soundpack.die(f"{name} is already in that folder; choose an empty one")
                shutil.copyfile(p, Path(d) / name)
            return len(loops)
        self.win.work("Saving", work, lambda n, _: self.win.tell(f"Saved {n} WAV files, named by their revs."))

    def send(self):
        loops, key = self.table.loops(self.table.picked() or None), self.use.currentData()
        if not loops:
            return self.win.tell("Open a file first.")
        make = self.win.make
        if key in export.BANKS:
            make.banks[key].table.set_loops(loops)
            self.win.status(f"{len(loops)} loops are now the {self.use.currentText().lower()}")
        elif len(loops) != 1:
            self.win.tell("Select the one row to use for this sound.")
        else:
            make.effects[key].path.setText(loops[0][1])
            self.win.status(f"{Path(loops[0][1]).name} is now the {self.use.currentText().lower()}")


class SharedPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        v.addWidget(note("Replace a turbo, gear, blow-off, backfire or nitrous sound <b>for every car</b>. This works in every version. For one car, "
                         "use “Make a sound” instead.<br><br>First copy the game's file off your own disc with the tool that comes with the game:"))
        cmd = QLineEdit("gt4tool extract game.iso sound/gt4race2.ins work")
        cmd.setReadOnly(True)
        v.addWidget(cmd)
        v.addWidget(note("gt4race2.ins has the turbo spool, gear whine and backfires; gt4race.ins has the blow-off and nitrous. To change a second "
                         "sound in one file, open the file you saved here the first time."))
        f = QFormLayout()
        self.ins, self.wav = QLineEdit(), QLineEdit()
        self.ins.textChanged.connect(self.read)
        self.program = QComboBox()
        self.fade, self.volume, self.keep = QSpinBox(), QSpinBox(), QCheckBox("as it was")
        self.fade.setRange(0, 200), self.fade.setSuffix(" ms"), self.volume.setRange(0, 127), self.volume.setValue(127)
        self.keep.setChecked(True)
        self.keep.toggled.connect(lambda on: self.volume.setEnabled(not on))
        self.volume.setEnabled(False)
        f.addRow("The game's file", self.pick(self.ins, "The game's effect files (*.ins)"))
        f.addRow("Sound to replace", self.program)
        f.addRow("Your sound", self.pick(self.wav, AUDIO_FILTER, True))
        f.addRow("Smooth a loop's join", self.fade)
        f.addRow("Volume", self.box(self.volume, self.keep))
        v.addLayout(f)
        v.addLayout(row(None, button("Save the changed file…", self.save)))
        v.addStretch()

    @staticmethod
    def box(*items):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        for i in items:
            h.addWidget(i, 1 if isinstance(i, QLineEdit) else 0)
        return w

    def pick(self, line, kinds, play=False):
        def choose():
            for p in self.win.ask_files("Choose a file", kinds, one=True):
                line.setText(p)
        extra = [button("Play", lambda: line.text().strip() and self.win.play_file(line.text().strip(), False))] if play else []
        return self.box(line, button("Choose…", choose), *extra)

    def read(self):
        self.program.clear()
        path = Path(self.ins.text().strip())
        if path.is_file():
            try:
                for n, name in export.programs(path).items():
                    self.program.addItem(name, n)
            except SystemExit as e:
                self.win.tell(re.sub("^error: ", "", str(e)))

    def save(self):
        ins, wav, program = self.ins.text().strip(), self.wav.text().strip(), self.program.currentData()
        if program is None or not wav:
            return self.win.tell("Choose the game's file and your sound first.")
        out = self.win.ask_save("Save as files/sound/" + Path(ins).name + " in your mod", str(Path(ins).with_name(Path(ins).name)), "Effect file (*.ins)")
        if not out:
            return
        a = SimpleNamespace(ins=ins, program=program, wav=wav, out=out, fade=self.fade.value(), volume=None if self.keep.isChecked() else self.volume.value())
        self.win.work("Saving", lambda: soundpack.cmd_effect(a),
                      lambda _, log: self.win.tell(f"Saved {out}\n\nIn the mod it must be files/sound/{Path(ins).name}."))


class AboutPage(QWidget):
    def __init__(self, win):
        super().__init__()
        v = QVBoxLayout(self)
        v.addWidget(note(f"<h2>{NAME} {VERSION}</h2><p>Makes car sounds for GT4 R-Spec (GT4 SpecII Revisited).</p>"
            f"<ol><li>Under <b>Make a sound</b>, add your engine and exhaust loops. Or take loops from a Forza or game file under <b>Import</b>.</li>"
            "<li>Check that each loop has the revs it was recorded at, and press <b>Play from idle to top</b>.</li>"
            "<li>Add turbo, gear, blow-off and backfire sounds if you want them.</li>"
            "<li>Choose the car mod's folder and press <b>Save the sounds</b>.</li></ol>"
            f"<p><a href='{GUIDE}'>The full guide</a></p>"
            "<p>In the game, your own turbo and blow-off are heard from the in-car views only.</p>"
            "<p>Sounds taken from other games are copyrighted: keep them for your own use, or publish at your own risk.</p>"
            "<p>This app uses Qt (LGPL) through PySide6, and runs FFmpeg (GPL) as a separate program. See LICENSES.txt beside the app.</p>"))
        v.addStretch()


# ---- The window ----------------------------------------------------------------------------------

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NAME)
        self.settings = QSettings("gt4-r-spec", "sound-maker")
        self.scratch = tempfile.TemporaryDirectory(prefix="rspec-sound-", ignore_cleanup_errors=True)
        self.temps, self.job, self.errors = 0, None, []
        self.quiet = False                       # the self test: no boxes
        self.player = Player(self)
        self.list = QListWidget()
        self.list.setFixedWidth(170)
        self.pages = QStackedWidget()
        self.make, self.load, self.shared = MakePage(self), ImportPage(self), SharedPage(self)
        for name, page in (("Make a sound", self.make), ("Import", self.load), ("Every car's effects", self.shared), ("Help", AboutPage(self))):
            self.list.addItem(name)
            area = QScrollArea()
            area.setWidgetResizable(True), area.setFrameShape(QScrollArea.Shape.NoFrame), area.setWidget(page)
            self.pages.addWidget(area)
        self.list.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.list.setCurrentRow(0)
        w = QWidget()
        h = QHBoxLayout(w)
        h.addWidget(self.list), h.addWidget(self.pages, 1)
        self.setCentralWidget(w)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0), self.bar.setFixedWidth(140), self.bar.hide()
        self.statusBar().addPermanentWidget(self.bar)
        self.resize(980, 720)

    def temp(self):
        """A new folder of its own each time: an earlier import's loops may still be in use."""
        self.temps += 1
        p = Path(self.scratch.name) / str(self.temps)
        p.mkdir()
        return p

    def status(self, text):
        self.statusBar().showMessage(text, 8000)

    def tell(self, text, bad=False):
        if self.quiet:
            return self.errors.append(text) if bad else None
        (QMessageBox.warning if bad else QMessageBox.information)(self, NAME, text)

    def saved(self, title, text, log, folder):
        self.last_saved = text
        if self.quiet:
            return
        box = QMessageBox(self)
        box.setWindowTitle(NAME), box.setIcon(QMessageBox.Icon.Information)
        box.setText("Saved."), box.setInformativeText(f"{title}\n\n{text}"), box.setDetailedText(log)
        copy = box.addButton("Copy the lines", QMessageBox.ButtonRole.ActionRole)
        show = box.addButton("Open the folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Ok)
        box.exec()
        if box.clickedButton() is copy:
            QGuiApplication.clipboard().setText(text)
        elif box.clickedButton() is show:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def remember(self, path):
        self.settings.setValue("folder", str(path))

    def last(self):
        return str(self.settings.value("folder", str(Path.home())))

    def ask_files(self, title, kinds, one=False):
        if one:
            p, _ = QFileDialog.getOpenFileName(self, title, self.last(), kinds)
            files = [p] if p else []
        else:
            files, _ = QFileDialog.getOpenFileNames(self, title, self.last(), kinds)
        if files:
            self.remember(Path(files[0]).parent)
        return files

    def ask_folder(self, title):
        return QFileDialog.getExistingDirectory(self, title, self.last())

    def ask_save(self, title, path, kinds):
        return QFileDialog.getSaveFileName(self, title, path, kinds)[0]

    def work(self, title, call, then):
        if self.job:
            return self.status("Still busy with the last one")
        job = self.job = Job(call)

        def finish():
            self.job = None
            self.bar.hide(), self.pages.setEnabled(True), self.statusBar().clearMessage()

        def done(result, log):
            finish()
            then(result, log)

        def failed(text):
            finish()
            self.tell(text, True)
        self.pages.setEnabled(False), self.bar.show(), self.statusBar().showMessage(title + "…")
        job.signals.done.connect(done), job.signals.failed.connect(failed)
        QThreadPool.globalInstance().start(job)

    def play(self, samples, rate, loop):
        try:
            self.player.play(samples, rate, loop)
        except SystemExit as e:
            self.tell(str(e).capitalize(), True)

    def play_file(self, path, loop, fade=0):
        def work():
            s, rate = soundpack.read_audio(path)
            return (soundpack.join_ends(s, int(rate * fade / 1000)) if loop and fade else s), rate
        self.work("Reading", work, lambda r, _: self.play(r[0], r[1], loop))

    def play_row(self, table, loop, fade=0):
        rows = table.picked() or ([0] if table.rowCount() else [])
        if not rows:
            return self.tell("Add a sound first.")
        self.play_file(table.loops(rows[:1])[0][1], loop, fade)

    def closeEvent(self, e):
        if self.job:
            self.status("Wait until this is saved")
            return e.ignore()
        self.player.stop()
        e.accept()


def main():
    soundpack.FFMPEG = find_ffmpeg()
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")                       # the same on each system
    app.setApplicationName(NAME)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "icon.png")))
    win = Window()
    if "--self-test" in sys.argv:
        import selftest
        return selftest.run(app, win, Path(sys.argv[sys.argv.index("--self-test") + 1]))
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
