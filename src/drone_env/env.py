"""Środowisko: nawigacja drona transportowego w siatce 2D.

Implementacja zgodna z formalizacją MDP z raportu:
  * stan  s = (x, y, B, L)   – pozycja, poziom baterii, status ładunku,
  * akcje: GÓRA, DÓŁ, LEWO, PRAWO, PODNIEŚ, ŁADUJ,
  * koszt ruchu e = c_base * mu_wiatr * mu_load (liczba całkowita),
  * nagrody końcowe zastępują nagrodę za krok.

API wzorowane na Gymnasium:
    obs, info = env.reset()
    obs, reward, terminated, truncated, info = env.step(action)

Środowisko nie zależy od żadnych bibliotek zewnętrznych.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from .maps import MAPS, GridMap, parse_map

# --------------------------------------------------------------------------- #
# Akcje
# --------------------------------------------------------------------------- #
UP, DOWN, LEFT, RIGHT, PICKUP, CHARGE = range(6)
N_ACTIONS = 6
ACTION_NAMES = ("GÓRA", "DÓŁ", "LEWO", "PRAWO", "PODNIEŚ", "ŁADUJ")

# Przesunięcia (dx, dy); y rośnie w dół (wiersze mapy).
MOVES = {
    UP: (0, -1),
    DOWN: (0, 1),
    LEFT: (-1, 0),
    RIGHT: (1, 0),
}

# Wyniki epizodu (info["outcome"])
OUTCOME_SUCCESS = "success"
OUTCOME_FAIL = "battery_depleted"
OUTCOME_TIMEOUT = "timeout"


@dataclass
class EnvConfig:
    """Parametry środowiska i funkcji nagrody (oznaczenia jak w raporcie)."""

    c_base: int = 1            # bazowy koszt ruchu
    mu_wind: int = 2           # współczynnik trudności pola z wiatrem (pole zwykłe = 1)
    mu_load: int = 2           # współczynnik obciążenia przy L = 1 (bez ładunku = 1)

    r_success: float = 100.0   # R_success – dostarczenie ładunku
    r_fail: float = -100.0     # R_fail – wyczerpanie baterii
    r_timeout: float = -50.0   # R_timeout – przekroczenie limitu kroków
    c_idle: float = 1.0        # kara za skuteczne podniesienie / ładowanie
    c_inv: float = 5.0         # kara za akcję nieskuteczną

    # None -> wartości zapisane przy mapie
    b_max: Optional[int] = None
    max_steps: Optional[int] = None

    def validate(self) -> None:
        for name in ("c_base", "mu_wind", "mu_load"):
            v = getattr(self, name)
            if not isinstance(v, int) or v < 1:
                raise ValueError(f"{name} musi być dodatnią liczbą całkowitą, jest {v!r}")
        if self.r_success <= 0:
            raise ValueError("R_success musi być > 0")
        if self.r_fail >= 0:
            raise ValueError("R_fail musi być < 0")
        if self.r_timeout > 0:
            raise ValueError("R_timeout musi być <= 0")
        if self.c_idle <= 0 or self.c_inv <= 0:
            raise ValueError("c_idle oraz c_inv muszą być > 0")


@dataclass(frozen=True)
class DroneState:
    x: int
    y: int
    battery: int
    loaded: int  # 0 / 1

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.battery, self.loaded)


@dataclass
class StepInfo:
    """Dodatkowe informacje zwracane w `info` (słownik) – pomocne w analizie."""

    action_valid: bool = True
    energy_cost: int = 0
    outcome: Optional[str] = None
    extras: dict = field(default_factory=dict)


class DroneDeliveryEnv:
    """Dyskretne środowisko drona transportowego.

    Parametry
    ---------
    map_name : nazwa mapy z `maps.MAPS` (np. "easy", "medium", "hard")
               albo obiekt `GridMap`, albo lista wierszy tekstu mapy.
    config   : obiekt `EnvConfig` z parametrami nagrody i kosztów.
    render_mode : None, "ansi" (tekst z render()), "human" (tekst na stdout)
                  albo "gui" (okno graficzne odświeżane w reset()/step()).
    gui_delay : opóźnienie [s] po każdym odświeżeniu okna w trybie "gui".
    seed     : ziarno generatora (środowisko jest deterministyczne,
               generator służy tylko do `sample_action`).
    """

    metadata = {"render_modes": ["ansi", "human", "gui"]}

    def __init__(
        self,
        map_name: str | GridMap | list[str] = "easy",
        config: Optional[EnvConfig] = None,
        render_mode: Optional[str] = None,
        seed: Optional[int] = None,
        gui_delay: float = 0.15,
    ) -> None:
        if isinstance(map_name, GridMap):
            self.grid_map = map_name
        elif isinstance(map_name, str):
            if map_name not in MAPS:
                raise KeyError(f"Nieznana mapa '{map_name}'. Dostępne: {list(MAPS)}")
            self.grid_map = MAPS[map_name]
        else:
            self.grid_map = parse_map(list(map_name))

        self.config = config or EnvConfig()
        self.config.validate()

        self.b_max: int = self.config.b_max or self.grid_map.b_max
        self.max_steps: int = self.config.max_steps or self.grid_map.max_steps

        if render_mode is not None and render_mode not in self.metadata["render_modes"]:
            raise ValueError(f"render_mode musi być jednym z {self.metadata['render_modes']}")
        self.render_mode = render_mode
        self.gui_delay = gui_delay
        self._gui = None

        self.width = self.grid_map.width
        self.height = self.grid_map.height
        self.n_actions = N_ACTIONS
        # |S| = W * H * (B_max + 1) * 2   (dla siatki N x N: N^2 * (B_max+1) * 2)
        self.n_states = self.width * self.height * (self.b_max + 1) * 2

        self._rng = random.Random(seed)
        self.state: Optional[DroneState] = None
        self.steps = 0
        self.done = True
        self.last_action: Optional[int] = None
        self.last_reward: float = 0.0
        self.episode_return: float = 0.0
        self.last_outcome: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Główne API
    # ------------------------------------------------------------------ #
    def reset(self, seed: Optional[int] = None) -> tuple[tuple[int, int, int, int], dict]:
        """Rozpoczyna nowy epizod. Stan początkowy: (x0, y0, B_max, 0)."""
        if seed is not None:
            self._rng.seed(seed)
        x0, y0 = self.grid_map.start
        self.state = DroneState(x0, y0, self.b_max, 0)
        self.steps = 0
        self.done = False
        self.last_action = None
        self.last_reward = 0.0
        self.episode_return = 0.0
        self.last_outcome = None
        if self.render_mode in ("human", "gui"):
            self.render()
        return self.state.as_tuple(), self._info(StepInfo())

    def step(self, action: int):
        """Wykonuje akcję. Zwraca (obs, reward, terminated, truncated, info)."""
        if self.state is None or self.done:
            raise RuntimeError("Epizod zakończony – wywołaj reset() przed step().")
        if action not in range(N_ACTIONS):
            raise ValueError(f"Niepoprawna akcja {action!r}; dozwolone 0..{N_ACTIONS - 1}")

        cfg = self.config
        s = self.state
        self.steps += 1
        step_info = StepInfo()
        terminated = False
        truncated = False

        if action in MOVES:
            dx, dy = MOVES[action]
            nx, ny = s.x + dx, s.y + dy
            if not self.grid_map.is_passable(nx, ny):
                # ruch poza siatkę (lub na przeszkodę) – akcja nieskuteczna
                reward = -cfg.c_inv
                step_info.action_valid = False
            else:
                mu_wind = cfg.mu_wind if self.grid_map.is_wind(nx, ny) else 1
                mu_load = cfg.mu_load if s.loaded else 1
                e = cfg.c_base * mu_wind * mu_load
                new_b = s.battery - e
                step_info.energy_cost = e
                self.state = DroneState(nx, ny, max(new_b, 0), s.loaded)

                if s.loaded and (nx, ny) == self.grid_map.goal and new_b >= 0:
                    # dostarczenie ma pierwszeństwo przed awarią
                    reward = cfg.r_success
                    terminated = True
                    step_info.outcome = OUTCOME_SUCCESS
                elif new_b <= 0:
                    reward = cfg.r_fail
                    terminated = True
                    step_info.outcome = OUTCOME_FAIL
                else:
                    reward = -float(e)

        elif action == PICKUP:
            if (s.x, s.y) == self.grid_map.package and s.loaded == 0:
                self.state = DroneState(s.x, s.y, s.battery, 1)
                reward = -cfg.c_idle
            else:
                reward = -cfg.c_inv
                step_info.action_valid = False

        else:  # CHARGE
            if (s.x, s.y) in self.grid_map.chargers:
                self.state = DroneState(s.x, s.y, self.b_max, s.loaded)
                reward = -cfg.c_idle
            else:
                reward = -cfg.c_inv
                step_info.action_valid = False

        # Limit kroków – tylko jeśli epizod nie zakończył się w inny sposób.
        if not terminated and self.steps >= self.max_steps:
            reward = cfg.r_timeout
            truncated = True
            step_info.outcome = OUTCOME_TIMEOUT

        self.done = terminated or truncated
        self.last_action = action
        self.last_reward = float(reward)
        self.episode_return += float(reward)
        self.last_outcome = step_info.outcome

        if self.render_mode in ("human", "gui"):
            self.render()

        return self.state.as_tuple(), float(reward), terminated, truncated, self._info(step_info)

    # ------------------------------------------------------------------ #
    # Pomocnicze – przydatne dla agentów tablicowych / DRL
    # ------------------------------------------------------------------ #
    def state_to_index(self, obs: tuple[int, int, int, int]) -> int:
        """Bijekcja stan -> indeks w {0, ..., n_states - 1} (np. wiersz tablicy Q)."""
        x, y, b, l = obs
        return (((y * self.width + x) * (self.b_max + 1) + b) * 2) + l

    def index_to_state(self, idx: int) -> tuple[int, int, int, int]:
        l = idx % 2
        idx //= 2
        b = idx % (self.b_max + 1)
        idx //= self.b_max + 1
        x = idx % self.width
        y = idx // self.width
        return (x, y, b, l)

    def normalized_obs(self, obs: tuple[int, int, int, int]) -> list[float]:
        """Obserwacja przeskalowana do [0, 1] – wygodna jako wejście sieci (DRL)."""
        x, y, b, l = obs
        return [
            x / max(self.width - 1, 1),
            y / max(self.height - 1, 1),
            b / self.b_max,
            float(l),
        ]

    def valid_actions(self) -> list[int]:
        """Akcje skuteczne w bieżącym stanie (np. do maskowania akcji)."""
        if self.state is None:
            return []
        s = self.state
        acts = [a for a, (dx, dy) in MOVES.items() if self.grid_map.is_passable(s.x + dx, s.y + dy)]
        if (s.x, s.y) == self.grid_map.package and s.loaded == 0:
            acts.append(PICKUP)
        if (s.x, s.y) in self.grid_map.chargers:
            acts.append(CHARGE)
        return acts

    def sample_action(self) -> int:
        """Losowa akcja z pełnego zbioru akcji (odpowiednik action_space.sample())."""
        return self._rng.randrange(N_ACTIONS)

    def _info(self, step_info: StepInfo) -> dict:
        info = {
            "steps": self.steps,
            "action_valid": step_info.action_valid,
            "energy_cost": step_info.energy_cost,
            "outcome": step_info.outcome,
        }
        info.update(step_info.extras)
        return info

    # ------------------------------------------------------------------ #
    # Wizualizacja tekstowa
    # ------------------------------------------------------------------ #
    def render(self) -> Optional[str]:
        if self.render_mode == "gui":
            if self._gui is None:
                from .gui import DroneGUI  # import leniwy – tkinter tylko gdy potrzebny
                self._gui = DroneGUI(self)
            self._gui.update(self.gui_delay)
            return None
        text = self._render_text()
        if self.render_mode == "human":
            print(text)
            return None
        return text

    def close(self) -> None:
        """Zamyka okno graficzne (jeśli było otwarte)."""
        if self._gui is not None:
            self._gui.close()
            self._gui = None

    def _render_text(self) -> str:
        gm = self.grid_map
        s = self.state
        lines = []
        for y in range(gm.height):
            row = []
            for x in range(gm.width):
                if s is not None and (x, y) == (s.x, s.y):
                    row.append("D" if s.loaded else "d")
                    continue
                ch = gm.cell(x, y)
                if ch == "P" and s is not None and s.loaded:
                    ch = "."  # paczka już zabrana
                row.append(ch)
            lines.append(" ".join(row))
        if s is not None:
            act = ACTION_NAMES[self.last_action] if self.last_action is not None else "-"
            lines.append(
                f"krok {self.steps}/{self.max_steps} | bateria {s.battery}/{self.b_max} | "
                f"ładunek {'TAK' if s.loaded else 'NIE'} | akcja {act} | r={self.last_reward:+.1f}"
            )
        return "\n".join(lines)
