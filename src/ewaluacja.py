from __future__ import annotations

import csv
import statistics
from pathlib import Path
from typing import Any

import config as cfg
from agent_bazowy import HeuristicAgent, RandomAgent
from drone_env import CHARGE, OUTCOME_FAIL, OUTCOME_SUCCESS, OUTCOME_TIMEOUT


def run_episode(env, agent) -> dict[str, Any]:
    was_training = getattr(agent, "training", None)
    if was_training is not None:
        agent.training = False

    obs, _ = env.reset()
    ret, steps, energy, charges, done = 0.0, 0, 0.0, 0, False
    info: dict[str, Any] = {}
    while not done:
        action = agent.act(obs)
        obs, reward, terminated, truncated, info = env.step(action)
        ret += float(reward)
        steps += 1
        energy += float(info.get("energy_cost", 0.0))
        charges += action == CHARGE and info.get("action_valid", False)
        done = terminated or truncated

    if was_training is not None:
        agent.training = was_training

    outcome = info.get("outcome")
    return {
        "return": ret,
        "steps": steps,
        "energy": energy,
        "charges": float(charges),
        "success": outcome == OUTCOME_SUCCESS,
        "fail": outcome == OUTCOME_FAIL,
        "timeout": outcome == OUTCOME_TIMEOUT,
    }


def summarize(episodes: list[dict[str, Any]]) -> dict[str, float]:
    n = len(episodes)
    if n == 0:
        return {
            "mean_return": 0.0,
            "success_rate": 0.0,
            "fail_rate": 0.0,
            "timeout_rate": 0.0,
            "mean_steps": 0.0,
            "mean_energy_success": 0.0,
            "mean_charges": 0.0,
        }
    succ_energies = [ep["energy"] for ep in episodes if ep["success"]]
    return {
        "mean_return": statistics.mean(ep["return"] for ep in episodes),
        "success_rate": sum(ep["success"] for ep in episodes) / n,
        "fail_rate": sum(ep["fail"] for ep in episodes) / n,
        "timeout_rate": sum(ep["timeout"] for ep in episodes) / n,
        "mean_steps": statistics.mean(ep["steps"] for ep in episodes),
        "mean_energy_success": statistics.mean(succ_energies) if succ_energies else 0.0,
        "mean_charges": statistics.mean(ep["charges"] for ep in episodes),
    }


def evaluate_baselines(env) -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}

    rand = [run_episode(env, RandomAgent(env, seed=s)) for s in range(cfg.RANDOM_EPISODES)]
    results["losowy"] = summarize(rand)

    for wind_aware in (False, True):
        agent = HeuristicAgent(env, wind_aware=wind_aware)
        results[agent.name] = summarize([run_episode(env, agent)])
    return results


SUMMARY_COLUMNS = [
    "mean_return",
    "success_rate",
    "fail_rate",
    "timeout_rate",
    "mean_steps",
    "mean_energy_success",
    "mean_charges",
]


def save_table(rows: list[dict[str, Any]], path: Path, columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in columns})