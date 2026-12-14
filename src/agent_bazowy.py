
from __future__ import annotations

import heapq
import random
from typing import Optional

from drone_env import CHARGE, DOWN, LEFT, PICKUP, RIGHT, UP, DroneDeliveryEnv
from drone_env.env import MOVES
INF = float("inf")


class RandomAgent:
    def __init__(self, env: DroneDeliveryEnv, only_valid: bool = False, seed: Optional[int] = None):
        self.env = env
        self.only_valid = only_valid
        self.rng = random.Random(seed)
        self.name = "losowy (akcje skuteczne)" if only_valid else "losowy"

    def reset(self) -> None:
        pass

    def act(self, obs) -> int:
        if self.only_valid:
            return self.rng.choice(self.env.valid_actions())
        return self.rng.randrange(self.env.n_actions)


class HeuristicAgent:
    def __init__(self, env: DroneDeliveryEnv, wind_aware: bool = False):
        self.env = env
        self.wind_aware = wind_aware
        self.name = "heurystyka (zna wiatr)" if wind_aware else "heurystyka (ignoruje wiatr)"
        gm = env.grid_map
        cfg = env.config
        self.gm = gm
        self.b_max = env.b_max
        self.mu_load = cfg.mu_load
        self._enter_cost = {
            (x, y): cfg.c_base * (cfg.mu_wind if (wind_aware and gm.is_wind(x, y)) else 1)
            for y in range(gm.height) for x in range(gm.width) if gm.is_passable(x, y)
        }
        self.dist_package = self._dijkstra(gm.package)
        self.dist_goal = self._dijkstra(gm.goal)
        self.dist_charger = {c: self._dijkstra(c) for c in gm.chargers}

    def _dijkstra(self, target: tuple[int, int]) -> dict[tuple[int, int], float]:
        dist = {p: INF for p in self._enter_cost}
        dist[target] = 0
        heap = [(0, target)]
        while heap:
            d, (x, y) = heapq.heappop(heap)
            if d > dist[(x, y)]:
                continue
            for dx, dy in MOVES.values():
                q = (x + dx, y + dy)
                if q in dist:
                    nd = d + self._enter_cost[(x, y)]
                    if nd < dist[q]:
                        dist[q] = nd
                        heapq.heappush(heap, (nd, q))
        return dist

    def _load(self, loaded: int) -> int:
        return self.mu_load if loaded else 1

    def _mission_feasible(self, pos, battery: float, loaded: int) -> bool:
        if loaded:
            return self.dist_goal[pos] * self.mu_load <= battery
        to_pkg = self.dist_package[pos]
        if to_pkg >= battery and pos != self.gm.package:
            return False
        left = battery - to_pkg
        p = self.gm.package
        can_deliver = self.dist_goal[p] * self.mu_load <= left
        can_recharge = any(d[p] * self.mu_load < left for d in self.dist_charger.values())
        return can_deliver or can_recharge

    def _step_towards(self, pos, dist: dict, loaded: int) -> int:
        best_a, best_v = UP, INF
        for a in (UP, DOWN, LEFT, RIGHT):
            dx, dy = MOVES[a]
            q = (pos[0] + dx, pos[1] + dy)
            if q not in dist:
                continue
            v = self._enter_cost[q] * self._load(loaded) + dist[q] * self._load(loaded)
            if v < best_v:
                best_a, best_v = a, v
        return best_a

    def reset(self) -> None:
        pass

    def act(self, obs) -> int:
        x, y, battery, loaded = obs
        pos = (x, y)

        if pos == self.gm.package and not loaded:
            return PICKUP
        if pos in self.gm.chargers and battery < self.b_max:
            return CHARGE

        target_dist = self.dist_goal if loaded else self.dist_package
        if self._mission_feasible(pos, battery, loaded):
            return self._step_towards(pos, target_dist, loaded)

        best_c, best_cost = None, INF
        for c, dist_c in self.dist_charger.items():
            if c == pos:
                continue
            to_c = dist_c[pos] * self._load(loaded)
            if to_c >= battery or not self._mission_feasible(c, self.b_max, loaded):
                continue
            total = to_c + target_dist[c] * self._load(loaded)
            if total < best_cost:
                best_c, best_cost = c, total

        if best_c is not None:
            return self._step_towards(pos, self.dist_charger[best_c], loaded)
        return self._step_towards(pos, target_dist, loaded)
