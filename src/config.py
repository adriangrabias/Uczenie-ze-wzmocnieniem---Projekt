from pathlib import Path

MAPS = ["easy", "medium", "hard"]
SEEDS = [0, 1, 2, 3, 4]
RANDOM_EPISODES = 200
TRAIN_EPISODES = {"easy": 20_000, "medium": 20_000, "hard": 60_000}
EPS_DECAY = {"easy": 0.999, "medium": 0.999, "hard": 0.9999}
ALPHA = 0.1
GAMMA = 0.99
EPS_START = 1.0
EPS_END = 0.05
EVAL_EVERY = 500
MAX_STEPS = {"easy": 50, "medium": 100, "hard": 200}

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

COLORS = {
    "losowy": "#8c8c8c",
    "heurystyka (ignoruje wiatr)": "#d95f02",
    "heurystyka (zna wiatr)": "#1b9e77",
    "Q-learning": "#1f77b4",
}