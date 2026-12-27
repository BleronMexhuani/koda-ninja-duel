"""Icon and version details of the PC app, as a resource object the Go linker picks up by itself.

    python art/appicon.py web/static/img/icon-512.png cmd/koda-pc/icon_windows_amd64.syso
"""
import io, struct, sys
from PIL import Image, ImageDraw

SIZES = (16, 24, 32, 48, 64, 128, 256)
ICON, GROUP, VERSION = 3, 14, 16
NAME, PRODUCT, MAKER, NUMBER = "Koda", "Koda: Path of the Storm", "Bleron Mexhuani", (1, 0, 0, 0)


def pictures(path):
    src = Image.open(path).convert("RGBA")
    big = Image.new("L", (src.width * 2, src.height * 2), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), big.width * .21, fill=255)
    src.putalpha(big.resize(src.size, Image.LANCZOS))
    for s in SIZES:
        b = io.BytesIO(); src.resize((s, s), Image.LANCZOS).save(b, "PNG"); yield s, b.getvalue()


def block(key, value=b"", kids=b"", text=False):
    """One node of a VERSIONINFO tree: every part starts on a multiple of four."""
    pad = lambda b: b + b"\0" * (-len(b) % 4)
    head = pad(b"\0" * 6 + (key + "\0").encode("utf-16-le"))
    body = pad(head + value) + kids if kids else head + value
    return struct.pack("<HHH", len(body), len(value) // 2 if text else len(value), int(text)) + body[6:]


def version():
    pad = lambda b: b + b"\0" * (-len(b) % 4)
    a, b, c, d = NUMBER
    fixed = struct.pack("<13I", 0xFEEF04BD, 0x10000, a << 16 | b, c << 16 | d, a << 16 | b, c << 16 | d, 0x3F, 0, 0x40004, 1, 0, 0, 0)
    dot = ".".join(map(str, NUMBER))
    rows = dict(CompanyName=MAKER, FileDescription=PRODUCT, FileVersion=dot, InternalName=NAME, OriginalFilename="Koda.exe", ProductName=PRODUCT, ProductVersion=dot)
    strings = b"".join(pad(block(k, (v + "\0").encode("utf-16-le"), text=True)) for k, v in rows.items())
    table = block("StringFileInfo", kids=block("040904b0", kids=strings, text=True), text=True)
    return block("VS_VERSION_INFO", fixed, pad(table) + block("VarFileInfo", kids=block("Translation", struct.pack("<HH", 0x409, 1200)), text=True))


def resources(tree):
    """tree: {type: {id: bytes}} -> the .rsrc section and the places that need the section's address."""
    dirs = 16 + 8 * len(tree) + sum(16 + 8 * len(ids) + 24 * len(ids) for ids in tree.values())
    n = sum(map(len, tree.values()))
    out, late, blobs, at = bytearray(dirs), [], bytearray(), dirs + 16 * n
    table = lambda o, k: struct.pack_into("<IIHHHH", out, o, 0, 0, 0, 0, 0, k)
    table(0, len(tree)); free, entry = 16 + 8 * len(tree), dirs
    entries = bytearray()
    for i, (kind, ids) in enumerate(sorted(tree.items())):
        struct.pack_into("<II", out, 16 + 8 * i, kind, free | 1 << 31); here = free; table(here, len(ids)); free += 16 + 8 * len(ids)
        for j, (key, data) in enumerate(sorted(ids.items())):
            struct.pack_into("<II", out, here + 16 + 8 * j, key, free | 1 << 31); table(free, 1); struct.pack_into("<II", out, free + 16, 0x409, entry); free += 24
            late.append(entry); entries += struct.pack("<IIII", at + len(blobs), len(data), 0, 0); entry += 16
            blobs += data + b"\0" * (-len(data) % 8)
    assert free == dirs
    return bytes(out + entries + blobs), late


def main(png, target):
    pics = list(pictures(png))
    group = struct.pack("<HHH", 0, 1, len(pics)) + b"".join(struct.pack("<BBBBHHIH", s % 256, s % 256, 0, 0, 1, 32, len(b), i + 1) for i, (s, b) in enumerate(pics))
    body, late = resources({ICON: {i + 1: b for i, (_, b) in enumerate(pics)}, GROUP: {1: group}, VERSION: {1: version()}})
    relocs = b"".join(struct.pack("<IIH", o, 0, 3) for o in late)  # 3: address relative to the image
    raw = 20 + 40
    head = struct.pack("<HHIIIHH", 0x8664, 1, 0, raw + len(body) + len(relocs), 1, 0, 0)
    section = struct.pack("<8sIIIIIIHHI", b".rsrc", 0, 0, len(body), raw, raw + len(body), 0, len(late), 0, 0x40000040)
    symbol = struct.pack("<8sIhHBB", b".rsrc", 0, 1, 0, 3, 0)
    open(target, "wb").write(head + section + body + relocs + symbol + struct.pack("<I", 4))
    print(target, len(pics), "sizes", len(body) // 1024, "KB")


main(*sys.argv[1:3])
