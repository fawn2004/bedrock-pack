#!/usr/bin/env python3
"""Generates the Colourful Clouds resource pack.

Run:  python3 tools/colourful_clouds.py [seed]
Outputs:
  packs/ColourfulClouds_RP/        (unzipped source)
  dist/ColourfulClouds.mcpack      (double-click to import)

The pack replaces textures/environment/clouds.png. Each pixel of that
texture is one cloud cell in the sky: transparent = clear sky, coloured =
cloud. Clouds are puffy cumulus shapes with lighter middles and softer
edges, and each one gets its own random soft colour.
Pass a different seed to get a different set of clouds and colours.
"""
import colorsys
import json
import math
import os
import random
import shutil
import sys
import uuid
import zipfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = "ColourfulClouds_RP"
NAME = "Colourful Clouds"
VERSION = [1, 1, 0]
MIN_ENGINE = [1, 20, 0]
SIZE = 256          # vanilla cloud texture size; it tiles across the sky
CLOUDS = 40         # how many clouds to try to fit into the sky
GAP = 3             # minimum clear-sky gap between two clouds, in cells
OUT = os.path.join(ROOT, "packs", PACK)
DIST = os.path.join(ROOT, "dist")


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "colourful-clouds/" + name))


def wrap_delta(a, b):
    """Shortest distance between two coordinates on the tiling sky."""
    d = (a - b) % SIZE
    return d - SIZE if d > SIZE // 2 else d


def cloud_shape(rng):
    """A puffy cumulus footprint: one big rounded body plus lumpy puffs around it.

    Returns a set of (dx, dy) cells relative to the cloud's centre.
    """
    length = rng.uniform(12, 26)          # half the cloud's length
    width = rng.uniform(0.35, 0.6)        # how wide it is compared to long
    puffs = []
    # a chain of overlapping puffs along a gently curving line, biggest in the
    # middle and shrinking towards the ends, so it reads as one cumulus cloud
    n = int(length / 2.5) + 3
    bend = rng.uniform(-0.25, 0.25)
    for i in range(n):
        t = -1 + 2 * i / (n - 1)
        px = t * length
        py = bend * px * t + rng.uniform(-2, 2)
        r = (4 + 6 * width * 1.6) * (1 - 0.55 * t * t) + rng.uniform(-1, 1.5)
        puffs.append((px, py, max(r, 3)))
    # extra lumps bulging off the sides make the outline cauliflower-like
    for _ in range(rng.randint(4, 9)):
        ax, ay, ar = rng.choice(puffs)
        angle = rng.uniform(0, 6.283)
        puffs.append((ax + math.cos(angle) * ar * 0.8,
                      ay + math.sin(angle) * ar * 0.8,
                      ar * rng.uniform(0.45, 0.7)))
    cells = set()
    reach = int(length + 10)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            for px, py, r in puffs:
                if (dx - px) ** 2 + (dy - py) ** 2 <= r * r:
                    cells.add((dx, dy))
                    break
    return cells


def soft_colour(rng):
    """Random hue, but muted and soft instead of neon."""
    h = rng.random()
    s = rng.uniform(0.22, 0.42)
    v = rng.uniform(0.86, 0.95)
    return colorsys.hsv_to_rgb(h, s, v)


def edge_distance(cells):
    """How many cells each cell is from the cloud's edge (1 = on the edge)."""
    dist = {}
    frontier = [c for c in cells
                if any((c[0] + ox, c[1] + oy) not in cells
                       for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for c in frontier:
        dist[c] = 1
    while frontier:
        nxt = []
        for x, y in frontier:
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + ox, y + oy)
                if n in cells and n not in dist:
                    dist[n] = dist[(x, y)] + 1
                    nxt.append(n)
        frontier = nxt
    return dist


def make_clouds(seed):
    rng = random.Random(seed)
    owner = [[-1] * SIZE for _ in range(SIZE)]
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    placed = 0
    for _ in range(CLOUDS * 20):
        if placed >= CLOUDS:
            break
        cells = cloud_shape(rng)
        cx, cy = rng.randrange(SIZE), rng.randrange(SIZE)
        # keep clear sky between clouds so each stays its own puffy shape
        clash = False
        for dx, dy in cells:
            for gx in (-GAP, 0, GAP):
                for gy in (-GAP, 0, GAP):
                    if owner[(cy + dy + gy) % SIZE][(cx + dx + gx) % SIZE] != -1:
                        clash = True
                        break
                if clash:
                    break
            if clash:
                break
        if clash:
            continue

        base = soft_colour(rng)
        dist = edge_distance(cells)
        deepest = max(dist.values())
        for (dx, dy), d in dist.items():
            x, y = (cx + dx) % SIZE, (cy + dy) % SIZE
            owner[y][x] = placed
            # puffy shading: bright fluffy middle, slightly darker soft edges,
            # with a little speckle so it doesn't look flat
            depth = min((d - 1) / max(min(deepest - 1, 5), 1), 1.0)
            light = 0.80 + 0.20 * depth + rng.uniform(-0.025, 0.025)
            # the middle also fades a little toward white, like sunlit cloud tops
            mix = 0.35 * depth
            r, g, b = (min(1.0, (c * (1 - mix) + mix) * light) for c in base)
            px[x, y] = (int(r * 255), int(g * 255), int(b * 255), 255)
        placed += 1
    return img, placed


def make_icon(clouds):
    """Pack icon: a sky-blue square with a slice of the clouds on top."""
    icon = Image.new("RGBA", (64, 64), (110, 170, 235, 255))
    crop = clouds.crop((0, 0, 32, 32)).resize((64, 64), Image.NEAREST)
    icon.alpha_composite(crop)
    return icon


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "textures", "environment"))

    clouds, count = make_clouds(seed)
    clouds.save(os.path.join(OUT, "textures", "environment", "clouds.png"))
    make_icon(clouds).save(os.path.join(OUT, "pack_icon.png"))

    manifest = {
        "format_version": 2,
        "header": {
            "name": NAME,
            "description": "Puffy clouds in lots of soft random colours.",
            "uuid": uid("header"),
            "version": VERSION,
            "min_engine_version": MIN_ENGINE,
        },
        "modules": [{"type": "resources", "uuid": uid("module"), "version": VERSION}],
    }
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")

    os.makedirs(DIST, exist_ok=True)
    with zipfile.ZipFile(os.path.join(DIST, "ColourfulClouds.mcpack"), "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(OUT):
            for fn in sorted(files):
                full = os.path.join(base, fn)
                z.write(full, os.path.relpath(full, OUT))
    print(f"Built {NAME}: {count} clouds, seed {seed}")


if __name__ == "__main__":
    main()
