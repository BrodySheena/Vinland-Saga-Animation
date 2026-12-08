"""
Vagabond-inspired letter animation.

Everything on screen is drawn with colored text characters: the sky, the sun,
the wind, the field, the lone swordsman and the petals blowing past him.

Controls:
    SPACE  pause / resume
    R      restart
    ESC    quit
"""

import math
import random

import pygame

# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------
CELL_W, CELL_H = 9, 15
COLS, ROWS = 140, 54
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H
FPS = 30

DURATION = 26.0  # seconds, then it loops

# density ramp: dim -> bright
RAMP = " .,:;irsXA253hMHGS#9B&@"

SKY_TOP = (252, 243, 214)
SKY_MID = (247, 206, 112)
SKY_LOW = (226, 148, 57)
SUN_CORE = (255, 253, 240)
FIELD_HI = (214, 164, 72)
FIELD_LO = (120, 80, 34)
FIGURE = (58, 44, 36)
FIGURE_RIM = (255, 228, 160)
PETAL = (232, 160, 96)

random.seed(7)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))


def ramp_char(v):
    v = max(0.0, min(0.999, v))
    return RAMP[int(v * len(RAMP))]


# ----------------------------------------------------------------------------
# value noise (for haze and wind)
# ----------------------------------------------------------------------------
_PERM = list(range(256))
random.shuffle(_PERM)
_PERM *= 2


def _fade(t):
    return t * t * (3 - 2 * t)


def noise2(x, y):
    xi, yi = int(math.floor(x)) & 255, int(math.floor(y)) & 255
    xf, yf = x - math.floor(x), y - math.floor(y)
    u, v = _fade(xf), _fade(yf)

    def h(a, b):
        return (_PERM[(_PERM[a] + b) & 255] / 255.0) * 2 - 1

    n00, n10 = h(xi, yi), h(xi + 1, yi)
    n01, n11 = h(xi, yi + 1), h(xi + 1, yi + 1)
    return lerp(lerp(n00, n10, u), lerp(n01, n11, u), v)


# ----------------------------------------------------------------------------
# the swordsman: a procedural silhouette mask, no traced artwork
# ----------------------------------------------------------------------------
def figure_mask(cx, cy, scale, sway):
    """Return a set of (col,row) cells covered by the lone figure."""
    cells = set()

    def disc(x, y, rx, ry):
        for r in range(int(y - ry) - 1, int(y + ry) + 2):
            for c in range(int(x - rx) - 1, int(x + rx) + 2):
                dx = (c - x) / max(rx, 0.001)
                dy = (r - y) / max(ry, 0.001)
                if dx * dx + dy * dy <= 1.0:
                    cells.add((c, r))

    def seg(x1, y1, x2, y2, w):
        steps = int(max(abs(x2 - x1), abs(y2 - y1)) * 2) + 1
        for i in range(steps + 1):
            t = i / steps
            disc(lerp(x1, x2, t), lerp(y1, y2, t), w, w * CELL_W / CELL_H * 0.9)

    s = scale
    # straw hat: wide shallow cone
    hat_y = cy - 11 * s
    disc(cx, hat_y, 9.5 * s, 2.6 * s)
    disc(cx, hat_y - 1.4 * s, 6.2 * s, 2.2 * s)
    disc(cx, hat_y - 2.6 * s, 3.0 * s, 1.6 * s)
    # neck + shoulders
    seg(cx, hat_y + 1.2 * s, cx + sway * 0.4, cy - 7.5 * s, 1.3 * s)
    seg(cx - 5.2 * s, cy - 6.2 * s, cx + 5.2 * s, cy - 6.4 * s, 2.0 * s)
    # torso, tapering, leaning with the wind
    for i in range(14):
        t = i / 13
        w = lerp(4.6, 3.2, t) * s
        seg(cx + sway * (0.5 - t * 0.2), cy - 6.0 * s + t * 7.5 * s,
            cx + sway * (0.5 - (t + 0.08) * 0.2), cy - 6.0 * s + (t + 0.08) * 7.5 * s, w)
    # legs lost in the grass
    seg(cx - 1.8 * s, cy + 1.2 * s, cx - 2.6 * s, cy + 5.0 * s, 1.6 * s)
    seg(cx + 1.8 * s, cy + 1.2 * s, cx + 2.8 * s, cy + 5.0 * s, 1.6 * s)
    # arm
    seg(cx + 4.4 * s, cy - 5.4 * s, cx + 5.6 * s, cy - 0.6 * s, 1.2 * s)
    # the long sword, slung low and back
    seg(cx + 5.4 * s, cy - 1.0 * s, cx + 15.0 * s, cy - 5.6 * s, 0.75 * s)
    seg(cx + 3.4 * s, cy - 0.2 * s, cx + 5.6 * s, cy - 1.2 * s, 1.0 * s)
    return cells


# ----------------------------------------------------------------------------
# petals
# ----------------------------------------------------------------------------
class Petal:
    def __init__(self):
        self.reset(True)

    def reset(self, anywhere=False):
        self.x = random.uniform(-10, COLS + 10) if anywhere else random.uniform(COLS, COLS + 25)
        self.y = random.uniform(-4, ROWS * 0.85)
        self.sp = random.uniform(7.0, 22.0)
        self.ph = random.uniform(0, math.tau)
        self.am = random.uniform(0.4, 1.8)
        self.ch = random.choice("*oxv,'`.")
        self.br = random.uniform(0.55, 1.0)

    def step(self, dt, t):
        self.x -= self.sp * dt
        self.y += math.sin(t * 2.2 + self.ph) * self.am * dt * 3.0 + dt * 2.2
        if self.x < -6 or self.y > ROWS + 2:
            self.reset()


# ----------------------------------------------------------------------------
# frame rendering
# ----------------------------------------------------------------------------
def render(screen, font, t, petals):
    # timeline: white-out dawn -> scene resolves -> wind picks up -> fade
    reveal = min(1.0, max(0.0, (t - 1.2) / 4.5))
    bloom = max(0.0, 1.0 - t / 3.2)
    gust = 0.45 + 0.55 * max(0.0, math.sin((t - 6.0) * 0.55))
    outro = max(0.0, min(1.0, (t - 22.5) / 3.0))

    horizon = ROWS * 0.70
    sun_x, sun_y = COLS * 0.28, horizon - 6.0
    sway = math.sin(t * 0.7) * 0.8 * gust
    fig = figure_mask(COLS * 0.60, horizon + 1.0, 1.0, sway)

    screen.fill((250, 246, 232))

    for r in range(ROWS):
        y = r / ROWS
        for c in range(COLS):
            # --- sky -------------------------------------------------------
            if y < 0.45:
                col = mix(SKY_TOP, SKY_MID, y / 0.45)
            else:
                col = mix(SKY_MID, SKY_LOW, (y - 0.45) / 0.35)
            v = 0.22 + 0.16 * noise2(c * 0.07 + t * 0.25, r * 0.11)

            # --- sun glow --------------------------------------------------
            dx, dy = (c - sun_x) * 0.55, (r - sun_y) * 1.0
            d = math.hypot(dx, dy)
            glow = max(0.0, 1.0 - d / 26.0) ** 1.7
            if glow > 0:
                col = mix(col, SUN_CORE, glow * 0.95)
                v += glow * 0.85

            # --- field -----------------------------------------------------
            if r > horizon:
                depth = (r - horizon) / max(1.0, ROWS - horizon)
                blade = noise2(c * 0.45 + math.sin(t * 1.3 + r * 0.3) * gust * 0.8, r * 0.9 + t * 0.4)
                v = 0.42 + depth * 0.35 + blade * 0.38
                col = mix(FIELD_HI, FIELD_LO, depth * 0.85 + 0.1)
                if blade > 0.42:
                    col = mix(col, SKY_MID, 0.35)

            # --- figure ----------------------------------------------------
            if (c, r) in fig:
                rim = (c + 1, r) not in fig or (c, r - 1) not in fig
                col = mix(FIGURE, FIGURE_RIM, 0.55 if rim else 0.0)
                v = 0.98 if rim else 0.80
                v *= reveal

            v *= 0.35 + 0.65 * reveal
            v += bloom * 1.2
            col = mix(col, (255, 252, 244), bloom)
            col = mix(col, (255, 255, 255), outro)

            ch = ramp_char(v)
            if ch != " ":
                screen.blit(font.render(ch, True, col), (c * CELL_W, r * CELL_H))

    # --- petals ----------------------------------------------------------
    for p in petals:
        c, r = int(p.x), int(p.y)
        if 0 <= c < COLS and 0 <= r < ROWS:
            col = mix(PETAL, (255, 240, 205), p.br * 0.5)
            col = mix(col, (255, 255, 255), max(bloom, outro))
            screen.blit(font.render(p.ch, True, col), (c * CELL_W, r * CELL_H))

    # --- closing line ------------------------------------------------------
    if t > 18.0:
        a = min(1.0, (t - 18.0) / 2.5) * (1.0 - outro)
        line = "he walks on,  alone,  toward the far shore"
        col = mix((250, 246, 232), (72, 54, 40), a)
        x0 = (COLS - len(line)) // 2
        for i, ch in enumerate(line):
            if ch != " ":
                screen.blit(font.render(ch, True, col), ((x0 + i) * CELL_W, int(ROWS * 0.90) * CELL_H))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("vagabond")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("menlo,dejavusansmono,consolas,monospace", CELL_H)

    petals = [Petal() for _ in range(220)]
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

        if not paused:
            t += dt
            if t > DURATION:
                t = 0.0
            gust = 0.45 + 0.55 * max(0.0, math.sin((t - 6.0) * 0.55))
            for p in petals:
                p.step(dt * (0.6 + gust), t)

        render(screen, font, t, petals)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
