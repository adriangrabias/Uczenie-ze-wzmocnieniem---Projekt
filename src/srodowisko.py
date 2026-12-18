from __future__ import annotations

import config as cfg
from drone_env import DroneDeliveryEnv, EnvConfig


def make_env(map_name: str, env_config: EnvConfig | None = None) -> DroneDeliveryEnv:
    if env_config is None:
        env = DroneDeliveryEnv(map_name)
    else:
        env = DroneDeliveryEnv(map_name, config=env_config)
    env.max_steps = cfg.MAX_STEPS[map_name]
    return env