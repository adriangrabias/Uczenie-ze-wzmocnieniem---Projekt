"""Ręczna gra w oknie graficznym – do sprawdzenia działania środowiska.

Uruchomienie (z katalogu głównego repozytorium):
    python3 src/play.py              # start od menu wyboru trudności
    python3 src/play.py --map hard   # od razu wybrana mapa

Menu:  ↑/↓ wybór, Enter lub kliknięcie – start, 1/2/3 – szybki wybór, Esc – wyjście
Gra:   strzałki / W S A D – ruch, P lub spacja – podnieś, C – ładuj,
       R – nowy epizod, M lub Esc – powrót do menu
"""

from __future__ import annotations

import argparse

from drone_env import CHARGE, DOWN, LEFT, MAPS, PICKUP, RIGHT, UP, DroneDeliveryEnv
from drone_env.gui import DroneGUI

KEYS = {
    "Up": UP, "w": UP,
    "Down": DOWN, "s": DOWN,
    "Left": LEFT, "a": LEFT,
    "Right": RIGHT, "d": RIGHT,
    "p": PICKUP, "space": PICKUP,
    "c": CHARGE,
}

# (nazwa mapy, tytuł w menu, opis)
LEVELS = [
    ("easy", "Łatwy", "Siatka 5×5, bez wiatru i stacji. Wystarczy dolecieć do paczki "
                      "i dostarczyć ją do celu – bateria wystarcza z zapasem."),
    ("medium", "Średni", "Siatka 7×7, pas wiatru i mała bateria (14). Bez naładowania "
                         "na stacji obok paczki dron nie doleci z ładunkiem do celu."),
    ("hard", "Trudny", "Siatka 10×10, dużo wiatru. Stacja leży z dala od trasy – trzeba "
                       "zrobić objazd z ładunkiem, żeby starczyło energii."),
]
HELP = "←↑→↓/WSAD ruch · P podnieś · C ładuj · R reset · M menu"


class Game:
    def __init__(self, start_map: str | None) -> None:
        self.env = DroneDeliveryEnv(start_map or LEVELS[0][0])
        self.env.reset()
        self.gui = DroneGUI(self.env)
        self.gui.message = HELP
        self.selected = 0
        self.card_rects: list[tuple[int, int, int, int]] = []
        self.root = self.gui.root
        self.root.bind("<KeyPress>", self.on_key)
        self.root.bind("<Button-1>", self.on_click)
        self.root.bind("<Motion>", self.on_motion)
        if start_map:
            self.start(start_map)
        else:
            self.show_menu()

    # ---------------------------------------------------------------- #
    def show_menu(self) -> None:
        self.mode = "menu"
        self.card_rects = self.gui.draw_menu(LEVELS, self.selected)

    def start(self, map_name: str) -> None:
        self.mode = "play"
        self.selected = [n for n, _, _ in LEVELS].index(map_name) if map_name in MAPS else 0
        self.env = DroneDeliveryEnv(map_name)
        self.env.reset()
        self.gui.set_env(self.env)
        self.gui.draw()

    def _card_at(self, x: int, y: int) -> int | None:
        for i, (x0, y0, x1, y1) in enumerate(self.card_rects):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    # ---------------------------------------------------------------- #
    def on_click(self, event) -> None:
        if self.mode == "menu":
            i = self._card_at(event.x, event.y)
            if i is not None:
                self.start(LEVELS[i][0])

    def on_motion(self, event) -> None:
        if self.mode == "menu":
            i = self._card_at(event.x, event.y)
            if i is not None and i != self.selected:
                self.selected = i
                self.show_menu()

    def on_key(self, event) -> None:
        key = event.keysym if len(event.keysym) > 1 else event.keysym.lower()
        if self.mode == "menu":
            if key == "Escape":
                self.gui.close()
            elif key in ("Up", "w"):
                self.selected = (self.selected - 1) % len(LEVELS)
                self.show_menu()
            elif key in ("Down", "s"):
                self.selected = (self.selected + 1) % len(LEVELS)
                self.show_menu()
            elif key in ("Return", "KP_Enter", "space"):
                self.start(LEVELS[self.selected][0])
            elif key.isdigit() and 1 <= int(key) <= len(LEVELS):
                self.start(LEVELS[int(key) - 1][0])
            return

        if key in ("Escape", "m"):
            self.show_menu()
            return
        if key == "r":
            self.env.reset()
        elif key in KEYS and not self.env.done:
            self.env.step(KEYS[key])
        self.gui.draw()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ręczna gra w środowisku drona")
    parser.add_argument("--map", default=None, choices=list(MAPS),
                        help="pomija menu i od razu uruchamia wybraną mapę")
    args = parser.parse_args()
    Game(args.map).root.mainloop()


if __name__ == "__main__":
    main()
