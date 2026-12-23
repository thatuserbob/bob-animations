#!/usr/bin/env python3
"""Render frames in batches on Windows, Mac or Linux. Finished frames are skipped, so it can be stopped and started again.

    python render.py <scene.blend> <out folder> <frames> [batch] [final|lite|preview]
    python render.py build <script.py> [<start.blend>]          run a builder, e.g. build bob_office.py bob_rig.blend

frames: 1-120,300,310-320  or the word  street  or  office
Blender is looked up in $BLENDER, then on the PATH, then in the usual install folders.
One Blender at a time. It waits while less than 6 GB of memory is free and stops its own Blender below 3.5 GB.
"""
import ctypes
import glob
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
START, FLOOR = 6000, 3500  # MB


def blender():
    found = os.environ.get("BLENDER") or shutil.which("blender")
    if not found:
        places = [r"C:\Program Files\Blender Foundation\Blender 5*\blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender"]
        hits = sorted(h for p in places for h in glob.glob(p))
        found = hits[-1] if hits else None
    if not found:
        sys.exit("Blender not found. Install Blender 5.0.1 or set BLENDER to its full path.")
    return found


def free_mb():
    """Free memory in MB, or None if this system does not say."""
    if os.name == "nt":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "a", "b", "c", "d", "e")]
        s = Status()
        s.length = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return s.avail // 2 ** 20
    try:
        with open("/proc/meminfo") as fh:
            return next(int(row.split()[1]) // 1024 for row in fh if row.startswith("MemAvailable"))
    except OSError:
        return None


def only_one():
    """Hold a lock while this script lives; a second one waits for its turn."""
    shared = os.environ.get("XDG_RUNTIME_DIR")  # the same lock safe_blender.sh uses
    fh = open(os.path.join(shared, "bob-blender.lock") if shared else os.path.join(HERE, ".render.lock"), "a+")
    said = False
    while True:
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            if not said:
                print("Another render is running, waiting for it", flush=True)
                said = True
            time.sleep(2)


def run(args):
    """Run Blender; returns its exit code, or None if it was stopped for memory."""
    while (m := free_mb()) is not None and m < START:
        print(f"Only {m} MB free, waiting for {START}", flush=True)
        time.sleep(15)
    log = os.path.join(HERE, "render.log")
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        p = subprocess.Popen([blender(), "-b", *args], stdout=out, stderr=subprocess.STDOUT)
        try:
            while p.poll() is None:
                m = free_mb()
                if m is not None and m < FLOOR:
                    print(f"Memory down to {m} MB, stopping this Blender", flush=True)
                    p.kill()
                    p.wait()
                    return None
                time.sleep(0.5)
        finally:
            if p.poll() is None:
                p.kill()
    with open(log, encoding="utf-8", errors="replace") as fh:
        for row in fh:
            if "Error" in row or "Traceback" in row:
                print(row.rstrip())
    return p.returncode


def frames(text):
    if text in ("street", "office"):
        sys.path.insert(0, HERE)
        from ep1_shots import FLASHES, OFFICE, SPAN, STREET_END
        if text == "office":
            return [f for a, b in OFFICE.values() for f in range(a, b + 1)]
        hidden = {f for n in FLASHES for f in range(SPAN[n][0], SPAN[n][1] + 1)}
        return [f for f in range(1, STREET_END + 1) if f not in hidden]
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    lock = only_one()  # noqa: F841  held until the end
    if sys.argv[1] == "build":
        start = [os.path.abspath(sys.argv[3])] if len(sys.argv) > 3 else ["--factory-startup"]
        code = run([*start, "--python-exit-code", "1", "--python", os.path.abspath(sys.argv[2])])
        sys.exit(f"Build failed, see {os.path.join(HERE, 'render.log')}" if code else print("BUILT"))
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    scene, folder, todo = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), frames(sys.argv[3])
    batch = int(sys.argv[4]) if len(sys.argv) > 4 else 24
    mode = sys.argv[5] if len(sys.argv) > 5 else "final"
    os.makedirs(folder, exist_ok=True)

    def left():
        path = lambda f: os.path.join(folder, f"{f:04d}.png")
        return [f for f in todo if not (os.path.exists(path(f)) and os.path.getsize(path(f)))]
    tries = 0
    while rest := left():
        run([scene, "--python", os.path.join(HERE, "bob_render.py"), "--", folder, ",".join(map(str, rest[:batch])), "0/1", "new", mode])
        now = left()
        print(f"{len(todo) - len(now)} of {len(todo)} frames", flush=True)
        tries = 0 if len(now) < len(rest) else tries + 1
        if tries == 3:
            sys.exit(f"Stopped: no new frames after 3 tries, see {os.path.join(HERE, 'render.log')}")
    print("ALL FRAMES DONE")


if __name__ == "__main__":
    main()
