"""Draws the animation: dark, calm December days under the hourly rule, one frame per hour."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

from figures import FIGURES, FONT, LOOKS, RESULTS, YEAR  # noqa: E402
from model import SOURCES, load, main_source  # noqa: E402

# ---------------------------------------------------------------- knobs
START, DAYS = "2024-12-08", 8
FRAME_MS, PAUSE_3AM_MS, LAST_MS = 75, 320, 3000
WIDTH_PX = 960
LOOK = LOOKS["dark"]
SAYS = {"own": "Wind and sun make the hydrogen.", "cheap": "Power is nearly free: the grid counts as green.",
        "borrowed": "", "storage": "Not enough wind or sun: the tank steps in."}


def mix(a, b, share):
    """Color between a (share 0) and b (share 1)."""
    return tuple(np.array(to_rgb(a)) * (1 - share) + np.array(to_rgb(b)) * share)


def daylight(hour):
    """0 at night, 1 at day, with a soft December sunrise and sunset."""
    return float(np.clip((hour - 7.2) / 1.8, 0, 1) * np.clip((17.0 - hour) / 1.8, 0, 1))


def turbine(ax, x, foot, height, blade, angle, color):
    ax.add_patch(Polygon([(x - 0.9, foot), (x + 0.9, foot), (x + 0.4, foot + height), (x - 0.4, foot + height)], fc=color))
    outline = np.array([(0, -0.35), (0.12, -0.75), (0.45, -0.42), (1, -0.06), (1, 0.06), (0.4, 0.25), (0, 0.35)])
    for turn in (0, 120, 240):
        a = np.radians(angle + turn)
        spin = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
        ax.add_patch(Polygon((outline * [blade, 1]) @ spin + [x, foot + height], fc=color))
    ax.add_patch(Circle((x, foot + height), 0.95, fc=color))


def panel(ax, x, foot, shine):
    ax.plot([x + 5.5, x + 5.5], [foot, foot + 3.5], color="#8b98a8", lw=2.4)
    corner, right, up = np.array([x, foot + 2.2]), np.array([9.0, 0]), np.array([2.4, 5.2])
    ax.add_patch(Polygon([corner, corner + right, corner + right + up, corner + up], fc=mix("#16264a", "#4f8fe6", shine),
                         ec="#c7d3e0", lw=1.2))
    for i in (1, 2, 3):
        ax.plot(*zip(corner + right * i / 4, corner + right * i / 4 + up), color="#c7d3e0", lw=0.6)
    ax.plot(*zip(corner + up / 2, corner + up / 2 + right), color="#c7d3e0", lw=0.6)


def pipe(ax, points, color, moving, step):
    """A pipe with bubbles of hydrogen running through it."""
    xs, ys = zip(*points)
    ax.plot(xs, ys, color="#8b98a8", lw=6.5, solid_capstyle="butt", solid_joinstyle="round")
    ax.plot(xs, ys, color="#101a2b", lw=4, solid_capstyle="butt", solid_joinstyle="round")
    if moving:
        length = np.hypot(np.diff(xs), np.diff(ys))
        way = np.append(0, length.cumsum())
        at = np.arange((step * 0.9) % 2.7, way[-1], 2.7)
        ax.scatter(np.interp(at, way, xs), np.interp(at, way, ys), s=9, color=color, linewidths=0, zorder=5)


def scene(ax, hour, wind, sun, running, filled, tonnes, angle, step, stars):
    light = daylight(hour)
    clear = min(1.0, sun * 2.2)
    top = mix("#070c1f", mix("#76879b", "#2f7fd6", clear), light)
    low = mix("#1a2648", mix("#c3ccd6", "#bfe0fb", clear), light)
    for i in range(10):
        ax.add_patch(Rectangle((0, 34 + i * 5.6), 160, 5.8, fc=mix(low, top, i / 9), lw=0))
    if light < 0.6:
        ax.scatter(*stars, s=3, color="white", alpha=0.8 * (1 - light / 0.6), linewidths=0)
    if light > 0.05:                                                       # sun
        way = (hour - 7.2) / 9.8
        ax.add_patch(Circle((20 + 120 * way, 50 + 17 * np.sin(np.pi * way)), 4.6,
                            fc=mix(low, "#ffd54a", 0.25 + 0.75 * clear), alpha=light))
    else:                                                                  # moon
        way = ((hour - 17) % 24) / 14.2
        outer, inner = np.linspace(0.45, 2 * np.pi - 0.45, 40), np.linspace(2 * np.pi - 0.75, 0.75, 40)
        moon = np.r_[np.c_[np.cos(outer), np.sin(outer)], np.c_[0.36 + 0.74 * np.cos(inner), 0.64 * np.sin(inner)]]
        ax.add_patch(Polygon(moon * 3.6 + [20 + 120 * way, 50 + 17 * np.sin(np.pi * way)], fc="#e8ecf4", lw=0))
    cloud = mix(mix(low, top, 0.6), mix("#3a4560", "#eef2f6", light), light * (1 - clear) * 0.85)
    for x, y, size in ((30, 62, 1.0), (78, 68, 1.3), (128, 60, 1.1)):
        drift = (x + step * (0.15 + 1.2 * wind)) % 190 - 15
        for dx, dy, r in ((-6, 0, 5), (0, 1.8, 7), (6.5, 0.2, 5.4)):
            ax.add_patch(Ellipse((drift + dx * size, y + dy * size), 2.2 * r * size, 1.15 * r * size,
                                 fc=cloud, lw=0, visible=light > 0.05))
    ax.add_patch(Rectangle((0, 22), 160, 13.5, fc=mix("#13233a", "#6f9a72", light), lw=0))
    ax.add_patch(Rectangle((0, 21), 160, 7, fc=mix("#0f1c30", "#5d8a63", light), lw=0))

    steel = mix("#93a3b8", "#f7f9fb", light)
    for x, foot, height, blade, lag in ((12, 33, 25, 12, 0), (47, 33, 25, 12, 71), (29.5, 29, 32, 15, 37)):
        turbine(ax, x, foot, height, blade, angle + lag, steel)
    for x in (61, 73.5):
        panel(ax, x, 27, min(1, sun * 1.6))

    # power line, electrolyzer, tank, customer
    glow = LOOK["own"]
    cable = "#ffc933" if running > 0.02 else "#56637a"
    for x, foot in ((12, 33), (29.5, 29), (47, 33), (66.5, 27.2), (79, 27.2)):
        ax.plot([x, x], [25.6, foot], color=cable, lw=2.2)
    ax.plot([11.7, 92], [25.6, 25.6], color=cable, lw=2.2)
    pipe(ax, [(112, 29), (117.5, 29)], "#8fd3ff", running > 0.02, step)
    pipe(ax, [(141, 29), (147, 29)], "#8fd3ff", True, step)
    ax.add_patch(FancyBboxPatch((92, 25), 20, 13, boxstyle="round,pad=0,rounding_size=1", fc="#24344f", ec="#c7d3e0", lw=1.4))
    for i in range(10):
        on = running * 10 > i + 0.05
        ax.add_patch(Rectangle((93.7 + i * 1.68, 27), 1.2, 9, fc=glow if on else "#3b4a63", lw=0))
    ax.add_patch(Rectangle((121, 24.2), 2.2, 4, fc="#8b98a8"))
    ax.add_patch(Rectangle((135.2, 24.2), 2.2, 4, fc="#8b98a8"))
    shell = FancyBboxPatch((117.5, 26), 23.5, 12.5, boxstyle="round,pad=0,rounding_size=6", fc="#1a2740", ec="#c7d3e0", lw=1.6)
    ax.add_patch(shell)
    level = Rectangle((117, 26), 24.5, 12.5 * filled, fc=LOOK["storage"], lw=0)
    ax.add_patch(level)
    level.set_clip_path(shell)
    ax.add_patch(FancyBboxPatch((117.5, 26), 23.5, 12.5, boxstyle="round,pad=0,rounding_size=6", fc="none", ec="#c7d3e0", lw=1.6))
    ax.text(129.25, 32.2, f"{tonnes:.0f} t", color="white", size=14, weight="bold", ha="center", va="center")
    wall = mix("#33435e", "#4d5f7a", light)
    ax.add_patch(Polygon([(147, 25), (157, 25), (157, 38), (153.7, 34.5), (153.7, 38), (150.4, 34.5), (150.4, 38), (147, 34.5)], fc=wall))
    ax.add_patch(Rectangle((155, 37), 1.6, 8, fc=wall))
    for i in range(3):
        ax.add_patch(Rectangle((148.2 + i * 3, 28), 1.9, 3, fc="#ffe08a", lw=0))
    ax.add_patch(Ellipse((155.8, 47 + 0.4 * np.sin(step * 1.7)), 2.0, 4.4 + 0.6 * np.sin(step * 2.3), fc=mix("#8fd3ff", "#2f86ff", light), lw=0))
    ink = "#10203a" if light > 0.75 else "#f0f6fc"
    for x, text in ((102, "Electrolyzer"), (129.25, "Hydrogen tank"), (151, "Customer")):
        ax.text(x, 22.9, text, color="white", size=10.5, ha="center", va="center")
    return ink


ACCENTS = ["#ffb020", "#ffc933", "#ffd54a", "#ffe08a", "#8fd3ff", LOOK["own"], LOOK["cheap"], LOOK["storage"], "#ffffff"]


def shrink(frame):
    """GIF allows 256 colors per frame. The strip of accents makes sure the small bright details survive."""
    sample = Image.new("RGB", (frame.width, frame.height + 60))
    sample.paste(frame, (0, 0))
    for i, color in enumerate(ACCENTS):
        sample.paste(tuple(int(255 * c) for c in to_rgb(color)), (i * 100, frame.height, i * 100 + 100, frame.height + 60))
    return frame.quantize(palette=sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT), dither=Image.Dither.NONE)


def draw():
    """Saves figures/a_dark_week.gif"""
    data = load(YEAR)
    hourly = pd.read_csv(RESULTS / f"hourly_{YEAR}_hour.csv", index_col=0, parse_dates=True)
    costs = pd.read_csv(RESULTS / "costs.csv").query("storage_type == 'steel tank' and year == @YEAR and rule == 'hour'").iloc[0]
    source = main_source(hourly, data)
    span = slice(START, str((pd.Timestamp(START) + pd.Timedelta(days=DAYS - 1)).date()))
    hourly, data, source = hourly.loc[span], data.loc[span], source.loc[span]
    hours = len(hourly)
    stars = np.random.default_rng(3).uniform([2, 42], [158, 74], (60, 2)).T
    plt.rcdefaults()
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": FONT})
    fig = plt.figure(figsize=(8, 4.5), dpi=WIDTH_PX / 8)
    ax = fig.add_axes([0, 0, 1, 1])
    frames, times, angle = [], [], 0.0
    for step, (now, row) in enumerate(hourly.iterrows()):
        ax.clear()
        ax.set(xlim=(0, 160), ylim=(0, 90))
        ax.axis("off")
        wind, sun = data.wind.iloc[step], data.solar.iloc[step]
        angle -= 2 + 34 * wind
        ink = scene(ax, now.hour, wind, sun, (row.green + row.grid) / costs.ely_mw, row.level / costs.storage_t,
                    row.level, angle, step, stars)
        three = now.hour == 3
        clock = {0: "midnight", 12: "noon"}.get(now.hour, f"{now.hour % 12} {'a.m.' if now.hour < 12 else 'p.m.'}")
        ax.text(4, 84, f"{now:%a, %b} {now.day}", color=ink, size=13, va="center")
        ax.text(4, 77.3, clock, color="#ffb020" if three else ink, size=21, weight="bold", va="center")
        now_from = SOURCES[source.iloc[step]]
        ax.text(150.5, 84, SAYS[now_from], color=ink, size=13, ha="right", va="center")
        ax.add_patch(Rectangle((152.5, 82.3), 3.5, 3.5, fc=LOOK[now_from], ec=ink, lw=0.8))
        # time line: one bar per hour in the colors of figure 1
        ax.add_patch(Rectangle((0, 0), 160, 21, fc=LOOK["paper"], lw=0))
        left, width = 4, 152 / hours
        for i in range(hours):
            ax.add_patch(Rectangle((left + i * width, 7.5), width * 1.02, 9, lw=0, fc=LOOK[SOURCES[source.iloc[i]]],
                                   alpha=1 if i <= step else 0.22))
        for d in range(DAYS):
            day = hourly.index[d * 24]
            ax.text(left + (d * 24 + 12) * width, 4, f"{day:%b} {day.day}", color=LOOK["soft"], size=10, ha="center", va="center")
        ax.plot([left + (step + 0.5) * width] * 2, [6.3, 17.8], color="white", lw=1.6)
        fig.canvas.draw()
        frames.append(Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy()))
        times.append(PAUSE_3AM_MS if three else FRAME_MS)
    plt.close(fig)
    times[-1] = LAST_MS
    small = [shrink(f) for f in frames]
    FIGURES.mkdir(exist_ok=True)
    path = FIGURES / "a_dark_week.gif"
    small[0].save(path, save_all=True, append_images=small[1:], duration=times, loop=0, optimize=True)
    print(f"animation saved: {path} ({path.stat().st_size / 1e6:.1f} MB, {hours} frames)")


if __name__ == "__main__":
    draw()
