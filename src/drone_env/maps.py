"""Mapy środowiska drona.

Legenda znaków:
    S – pole startowe drona (zachowuje się jak pole zwykłe)
    . – pole zwykłe
    W – strefa silnego wiatru (koszt wejścia mnożony przez mu_wiatr)
    C – stacja ładowania
    P – pole z paczką (punkt odbioru)
    G – pole docelowe (punkt dostarczenia)
    # – przeszkoda (opcjonalnie; wejście = akcja nieskuteczna)

Każda mapa ma przypisane domyślne B_max i limit kroków; można je nadpisać
w `EnvConfig`. Nowe mapy dodaje się wpisem do słownika `MAPS`
lub przekazując listę wierszy bezpośrednio do `DroneDeliveryEnv`.
"""

from __future__ import annotations

from dataclasses import dataclass

VALID_CHARS = set("S.WCPG#")


@dataclass(frozen=True)
class GridMap:
    rows: tuple[str, ...]
    start: tuple[int, int]
    package: tuple[int, int]
    goal: tuple[int, int]
    chargers: frozenset[tuple[int, int]]
    wind: frozenset[tuple[int, int]]
    obstacles: frozenset[tuple[int, int]]
    b_max: int
    max_steps: int
    name: str = ""

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_passable(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and (x, y) not in self.obstacles

    def is_wind(self, x: int, y: int) -> bool:
        return (x, y) in self.wind

    def cell(self, x: int, y: int) -> str:
        return self.rows[y][x]


def parse_map(rows: list[str], b_max: int = 20, max_steps: int = 100, name: str = "") -> GridMap:
    """Tworzy `GridMap` z listy wierszy (spacje między znakami są ignorowane)."""
    rows = [r.replace(" ", "") for r in rows if r.strip()]
    if not rows:
        raise ValueError("Pusta mapa")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError("Wszystkie wiersze mapy muszą mieć tę samą długość")

    found: dict[str, list[tuple[int, int]]] = {c: [] for c in VALID_CHARS}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch not in VALID_CHARS:
                raise ValueError(f"Nieznany znak '{ch}' w ({x}, {y})")
            found[ch].append((x, y))

    for ch in "SPG":
        if len(found[ch]) != 1:
            raise ValueError(f"Mapa musi zawierać dokładnie jedno pole '{ch}'")

    return GridMap(
        rows=tuple(rows),
        start=found["S"][0],
        package=found["P"][0],
        goal=found["G"][0],
        chargers=frozenset(found["C"]),
        wind=frozenset(found["W"]),
        obstacles=frozenset(found["#"]),
        b_max=b_max,
        max_steps=max_steps,
        name=name,
    )


# --------------------------------------------------------------------------- #
# Mapy testowe o rosnącej trudności
# --------------------------------------------------------------------------- #
MAPS: dict[str, GridMap] = {
    # 5x5 – brak stacji, bateria wystarcza na prostą trasę;
    # agent uczy się sekwencji: dolot -> podniesienie -> dostarczenie.
    "easy": parse_map(
        [
            "S . . . .",
            ". . . . .",
            ". . P . .",
            ". . . . .",
            ". . . . G",
        ],
        b_max=20,
        max_steps=50,
        name="easy",
    ),
    # 7x7 – pas wiatru między paczką a celem; bateria nie wystarcza na
    # przelot z ładunkiem bez wcześniejszego naładowania na stacji obok paczki.
    "medium": parse_map(
        [
            "S . . . . . .",
            ". . . . . . .",
            ". P C . . . .",
            "W W W W W . .",
            ". . . . . . .",
            ". . . . . . .",
            "G . . . . . .",
        ],
        b_max=14,
        max_steps=100,
        name="medium",
    ),
    # 10x10 – bez ładowania misja jest niewykonalna; stacja leży poza
    # najkrótszą trasą, a wiatr dodatkowo karze skróty.
    "hard": parse_map(
        [
            "S . . . . . . . . .",
            ". . . . . . W W . .",
            ". . . . . . W W . .",
            ". . . . . . W W P .",
            "W W W . W W W W . .",
            ". . . . . . . . . .",
            ". C . . W W W W W W",
            ". . . . . . . . . .",
            ". . . . . . . . . .",
            "G . . . . . . . . .",
        ],
        b_max=34,
        max_steps=200,
        name="hard",
    ),
}
