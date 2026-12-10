#!/usr/bin/env python3
"""Generates the Colourful Clouds resource pack.

Run:  python3 tools/colourful_clouds.py [seed]
Outputs:
  packs/ColourfulClouds_RP/        (unzipped source)
  dist/ColourfulClouds.mcpack      (double-click to import)

The pack replaces textures/environment/clouds.png. Each pixel of that
texture is one cloud cell in the sky: transparent = clear sky, coloured =
cloud. Every separate cloud gets its own random bright colour.
Pass a different seed to get a different set of clouds and colours.
"""
import colorsys
import json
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
VERSION = [1, 0, 0]
MIN_ENGINE = [1, 20, 0]
SIZE = 256          # vanilla cloud texture size; it tiles across the sky
COVERAGE = 0.30     # roughly how much of the sky is cloud
OUT = os.path.join(ROOT, "packs", PACK)
DIST = os.path.join(ROOT, "dist")


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "colourful-clouds/" + name))


def tiling_noise(rng, size, octaves=((32, 1.0), (64, 0.45), (128, 0.2))):
    """Smooth value noise that wraps at the edges so the sky tiles seamlessly."""
    total = [[0.0] * size for _ in range(size)]
    for cells, amp in octaves:
        grid = [[rng.random() for _ in range(cells)] for _ in range(cells)]
        step = size / cells
        for y in range(size):
            gy = y / step
            y0 = int(gy) % cells
            y1 = (y0 + 1) % cells
            ty = gy - int(gy)
            ty = ty * ty * (3 - 2 * ty)
            row = total[y]
            for x in range(size):
                gx = x / step
                x0 = int(gx) % cells
                x1 = (x0 + 1) % cells
                tx = gx - int(gx)
                tx = tx * tx * (3 - 2 * tx)
                a = grid[y0][x0] + (grid[y0][x1] - grid[y0][x0]) * tx
                b = grid[y1][x0] + (grid[y1][x1] - grid[y1][x0]) * tx
                row[x] += (a + (b - a) * ty) * amp
    return total


def cloud_mask(rng, size):
    noise = tiling_noise(rng, size)
    flat = sorted(v for row in noise for v in row)
    cut = flat[int(len(flat) * (1 - COVERAGE))]
    return [[v >= cut for v in row] for row in noise]


def label_clouds(mask, size):
    """Groups touching cloud pixels into separate clouds (wrapping at edges)."""
    labels = [[-1] * size for _ in range(size)]
    count = 0
    for sy in range(size):
        for sx in range(size):
            if not mask[sy][sx] or labels[sy][sx] != -1:
                continue
            stack = [(sx, sy)]
            labels[sy][sx] = count
            while stack:
                x, y = stack.pop()
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    nx %= size
                    ny %= size
                    if mask[ny][nx] and labels[ny][nx] == -1:
                        labels[ny][nx] = count
                        stack.append((nx, ny))
            count += 1
    # drop tiny specks so every cloud is a proper puff
    sizes = [0] * count
    for row in labels:
        for v in row:
            if v >= 0:
                sizes[v] += 1
    keep = {}
    for i, n in enumerate(sizes):
        if n >= 6:
            keep[i] = len(keep)
    labels = [[keep.get(v, -1) for v in row] for row in labels]
    return labels, len(keep)


def random_colour(rng):
    h = rng.random()
    s = rng.uniform(0.55, 0.9)
    v = rng.uniform(0.9, 1.0)
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def make_clouds(seed):
    rng = random.Random(seed)
    mask = cloud_mask(rng, SIZE)
    labels, count = label_clouds(mask, SIZE)
    colours = [random_colour(rng) for _ in range(count)]
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    for y in range(SIZE):
        for x in range(SIZE):
            if labels[y][x] >= 0:
                px[x, y] = colours[labels[y][x]] + (255,)
    return img, count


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
            "description": "Turns the clouds into lots of random colours.",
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
