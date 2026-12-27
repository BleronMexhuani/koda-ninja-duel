"""The part file format. u32 header length, JSON header, then per mesh: position f32x3, normal i8x4, colour u8x4 (square-root
encoded, alpha = material slot), optional joints u8x4 and weights u8x4, optional uv u16x2, optional morphs i16x4 (1 = MORPH metres), indices."""
import json
import struct

import numpy as np

MORPH = .04


def write(path, parts, extra=None):
    head, body = {"meshes": [], **(extra or {})}, bytearray()

    def put(a):
        at = len(body)
        body.extend(a.tobytes()); body.extend(b"\0" * (-len(body) % 4))
        return at
    up = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)  # Blender Z-up to glTF Y-up
    for p in parts:
        vi = np.array([o[0] for o in p["out"]])
        col = np.array([o[2] for o in p["out"]])
        rgba = np.empty((len(vi), 4), np.uint8)
        rgba[:, :3] = np.clip(np.sqrt(np.clip(col, 0, 1)) * 255 + .5, 0, 255)
        rgba[:, 3] = [o[1] for o in p["out"]]
        nor = np.zeros((len(vi), 4), np.int8)
        no = up(p["no"][vi]).astype(float); long = np.linalg.norm(no, axis=1, keepdims=True); no = np.where(long > .5, no / np.maximum(long, 1e-9), (0., 1., 0.))  # a point in a folded face has no direction of its own
        nor[:, :3] = np.round(no * 127)
        e = {"name": p["name"], "n": len(vi), "pos": put(up(p["co"][vi]).astype(np.float32)), "nor": put(nor), "col": put(rgba)}
        if p.get("wt"):
            j, w = np.zeros((len(vi), 4), np.uint8), np.zeros((len(vi), 4))
            for r, v in enumerate(vi):
                for k, (x, g) in enumerate(p["wt"][v]):
                    j[r, k], w[r, k] = g, x
            w = w / np.maximum(w.sum(1, keepdims=True), 1e-6)
            q = np.round(w * 255).astype(int)
            q[:, 0] += 255 - q.sum(1)
            e["joi"], e["wei"] = put(j), put(q.astype(np.uint8))
        if p.get("uv") is not None:
            e["uv"] = put(np.round(np.clip(p["uv"], 0, 1) * 65535).astype(np.uint16))
        if p.get("morph"):
            e["morph"] = {}
            for k, d in p["morph"].items():
                m = np.zeros((len(vi), 4), np.int16); m[:, :3] = np.round(np.clip(up(d[vi]) / MORPH, -1, 1) * 32767)
                e["morph"][k] = put(m)
        big = len(vi) > 65535
        e["idx"], e["i"], e["big"] = put(np.array(p["idx"], np.uint32 if big else np.uint16)), len(p["idx"]), big
        head["meshes"].append(e)
    h = json.dumps(head, separators=(",", ":")).encode()
    h += b" " * (-(len(h) + 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<I", len(h)) + h + body)
    return len(body)
