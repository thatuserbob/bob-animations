"""Small BVH reader: world joint positions and rotations per frame (numpy, file's own Y-up axes)."""

import numpy as np


class Bvh:
    def __init__(self, path):
        self.names, self.parent, self.offset, self.channels, self.ends = [], [], [], [], {}
        stack, ending = [], False
        lines = iter(open(path))
        for line in lines:
            t = line.split()
            if not t:
                continue
            if t[0] in ("ROOT", "JOINT"):
                self.names.append(t[1])
                self.parent.append(stack[-1] if stack else -1)
                stack.append(len(self.names) - 1)
            elif t[0] == "End":
                stack.append(stack[-1])
                ending = True
            elif t[0] == "OFFSET":
                o = np.array(list(map(float, t[1:4])))
                if ending:
                    self.ends[stack[-1]] = o
                    ending = False
                else:
                    self.offset.append(o)
            elif t[0] == "CHANNELS":
                self.channels.append(t[2:])
            elif t[0] == "}":
                stack.pop()
            elif t[0] == "Frames:":
                self.count = int(t[1])
            elif t[0] == "Frame":
                self.dt = float(t[2])
                break
        self.data = np.array([list(map(float, l.split())) for l in lines if l.strip()])

    def frames(self, rows):
        """(positions [f, joint, 3], rotations [f, joint, 3, 3]) for the given rows."""
        d = self.data[rows]
        n = len(d)
        pos, rot = np.zeros((n, len(self.names), 3)), np.zeros((n, len(self.names), 3, 3))
        c = 0
        for j, ch in enumerate(self.channels):
            local, r = np.tile(self.offset[j], (n, 1)), np.tile(np.eye(3), (n, 1, 1))
            for name in ch:
                v = d[:, c]
                c += 1
                axis = "XYZ".index(name[0])
                if name.endswith("position"):
                    local[:, axis] = v if self.parent[j] < 0 else local[:, axis] + v
                else:
                    a = np.radians(v)
                    m = np.tile(np.eye(3), (n, 1, 1))
                    i, k = (axis + 1) % 3, (axis + 2) % 3
                    m[:, i, i] = m[:, k, k] = np.cos(a)
                    m[:, i, k], m[:, k, i] = -np.sin(a), np.sin(a)
                    r = r @ m
            p = self.parent[j]
            if p < 0:
                pos[:, j], rot[:, j] = local, r
            else:
                pos[:, j] = pos[:, p] + np.einsum("fij,fj->fi", rot[:, p], local)
                rot[:, j] = rot[:, p] @ r
        return pos, rot
