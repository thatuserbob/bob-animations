"""Put the street frames together. Office flashes come from their own frames, numbered like the street.

  python3 ep1_cut.py list                                  -> street frames that need rendering
  python3 ep1_cut.py office                                -> office frames that need rendering
  python3 ep1_cut.py <street frames> <out.mp4> [<office frames>]   without office frames the animatic fills in
"""
import os
import subprocess
import sys

from ep1_shots import FLASHES, SPAN, STREET, STREET_END

SIZE = os.environ.get("SIZE", "1080:1920")  # SIZE=270:480 for a quick test
ANIMATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "ep1-v1.mp4")
flash = {f for n in FLASHES for f in range(SPAN[n][0], SPAN[n][1] + 1)}
todo = [f for f in range(1, STREET_END + 1) if f not in flash]
if sys.argv[1] == "list":
    print(",".join(map(str, todo)))
    sys.exit()
if sys.argv[1] == "office":
    print(",".join(map(str, sorted(flash))))
    sys.exit()
frames, out = sys.argv[1:3]
office = sys.argv[3] if len(sys.argv) > 3 else None
missing = [f for f in todo if not os.path.exists(f"{frames}/{f:04d}.png")] + [f for f in flash if office and not os.path.exists(f"{office}/{f:04d}.png")]
assert not missing, f"{len(missing)} frames missing, first {missing[:5]}"
inputs, graph, joined = [], [], ""
for i, (name, n, slot) in enumerate(STREET):
    a = SPAN[name][0]
    drawn = slot and not office
    inputs += ["-i", ANIMATIC] if drawn else ["-framerate", "30", "-start_number", str(a), "-i", f"{office if slot else frames}/%04d.png"]
    s = slot if drawn else 0
    graph.append(f"[{i}:v]trim=start_frame={s}:end_frame={s + n},setpts=PTS-STARTPTS,scale={SIZE}:flags=lanczos,setsar=1,fps=30,format=yuv420p[v{i}]")
    joined += f"[v{i}]"
graph.append(f"{joined}concat=n={len(STREET)}:v=1[v]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-threads", "4", "-c:v", "libx264", "-crf", "18", "-movflags", "+faststart", out], check=True)
print("WROTE", out)
