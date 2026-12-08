# Vagabond Animation

A Pygame animation rendered entirely in colored text characters — golden dawn sky,
a low sun, a wind-blown field, petals, and a lone swordsman in a straw hat.

## Run

```bash
pip install pygame
python vagabond_animation.py
```

## Controls

- `SPACE` — pause / resume
- `R` — restart
- `ESC` — quit

## Tuning

Everything lives in `vagabond_animation.py`:

- `COLS` / `ROWS` / `CELL_W` / `CELL_H` — resolution of the character grid
- `RAMP` — the dim→bright character ramp
- the color constants (`SKY_TOP`, `FIELD_HI`, `PETAL`, …)
- `DURATION` — length of the loop
- `figure_mask()` — the swordsman's silhouette (hat, torso, sword)
