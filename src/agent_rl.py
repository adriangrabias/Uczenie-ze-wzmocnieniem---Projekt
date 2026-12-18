from __future__ import annotations
import pickle
import random
from collections import defaultdict
from typing import Optional
from drone_env import CHARGE, PICKUP, DroneDeliveryEnv
from drone_env.env import MOVES


class QLearningAgent:
    def __init__(
        self,
        env: DroneDeliveryEnv,
        alpha: float = 0.1,
        gamma: float = 0.99,
        eps_start: float = 1.0,
        eps_end: float = 0.05,
        eps_decay: float = 0.999,
        seed: Optional[int] = None,
    ):
        self.grid_map = env.grid_map
        self.n_actions = env.n_actions
        self.alpha, self.gamma = alpha, gamma
        self.eps, self.eps_end, self.eps_decay = eps_start, eps_end, eps_decay
        self.rng = random.Random(seed)
        self.Q: dict = defaultdict(lambda: [0.0] * self.n_actions)
        self.training = True
        self.name = "Q-learning"

    def valid_actions(self, obs) -> list[int]:
        x, y, _battery, loaded = obs
        gm = self.grid_map
        acts = [a for a, (dx, dy) in MOVES.items() if gm.is_passable(x + dx, y + dy)]
        if (x, y) == gm.package and not loaded:
            acts.append(PICKUP)
        if (x, y) in gm.chargers:
            acts.append(CHARGE)
        return acts

    def _greedy(self, obs) -> int:
        q = self.Q[obs]
        acts = self.valid_actions(obs)
        best = max(q[a] for a in acts)
        return self.rng.choice([a for a in acts if q[a] == best])  # losowy remis

    def reset(self) -> None:
        pass

    def act(self, obs) -> int:
        if self.training and self.rng.random() < self.eps:
            return self.rng.choice(self.valid_actions(obs))
        return self._greedy(obs)

    def update(self, obs, action, reward, next_obs, terminated: bool) -> None:
        if terminated:
            target = reward
        else:
            best_next = max(self.Q[next_obs][a] for a in self.valid_actions(next_obs))
            target = reward + self.gamma * best_next
        self.Q[obs][action] += self.alpha * (target - self.Q[obs][action])

    def end_episode(self) -> None:
        self.eps = max(self.eps_end, self.eps * self.eps_decay)

    def save(self, path: str) -> None:
        with open(path, "wb") as f:
            pickle.dump(dict(self.Q), f)

    def load(self, path: str) -> None:
        with open(path, "rb") as f:
            self.Q.update(pickle.load(f))
