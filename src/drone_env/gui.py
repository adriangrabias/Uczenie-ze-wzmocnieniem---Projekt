"""Graficzna wizualizacja środowiska drona (tkinter – biblioteka standardowa).

Dwa zastosowania:
  * gra ręczna:            python src/play.py --map hard
  * podgląd agenta:        env = DroneDeliveryEnv("hard", render_mode="gui")
                           (okno odświeża się przy każdym reset()/step())
"""

from __future__ import annotations

import time
import tkinter as tk
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .env import DroneDeliveryEnv

# Paleta
BG = "#1e2230"
PANEL = "#272c3d"
TEXT = "#e8eaf0"
MUTED = "#9aa1b5"
GRID_LINE = "#3a4055"
CELL = "#f4f1ea"
WIND = "#bcd7f0"
WIND_LINE = "#6f9fcf"
CHARGER = "#bfe8c4"
CHARGER_ICON = "#2e9b45"
GOAL = "#f6d7d2"
GOAL_ICON = "#d0473a"
PACKAGE = "#c58b4c"
PACKAGE_DARK = "#8a5a2b"
START = "#e3e0d6"
OBSTACLE = "#4a4f61"
DRONE = "#3b4cca"
DRONE_DARK = "#26318a"
ROTOR = "#7b88e8"

OUTCOME_TEXT = {
    "success": ("DOSTARCZONO!", "#3fbf5f"),
    "battery_depleted": ("AWARIA – brak baterii", "#e0493b"),
    "timeout": ("Przekroczono limit kroków", "#e0a43b"),
}


class DroneGUI:
    """Okno z siatką, dronem i panelem stanu."""

    def __init__(self, env: "DroneDeliveryEnv", cell_size: Optional[int] = None,
                 title: str = "Dron transportowy – RL") -> None:
        self.env = env
        self.closed = False
        self.root = tk.Tk()
        self.root.title(title)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.cell = cell_size or max(44, min(80, 640 // max(env.width, env.height)))
        self.pad = 16
        self.panel_h = 116
        self.footer_h = 30

        self.canvas = tk.Canvas(self.root, highlightthickness=0, bg=BG)
        self.canvas.pack(fill="both", expand=True)
        self.message: Optional[str] = None
        self._resize()

    # ------------------------------------------------------------------ #
    def _resize(self) -> None:
        w = self.env.width * self.cell + 2 * self.pad
        h = self.env.height * self.cell + 2 * self.pad + self.panel_h + self.footer_h
        self.canvas.config(width=w, height=h)
        self.root.geometry(f"{w}x{h}")
        self.root.resizable(False, False)

    def set_env(self, env: "DroneDeliveryEnv") -> None:
        """Podmiana środowiska (np. zmiana mapy w grze ręcznej)."""
        self.env = env
        self.cell = max(44, min(80, 640 // max(env.width, env.height)))
        self._resize()

    # ------------------------------------------------------------------ #
    # Menu wyboru trudności
    # ------------------------------------------------------------------ #
    MENU_W, CARD_H = 600, 118

    def draw_menu(self, items: list[tuple[str, str, str]], selected: int) -> list[tuple[int, int, int, int]]:
        """Rysuje menu. `items` = [(nazwa_mapy, tytuł, opis), ...].
        Zwraca prostokąty kart (do obsługi kliknięć)."""
        from .maps import MAPS

        c = self.canvas
        w = self.MENU_W
        top = 120
        h = top + len(items) * (self.CARD_H + 14) + 60
        self.canvas.config(width=w, height=h)
        self.root.geometry(f"{w}x{h}")
        c.delete("all")
        c.create_rectangle(0, 0, w, h, fill=BG, outline="")
        c.create_text(w / 2, 46, text="Dron transportowy", fill=TEXT, font=("Helvetica", 26, "bold"))
        c.create_text(w / 2, 82, text="Wybierz poziom trudności", fill=MUTED, font=("Helvetica", 14))

        rects = []
        accents = ["#3fbf5f", "#e0a43b", "#e0493b", "#8f7be8", "#4fb3d9"]
        for i, (name, title, desc) in enumerate(items):
            x0, y0 = 24, top + i * (self.CARD_H + 14)
            x1, y1 = w - 24, y0 + self.CARD_H
            sel = i == selected
            accent = accents[i % len(accents)]
            c.create_rectangle(x0, y0, x1, y1, fill="#323850" if sel else PANEL,
                               outline=accent if sel else GRID_LINE, width=3 if sel else 1)
            c.create_rectangle(x0, y0, x0 + 8, y1, fill=accent, outline="")

            # miniatura mapy
            gm = MAPS[name]
            mini = min(10, (self.CARD_H - 24) // max(gm.width, gm.height))
            mx0 = x1 - 16 - gm.width * mini
            my0 = y0 + (self.CARD_H - gm.height * mini) / 2
            colors = {"W": WIND_LINE, "C": CHARGER_ICON, "G": GOAL_ICON, "P": PACKAGE,
                      "S": DRONE, "#": OBSTACLE}
            for yy in range(gm.height):
                for xx in range(gm.width):
                    col = colors.get(gm.cell(xx, yy), CELL)
                    c.create_rectangle(mx0 + xx * mini, my0 + yy * mini, mx0 + (xx + 1) * mini,
                                       my0 + (yy + 1) * mini, fill=col, outline=GRID_LINE)

            c.create_text(x0 + 26, y0 + 26, anchor="w", text=f"{i + 1}. {title}", fill=TEXT,
                          font=("Helvetica", 17, "bold"))
            c.create_text(x0 + 26, y0 + 52, anchor="nw", text=desc, fill=MUTED, font=("Helvetica", 12),
                          width=mx0 - x0 - 64)
            rects.append((x0, y0, x1, y1))

        c.create_text(w / 2, h - 28, fill=MUTED, font=("Helvetica", 11),
                      text="↑↓ wybór · Enter / klik – start · 1-3 szybki wybór · Esc – wyjście")
        return rects

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                self.root.destroy()
            except tk.TclError:
                pass

    def update(self, delay: float = 0.0) -> None:
        """Przerysowanie + obsługa zdarzeń okna (do podglądu agenta)."""
        if self.closed:
            return
        self.draw()
        try:
            self.root.update()
        except tk.TclError:
            self.closed = True
            return
        if delay > 0:
            time.sleep(delay)

    # ------------------------------------------------------------------ #
    # Rysowanie
    # ------------------------------------------------------------------ #
    def _xy(self, x: int, y: int) -> tuple[int, int, int, int]:
        x0 = self.pad + x * self.cell
        y0 = self.pad + self.panel_h + y * self.cell
        return x0, y0, x0 + self.cell, y0 + self.cell

    def draw(self) -> None:
        c = self.canvas
        c.delete("all")
        gm = self.env.grid_map
        s = self.env.state
        loaded = bool(s and s.loaded)

        for y in range(gm.height):
            for x in range(gm.width):
                self._draw_cell(x, y, gm.cell(x, y), loaded)

        if s is not None:
            self._draw_drone(s.x, s.y, loaded)
        self._draw_panel()

    def _draw_cell(self, x: int, y: int, ch: str, loaded: bool) -> None:
        c = self.canvas
        x0, y0, x1, y1 = self._xy(x, y)
        k = self.cell
        fill = {"W": WIND, "C": CHARGER, "G": GOAL, "S": START, "#": OBSTACLE}.get(ch, CELL)
        c.create_rectangle(x0, y0, x1, y1, fill=fill, outline=GRID_LINE)

        if ch == "W":  # linie wiatru
            for i in range(3):
                yy = y0 + k * (0.3 + 0.2 * i)
                off = k * 0.12 * (i % 2)
                c.create_line(x0 + k * 0.18 + off, yy, x0 + k * 0.62 + off, yy,
                              x0 + k * 0.74 + off, yy - k * 0.07,
                              fill=WIND_LINE, width=2, smooth=True)
        elif ch == "C":  # błyskawica
            pts = [0.56, 0.12, 0.30, 0.54, 0.48, 0.54, 0.40, 0.88, 0.70, 0.42, 0.52, 0.42, 0.62, 0.12]
            c.create_polygon([x0 + k * p if i % 2 == 0 else y0 + k * p for i, p in enumerate(pts)],
                             fill=CHARGER_ICON, outline="")
        elif ch == "G":  # tarcza celu
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for r, col in ((0.36, GOAL_ICON), (0.25, "white"), (0.13, GOAL_ICON)):
                c.create_oval(cx - k * r, cy - k * r, cx + k * r, cy + k * r, fill=col, outline="")
        elif ch == "P" and not loaded:
            self._draw_box((x0 + x1) / 2, (y0 + y1) / 2, k * 0.42)
        elif ch == "S":
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="START", fill=MUTED,
                          font=("Helvetica", max(8, k // 7), "bold"))
        elif ch == "#":
            c.create_line(x0 + 6, y0 + 6, x1 - 6, y1 - 6, fill="#2c3040", width=3)
            c.create_line(x0 + 6, y1 - 6, x1 - 6, y0 + 6, fill="#2c3040", width=3)

    def _draw_box(self, cx: float, cy: float, size: float) -> None:
        h = size / 2
        self.canvas.create_rectangle(cx - h, cy - h, cx + h, cy + h, fill=PACKAGE, outline=PACKAGE_DARK, width=2)
        self.canvas.create_line(cx, cy - h, cx, cy + h, fill=PACKAGE_DARK, width=2)
        self.canvas.create_line(cx - h, cy, cx + h, cy, fill=PACKAGE_DARK, width=1)

    def _draw_drone(self, x: int, y: int, loaded: bool) -> None:
        c = self.canvas
        x0, y0, x1, y1 = self._xy(x, y)
        k = self.cell
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - (k * 0.08 if loaded else 0)
        arm = k * 0.28
        rr = k * 0.12
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            ax, ay = cx + dx * arm, cy + dy * arm * 0.75
            c.create_line(cx, cy, ax, ay, fill=DRONE_DARK, width=3)
            c.create_oval(ax - rr, ay - rr * 0.45, ax + rr, ay + rr * 0.45, fill=ROTOR, outline=DRONE_DARK)
        c.create_oval(cx - k * 0.14, cy - k * 0.11, cx + k * 0.14, cy + k * 0.11, fill=DRONE, outline=DRONE_DARK, width=2)
        if loaded:
            c.create_line(cx, cy + k * 0.1, cx, cy + k * 0.24, fill=DRONE_DARK, width=2)
            self._draw_box(cx, cy + k * 0.33, k * 0.22)

    def _draw_panel(self) -> None:
        c = self.canvas
        env = self.env
        s = env.state
        w = env.width * self.cell + 2 * self.pad
        c.create_rectangle(0, 0, w, self.panel_h, fill=PANEL, outline="")

        name = getattr(env.grid_map, "name", "")
        c.create_text(self.pad, 18, anchor="w", fill=TEXT, font=("Helvetica", 14, "bold"),
                      text=f"Mapa: {name}" if name else "Dron transportowy")
        if s is None:
            return

        # Pasek baterii
        bx0, by0, bw, bh = self.pad, 40, min(260, w - 2 * self.pad - 10), 20
        frac = s.battery / env.b_max
        col = "#3fbf5f" if frac > 0.5 else "#e0a43b" if frac > 0.25 else "#e0493b"
        c.create_rectangle(bx0, by0, bx0 + bw, by0 + bh, fill="#1a1d29", outline=MUTED)
        c.create_rectangle(bx0 + 2, by0 + 2, bx0 + 2 + (bw - 4) * frac, by0 + bh - 2, fill=col, outline="")
        c.create_rectangle(bx0 + bw, by0 + 6, bx0 + bw + 5, by0 + bh - 6, fill=MUTED, outline="")
        c.create_text(bx0 + bw / 2, by0 + bh / 2, fill="white", font=("Helvetica", 11, "bold"),
                      text=f"Bateria {s.battery}/{env.b_max}")

        from .env import ACTION_NAMES  # import lokalny – unika cyklu
        act = ACTION_NAMES[env.last_action] if env.last_action is not None else "–"
        line1 = f"Krok {env.steps}/{env.max_steps}    Ładunek: {'TAK' if s.loaded else 'NIE'}"
        line2 = f"Akcja: {act}    r = {env.last_reward:+.1f}    Zwrot: {env.episode_return:+.1f}"
        c.create_text(self.pad, 76, anchor="w", fill=TEXT, font=("Helvetica", 12), text=line1)
        c.create_text(self.pad, 97, anchor="w", fill=MUTED, font=("Helvetica", 12), text=line2)

        if self.message:
            fy = self.panel_h + self.pad + env.height * self.cell + self.footer_h / 2 + 4
            c.create_text(w / 2, fy, fill=MUTED, font=("Helvetica", 11), text=self.message)

        outcome = getattr(env, "last_outcome", None)
        if outcome in OUTCOME_TEXT:
            txt, colr = OUTCOME_TEXT[outcome]
            gy0 = self.panel_h + self.pad
            gy1 = gy0 + env.height * self.cell
            mid = (gy0 + gy1) / 2
            c.create_rectangle(self.pad, mid - 34, w - self.pad, mid + 34, fill=BG, outline=colr, width=3)
            c.create_text(w / 2, mid - 8, text=txt, fill=colr, font=("Helvetica", 18, "bold"))
            c.create_text(w / 2, mid + 16, text="R – nowy epizod · M – menu", fill=TEXT, font=("Helvetica", 11))
