from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def style_axes(ax: plt.Axes, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, fontsize=10, color="#222222", pad=8)
    ax.set_xlabel(xlabel, fontsize=9, color="#333333")
    ax.set_ylabel(ylabel, fontsize=9, color="#333333")
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.6, color="#bbbbbb")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(labelsize=8, colors="#333333")


def figure_legend(fig: plt.Figure, ax: plt.Axes, ncol: int = 4) -> None:
    handles, labels = ax.get_legend_handles_labels()
    if handles:
        fig.legend(
            handles,
            labels,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.90),
            ncol=ncol,
            frameon=False,
            fontsize=8.5,
        )


def figure_title(fig: plt.Figure, text: str) -> None:
    fig.suptitle(text, x=0.01, ha="left", fontsize=12, color="#191919")


def save_figure(fig: plt.Figure, path: Path, legend_space: float = 0.08) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0, 1, 0.90 - legend_space * 0.5))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_curve(ax: plt.Axes, xs: list[int], ys: list[list[float]], label: str, color: str) -> None:
    """Średnia ± odchylenie po seedach."""
    if not xs or not ys:
        return
    arr = np.array(ys, dtype=float)
    mean = arr.mean(axis=0)
    std = arr.std(axis=0)
    ax.plot(xs, mean, color=color, linewidth=1.8, label=label)
    ax.fill_between(xs, mean - std, mean + std, color=color, alpha=0.18)


def plot_references(ax: plt.Axes, references: list[tuple[str, float, str]]) -> None:
    """Poziome linie odniesienia (agenci bazowi)."""
    for name, value, color in references:
        ax.axhline(value, color=color, linestyle="--", linewidth=1.3, label=name)