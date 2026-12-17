"""Generate colored, paired box plots for the course report."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

COLORS = ("#3463ad", "#196b54")
FILLS = ("#d8e6fb", "#c9ecdf")


def plot(out, people, get_pairs, measure, title, y_label, filename):
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 4.6), sharey=True, layout="constrained")
    fig.suptitle(title, fontsize=16, fontweight="bold", x=.07, ha="left")
    axes[0].set_ylabel(y_label, fontsize=10)
    for axis, track in zip(axes, ("code", "text")):
        people_in_track = [p for p in people if p["track"] == track]
        values = get_pairs(people_in_track, measure)
        axis.set_title(f"{track.title()} track · {len(values)} pairs", loc="left", fontsize=11, pad=10)
        axis.set_axisbelow(True)
        axis.grid(axis="y", color="#dce3ed", linewidth=.8)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axis.spines[side].set_color("#aebbcf")
        if measure == "accuracy":
            axis.set_yticks([0, 25, 50, 75, 100])
            axis.set_ylim(-3, 103)
        else:
            axis.yaxis.set_major_locator(MaxNLocator(nbins=6))
        if values:
            before, after, _ = zip(*values)
            for index, (unified, side, _) in enumerate(values):
                # Deterministic small offset reveals tied points and keeps each pair aligned.
                offset = ((index * 0.61803398875) % 1 - .5) * .20
                axis.plot([1 + offset, 2 + offset], [unified, side], color="#738299",
                          alpha=.4, linewidth=.7, zorder=2)
                axis.scatter([1 + offset, 2 + offset], [unified, side], color=list(COLORS),
                             s=21, alpha=.8, edgecolors="white", linewidths=.4, zorder=4)
            result = axis.boxplot([before, after], positions=[1, 2], widths=.42,
                                  patch_artist=True, showfliers=False, zorder=1)
            for index, box in enumerate(result["boxes"]):
                color = COLORS[index]
                box.set(facecolor=FILLS[index], edgecolor=color, linewidth=1.3)
                result["medians"][index].set(color=color, linewidth=2)
                for part in ("whiskers", "caps"):
                    for line in result[part][2 * index:2 * index + 2]:
                        line.set(color=color, linewidth=1.2)
        else:
            axis.text(.5, .51, "No eligible pairs", ha="center", va="center",
                      transform=axis.transAxes, color="#526079", fontsize=10)
        axis.set_xlim(.5, 2.5)
        axis.set_xticks([1, 2], ["Unified", "Side by side"])
        for tick, color in zip(axis.get_xticklabels(), COLORS):
            tick.set_color(color)
            tick.set_fontweight("bold")
    for extension in ("png", "svg"):
        fig.savefig(out / f"{filename}.{extension}", dpi=190, facecolor="white")
    plt.close(fig)


def save_figures(out, people, get_pairs):
    plot(out, people, get_pairs, "accuracy", "Review accuracy by layout",
         "Correct answers per participant (%)", "figure_1_accuracy")
    plot(out, people, get_pairs, "rt", "Correct-answer response time by layout",
         "Participant median (seconds)", "figure_2_time")
