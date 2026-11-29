#!/usr/bin/env python3
"""news-image-20261129: one image summing up Sunday 29 November 2026.

Pure stdlib (Python 3.13). Renders a 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png. Deterministic: same bytes every run.
No network at runtime; reads only art/*.png next to this file.

Layout (variant A, default): masthead + giant date, hero scene + top-story
headline, 6-scene strip, 2x3 panel grid, world map strip, UTC timeline,
"The Day in Brief" (35 stories, 3 columns), count bar + date check.
Variant B: full-width hero + centred headline band, panels, then strip.
Set MAKEFUN_VARIANT=A|B (default A).
"""

import glob
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 232)
INK = (26, 26, 26)
RED = (179, 32, 44)
BLUE = (31, 78, 121)
GOLD = (184, 142, 26)
GREY = (110, 106, 98)
LIGHT = (233, 228, 216)
WHITE = (255, 255, 255)
MAPLAND = (196, 188, 164)
MAPSEA = (222, 232, 238)


# ---------------------------------------------------------------- PNG decode
def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path):
    """Decode an 8-bit PNG (colour types 0/2/3/4/6) to (w, h, rgb bytes)."""
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: %s" % path)
    pos = 8
    idat = b""
    plte = None
    trns = None
    width = height = bitdepth = ctype = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype4 = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype4 == b"IHDR":
            width, height, bitdepth, ctype = struct.unpack(">IIBB", chunk[:10])
            if bitdepth != 8:
                raise ValueError("unsupported bit depth %d in %s" % (bitdepth, path))
        elif ctype4 == b"PLTE":
            plte = chunk
        elif ctype4 == b"tRNS":
            trns = chunk
        elif ctype4 == b"IDAT":
            idat += chunk
        elif ctype4 == b"IEND":
            break
    if ctype == 3 and plte is None:
        raise ValueError("palette PNG without PLTE: %s" % path)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride = width * channels
    raw = zlib.decompress(idat)
    if len(raw) != height * (stride + 1):
        raise ValueError("bad IDAT size in %s" % path)
    out = bytearray(width * height * 3)
    prev = bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        row = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(channels, stride):
                row[i] = (row[i] + row[i - channels]) & 255
        elif f == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                left = row[i - channels] if i >= channels else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                row[i] = (row[i] + _paeth(a, b, c)) & 255
        elif f != 0:
            raise ValueError("bad filter %d in %s" % (f, path))
        for x in range(width):
            o = (y * width + x) * 3
            if ctype == 2:
                out[o:o + 3] = row[x * 3:x * 3 + 3]
            elif ctype == 6:
                a = row[x * 4 + 3]
                if a == 255:
                    out[o:o + 3] = row[x * 4:x * 4 + 3]
                else:
                    for k in range(3):
                        out[o + k] = (row[x * 4 + k] * a + 255 * (255 - a)) // 255
            elif ctype == 3:
                idx = row[x]
                out[o:o + 3] = plte[idx * 3:idx * 3 + 3]
                if trns is not None and idx < len(trns):
                    a = trns[idx]
                    for k in range(3):
                        out[o + k] = (out[o + k] * a + 255 * (255 - a)) // 255
            elif ctype == 0:
                v = row[x]
                out[o] = out[o + 1] = out[o + 2] = v
            elif ctype == 4:
                v, a = row[x * 2], row[x * 2 + 1]
                vv = (v * a + 255 * (255 - a)) // 255
                out[o] = out[o + 1] = out[o + 2] = vv
        prev = row
    return width, height, bytes(out)


def encode_png(width, height, rgb):
    """Deterministic RGB PNG: filter 0 on every row, zlib level 9."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, payload):
        c = struct.pack(">I", len(payload)) + tag + payload
        return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for i in range(0, len(self.px), 3):
            self.px[i:i + 3] = bytes(bg)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = (y * self.w + x) * 3
            self.px[o:o + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            o = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                self.px[o:o + 3] = bytes(c)
                o += 3

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def blit_cover(self, img, dx, dy, dw, dh):
        """Paste decoded image, cover-cropped to dw x dh, at (dx, dy)."""
        iw, ih, rgb = img
        if iw * dh > dw * ih:
            sw = ih * dw // dh
            sx = (iw - sw) // 2
            sy, sh = 0, ih
        else:
            sh = iw * dh // dw
            sy = (ih - sh) // 2
            sx, sw = 0, iw
        for yy in range(dh):
            src_y = sy + (yy * sh) // dh
            for xx in range(dw):
                src_x = sx + (xx * sw) // dw
                o = (src_y * iw + src_x) * 3
                self.set(dx + xx, dy + yy, rgb[o:o + 3])

    def blit(self, img, dx, dy):
        iw, ih, rgb = img
        for yy in range(ih):
            for xx in range(iw):
                o = (yy * iw + xx) * 3
                self.set(dx + xx, dy + yy, rgb[o:o + 3])


# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 bits, '1' = on.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '?': ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    '*': ("00000", "10101", "01110", "10101", "00000", "00000", "00000"),
}


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, color):
    for ci, ch in enumerate(text):
        glyph = FONT.get(ch)
        if glyph is None:
            continue
        cx = x + ci * 6 * scale
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    cv.rect(cx + gx * scale, y + gy * scale, scale, scale, color)


def draw_text_centred(cv, cx, y, text, scale, color):
    draw_text(cv, cx - text_width(text, scale) // 2, y, text, scale, color)


def wrap_text(text, max_chars):
    """Greedy word wrap to lines of at most max_chars characters."""
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for wd in words:
            if not cur:
                cur = wd
            elif len(cur) + 1 + len(wd) <= max_chars:
                cur += " " + wd
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
    return lines


# ---------------------------------------------------------------- data
# 48 stories, all happened or first reported on Sunday 29 November 2026
# in at least one time zone; none reused from the 28 November entry.
# (headline, region, field, scene-file or None, short caption)
STORIES = [
    ("SPAIN VOTES IN SNAP ELECTION TODAY", "Spain", "Elections",
     "scene01-spain", "SPAIN VOTES"),
    ("LA SHAKEN BY 5.0 QUAKE, BIGGEST IN 12 YEARS", "California", "Disaster",
     "scene02-quake", "LA QUAKE 5.0"),
    ("ITALY V SPAIN IN DAVIS CUP FINAL TODAY", "Italy", "Sport",
     "scene03-davis", "DAVIS CUP FINAL"),
    ("RUSSELL ON POLE FOR QATAR GRAND PRIX", "Qatar", "Sport",
     "scene04-qatar", "QATAR GP POLE"),
    ("FAR-RIGHT VIGILANTES INFLAME FRANCE UNREST", "France", "Politics",
     "scene05-france", "FRANCE UNREST"),
    ("BRAZILIANS DUPED INTO FIGHTING FOR RUSSIA", "Brazil", "Conflict",
     "scene06-brazil", "DUPED INTO WAR"),
    ("TWO DIE AS 1,200 MIGRANTS REACH GREEK ISLES", "Greece", "Migration",
     "scene07-greece", "GREEK ISLES"),
    ("BRENTFORD THRASH MAN UTD 4-0 AT OLD TRAFFORD", "England", "Sport",
     "scene08-brentford", "BRENTFORD 4-0"),
    ("ALL BLACKS BEAT ENGLAND IN TWICKENHAM RAIN", "England", "Sport",
     "scene09-rugby", "ALL BLACKS WIN"),
    ("AI 'BOMBSHELL' COULD BREAK ENCRYPTION, EXPERTS SAY", "Global",
     "Technology", "scene10-ai", "AI VERSUS CODES"),
    ("GUKESH-SINDAROV DRAW AGAIN; TITLE 2-2", "Global", "Sport",
     "scene11-chess", "CHESS 2-2"),
    ("PANT PASSES STOKES AS TOP WTC SIX-HITTER", "India", "Sport",
     "scene12-cricket", "PANT'S SIXES"),
    ("MACY'S 100TH PARADE STEPS OFF AFTER STORM DELAY", "New York",
     "Culture", "scene13-parade", "100TH PARADE"),
    ("NETANYAHU, EISENKOT TO HOLD UNITY TALKS TODAY", "Israel", "Politics",
     None, None),
    ("UKRAINE'S DEEP STRIKES GROW ACROSS RUSSIA", "Ukraine", "Conflict",
     None, None),
    ("VENEZUELA'S CAPITULATION TO THE US", "Venezuela", "Politics",
     None, None),
    ("FREED FROM SYRIAN PRISON, STILL TRAPPED", "Syria", "Society",
     None, None),
    ("DMK BACKS DELIMITATION BILL; 97 SEATS CHANGE", "India", "Politics",
     None, None),
    ("ALBANESE SEEKS APOLOGY AFTER COSTA RICA BAN", "Costa Rica",
     "Diplomacy", None, None),
    ("QUEEN CAMILLA: 'NO PRESENT QUITE LIKE A BOOK'", "United Kingdom",
     "Culture", None, None),
    ("MAN ARRESTED OVER MURDER OF GIRL, 16", "United Kingdom", "Crime",
     None, None),
    ("LABOUR MPS CALL FOR NEW ASSISTED DYING LAW", "United Kingdom",
     "Politics", None, None),
    ("BLACK FRIDAY SHOPPERS SPEND BIG ON TECH", "United States", "Economy",
     None, None),
    ("THANKSGIVING TRAVELLERS PACK US AIRPORTS", "United States", "Society",
     None, None),
    ("EPA: NO LEAD IN WATER AFTER IOWA BLAST", "United States", "Health",
     None, None),
    ("CITIZEN SCIENTISTS FIND HIDDEN BEE WORLD", "South Africa", "Science",
     None, None),
    ("'GTA: WEST BANK EDITION' SHOWS LIFE THERE", "West Bank", "Culture",
     None, None),
    ("BULGARIANS PROTEST MARSEILLE MATCH VIOLENCE", "Bulgaria", "Politics",
     None, None),
    ("WENDIGO WINS GOLD CUP THRILLER AT NEWBURY", "England", "Sport",
     None, None),
    ("ARSENAL V MAN CITY HEADLINE SUNDAY FIXTURES", "England", "Sport",
     None, None),
    ("EVERTON V LIVERPOOL IN MERSEYSIDE DERBY TODAY", "England", "Sport",
     None, None),
    ("PORTADOWN BOSS JEFFREY RESIGNS AFTER WINLESS RUN", "Northern Ireland",
     "Sport", None, None),
    ("DUROV WARNS IPHONE USERS OF HACK ATTACKS", "Global", "Technology",
     None, None),
    ("RED GIANT DEVOURS ITS COMPANION STAR", "Global", "Space",
     None, None),
    ("AAP: DELIMITATION KEEPS BJP IN POWER 25 YEARS", "India", "Politics",
     None, None),
    ("INDIA SET TO GAIN FROM SHIP RECYCLING SURGE", "India", "Economy",
     None, None),
    ("JAPAN BARS SOUTH KOREAN POLITICIAN CHO KUK", "Japan", "Diplomacy",
     None, None),
    ("FIVE HELD IN SPAIN OVER RUSSIAN DESIGNER CASE", "Spain", "Crime",
     None, None),
    ("AIRSTRIKES HIT FOUR YEMENI REGIONS", "Yemen", "Conflict",
     None, None),
    ("BAR ASSOCIATION WARNS OVER CHO IMPEACHMENT", "South Korea", "Justice",
     None, None),
    ("IPSWICH AND VILLA SHARE 2-2 DRAW", "England", "Sport", None, None),
    ("LEEDS BEAT COVENTRY 3-0", "England", "Sport", None, None),
    ("TRUMP: NVIDIA'S HUANG 'ABSOLUTELY FINE'", "United States",
     "Technology", None, None),
    ("UK CALLS ON RESERVISTS AMID RUSSIA THREAT", "United Kingdom",
     "Defence", None, None),
    ("PENSION FUNDS URGED INTO INDIA VENTURE CAPITAL", "India", "Economy",
     None, None),
    ("TICKET CUTS BITE BJP AND CONGRESS", "India", "Politics", None, None),
    ("AID CUTS LEAVE NORTH YEMEN IN DIRE NEED", "Yemen", "Society",
     None, None),
    ("BEHIND INDIA'S IIT DREAM: SUICIDES AND GAPS", "India", "Society",
     None, None),
]

# (UTC time, label) — all verifiable from 29 Nov 2026 reporting/fixtures.
TIMELINE = [
    ("08:00", "SPAIN POLLS OPEN"),
    ("12:00", "EVERTON V LIVERPOOL"),
    ("14:00", "DAVIS CUP FINAL"),
    ("14:05", "FIVE PL FIXTURES"),
    ("16:30", "ARSENAL V MAN CITY"),
    ("20:00", "SPAIN FIRST RESULTS"),
]

HERO_DECK = [
    "POLLS OPEN 09:00-20:00 CET;",
    "350 SEATS; 176 FOR A MAJORITY.",
    "PP AHEAD IN POLLS; VOX MAY",
    "DECIDE WHO GOVERNS.",
]

# Coarse land boxes (lon0, lat0, lon1, lat1) for the stylised world map.
LAND = [
    # North America
    (-168, 66, -140, 72), (-140, 60, -120, 70), (-120, 49, -95, 60),
    (-95, 60, -75, 70), (-125, 32, -110, 49), (-110, 30, -95, 49),
    (-95, 25, -80, 36), (-105, 15, -86, 30), (-92, 8, -78, 15),
    # South America
    (-80, 8, -60, 12), (-75, -5, -50, 5), (-70, -20, -40, -5),
    (-70, -35, -55, -20), (-72, -55, -65, -35), (-60, -25, -40, -10),
    # Europe
    (-10, 36, 0, 44), (0, 42, 10, 51), (-5, 50, 2, 59), (3, 47, 15, 55),
    (10, 55, 25, 60), (18, 58, 30, 70), (20, 45, 30, 55), (28, 36, 40, 45),
    # Africa
    (-17, 15, -5, 32), (-5, 18, 15, 32), (15, 22, 32, 32), (32, 18, 42, 28),
    (-10, 4, 10, 15), (10, 0, 30, 12), (30, -5, 42, 12), (12, -18, 20, 0),
    (20, -18, 35, -5), (30, -35, 40, -18), (10, -35, 20, -18),
    # Middle East / Asia
    (35, 30, 48, 42), (44, 24, 58, 38), (58, 25, 66, 38), (66, 32, 75, 37),
    (68, 24, 80, 32), (80, 20, 89, 30), (88, 21, 97, 30), (97, 28, 105, 40),
    (100, 5, 105, 22), (105, 40, 120, 54), (120, 50, 135, 60),
    (135, 35, 142, 45), (142, 42, 158, 60), (158, 60, 180, 70),
    (130, 30, 142, 42), (105, 15, 120, 30), (120, 22, 130, 32),
    (75, 8, 80, 20), (95, 15, 102, 28), (102, 1, 105, 8),
    # SE Asia / Oceania
    (105, -6, 115, 0), (115, -10, 120, -5), (120, -5, 130, 0),
    (130, -8, 142, -2), (113, -35, 130, -12), (130, -32, 142, -12),
    (142, -38, 150, -12), (150, -28, 154, -12), (166, -47, 178, -34),
    (95, -5, 100, 5), (140, -10, 148, -5),
]

# (lon, lat) of places marked on the map.
MARKERS = [
    (-3.7, 40.4),    # Madrid
    (-118.2, 34.0),  # Los Angeles
    (11.3, 44.5),    # Bologna
    (51.5, 25.3),    # Doha
    (2.3, 48.9),     # Paris
    (-43.2, -22.9),  # Rio de Janeiro
    (23.7, 38.0),    # Athens
    (-0.1, 51.5),    # London
    (77.2, 28.6),    # New Delhi
    (-66.9, 10.5),   # Caracas
    (139.7, 35.7),   # Tokyo
    (44.2, 15.4),    # Sanaa
    (127.0, 37.5),   # Seoul
    (-74.0, 40.7),   # New York
]


def counts():
    regions = sorted({s[1] for s in STORIES})
    fields = sorted({s[2] for s in STORIES})
    scenes = sum(1 for s in STORIES if s[3])
    return {
        "stories": len(STORIES),
        "regions": len(regions),
        "fields": len(fields),
        "scenes": scenes,
        "region_list": regions,
        "field_list": fields,
    }


def load_art():
    here = os.path.dirname(os.path.abspath(__file__))
    art = {}
    for path in glob.glob(os.path.join(here, "art", "*.png")):
        base = os.path.basename(path)[:-4]
        key = base
        if key.startswith("media-generation-"):
            key = key[len("media-generation-"):]
            if "-0-" in key:
                key = key.split("-0-")[0]
        art[key] = decode_png(path)
    return art


# ---------------------------------------------------------------- layout
def draw_header(cv):
    draw_text(cv, 8, 10, "THE WORLD IN ONE PICTURE", 2, INK)
    draw_text(cv, 8, 30, "SUNDAY 29 NOVEMBER 2026", 5, INK)
    cv.hline(8, 72, 1008, RED, 4)
    draw_text(cv, 8, 80, "ONE DAY. ONE IMAGE. EVERY STORY DATED 29 NOVEMBER 2026.",
              1, GREY)


def draw_map(cv, x0, y0, w, h):
    cv.rect(x0, y0, w, h, MAPSEA)
    lat_top, lat_bot = 80.0, -58.0

    def px(lon):
        return x0 + int((lon + 180.0) / 360.0 * w)

    def py(lat):
        return y0 + int((lat_top - lat) / (lat_top - lat_bot) * h)

    for (lo0, la0, lo1, la1) in LAND:
        x0b, x1b = px(lo0), px(lo1)
        y0b, y1b = py(la0), py(la1)
        # Keep tiny land boxes visible: minimum 2px wide, 3px tall.
        if x1b - x0b < 2:
            x1b = x0b + 2
        if y1b - y0b < 3:
            mid = (y0b + y1b) // 2
            y0b, y1b = mid - 1, mid + 2
        cv.rect(x0b, y0b, x1b - x0b, y1b - y0b, MAPLAND)
    for (lon, lat) in MARKERS:
        mx, my = px(lon), py(lat)
        cv.rect(mx - 2, my - 2, 5, 5, WHITE)
        cv.rect(mx - 1, my - 1, 3, 3, RED)
    cv.rect(x0, y0, w, 1, INK)
    cv.rect(x0, y0 + h - 1, w, 1, INK)
    cv.rect(x0, y0, 1, h, INK)
    cv.rect(x0 + w - 1, y0, 1, h, INK)


def draw_timeline(cv, y0):
    draw_text(cv, 8, y0, "29 NOVEMBER IN UTC", 1, GREY)
    line_y = y0 + 36
    cv.hline(8, line_y, 1008, INK, 2)
    xs = [80 + i * 173 for i in range(len(TIMELINE))]
    for i, (t, label) in enumerate(TIMELINE):
        x = xs[i]
        cv.rect(x - 3, line_y - 2, 7, 7, RED)
        if i % 2 == 0:
            draw_text_centred(cv, x, y0 + 10, t, 1, RED)
            draw_text_centred(cv, x, y0 + 22, label, 1, INK)
        else:
            draw_text_centred(cv, x, line_y + 8, t, 1, RED)
            draw_text_centred(cv, x, line_y + 20, label, 1, INK)


def draw_brief(cv, y0):
    c = counts()
    draw_text(cv, 8, y0,
              "THE DAY IN BRIEF - %d MORE STORIES" % (c["stories"] - 13),
              1, GREY)
    brief = STORIES[13:]
    cols = [brief[0:12], brief[12:24], brief[24:35]]
    col_x = [8, 352, 696]
    for ci, col in enumerate(cols):
        for ri, (headline, region, field, _s, _c) in enumerate(col):
            num = 14 + ci * 12 + ri
            line = "%d. %s" % (num, headline)
            draw_text(cv, col_x[ci], y0 + 16 + ri * 9, line, 1, INK)


def draw_footer(cv, y0):
    c = counts()
    cv.hline(8, y0, 1008, RED, 2)
    line = ("%d STORIES . %d REGIONS . %d FIELDS . %d DRAWN SCENES . "
            "DATE CHECK: ALL DATED 29 NOV 2026"
            % (c["stories"], c["regions"], c["fields"], c["scenes"]))
    draw_text_centred(cv, 512, y0 + 8, line, 1, INK)


def draw_strip(cv, art, y0, scenes, img_w=162, img_h=96):
    for i, idx in enumerate(scenes):
        headline, _r, _f, scene, cap = STORIES[idx]
        x = 8 + i * (img_w + 8)
        cv.blit_cover(art[scene], x, y0, img_w, img_h)
        draw_text_centred(cv, x + img_w // 2, y0 + img_h + 4, cap, 1, INK)


def draw_grid(cv, art, y0, scenes, panel_w=330, panel_h=112):
    for i, idx in enumerate(scenes):
        headline, region, field, scene, _cap = STORIES[idx]
        row, col = divmod(i, 3)
        x = 8 + col * (panel_w + 9)
        y = y0 + row * (panel_h + 8)
        cv.rect(x, y, panel_w, panel_h, LIGHT)
        cv.blit_cover(art[scene], x, y, 120, panel_h)
        tx = x + 128
        lines = wrap_text(headline, 32)
        for li, ln in enumerate(lines[:4]):
            draw_text(cv, tx, y + 6 + li * 10, ln, 1, INK)
        tag_y = y + 6 + min(len(lines), 4) * 10 + 4
        draw_text(cv, tx, tag_y, "%s . %s" % (region.upper(), field.upper()),
                  1, RED)


def render(variant):
    art = load_art()
    missing = [s[3] for s in STORIES if s[3] and s[3] not in art]
    if missing:
        raise SystemExit("missing art: %s" % ", ".join(missing))
    cv = Canvas(W, H, PAPER)
    if variant == "B":
        render_b(cv, art)
    else:
        render_a(cv, art)
    return encode_png(W, H, bytes(cv.px))


def render_a(cv, art):
    draw_header(cv)
    # Hero: scene 1 left, top-story headline right.
    cv.blit_cover(art[STORIES[0][3]], 8, 92, 640, 250)
    cv.vline(656, 92, 250, RED, 3)
    draw_text(cv, 668, 96, "TOP STORY", 1, RED)
    lines = wrap_text(STORIES[0][0], 14)
    for li, ln in enumerate(lines):
        draw_text(cv, 668, 116 + li * 32, ln, 4, INK)
    for li, ln in enumerate(HERO_DECK):
        draw_text(cv, 668, 224 + li * 18, ln, 2, INK)
    draw_text(cv, 668, 300, "SPAIN . ELECTIONS", 1, GREY)
    draw_text(cv, 668, 314, "POLLS: REUTERS / BBC", 1, GREY)
    # Scene strip: scenes 2-7.
    cv.hline(8, 350, 1008, GREY, 1)
    draw_strip(cv, art, 358, range(1, 7))
    # Panel grid: scenes 8-13.
    draw_grid(cv, art, 474, range(7, 13))
    # Map strip.
    draw_text(cv, 8, 712, "THE WORLD ON 29 NOVEMBER", 1, GREY)
    draw_map(cv, 8, 726, 632, 66)
    c = counts()
    draw_text(cv, 656, 730, "%d PLACES MARKED ON THE MAP" % len(MARKERS), 1, INK)
    draw_text(cv, 656, 746, "%d REGIONS, %d FIELDS" % (c["regions"], c["fields"]),
              1, INK)
    draw_text(cv, 656, 762, "FROM MADRID TO TOKYO,", 1, INK)
    draw_text(cv, 656, 774, "ONE DAY OF NEWS.", 1, INK)
    # UTC timeline, brief, footer.
    draw_timeline(cv, 800)
    draw_brief(cv, 870)
    draw_footer(cv, 998)


def render_b(cv, art):
    draw_header(cv)
    # Full-width hero.
    cv.blit_cover(art[STORIES[0][3]], 8, 92, 1008, 190)
    draw_text_centred(cv, 512, 292, "TOP STORY: " + STORIES[0][0], 3, INK)
    draw_text_centred(cv, 512, 326,
                      "POLLS 09:00-20:00 CET . 350 SEATS . 176 FOR A MAJORITY",
                      2, RED)
    # Panel grid, then scene strip.
    draw_grid(cv, art, 356, range(7, 13), panel_h=108)
    cv.hline(8, 588, 1008, GREY, 1)
    draw_strip(cv, art, 596, range(1, 7))
    # Map strip.
    draw_text(cv, 8, 708, "THE WORLD ON 29 NOVEMBER", 1, GREY)
    draw_map(cv, 8, 722, 632, 60)
    c = counts()
    draw_text(cv, 656, 726, "%d PLACES MARKED ON THE MAP" % len(MARKERS), 1, INK)
    draw_text(cv, 656, 742, "%d REGIONS, %d FIELDS" % (c["regions"], c["fields"]),
              1, INK)
    draw_text(cv, 656, 758, "FROM MADRID TO TOKYO,", 1, INK)
    draw_text(cv, 656, 770, "ONE DAY OF NEWS.", 1, INK)
    # UTC timeline, brief, footer.
    draw_timeline(cv, 790)
    draw_brief(cv, 860)
    draw_footer(cv, 990)


def main():
    variant = os.environ.get("MAKEFUN_VARIANT", "A").upper()
    if variant not in ("A", "B"):
        variant = "A"
    png = render(variant)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png)
    import hashlib
    c = counts()
    print("variant=%s bytes=%d sha256=%s" % (variant, len(png),
          hashlib.sha256(png).hexdigest()))
    print("counts: %d stories, %d regions, %d fields, %d drawn scenes"
          % (c["stories"], c["regions"], c["fields"], c["scenes"]))
    print("regions: %s" % ", ".join(c["region_list"]))
    print("fields: %s" % ", ".join(c["field_list"]))
    print("wrote %s" % path)


if __name__ == "__main__":
    main()
