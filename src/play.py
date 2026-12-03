"""Ręczna gra w oknie graficznym – do sprawdzenia działania środowiska.

Uruchomienie (z katalogu głównego repozytorium):
    python3 src/play.py --map hard

Sterowanie:
    strzałki / W S A D – ruch
    P lub spacja       – podnieś ładunek
    C                  – ładuj baterię
    R                  – nowy epizod
    1 / 2 / 3          – mapa easy / medium / hard
    Esc                – wyjście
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
MAP_KEYS = {str(i + 1): name for i, name in enumerate(MAPS)}
HELP = "←↑→↓/WSAD ruch · P podnieś · C ładuj · R reset · 1-3 mapa"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ręczna gra w środowisku drona")
    parser.add_argument("--map", default="easy", choices=list(MAPS))
    args = parser.parse_args()

    env = DroneDeliveryEnv(args.map)
    env.reset()
    gui = DroneGUI(env)
    gui.message = HELP

    def on_key(event) -> None:
        nonlocal env
        key = event.keysym if len(event.keysym) > 1 else event.keysym.lower()
        if key == "Escape":
            gui.close()
            return
        if key == "r":
            env.reset()
        elif key in MAP_KEYS:
            env = DroneDeliveryEnv(MAP_KEYS[key])
            env.reset()
            gui.set_env(env)
        elif key in KEYS and not env.done:
            env.step(KEYS[key])
        gui.draw()

    gui.root.bind("<KeyPress>", on_key)
    gui.draw()
    gui.root.mainloop()


if __name__ == "__main__":
    main()
