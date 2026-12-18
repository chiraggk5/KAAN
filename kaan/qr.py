"""A small QR code encoder, so the gateway can print motor labels with no internet and no extra package.

Byte mode, error-correction level M (about 15 % of the symbol can be dirty or torn and it still
scans), versions 1 to 10 (up to 213 bytes: plenty for a URL or a Wi-Fi join code). Follows
ISO/IEC 18004; the structure follows Project Nayuki's reference encoder. Checked in the tests
against published codewords and format strings.
"""
from __future__ import annotations

# version -> (EC codewords per block, [(number of blocks, data codewords per block), ...]) at level M
_M = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
      6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
      10: (26, [(4, 43), (1, 44)])}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}
_FORMAT_M = 0                       # level M's two format bits

# ------------------------------------------------------------------ GF(256) and Reed-Solomon
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def rs_divisor(degree: int) -> list[int]:
    res = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            res[j] = _mul(res[j], root)
            if j + 1 < degree:
                res[j] ^= res[j + 1]
        root = _mul(root, 2)
    return res


def rs_remainder(data: list[int], degree: int) -> list[int]:
    div = rs_divisor(degree)
    res = [0] * degree
    for b in data:
        f = b ^ res.pop(0)
        res.append(0)
        for i, c in enumerate(div):
            res[i] ^= _mul(c, f)
    return res


def format_bits(mask: int, ecl: int = _FORMAT_M) -> int:
    data = ecl << 3 | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return (data << 10 | rem) ^ 0x5412


def version_bits(ver: int) -> int:
    rem = ver
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    return ver << 12 | rem


# ------------------------------------------------------------------ encoding
def _codewords(data: bytes) -> tuple[int, list[int]]:
    for ver in range(1, 11):
        ec, groups = _M[ver]
        cap = sum(n * k for n, k in groups)
        cc_bits = 8 if ver < 10 else 16
        if 4 + cc_bits + 8 * len(data) <= cap * 8:
            break
    else:
        raise ValueError(f"too long for a version 10 QR code at level M: {len(data)} bytes, at most 213")
    bits: list[int] = []

    def put(v: int, n: int) -> None:
        bits.extend((v >> (n - 1 - i)) & 1 for i in range(n))

    put(0b0100, 4)
    put(len(data), cc_bits)
    for b in data:
        put(b, 8)
    put(0, min(4, cap * 8 - len(bits)))
    put(0, (-len(bits)) % 8)
    pad = [0xEC, 0x11]
    k = 0
    while len(bits) < cap * 8:
        put(pad[k % 2], 8)
        k += 1
    dw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    blocks, pos = [], 0
    for n, k in groups:
        for _ in range(n):
            blocks.append(dw[pos:pos + k])
            pos += k
    ecs = [rs_remainder(b, ec) for b in blocks]
    out = []
    for i in range(max(len(b) for b in blocks)):
        out.extend(b[i] for b in blocks if i < len(b))
    for i in range(ec):
        out.extend(e[i] for e in ecs)
    return ver, out


def _mask(m: int, x: int, y: int) -> bool:
    return [(x + y) % 2 == 0, y % 2 == 0, x % 3 == 0, (x + y) % 3 == 0, (x // 3 + y // 2) % 2 == 0,
            x * y % 2 + x * y % 3 == 0, (x * y % 2 + x * y % 3) % 2 == 0, ((x + y) % 2 + x * y % 3) % 2 == 0][m]


def _penalty(g: list[list[bool]]) -> int:
    n = len(g)
    p = 0
    lines = g + [list(c) for c in zip(*g)]
    pat1 = [True, False, True, True, True, False, True, False, False, False, False]
    pat2 = pat1[::-1]
    for row in lines:
        run, prev = 0, None
        for v in row:
            if v == prev:
                run += 1
            else:
                if run >= 5:
                    p += run - 2
                run, prev = 1, v
        if run >= 5:
            p += run - 2
        for i in range(n - 10):
            seg = row[i:i + 11]
            if seg == pat1 or seg == pat2:
                p += 40
    for y in range(n - 1):
        for x in range(n - 1):
            if g[y][x] == g[y][x + 1] == g[y + 1][x] == g[y + 1][x + 1]:
                p += 3
    dark = sum(map(sum, g))
    p += abs(dark * 20 - n * n * 10) // (n * n) * 10
    return p


def encode(text: str | bytes) -> list[list[bool]]:
    """The module grid, True = dark. Add a 4-module light border when drawing it."""
    data = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    ver, cw = _codewords(data)
    n = ver * 4 + 17
    g = [[False] * n for _ in range(n)]
    fn = [[False] * n for _ in range(n)]

    def setf(x, y, v):
        g[y][x] = v
        fn[y][x] = True

    for i in range(n):                                  # timing patterns
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):     # finders with separators
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    d = max(abs(dx), abs(dy))
                    setf(x, y, d not in (2, 4))
    al = _ALIGN[ver]
    for i, ax in enumerate(al):                         # alignment patterns
        for j, ay in enumerate(al):
            if (i == 0 and j == 0) or (i == 0 and j == len(al) - 1) or (i == len(al) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format(mask):
        b = format_bits(mask)
        bit = lambda i: (b >> i) & 1 == 1
        for i in range(6):
            setf(8, i, bit(i))
        setf(8, 7, bit(6))
        setf(8, 8, bit(7))
        setf(7, 8, bit(8))
        for i in range(9, 15):
            setf(14 - i, 8, bit(i))
        for i in range(8):
            setf(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            setf(8, n - 15 + i, bit(i))
        setf(8, n - 8, True)                            # the dark module

    draw_format(0)                                      # reserve the format areas
    if ver >= 7:
        vb = version_bits(ver)
        for i in range(18):
            v = (vb >> i) & 1 == 1
            a, b2 = n - 11 + i % 3, i // 3
            setf(a, b2, v)
            setf(b2, a, v)
    i, total = 0, len(cw) * 8                           # zig-zag data placement
    right = n - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(n):
            for j in range(2):
                x = right - j
                up = ((right + 1) & 2) == 0
                y = n - 1 - vert if up else vert
                if not fn[y][x] and i < total:
                    g[y][x] = (cw[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2
    best = None
    for m in range(8):
        t = [row[:] for row in g]
        for y in range(n):
            for x in range(n):
                if not fn[y][x] and _mask(m, x, y):
                    t[y][x] = not t[y][x]
        g0, g[:] = [r[:] for r in g], t
        draw_format(m)
        score = _penalty(g)
        if best is None or score < best[0]:
            best = (score, [r[:] for r in g])
        g[:] = g0
    return best[1]


def svg(text: str | bytes, px: int = 4, border: int = 4, dark: str = "#000") -> str:
    """A crisp SVG of the code: one path, scales to any print size."""
    g = encode(text)
    n = len(g) + 2 * border
    d = "".join(f"M{x + border},{y + border}h1v1h-1z" for y, row in enumerate(g) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * px}" height="{n * px}" '
            f'shape-rendering="crispEdges" role="img"><rect width="{n}" height="{n}" fill="#fff"/>'
            f'<path d="{d}" fill="{dark}"/></svg>')
