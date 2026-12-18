from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import config as cfg
from agent_rl import QLearningAgent
from drone_env import DroneDeliveryEnv, EnvConfig
from ewaluacja import run_episode
from srodowisko import make_env

RewardFn = Callable[..., float]


def train_q(
    map_name: str,
    seed: int,
    episodes: int | None = None,
    eps_decay: float | None = None,
    env_config: EnvConfig | None = None,
    transform: RewardFn | None = None,
    eval_every: int = cfg.EVAL_EVERY,
) -> tuple[QLearningAgent, dict[str, list]]:
    episodes = episodes or cfg.TRAIN_EPISODES[map_name]
    eps_decay = eps_decay or cfg.EPS_DECAY[map_name]

    env = make_env(map_name, env_config)
    eval_env = make_env(map_name, env_config)  
    agent = QLearningAgent(
        env,
        alpha=cfg.ALPHA,
        gamma=cfg.GAMMA,
        eps_start=cfg.EPS_START,
        eps_end=cfg.EPS_END,
        eps_decay=eps_decay,
        seed=seed,
    )
    curve: dict[str, list] = {"episodes": [], "returns": []}

    for ep in range(1, episodes + 1):
        obs, _ = env.reset(seed=seed * 10_000 + ep)
        agent.training = True
        done = False
        while not done:
            action = agent.act(obs)
            next_obs, reward, terminated, truncated, _ = env.step(action)
            if transform is not None:
                reward = transform(obs, reward, next_obs, terminated, truncated)
            agent.update(obs, action, reward, next_obs, terminated)
            obs = next_obs
            done = terminated or truncated
        agent.end_episode()

        if ep == 1 or ep % eval_every == 0 or ep == episodes:
            ev = run_episode(eval_env, agent)
            curve["episodes"].append(ep)
            curve["returns"].append(ev["return"])

    agent.training = False
    return agent, curve



def models_dir(experiment: str, variant: str) -> Path:
    return cfg.RESULTS_DIR / experiment / "models" / variant


def _model_path(run_dir: Path, seed: int) -> Path:
    return run_dir / f"q_seed_{seed}.pkl"


def _curve_path(run_dir: Path, seed: int) -> Path:
    return run_dir / f"curve_seed_{seed}.json"


def train_variant(
    run_dir: Path,
    map_name: str,
    seeds: list[int] | None = None,
    force: bool = False,
    **train_kwargs,
) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    for seed in seeds or cfg.SEEDS:
        model_path, curve_path = _model_path(run_dir, seed), _curve_path(run_dir, seed)
        if not force and model_path.exists() and curve_path.exists():
            continue
        agent, curve = train_q(map_name, seed, **train_kwargs)
        agent.save(str(model_path))
        with curve_path.open("w", encoding="utf-8") as f:
            json.dump(curve, f)


def load_q_agent(
    run_dir: Path,
    map_name: str,
    seed: int,
    env_config: EnvConfig | None = None,
) -> tuple[QLearningAgent, DroneDeliveryEnv]:
    model_path = _model_path(run_dir, seed)
    if not model_path.exists():
        raise FileNotFoundError()
    env = make_env(map_name, env_config)
    agent = QLearningAgent(env, seed=seed)
    agent.load(str(model_path))
    agent.training = False
    return agent, env


def load_curves(run_dir: Path, seeds: list[int] | None = None) -> tuple[list[int], list[list[float]]]:
    xs: list[int] = []
    ys: list[list[float]] = []
    for seed in seeds or cfg.SEEDS:
        path = _curve_path(run_dir, seed)
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        xs = xs or data["episodes"]
        ys.append(data["returns"])
    return xs, ys