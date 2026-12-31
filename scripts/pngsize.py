import struct
import sys

for p in sys.argv[1:]:
    with open(p, "rb") as f:
        head = f.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        print(p, "not a png")
        continue
    w, h = struct.unpack(">II", head[16:24])
    print(p, w, "x", h)
