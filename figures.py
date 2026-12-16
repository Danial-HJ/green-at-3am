"""Draws the two figures from the saved results, once for a light and once for a dark page."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from model import RULES, SOURCES, load, main_source  # noqa: E402

# ---------------------------------------------------------------- knobs
HERE = Path(__file__).resolve().parent
RESULTS, FIGURES = HERE / "results", HERE / "figures"
YEAR = 2024
DPI = 200
FONT = ["Segoe UI", "Arial", "DejaVu Sans"]
# the four source colors stay apart for color-blind readers (checked for all three types)
LOOKS = {
    "light": dict(paper="#ffffff", ink="#191919", soft="#59636e", line="#c2c2c2",
                  own="#139676", cheap="#b9eeba", borrowed="#ff9e14", storage="#1d4bc0"),
    "dark": dict(paper="#0d1117", ink="#f0f6fc", soft="#9da7b1", line="#3d444d",
                 own="#27b892", cheap="#b9eeba", borrowed="#f1840b", storage="#3364db")}
NAMES = {"own": "Own wind and solar", "cheap": "Grid at a very low price (always counts)",
         "borrowed": "Grid, matched at another time", "storage": "Storage tank"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def start(look, width, height):
    plt.rcdefaults()
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": FONT, "font.size": 12,
                         "text.color": look["ink"], "axes.labelcolor": look["soft"],
                         "xtick.color": look["soft"], "ytick.color": look["soft"], "axes.edgecolor": look["line"]})
    return plt.figure(figsize=(width, height), facecolor=look["paper"])


def finish(fig, name, mode):
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(FIGURES / f"{name}_{mode}.png", dpi=DPI, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------------------------------------------------------------- figure 1: every hour of the year
def draw_year(mode):
    look, data = LOOKS[mode], load(YEAR)
    colors = ListedColormap([look[s] for s in SOURCES])
    fig = start(look, 11, 7.6)
    fig.text(0.065, 0.951, "Who powers your hydrogen at 3 a.m.?", size=23, weight="bold", va="center")
    fig.text(0.065, 0.902, f"Every pixel is one hour of {YEAR}. The color shows where most of that hour's hydrogen came from.",
             size=12.5, color=look["soft"], va="center")
    x = 0.065
    for s in SOURCES:
        fig.patches.append(Rectangle((x, 0.846), 0.0135, 0.0195, transform=fig.transFigure, facecolor=look[s]))
        text = fig.text(x + 0.019, 0.8555, NAMES[s], size=12, va="center")
        x = text.get_window_extent(fig.canvas.get_renderer()).x1 / fig.bbox.width + 0.03

    days = len(data) // 24
    firsts = np.flatnonzero(data.index[::24].day == 1)
    for rule, top, title in (("month", 0.785, "Today's rule: match your power within the same month"),
                             ("hour", 0.385, "From 2030: match your power within the same hour")):
        hourly = pd.read_csv(RESULTS / f"hourly_{YEAR}_{rule}.csv", index_col=0, parse_dates=True)
        source = main_source(hourly, data).to_numpy().reshape(days, 24).T
        nights = int((source[3] == SOURCES.index("borrowed")).sum())
        fig.text(0.065, top, title, size=14, weight="bold", va="center")
        fig.text(0.975, top, f"Not green on its own at 3 a.m.: {nights} of {days} nights", size=12.5,
                 ha="right", va="center")
        big = fig.add_axes([0.065, top - 0.255, 0.91, 0.23])
        big.imshow(source, cmap=colors, vmin=-0.5, vmax=3.5, aspect="auto", origin="lower",
                   extent=(0, days, 0, 24), interpolation="nearest")
        big.set_yticks([0, 6, 12, 18, 24], ["0 h", "6 h", "12 h", "18 h", "24 h"])
        strip = fig.add_axes([0.065, top - 0.308, 0.91, 0.035])
        strip.imshow(source[3:4], cmap=colors, vmin=-0.5, vmax=3.5, aspect="auto",
                     extent=(0, days, 0, 1), interpolation="nearest")
        strip.set_yticks([0.5], ["3 a.m."])
        strip.get_yticklabels()[0].set(color=look["ink"], weight="bold")
        for ax in (big, strip):
            ax.set_xticks([])
            ax.tick_params(length=0, labelsize=11)
            ax.spines[:].set_visible(False)
        if rule == "hour":
            middles = (firsts + np.append(firsts[1:], days)) / 2
            strip.set_xticks(middles, MONTHS)
    finish(fig, "who_powers_3am", mode)


# ---------------------------------------------------------------- figure 2: the price of being strict
def draw_cost(mode):
    look, costs = LOOKS[mode], pd.read_csv(RESULTS / "costs.csv")
    fig = start(look, 11, 5.6)
    fig.text(0.065, 0.938, "The price of being strict", size=23, weight="bold", va="center")
    fig.text(0.065, 0.872, "Cost of 1 kg of hydrogen, delivered around the clock. Mean of 2023 to 2025, shaded from the cheapest to the costliest year.",
             size=12.5, color=look["soft"], va="center")

    left = fig.add_axes([0.065, 0.13, 0.475, 0.63])
    left.set_title("How often must your green power match?", size=14, weight="bold", loc="left", pad=12)
    marks = np.arange(len(RULES))
    for storage, color, text in (("steel tank", look["storage"], "with a steel tank"),
                                 ("salt cavern", look["own"], "with a salt cavern")):
        table = costs[costs.storage_type == storage].pivot(index="rule", columns="year", values="eur_per_kg").loc[RULES]
        mean = table.mean(axis=1).to_numpy()
        left.fill_between(marks, table.min(axis=1), table.max(axis=1), color=color, alpha=0.16, linewidth=0)
        left.plot(marks, mean, color=color, lw=2.5, marker="o", ms=9, mec=look["paper"], mew=1.5, clip_on=False)
        left.annotate(f"{mean[-1]:.1f}", (marks[-1], mean[-1]), xytext=(11, 0), textcoords="offset points",
                      size=14, weight="bold", va="center")
        up = storage == "steel tank"
        left.annotate(text, (marks[2], mean[2]), xytext=(0, 26 if up else -30), textcoords="offset points",
                      size=12.5, ha="center", va="center")
    left.set_xticks(marks, ["every\nyear", "every\nmonth", "every\nweek", "every\nday", "every\nhour"])
    left.set_xlim(-0.25, 4.45)
    for at, text in ((1, "today's rule"), (4, "from 2030")):
        left.annotate(text, (at, 0), xytext=(0, 9), textcoords="offset points", size=11.5, ha="center",
                      color=look["ink"], weight="bold")

    right = fig.add_axes([0.605, 0.13, 0.37, 0.63])
    right.set_title("Why? Bigger machines, not pricier power", size=14, weight="bold", loc="left", pad=12)
    parts = costs[costs.storage_type == "steel tank"].groupby("rule")[["power", "electrolyzer", "storage"]].mean()
    before, after = parts.loc["month"], parts.loc["hour"]
    level = before.sum()
    bars = [("every\nmonth", 0, level, look["soft"])]
    for part, color in (("power", look["borrowed"]), ("electrolyzer", look["own"]), ("storage", look["storage"])):
        change = after[part] - before[part]
        bars.append(({"power": "power", "electrolyzer": "electro-\nlyzer", "storage": "tank"}[part], level, change, color))
        level += change
    bars.append(("every\nhour", 0, level, look["soft"]))
    for i, (_, base, size, color) in enumerate(bars):
        right.bar(i, size, bottom=base, width=0.62, color=color, linewidth=0)
        total = i in (0, len(bars) - 1)
        right.text(i, max(base, base + size) + 0.16, f"{size:.1f}" if total else f"{size:+.1f}".replace("-", "\u2212"),
                   ha="center", va="bottom", size=14, weight="bold")
        if i < len(bars) - 1:
            end = base + size
            right.plot([i + 0.31, i + 0.69], [end, end], color=look["soft"], lw=1)
    right.set_xticks(range(len(bars)), [b[0] for b in bars])
    for ax in (left, right):
        ax.set_facecolor(look["paper"])
        ax.set_ylim(0, 9)
        ax.set_yticks([0, 3, 6, 9], ["0", "3", "6", "9 EUR"])
        ax.tick_params(length=0, labelsize=12)
        ax.spines[["top", "right", "left"]].set_visible(False)
    finish(fig, "price_of_being_strict", mode)


def draw_all():
    for mode in LOOKS:
        draw_year(mode)
        draw_cost(mode)
    print(f"figures saved in {FIGURES}")


if __name__ == "__main__":
    draw_all()
