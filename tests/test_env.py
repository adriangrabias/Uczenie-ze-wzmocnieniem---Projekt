"""Testy środowiska (bez zależności zewnętrznych).

Uruchomienie z katalogu głównego repozytorium:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import heapq
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from drone_env import (  # noqa: E402
    CHARGE,
    DOWN,
    LEFT,
    MAPS,
    OUTCOME_FAIL,
    OUTCOME_SUCCESS,
    OUTCOME_TIMEOUT,
    PICKUP,
    RIGHT,
    UP,
    DroneDeliveryEnv,
    DroneState,
    EnvConfig,
)

# Mała mapa testowa: S P W G w jednym wierszu, stacja pod startem.
TINY = [
    "S P W G",
    "C . . .",
]


def make(rows=TINY, **cfg):
    return DroneDeliveryEnv(rows, config=EnvConfig(**cfg) if cfg else None)


class TestBasics(unittest.TestCase):
    def test_reset_initial_state(self):
        env = make(b_max=10)
        obs, info = env.reset()
        self.assertEqual(obs, (0, 0, 10, 0))
        self.assertEqual(info["steps"], 0)

    def test_state_space_size_and_index_bijection(self):
        env = make(b_max=7)
        self.assertEqual(env.n_states, 4 * 2 * 8 * 2)
        seen = set()
        for idx in range(env.n_states):
            obs = env.index_to_state(idx)
            self.assertEqual(env.state_to_index(obs), idx)
            seen.add(obs)
        self.assertEqual(len(seen), env.n_states)

    def test_step_before_reset_raises(self):
        env = make()
        with self.assertRaises(RuntimeError):
            env.step(UP)

    def test_invalid_action_value(self):
        env = make()
        env.reset()
        with self.assertRaises(ValueError):
            env.step(6)


class TestDynamics(unittest.TestCase):
    def test_move_cost_plain_wind_and_load(self):
        env = make(b_max=20, c_base=1, mu_wind=3, mu_load=2)
        env.reset()
        obs, r, *_ = env.step(RIGHT)              # na P, bez ładunku: koszt 1
        self.assertEqual(obs, (1, 0, 19, 0))
        self.assertEqual(r, -1)
        obs, r, *_ = env.step(PICKUP)             # podniesienie: bez kosztu baterii
        self.assertEqual(obs, (1, 0, 19, 1))
        self.assertEqual(r, -env.config.c_idle)
        obs, r, *_ = env.step(RIGHT)              # wiatr z ładunkiem: 1*3*2 = 6
        self.assertEqual(obs, (2, 0, 13, 1))
        self.assertEqual(r, -6)

    def test_invalid_actions_do_not_change_state(self):
        env = make(b_max=10)
        env.reset()
        for a in (UP, LEFT, PICKUP, CHARGE):      # UP/LEFT poza siatkę, brak paczki, brak stacji
            obs, r, term, trunc, info = env.step(a)
            self.assertEqual(obs, (0, 0, 10, 0))
            self.assertEqual(r, -env.config.c_inv)
            self.assertFalse(info["action_valid"])
            self.assertFalse(term or trunc)
        self.assertEqual(env.steps, 4)            # liczą się do limitu kroków

    def test_pickup_twice_is_invalid(self):
        env = make()
        env.reset()
        env.step(RIGHT)
        env.step(PICKUP)
        _, r, _, _, info = env.step(PICKUP)
        self.assertFalse(info["action_valid"])
        self.assertEqual(r, -env.config.c_inv)

    def test_charge_restores_full_battery(self):
        env = make(b_max=10)
        env.reset()
        env.step(DOWN)                            # na C, bateria 9
        obs, r, *_ = env.step(CHARGE)
        self.assertEqual(obs[2], 10)
        self.assertEqual(r, -env.config.c_idle)

    def test_goal_without_load_is_not_success(self):
        env = make(b_max=20)
        env.reset()
        env.step(RIGHT)
        env.step(RIGHT)
        obs, r, term, trunc, _ = env.step(RIGHT)  # na G bez ładunku
        self.assertEqual(obs[:2], (3, 0))
        self.assertFalse(term or trunc)


class TestTermination(unittest.TestCase):
    def test_success(self):
        env = make(b_max=20, mu_wind=2, mu_load=2)
        env.reset()
        env.step(RIGHT)
        env.step(PICKUP)
        env.step(RIGHT)
        _, r, term, trunc, info = env.step(RIGHT)
        self.assertTrue(term)
        self.assertFalse(trunc)
        self.assertEqual(r, env.config.r_success)
        self.assertEqual(info["outcome"], OUTCOME_SUCCESS)

    def test_success_with_exactly_zero_battery_has_priority(self):
        # koszty: 1 (na P) + 4 (wiatr z ładunkiem) + 2 (cel z ładunkiem) = 7
        env = make(b_max=7, mu_wind=2, mu_load=2)
        env.reset()
        env.step(RIGHT)
        env.step(PICKUP)
        env.step(RIGHT)
        obs, r, term, _, info = env.step(RIGHT)
        self.assertEqual(obs[2], 0)
        self.assertTrue(term)
        self.assertEqual(info["outcome"], OUTCOME_SUCCESS)

    def test_battery_depleted(self):
        env = make(b_max=4, mu_wind=2, mu_load=2)
        env.reset()
        env.step(RIGHT)                           # 3
        env.step(PICKUP)
        obs, r, term, _, info = env.step(RIGHT)   # 3 - 4 < 0
        self.assertTrue(term)
        self.assertEqual(r, env.config.r_fail)
        self.assertEqual(info["outcome"], OUTCOME_FAIL)
        self.assertEqual(obs[2], 0)

    def test_battery_reaching_zero_off_goal_is_failure(self):
        env = make(b_max=1)
        env.reset()
        _, r, term, _, info = env.step(RIGHT)
        self.assertTrue(term)
        self.assertEqual(info["outcome"], OUTCOME_FAIL)

    def test_timeout(self):
        env = make(b_max=10, max_steps=3)
        env.reset()
        env.step(UP)
        env.step(UP)
        _, r, term, trunc, info = env.step(UP)
        self.assertFalse(term)
        self.assertTrue(trunc)
        self.assertEqual(r, env.config.r_timeout)
        self.assertEqual(info["outcome"], OUTCOME_TIMEOUT)
        with self.assertRaises(RuntimeError):
            env.step(UP)

    def test_random_rollouts_always_terminate(self):
        for name in MAPS:
            env = DroneDeliveryEnv(name, seed=0)
            for _ in range(50):
                env.reset()
                done = False
                while not done:
                    _, _, term, trunc, _ = env.step(env.sample_action())
                    done = term or trunc
                self.assertLessEqual(env.steps, env.max_steps)


def best_return(env: DroneDeliveryEnv, allow_charge: bool = True):
    """Dijkstra po przestrzeni stanów: maksymalny osiągalny zwrot (bez dyskontowania)
    albo None, jeśli dostarczenie jest niemożliwe. Służy tylko do weryfikacji map."""
    start, _ = env.reset()
    cost = {start: 0.0}
    pq = [(0.0, start)]
    best = None
    while pq:
        c, s = heapq.heappop(pq)
        if c > cost.get(s, float("inf")):
            continue
        for a in range(env.n_actions):
            if a == CHARGE and not allow_charge:
                continue
            env.state, env.steps, env.done = DroneState(*s), 0, False
            obs, r, term, _, info = env.step(a)
            if not info["action_valid"]:
                continue
            if term:
                if info["outcome"] == OUTCOME_SUCCESS and (best is None or c - r < best):
                    best = c - r
                continue
            if c - r < cost.get(obs, float("inf")):
                cost[obs] = c - r
                heapq.heappush(pq, (c - r, obs))
    return None if best is None else -best


class TestMaps(unittest.TestCase):
    def test_all_maps_solvable(self):
        for name in MAPS:
            self.assertIsNotNone(best_return(DroneDeliveryEnv(name)), name)

    def test_easy_does_not_need_charging(self):
        self.assertIsNotNone(best_return(DroneDeliveryEnv("easy"), allow_charge=False))

    def test_medium_and_hard_require_charging(self):
        for name in ("medium", "hard"):
            self.assertIsNone(best_return(DroneDeliveryEnv(name), allow_charge=False), name)


if __name__ == "__main__":
    unittest.main()
