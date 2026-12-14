# Projekt na przedmiot uczenie ze wzmocnieniem

Nawigacja drona transportowego w siatce 2D: dron musi odebrać paczkę i dostarczyć ją
do celu, zarządzając ograniczoną baterią (strefy wiatru, stacje ładowania, większe
zużycie energii z ładunkiem). Formalizacja MDP – patrz `raport/`.

## Struktura

```
src/drone_env/env.py    – środowisko DroneDeliveryEnv (API w stylu Gymnasium)
src/drone_env/maps.py   – mapy easy / medium / hard i parser map tekstowych
src/drone_env/gui.py    – okno graficzne (tkinter)
src/play.py             – ręczna gra w oknie graficznym
src/agent_bazowy.py     – agenci bazowi: losowy i heurystyczny (2 warianty)
src/evaluate_baselines.py – ewaluacja agentów bazowych, zapis do results/
tests/test_env.py       – testy środowiska i wykonalności map
tests/test_baselines.py – testy agentów bazowych
results/                – wyniki eksperymentów (CSV)
raport/                 – sprawozdanie (LaTeX)
transkrypcje/           – transkrypty rozmów z AI
```

## Uruchomienie

Wymagany Python 3.10+ z tkinterem (w standardowej instalacji; środowisko nie ma zależności zewnętrznych).
Na macOS/Linuksie używaj `python3`.

```bash
python3 src/play.py                     # menu wyboru trudności (easy / medium / hard)
python3 src/play.py --map hard          # od razu wybrana mapa, bez menu
python3 -m unittest discover -s tests   # testy
```


## Użycie środowiska z agentem

```python
import sys; sys.path.insert(0, "src")
from drone_env import DroneDeliveryEnv, EnvConfig

env = DroneDeliveryEnv("medium", config=EnvConfig(r_success=100, c_inv=5))
obs, info = env.reset()                    # obs = (x, y, bateria, ładunek)
s = env.state_to_index(obs)                # indeks 0..env.n_states-1 (tablica Q)
obs, reward, terminated, truncated, info = env.step(action)   # action w 0..5
```

Akcje: `0` góra, `1` dół, `2` lewo, `3` prawo, `4` podnieś, `5` ładuj.
`info["outcome"]` po zakończeniu epizodu: `success`, `battery_depleted` lub `timeout`.
Pomocnicze: `env.n_states`, `env.n_actions`, `env.normalized_obs(obs)` (wejście sieci),
`env.valid_actions()`, `env.sample_action()`, `env.render()`.

Podgląd agenta w oknie: `DroneDeliveryEnv("hard", render_mode="gui", gui_delay=0.1)` – okno
odświeża się przy każdym `reset()`/`step()`; na koniec `env.close()`. Do szybkiego uczenia
używaj `render_mode=None`.
