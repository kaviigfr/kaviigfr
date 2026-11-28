"""Render the looping Golden Dragon contribution graph with Pillow.

Fetch contributions first, or pass --demo to render deterministic sample data.
"""
import argparse
from math import atan, cos, degrees, hypot, pi, sin
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter

if __package__:
    from .fetch_contributions import DATA_PATH, ContributionError, grid_levels, load_calendar
else:
    from fetch_contributions import DATA_PATH, ContributionError, grid_levels, load_calendar

WIDTH, HEIGHT = 1200, 350
COLS, ROWS = 53, 7
FRAMES, FRAME_MS = 100, 50
SCALE = 2
PERIOD = 1250
TAU = 2 * pi
OUTPUT = Path(__file__).resolve().parents[1] / "assets/animations/golden-dragon.gif"
LEVELS = ["#1c160f", "#3e2813", "#694219", "#9a6020", "#e5a53d"]
EDGE = "#190e08"


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def scaled(points):
    return [(round(x * SCALE), round(y * SCALE)) for x, y in points]


def stroke(draw, points, fill, width=1):
    draw.line(scaled(points), fill=fill, width=max(1, round(width * SCALE)), joint="curve")


def polygon(draw, points, fill):
    draw.polygon(scaled(points), fill=fill)


def curve(start, *segments):
    """Sample chained cubic Béziers, each with two controls and an endpoint."""
    points = [start]
    for x1, y1, x2, y2, x3, y3 in segments:
        x0, y0 = points[-1]
        for step in range(1, 13):
            t = step / 12
            u = 1 - t
            points.append((
                u**3*x0 + 3*u*u*t*x1 + 3*u*t*t*x2 + t**3*x3,
                u**3*y0 + 3*u*u*t*y1 + 3*u*t*t*y2 + t**3*y3,
            ))
    return points


def bloom(mask, color, radius):
    light = Image.new("RGBA", mask.size, color)
    light.putalpha(mask.filter(ImageFilter.GaussianBlur(radius)))
    return light


def dragon_head():
    """Paint a layered profile with metallic gradients and engraved ornament."""
    image = Image.new("RGBA", (170*SCALE, 132*SCALE))
    draw = ImageDraw.Draw(image)

    def metal(points, colors, outline=EDGE):
        mask = Image.new("L", image.size)
        polygon(ImageDraw.Draw(mask), points, 255)
        left, top, right, bottom = mask.getbbox()
        patch = Image.new("RGB", (right-left, bottom-top))
        lines = ImageDraw.Draw(patch)
        for y in range(patch.height):
            pos = y / max(1, patch.height - 1) * (len(colors) - 1)
            index = min(int(pos), len(colors) - 2)
            lines.line((0, y, patch.width, y), fill=mix(colors[index], colors[index+1], pos-index))
        image.paste(patch, (left, top), mask.crop((left, top, right, bottom)))
        stroke(draw, points + points[:1], outline, 1.1)

    gold = [(255, 235, 159), (198, 122, 36), (88, 44, 15), (224, 152, 55), (66, 31, 12)]
    ivory = [(255, 245, 192), (247, 190, 79), (124, 67, 21), (44, 22, 12)]
    bronze = [(192, 119, 39), (67, 34, 18), (127, 69, 24), (32, 18, 12)]

    # The far horn and the near horn sweep back from separate attachment points.
    metal(curve((104, 59), (86, 53, 90, 28, 70, 21), (97, 22, 97, 44, 116, 49),
                (114, 55, 110, 58, 104, 59)), bronze)
    horn = curve((83, 67), (64, 61, 65, 40, 54, 30), (42, 21, 28, 25, 22, 8),
                 (38, 19, 48, 14, 62, 25), (74, 32, 77, 50, 94, 51),
                 (96, 58, 91, 65, 83, 67))
    metal(horn, ivory)
    stroke(draw, curve((24, 10), (41, 23, 49, 17, 61, 28), (73, 37, 77, 52, 90, 54)), "#ffe7a0", 1.2)
    for x, y, reach in [(50, 20, 7), (57, 23, 10), (64, 27, 13), (69, 33, 13),
                        (74, 41, 13), (80, 47, 12), (86, 50, 13)]:
        rib = curve((x, y), (x-4, y+4, x-6, y+8, x-3, y+reach))
        stroke(draw, rib, "#603710", 1.25)
        stroke(draw, [(a+1, b+.4) for a, b in rib], "#fac365", .6)

    # Sweep individual mane blades behind the cheek and below the jaw.
    for root, tip, bow in [
        ((82, 75), (32, 37), (53, 67)), ((82, 78), (22, 49), (53, 76)),
        ((81, 85), (15, 68), (47, 87)), ((85, 90), (23, 89), (46, 96)),
        ((88, 92), (35, 108), (53, 104)), ((96, 94), (55, 118), (68, 109)),
        ((108, 96), (79, 126), (88, 110)), ((116, 94), (98, 123), (103, 113)),
        ((124, 92), (112, 116), (113, 104)),
    ]:
        x, y = root
        tx, ty = tip
        bx, by = bow
        blade = curve(root, (bx, by-10, tx+7, ty+4, tx, ty),
                      (tx+10, ty+14, bx, by+6, x-11, y+10), (x-1, y+9, x+3, y+3, x, y))
        metal(blade, gold)
        stroke(draw, curve((x-5, y+3), (bx, by+2, tx+9, ty+8, tx+2, ty+2)), "#eaa950", .65)

    jaw = curve((80, 76), (94, 64, 108, 72, 120, 76), (128, 82, 139, 85, 151, 82),
                (154, 103, 127, 113, 110, 106), (96, 106, 84, 98, 80, 76))
    metal(jaw, gold)
    mouth = curve((97, 82), (116, 89, 137, 87, 152, 80),
                  (147, 96, 132, 104, 118, 101), (112, 98, 102, 96, 97, 82))
    polygon(draw, mouth, "#200b0b")
    stroke(draw, curve((109, 97), (127, 104, 144, 97, 150, 86)), "#f5bc56", 1.5)
    for x, y, length in [(107, 88, 5), (114, 89, 7), (121, 90, 5), (128, 89, 8), (137, 87, 5), (145, 85, 4)]:
        polygon(draw, [(x-2, y-1), (x+2, y-1), (x, y+length)], "#ffe7a4")
    for x, y in [(121, 100), (128, 100), (135, 98), (141, 94)]:
        polygon(draw, [(x-1, y), (x+2.5, y), (x+1, y-4)], "#eac472")

    skull = curve((72, 79), (72, 66, 81, 54, 99, 53), (116, 49, 117, 63, 131, 66),
                  (142, 69, 155, 62, 159, 72), (164, 82, 147, 89, 134, 89),
                  (119, 90, 103, 90, 94, 94), (83, 95, 75, 88, 72, 79))
    metal(skull, gold)
    for row in range(4):
        for col in range(5 - row//2):
            x = 78 + col*4 + row*1.7
            y = 69 + row*5 - col*.7
            stroke(draw, curve((x, y), (x+2, y-2.8, x+4, y-2, x+5, y)), "#efbd65", .65)
            stroke(draw, curve((x, y+.7), (x+2, y-1.5, x+4, y-1, x+5, y+.7)), "#643b17", .65)

    # Overlapping brow, cheek and snout plates frame the eye and nostril.
    for plate in [
        curve((78, 70), (87, 55, 92, 52, 105, 48), (99, 57, 105, 64, 112, 65),
              (96, 62, 92, 70, 78, 70)),
        curve((85, 76), (91, 69, 98, 67, 115, 67), (110, 76, 100, 78, 93, 84),
              (89, 84, 86, 81, 85, 76)),
        curve((95, 85), (103, 75, 109, 80, 118, 76), (116, 81, 115, 85, 121, 87),
              (113, 89, 106, 87, 99, 91), (97, 90, 95, 88, 95, 85)),
        curve((117, 76), (126, 69, 136, 75, 147, 69), (157, 66, 162, 71, 158, 76),
              (147, 81, 142, 80, 134, 84), (129, 85, 121, 82, 117, 76)),
    ]:
        metal(plate, gold)

    eye = curve((97, 68), (104, 63, 113, 62, 120, 65),
                (115, 74, 104, 75, 97, 68))
    polygon(draw, eye, "#2d170b")
    polygon(draw, curve((100, 68), (106, 66, 111, 65, 117, 66),
                        (113, 72, 105, 73, 100, 68)), "#ffc34e")
    draw.ellipse(scaled([(106, 66), (112, 71.5)]), fill="#fff2ae")
    polygon(draw, [(111, 65.6), (112.5, 68), (110.5, 71.6), (110, 68)], "#351c0d")
    draw.ellipse(scaled([(107.3, 66.8), (108.8, 68.4)]), fill="#fffdf0")
    ridge = curve((90, 65), (101, 55, 110, 56, 123, 64), (114, 62, 103, 65, 96, 69))
    metal(ridge, ivory)
    polygon(draw, curve((145, 74), (149, 69, 158, 71, 155, 74),
                        (152, 77, 147, 76, 145, 74)), "#351b0d")
    stroke(draw, curve((144, 74), (148, 70, 153, 69, 157, 72)), "#ffe1a0", 1)
    for x, y in [(123, 76), (128, 77), (131, 74), (131, 80), (135, 77), (138, 76), (135, 81)]:
        draw.ellipse(scaled([(x, y), (x+1.3, y+1.2)]), fill="#ffe3a0")
    return image


def demo_levels(rng):
    levels = []
    for col in range(COLS):
        for row in range(ROWS):
            activity = rng.random() + .18*sin(col*.29) + .07*cos(row*1.7+col*.57)
            levels.append(sum(activity > threshold for threshold in (.43, .65, .82, .97)))
    return levels


def make_background(levels, *, demo=False):
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            vignette = max(0, 1 - ((x-600)/710)**2 - ((y-175)/225)**2)
            haze = .65 + .35*sin(x/152 + y/55)
            light = vignette * haze
            pixels.append((int(7+18*light), int(7+10*light), int(10+4*light)))
    image.putdata(pixels)
    rng = Random(5814)
    draw = ImageDraw.Draw(image)
    for _ in range(250):
        draw.point((rng.randrange(WIDTH), rng.randrange(HEIGHT)),
                   fill=rng.choice(["#221910", "#302114", "#44301b", "#161219"]))

    if demo:
        levels = demo_levels(rng)
    cells = [(46 + (offset // ROWS)*21, 106 + (offset % ROWS)*20, level)
             for offset, level in enumerate(levels) if level is not None]
    glow = Image.new("L", image.size)
    glow_draw = ImageDraw.Draw(glow)
    for x, y, level in cells:
        if level >= 2:
            glow_draw.rounded_rectangle((x-1, y-1, x+15, y+15), 4,
                                        fill=14 + 8*level)
    image = Image.alpha_composite(image.convert("RGBA"), bloom(glow, "#ac5d21", 5)).convert("RGB")
    draw = ImageDraw.Draw(image)
    for x, y, level in cells:
        draw.rounded_rectangle((x, y, x+14, y+14), radius=3, fill=LEVELS[level],
                               outline=["#302418", "#68451e", "#9f6429", "#c68b3b", "#ffd378"][level])
        if level >= 3:
            draw.line((x+4, y+2, x+10, y+2), fill=["#bc7a2c", "#ffc867"][level-3])
    return image


def spine(x, phase):
    a = TAU*x/PERIOD
    b = 4*a - phase
    return (
        174 + 34*sin(a) + 33*sin(b),
        (34*cos(a) + 132*cos(b))*TAU/PERIOD,
    )


def body(draw, head_x, phase):
    def mesh(distance, side):
        x = head_x - distance
        y, slope = spine(x, phase)
        # Taper from the shoulders to a fine point along the local normal.
        taper = min(1, max(0, distance / 346))
        radius = max(.15, 17 * (1 - taper**1.65)**.82)
        offset = radius*side / hypot(1, slope)
        return x - offset*slope, y + offset

    # The silhouette and belly establish the lighting underneath individual scales.
    distances = list(range(-8, 344, 4)) + [346]
    polygon(draw, [mesh(d, -1) for d in distances] +
            [mesh(d, 1) for d in reversed(distances)], EDGE)
    polygon(draw, [mesh(d, .48) for d in distances] +
            [mesh(d, .95) for d in reversed(distances)], "#74421d")

    for d in range(326, -9, -12):
        fin = [mesh(d+5, -.83), mesh(d+20, -1.58), mesh(d+9, -1.47),
               mesh(d-5, -.87)]
        polygon(draw, fin, "#ad6c2c")
        stroke(draw, fin[1:3], "#f5bb62", .8)
        plate = [mesh(d+10, .48), mesh(d+7, .94), mesh(d-3, .94),
                 mesh(d-1, .48)]
        polygon(draw, plate, "#bc8544" if d % 5 else "#c49350")
        stroke(draw, plate[:2], "#53321b", .9)
        stroke(draw, plate[1:3], "#e8b96c", .75)

    for lane, side in enumerate((-.89, -.60, -.28, .04, .36, .60)):
        start = 331 - 5*(lane % 2)
        for d in range(start, -10, -9):
            shimmer = .5 + .5*sin(d*.14 + lane*1.61 + phase)
            light = (.66, .94, 1, .78, .53, .35)[lane]*(.68 + .32*shimmer)
            shell = [mesh(d+5, side), mesh(d+2, side-.18), mesh(d-3, side-.16),
                     mesh(d-6, side), mesh(d-3, side+.17), mesh(d+2, side+.18)]
            polygon(draw, shell, mix((30, 22, 17), (171, 110, 46), light))
            stroke(draw, shell[-1:] + shell[:3], mix((71, 40, 22), (250, 196, 103), light), .8)
            stroke(draw, shell[2:5], "#342216", .65)
            if shimmer > .72 and d < 240:
                stroke(draw, [mesh(d+1, side-.11), mesh(d-2, side-.09)], "#f7cb7b", .65)
    stroke(draw, [mesh(d, 0) for d in range(330, 347, 2)], "#e8a24c", .75)


SPARK_RNG = Random(9132)
SPARKS = [(SPARK_RNG.uniform(0, 340), SPARK_RNG.random(), SPARK_RNG.uniform(-1, 1),
           SPARK_RNG.uniform(.8, 2.4)) for _ in range(57)]


def particles(layer, x, phase):
    draw = ImageDraw.Draw(layer)
    for strand in range(3):
        for d in range(11, 390, 4):
            fade = (1-d/390)**1.05
            points = []
            for offset in (0, 4):
                s = d + offset
                px = x-s
                py, _ = spine(px, phase)
                wiggle = sin(s*.035 + phase + strand*2)
                points.append((px, py + (12+strand*6+s*.035)*wiggle))
            stroke(draw, points, (255, 163+strand*23, 56+strand*25, int(142*fade)), 1.3)
    for index, (distance, age, drift, size) in enumerate(SPARKS):
        life = .5-.5*cos(TAU*age + phase)
        px = x-distance-15*life
        py, _ = spine(px, phase)
        py += drift*(15+49*life)
        strength = int((.25+.75*life)*(1-distance/440)*255)
        stroke(draw, [(px-size*2.2, py+drift*size*.7), (px, py)],
               (255, 177, 65, strength), size*.72)
        if strength > 130:
            stroke(draw, [(px-.5, py), (px+size*.65, py)], (255, 234, 157, strength), .8)
        if index % 5 == 0:
            ray = max(.4, size*2.6*life**3)
            stroke(draw, [(px, py-ray), (px, py+ray)], (255, 189, 92, strength), .8)
            stroke(draw, [(px-ray, py), (px+ray, py)], (255, 219, 131, strength), .8)


def whiskers(layer, x, y, angle, phase):
    draw = ImageDraw.Draw(layer)
    flick = 7*sin(phase*3)
    # Each filament is rooted on the snout and oscillates farther out.
    for points, color in [
        (curve((x+66, y-2), (x+91, y-18, x+108, y+8, x+105, y+20+flick),
               (x+102, y+31+flick, x+88, y+25+flick, x+92, y+18+flick)), "#ffd787"),
        (curve((x+64, y+2), (x+91, y+4, x+85, y+44, x+111, y+42-flick),
               (x+122, y+41-flick, x+124, y+30-flick, x+118, y+29-flick)), "#e8a54d"),
        (curve((x+58, y+2), (x+42, y-10, x+21, y+5, x+6, y+21),
               (x-6, y+34, x-23, y+20+flick, x-18, y+13+flick)), "#e2a451"),
    ]:
        rotated = [(x+(px-x)*cos(angle)-(py-y)*sin(angle),
                    y+(px-x)*sin(angle)+(py-y)*cos(angle)) for px, py in points]
        stroke(draw, rotated, "#593416", 2.1)
        stroke(draw, rotated, color, .85)


def render(background, head, index):
    phase = TAU*index/FRAMES
    position = PERIOD*index/FRAMES
    effects = Image.new("RGBA", (WIDTH*SCALE, HEIGHT*SCALE))
    foreground = Image.new("RGBA", effects.size)
    draw = ImageDraw.Draw(foreground)
    aura = Image.new("L", (WIDTH//2, HEIGHT//2))
    light = ImageDraw.Draw(aura)
    for x in (position-PERIOD, position, position+PERIOD):
        if x + 130 < 0 or x - 410 > WIDTH:
            continue
        y, slope = spine(x, phase)
        particles(effects, x, phase)
        for d in range(0, 315, 7):
            py, _ = spine(x-d, phase)
            px = (x-d)/2
            light.ellipse((px-12, py/2-9, px+12, py/2+9),
                          fill=int(35*(1-d/350)))
        light.ellipse(((x+15)/2, (y-28)/2, (x+76)/2, (y+22)/2), fill=69)
        body(draw, x, phase)
        # Rotate about the neck so the head follows the tangent of the spine.
        angle = atan(slope)*.68
        sprite = head.rotate(-degrees(angle), Image.Resampling.BICUBIC, center=(78*SCALE, 80*SCALE))
        foreground.alpha_composite(sprite, (round((x-78)*SCALE), round((y-80)*SCALE)))
        whiskers(foreground, x, y, angle, phase)
    frame = Image.alpha_composite(background, bloom(aura, "#bb5b18", 12).resize(background.size, Image.Resampling.BILINEAR))
    effects = effects.resize(background.size, Image.Resampling.LANCZOS)
    frame = Image.alpha_composite(frame, bloom(effects.getchannel("A"), "#ffa134", 3))
    frame = Image.alpha_composite(frame, effects)
    return Image.alpha_composite(frame, foreground.resize(background.size, Image.Resampling.LANCZOS)).convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--data", type=Path, default=DATA_PATH, help="Normalized contribution JSON.")
    source.add_argument("--demo", action="store_true", help="Use deterministic sample data.")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="Destination GIF file.")
    args = parser.parse_args()
    try:
        levels = [] if args.demo else grid_levels(load_calendar(args.data), COLS)
    except ContributionError as error:
        parser.exit(1, f"{error}\n")
    background = make_background(levels, demo=args.demo).convert("RGBA")
    head = dragon_head()
    frames = [render(background, head, i) for i in range(FRAMES)]
    # A shared palette avoids inter-frame color flicker and confines GIF deltas
    # to the animated region. No dithering keeps dark gradients compressible.
    samples = Image.new("RGB", (WIDTH//2, HEIGHT//2*10))
    for i in range(10):
        samples.paste(frames[i*FRAMES//10].resize((WIDTH//2, HEIGHT//2)), (0, i*HEIGHT//2))
    palette = samples.quantize(colors=192)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    indexed[0].save(args.output, format="GIF", save_all=True, append_images=indexed[1:],
                    duration=FRAME_MS, loop=0, disposal=1, optimize=True)
    print(args.output)


if __name__ == "__main__":
    main()
