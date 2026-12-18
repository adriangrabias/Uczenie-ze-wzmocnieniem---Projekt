from __future__ import annotations

import argparse
import statistics

import matplotlib.pyplot as plt

import config as cfg
from ewaluacja import SUMMARY_COLUMNS, evaluate_baselines, run_episode, save_table, summarize
from srodowisko import make_env
from trening import load_curves, load_q_agent, models_dir, train_variant
from wykresy import (
    figure_legend,
    figure_title,
    plot_curve,
    plot_references,
    save_figure,
    style_axes,
)

OUT = cfg.RESULTS_DIR / "e1"

AGENTS = [
    "losowy",
    "heurystyka (ignoruje wiatr)",
    "heurystyka (zna wiatr)",
    "Q-learning",
]


def run_dir(map_name: str):
    return models_dir("e1", map_name)


def evaluate_map(map_name: str) -> dict[str, dict[str, float]]:
    results = evaluate_baselines(make_env(map_name))
    q_eps = []
    for seed in cfg.SEEDS:
        agent, env = load_q_agent(run_dir(map_name), map_name, seed)
        q_eps.append(run_episode(env, agent))
    results["Q-learning"] = summarize(q_eps)
    return results


def plot_learning_curves(table: dict[str, dict[str, dict[str, float]]]) -> None:
    fig, axes = plt.subplots(1, len(cfg.MAPS), figsize=(15, 4.4))
    axes_list = [axes] if len(cfg.MAPS) == 1 else list(axes)

    for ax, map_name in zip(axes_list, cfg.MAPS):
        xs, ys = load_curves(run_dir(map_name))
        plot_curve(
            ax, xs, ys,
            label=f"Q-learning (średnia ± odchylenie, {len(ys)} seedów)",
            color=cfg.COLORS["Q-learning"],
        )
        plot_references(ax, [
            (name, table[map_name][name]["mean_return"], cfg.COLORS[name])
            for name in AGENTS
            if name != "Q-learning"
        ])
        style_axes(ax, f"Mapa {map_name}", "epizod uczenia", "zwrot (ewaluacja, ε = 0)")

    figure_legend(fig, axes_list[0], ncol=len(AGENTS))
    figure_title(fig, "E1: krzywe uczenia Q-learningu na tle agentów bazowych (linie przerywane)")
    save_figure(fig, OUT / "e1_curves.png")


def plot_bars(table: dict[str, dict[str, dict[str, float]]]) -> None:
    fig, (ax_s, ax_r) = plt.subplots(1, 2, figsize=(14, 4.6))
    width = 0.8 / len(AGENTS)

    for i, name in enumerate(AGENTS):
        xs = [m + (i - (len(AGENTS) - 1) / 2) * width for m in range(len(cfg.MAPS))]
        succ = [100.0 * table[m][name]["success_rate"] for m in cfg.MAPS]
        rets = [table[m][name]["mean_return"] for m in cfg.MAPS]
        for ax, vals, fmt in ((ax_s, succ, "{:.0f}%"), (ax_r, rets, "{:.0f}")):
            bars = ax.bar(xs, vals, width * 0.92, color=cfg.COLORS[name], label=name)
            ax.bar_label(
                bars,
                labels=[fmt.format(v) for v in vals],
                fontsize=7,
                padding=2,
                color="#666666",
            )

    for ax in (ax_s, ax_r):
        ax.set_xticks(range(len(cfg.MAPS)), cfg.MAPS)
    ax_r.axhline(0, color="#999999", linewidth=0.8)

    style_axes(ax_s, "Skuteczność (dostarczenie ładunku)", "mapa", "epizody zakończone sukcesem [%]")
    style_axes(ax_r, "Średni zwrot", "mapa", "zwrot")
    ax_s.set_ylim(0, 112)

    figure_legend(fig, ax_s, ncol=len(AGENTS))
    figure_title(fig, "E1: porównanie agentów (polityka końcowa)")
    save_figure(fig, OUT / "e1_bars.png")


def main() -> None:
    p = argparse.ArgumentParser(description="E1: Q-learning vs agenci bazowi")
    p.add_argument("--plot-only", action="store_true", help="bez treningu")
    p.add_argument("--force", action="store_true", help="trening od nowa")
    args = p.parse_args()

    if not args.plot_only:
        for map_name in cfg.MAPS:
            train_variant(run_dir(map_name), map_name, seeds=cfg.SEEDS, force=args.force)

    table = {m: evaluate_map(m) for m in cfg.MAPS}
    rows = [{"map": m, "agent": name, **table[m][name]} for m in cfg.MAPS for name in AGENTS]
    save_table(rows, OUT / "e1_summary.csv", columns=["map", "agent", *SUMMARY_COLUMNS])

    for m in cfg.MAPS:
        _, ys = load_curves(run_dir(m))
        if ys:
            trained = statistics.mean(y[-1] for y in ys)
            eval_mean = table[m]["Q-learning"]["mean_return"]
            if abs(trained - eval_mean) >= 1e-6:
                print(
                    f"[Uwaga] {m}: wynik z krzywej ({trained:.4f}) "
                    f"różni się od ewaluacji ({eval_mean:.4f})."
                )

    plot_learning_curves(table)
    plot_bars(table)


if __name__ == "__main__":
    main()