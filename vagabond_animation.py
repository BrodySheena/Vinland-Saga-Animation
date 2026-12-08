"""
Vagabond letter animation.

Everything is drawn with colored text characters. The timeline follows the
reference clip: six slow shots, each one drifting, separated by white
light-bloom cuts, with leaves blowing right-to-left the whole way through.

    0.0 -  5.0   close profile, sunset behind
    5.0 -  8.4   low angle behind the straw hat, god rays
    8.4 - 11.5   wide wheat field, tree at the left edge
   11.5 - 14.5   back of the hat, drifting up
   14.5 - 17.8   closer on the hat, wind picking up
   17.8 - 21.0   wide field again, then fade

Controls:
    SPACE  pause / resume
    R      restart
    LEFT   / RIGHT   jump a shot
    ESC    quit
"""

import math
import random

import pygame

# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------
CELL_W, CELL_H = 9, 15
COLS, ROWS = 148, 56
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H
FPS = 30
LOOP_PAUSE = 1.4

RAMP = " .,:;irsXA253hMHGS#9B&@"

CUTS = [0.0, 5.0, 8.4, 11.5, 14.5, 17.8, 21.0]
FLASH = 0.30  # white bloom either side of a cut

# palette pulled off the reference frames
GOLD_HI = (255, 244, 205)
GOLD = (252, 196, 72)
AMBER = (238, 128, 36)
SKY_PALE = (255, 226, 140)
CLOUD = (255, 242, 214)
WHEAT_HI = (252, 196, 84)
WHEAT_LO = (196, 112, 34)
INK = (64, 40, 26)
INK_SOFT = (104, 70, 44)
PALE_SKIN = (250, 238, 216)
HAIR = (252, 248, 238)
LEAF = (92, 54, 28)
TREE = (52, 34, 22)

random.seed(11)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return (int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t))


def ramp_char(v):
    if v <= 0.02:
        return " "
    if v >= 0.999:
        v = 0.999
    return RAMP[int(v * len(RAMP))]


def cell(v, col):
    """A character plus a colour dimmed to match its density."""
    f = 0.62 + 0.38 * (1.0 if v > 1 else (0.0 if v < 0 else v))
    return ramp_char(v), (int(col[0] * f), int(col[1] * f), int(col[2] * f))


def smooth(t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------
# value noise
# ----------------------------------------------------------------------------
_P = list(range(256))
random.shuffle(_P)
_P *= 2


def noise2(x, y):
    xi, yi = int(x) & 255, int(y) & 255
    xf, yf = x - int(x), y - int(y)
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)

    def h(a, b):
        return (_P[(_P[a] + b) & 255] / 127.5) - 1.0

    return lerp(lerp(h(xi, yi), h(xi + 1, yi), u),
                lerp(h(xi, yi + 1), h(xi + 1, yi + 1), u), v)


# ----------------------------------------------------------------------------
# shared background pieces
# ----------------------------------------------------------------------------
def sun_rays(c, r, sx, sy, t, strength):
    """Straight god rays fanning out of the sun, slowly turning."""
    dx, dy = (c - sx) * 0.52, (r - sy)
    d = math.hypot(dx, dy)
    if d < 0.6:
        return strength
    ang = math.atan2(dy, dx)
    fan = math.sin(ang * 7.0 + t * 0.18) * 0.5 + 0.5
    fan *= math.sin(ang * 3.0 - t * 0.11) * 0.5 + 0.5
    falloff = max(0.0, 1.0 - d / 70.0)
    core = max(0.0, 1.0 - d / 18.0) ** 1.6
    return strength * (fan * falloff * 0.55 + core * 1.1)


def sky(c, r, t, horizon, sx, sy):
    y = r / max(1.0, horizon)
    col = mix(SKY_PALE, GOLD, min(1.0, y * 1.5))
    col = mix(col, AMBER, max(0.0, y - 0.45) * 1.6)
    v = 0.70 + 0.14 * noise2(c * 0.06 + t * 0.2, r * 0.1)
    g = sun_rays(c, r, sx, sy, t, 1.0)
    if g > 0:
        col = mix(col, GOLD_HI, min(0.95, g))
        v += g * 0.5
    return v, col


def clouds(c, r, t, band_y, thick, v, col):
    d = abs(r - band_y) / thick
    if d < 1.0:
        n = noise2(c * 0.08 + t * 0.07, r * 0.25)
        m = (1.0 - d) * (0.55 + n * 0.75)
        if m > 0.18:
            return v + m * 0.25, mix(col, CLOUD, min(0.9, m))
    return v, col


def wheat(c, r, t, horizon, gust, v, col):
    depth = (r - horizon) / max(1.0, ROWS - horizon)
    sway = math.sin(t * 1.6 + c * 0.22 + r * 0.1) * gust
    blade = noise2(c * 0.5 + sway * 1.4, r * 0.85 + t * 0.35)
    v = 0.76 + depth * 0.10 + blade * 0.18
    col = mix(WHEAT_HI, WHEAT_LO, depth * 0.85 + 0.15)
    if blade > 0.45:
        col = mix(col, GOLD_HI, 0.45)
    elif blade < -0.55:
        col = mix(col, INK, 0.30)
    return v, col


# ----------------------------------------------------------------------------
# silhouettes, built from shapes rather than traced art
# ----------------------------------------------------------------------------
def hat_mask(cx, cy, s):
    """Woven conical hat seen from behind, plus shoulders below it."""
    cells = {}
    rows = int(13 * s)
    for i in range(rows):
        p = i / max(1, rows - 1)
        w = lerp(3.0, 22.0, p ** 0.72) * s
        rr = int(cy - 11 * s + p * 11 * s)
        for c in range(int(cx - w), int(cx + w) + 1):
            e = abs(c - cx) / max(w, 0.01)
            cells[(c, rr)] = ("rim" if e > 0.86 or p > 0.93 else "hat", p, e)
    # brim lip
    for c in range(int(cx - 23 * s), int(cx + 23 * s) + 1):
        e = abs(c - cx) / (23 * s)
        if e <= 1.0:
            rr = int(cy + 0.4 * s + math.cos(e * 1.5) * 1.2 * s)
            cells[(c, rr)] = ("rim", 1.0, e)
    # shoulders / back
    for i in range(int(14 * s)):
        p = i / max(1, int(14 * s) - 1)
        w = lerp(14.0, 24.0, p) * s
        rr = int(cy + 2 * s + p * 13 * s)
        for c in range(int(cx - w), int(cx + w) + 1):
            e = abs(c - cx) / max(w, 0.01)
            cells[(c, rr)] = ("body", p, e)
    return cells


def face_profile(c, r, cx, cy, s):
    """Right-facing profile: returns None, 'hair', 'skin' or 'line'."""
    dy = (r - cy) / s
    if dy < -16 or dy > 15:
        return None
    # silhouette boundary sweeping down forehead -> nose -> lips -> chin
    b = (math.cos(dy * 0.11) * 9.5
         - 3.2 * math.exp(-((dy + 1.0) ** 2) / 5.0)      # brow
         + 4.0 * math.exp(-((dy - 2.6) ** 2) / 1.8)      # nose
         + 1.4 * math.exp(-((dy - 6.4) ** 2) / 2.4))     # lips
    left = cx - b * s * 1.9
    if c < left:
        return None
    if c > cx + 34 * s:
        return None
    if abs(c - left) < 1.2 * s:
        return "line"
    if dy < -3.5 + math.sin(c * 0.15) * 1.6:
        return "hair"
    if abs(dy - 1.4) < 1.0 and (c - left) < 9 * s:
        return "line"  # eye
    return "skin"


def resting_figure(c, r, cx, cy, s):
    """Low mass of a seated figure half-sunk in the wheat."""
    dx, dy = (c - cx) / (22 * s), (r - cy) / (6.5 * s)
    if dx * dx + dy * dy <= 1.0 and r <= cy + 4 * s:
        return True
    dx, dy = (c - cx - 5 * s) / (6.5 * s), (r - cy + 7.0 * s) / (5.0 * s)
    return dx * dx + dy * dy <= 1.0


# ----------------------------------------------------------------------------
# leaves
# ----------------------------------------------------------------------------
class Leaf:
    __slots__ = ("x", "y", "sp", "ph", "am", "ch", "br", "sz")

    def __init__(self):
        self.reset(True)

    def reset(self, anywhere=False):
        self.x = random.uniform(-6, COLS + 6) if anywhere else random.uniform(COLS + 1, COLS + 30)
        self.y = random.uniform(-6, ROWS * 0.8)
        self.sp = random.uniform(9.0, 30.0)
        self.ph = random.uniform(0, math.tau)
        self.am = random.uniform(0.6, 2.4)
        self.sz = random.random()
        self.ch = random.choice("0oOc*" if self.sz > 0.7 else "ov,`'.")
        self.br = random.uniform(0.4, 1.0)

    def step(self, dt, t):
        self.x -= self.sp * dt
        self.y += (math.sin(t * 2.0 + self.ph) * self.am + 2.6) * dt
        if self.x < -4 or self.y > ROWS + 2:
            self.reset()


# ----------------------------------------------------------------------------
# the six shots
# ----------------------------------------------------------------------------
def shot_face(buf, t, p):
    """0-5s: extreme close profile, sunset behind, very slow push in."""
    s = 1.0 + p * 0.08
    cx, cy = COLS * (0.46 - p * 0.03), ROWS * (0.46 + p * 0.03)
    sx, sy = COLS * 0.12, ROWS * 0.62
    for r in range(ROWS):
        for c in range(COLS):
            v, col = sky(c, r, t, ROWS * 0.95, sx, sy)
            v, col = clouds(c, r, t, ROWS * 0.34, 7.0, v, col)
            part = face_profile(c, r, cx, cy, s * 1.45)
            if part == "hair":
                strand = math.sin(c * 0.9 + r * 0.35 + noise2(c * 0.2, r * 0.2) * 3.0)
                col = INK if strand > 0.9 else mix(HAIR, GOLD, 0.12)
                v = 0.92
            elif part == "skin":
                col = mix(PALE_SKIN, GOLD, 0.20)
                v = 0.80 + 0.10 * noise2(c * 0.2, r * 0.2)
            elif part == "line":
                col = INK
                v = 0.99
            buf[r][c] = cell(v, col)


def shot_hat(buf, t, p, scale, rise, gust):
    """Low angle behind the straw hat, backlit, leaves crossing."""
    cx = COLS * (0.52 - p * 0.02)
    cy = ROWS * (rise - p * 0.07)
    sx, sy = COLS * 0.18, ROWS * 0.30
    mask = hat_mask(cx, cy, scale)
    for r in range(ROWS):
        for c in range(COLS):
            v, col = sky(c, r, t, ROWS * 0.92, sx, sy)
            v, col = clouds(c, r, t, ROWS * 0.22, 6.0, v, col)
            m = mask.get((c, r))
            if m is not None:
                kind, q, e = m
                if kind == "hat":
                    weave = math.sin(q * 34.0 + e * 5.0) * 0.5 + 0.5
                    col = mix(INK, (150, 96, 46), weave * 0.6)
                    v = 0.80 + weave * 0.18
                elif kind == "rim":
                    col = mix(GOLD_HI, HAIR, 0.3)
                    v = 0.99
                else:
                    fold = noise2(c * 0.35, r * 0.4 + 9.0)
                    col = mix(PALE_SKIN, INK, 0.55 + fold * 0.45)
                    v = 0.85 + abs(fold) * 0.12
                light = max(0.0, 1.0 - abs(c - (cx - 16 * scale)) / (18 * scale))
                if light > 0:
                    col = mix(col, GOLD_HI, light * 0.45)
            buf[r][c] = cell(v, col)


def shot_field(buf, t, p, zoom):
    """Wide wheat field: tree at the left edge, clouds, a figure resting."""
    horizon = ROWS * (0.50 + p * 0.02)
    sx, sy = COLS * (0.30 - p * 0.02), horizon - 3.0
    gust = 0.7 + 0.5 * math.sin(t * 0.6)
    fx, fy = COLS * (0.55 + p * 0.02), horizon + ROWS * 0.12
    trunk = COLS * (0.055 - p * 0.03)
    for r in range(ROWS):
        for c in range(COLS):
            if r < horizon:
                v, col = sky(c, r, t, horizon, sx, sy)
                v, col = clouds(c, r, t, horizon * 0.52, horizon * 0.30, v, col)
            else:
                v, col = wheat(c, r, t, horizon, gust, v=0.0, col=GOLD)
            # tree: trunk up the left edge with a canopy in the top corner
            if abs(c - trunk) < 3.4 * zoom and r < horizon + 3:
                col, v = TREE, 0.97
            can = math.hypot((c - trunk - 6 * zoom) * 0.42, (r + 3) * 1.0)
            if can < 14 * zoom and r < horizon * 0.46:
                leaf = noise2(c * 0.35, r * 0.5 + 21.0)
                if leaf > -0.25:
                    col = mix(TREE, (70, 84, 40), 0.3 + leaf * 0.3)
                    v = 0.80 + leaf * 0.2
            if abs(r - horizon) < 1.0:
                col, v = mix(GOLD_HI, WHEAT_HI, 0.3), 0.78
            if resting_figure(c, r, fx, fy, zoom):
                edge = (not resting_figure(c, r - 1, fx, fy, zoom)
                        or not resting_figure(c - 1, r, fx, fy, zoom))
                patch = noise2(c * 0.3, r * 0.45 + 40.0)
                col = GOLD_HI if edge else (mix(PALE_SKIN, GOLD, 0.15) if patch > -0.25 else INK_SOFT)
                v = 1.0 if edge else 0.92
            buf[r][c] = cell(v, col)


SHOTS = [
    lambda b, t, p: shot_face(b, t, p),
    lambda b, t, p: shot_hat(b, t, p, 2.10, 0.66, 0.8),
    lambda b, t, p: shot_field(b, t, p, 1.0),
    lambda b, t, p: shot_hat(b, t, p, 2.45, 0.72, 1.0),
    lambda b, t, p: shot_hat(b, t, p, 2.95, 0.80, 1.3),
    lambda b, t, p: shot_field(b, t, p, 1.35),
]


# ----------------------------------------------------------------------------
# main loop
# ----------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("vagabond")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("menlo,dejavusansmono,consolas,monospace", CELL_H)

    glyphs = {}

    def glyph(ch, col):
        key = (ch, col[0] >> 3, col[1] >> 3, col[2] >> 3)
        g = glyphs.get(key)
        if g is None:
            g = font.render(ch, True, col)
            glyphs[key] = g
        return g

    leaves = [Leaf() for _ in range(260)]
    buf = [[(" ", INK) for _ in range(COLS)] for _ in range(ROWS)]
    total = CUTS[-1] + LOOP_PAUSE
    t, paused, running = 0.0, False, True

    while running:
        dt = clock.tick(FPS) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_SPACE:
                    paused = not paused
                elif e.key == pygame.K_r:
                    t = 0.0
                elif e.key in (pygame.K_RIGHT, pygame.K_LEFT):
                    step = 1 if e.key == pygame.K_RIGHT else -1
                    i = max(0, min(len(SHOTS) - 1,
                                   sum(1 for x in CUTS[1:-1] if t >= x) + step))
                    t = CUTS[i]

        if not paused:
            t += dt
            if t > total:
                t = 0.0
            for lf in leaves:
                lf.step(dt, t)

        # which shot, and how far through it
        tt = min(t, CUTS[-1] - 0.001)
        i = max(0, sum(1 for x in CUTS[1:-1] if tt >= x))
        a, b = CUTS[i], CUTS[i + 1]
        p = (tt - a) / (b - a)

        SHOTS[i](buf, tt, p)

        # white bloom across each cut, and the fade out at the end
        bloom = 0.0
        if i > 0 and tt - a < FLASH:
            bloom = 1.0 - (tt - a) / FLASH
        if i < len(SHOTS) - 1 and b - tt < FLASH:
            bloom = max(bloom, 1.0 - (b - tt) / FLASH)
        bloom = smooth(bloom)
        fade = smooth(max(0.0, (t - (CUTS[-1] - 1.6)) / 1.6))

        screen.fill(mix(mix((70, 38, 14), (255, 255, 255), bloom), (0, 0, 0), fade))
        blit = screen.blit
        for r in range(ROWS):
            row = buf[r]
            y = r * CELL_H
            for c in range(COLS):
                ch, col = row[c]
                if ch == " ":
                    continue
                if bloom:
                    col = mix(col, (255, 255, 255), bloom * 0.92)
                if fade:
                    col = mix(col, (0, 0, 0), fade)
                blit(glyph(ch, col), (c * CELL_W, y))

        for lf in leaves:
            c, r = int(lf.x), int(lf.y)
            if 0 <= c < COLS and 0 <= r < ROWS:
                col = mix(LEAF, GOLD_HI, lf.br * 0.45)
                col = mix(col, (255, 255, 255), bloom * 0.9)
                col = mix(col, (0, 0, 0), fade)
                blit(glyph(lf.ch, col), (c * CELL_W, r * CELL_H))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
