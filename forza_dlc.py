#!/usr/bin/env python3
"""forza_dlc.py - copies the engine sounds (.fsb) out of Xbox 360 Forza DLC packages.

  python forza_dlc.py PACKAGE_OR_FOLDER OUTDIR

A folder is searched with everything in it. Each pack's sounds go into OUTDIR/<pack name>. The packages are only read.
Needs Python 3.9+ and nothing else. It opens the packages of Forza Motorsport 2, 3 and 4 (LIVE and PIRS files).
The app does the same under Import.
"""
import hashlib, io, re, sys, zipfile
from pathlib import Path

BLOCK, GROUP = 0x1000, 0xAA      # a hash table stands before every 170 blocks, and one more before every 170 tables


class Package:
    def __init__(self, path):
        self.f = open(path, "rb")
        head = self.f.read(0x971A)
        if len(head) < 0x971A or head[:4] not in (b"LIVE", b"PIRS", b"CON "):
            raise ValueError("not an Xbox 360 package")
        self.name = head[0x411:0x491].decode("utf-16-be", "ignore").split("\0")[0].strip()
        self.base = (int.from_bytes(head[0x340:0x344], "big") + BLOCK - 1) & -BLOCK
        self.tables = 1 if head[0x37B] & 1 else 2
        count, first = int.from_bytes(head[0x37C:0x37E], "little"), int.from_bytes(head[0x37E:0x381], "little")
        self.entries, block = [], first
        for _ in range(count):
            data, block = self.block(block)
            for i in range(0, BLOCK, 64):
                e = data[i:i + 64]
                if e[40] & 63:
                    self.entries.append((e[:e[40] & 63].decode("latin-1"), e[40] & 128, int.from_bytes(e[47:50], "little"),
                                         int.from_bytes(e[50:52], "big", signed=True), int.from_bytes(e[52:56], "big")))
                else:
                    self.entries.append(None)

    def block(self, n):
        """-> a block, checked against its hash, and the number of the one after it"""
        extra = n // GROUP + 1
        if n >= GROUP:
            extra += n // GROUP ** 2 + 1
        if n >= GROUP ** 2:
            extra += 1
        at = self.base + (n + extra * self.tables) * BLOCK
        self.f.seek(at)
        data = self.f.read(BLOCK)
        want = hashlib.sha1(data).digest()
        for t in range(1, self.tables + 1):
            self.f.seek(at - (n % GROUP + t) * BLOCK + n % GROUP * 24)
            entry = self.f.read(24)
            if entry[:20] == want:
                return data, int.from_bytes(entry[21:24], "big")
        raise ValueError(f"damaged at block {n}")

    def files(self):
        for e in self.entries:
            if e and not e[1]:
                names, up = [e[0]], e[3]
                while up >= 0:
                    names.insert(0, self.entries[up][0])
                    up = self.entries[up][3]
                yield "/".join(names), e

    def read(self, e):
        out, n = bytearray(), e[2]
        while len(out) < e[4]:
            data, n = self.block(n)
            out += data
        return bytes(out[:e[4]])


def wanted(name):
    """Car sounds; Motorsport 2 also has a shorter LOD2 copy of each engine."""
    name = "/" + name.lower()
    return name.endswith(".fsb") and "/audio/cars/" in name and "/lod2/" not in name


def sounds(package):
    """-> [(file name, a call that reads it)], by name"""
    files = list(package.files())
    found = [(Path(n).name, lambda e=e: package.read(e)) for n, e in files if wanted(n)]
    if not found:                                # some Motorsport 2 packs keep the sounds in a ZIP
        for name, e in files:
            if name.lower().endswith(".zip"):
                z = zipfile.ZipFile(io.BytesIO(package.read(e)))
                found += [(Path(i.filename).name, lambda z=z, i=i: z.read(i)) for i in z.infolist() if wanted(i.filename)]
    return sorted(found, key=lambda f: f[0].lower())


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    source, out, total = Path(sys.argv[1]), Path(sys.argv[2]), 0
    if not source.exists():
        sys.exit(f"error: {source} does not exist")
    for path in [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file()):
        try:
            package = Package(path)
        except (ValueError, OSError) as e:
            if source.is_file():
                sys.exit(f"error: {path.name}: {e}")
            continue
        folder, n = out / (re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", package.name).strip(" .") or path.name), 0
        try:
            for name, read in sounds(package):
                folder.mkdir(parents=True, exist_ok=True)
                (folder / name).write_bytes(read())
                n += 1
        except (ValueError, OSError, zipfile.BadZipFile, NotImplementedError) as e:
            print(f"{package.name}: stopped, {e}")
        print(f"{package.name}: {n} sound files")
        total += n
    print(f"{total} sound files in {out}" if total else "No engine sounds found.")


if __name__ == "__main__":
    main()
