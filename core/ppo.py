import hashlib
import json
import os
import numpy as np
from config import BASE_DIR
from core.models import FJSPInstance, Schedule
from core.fjsp_env import FJSPMaskedEnv

try:
    from stable_baselines3 import PPO
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.vec_env import DummyVecEnv
    SB3_AVAILABLE = True
except ImportError:
    SB3_AVAILABLE = False

try:
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker
    MASKABLE_PPO_AVAILABLE = True
except ImportError:
    MASKABLE_PPO_AVAILABLE = False


def _instance_cache_key(instance: FJSPInstance) -> str:
    payload = {
        "num_jobs": instance.num_jobs,
        "num_machines": instance.num_machines,
        "jobs": [
            [
                sorted((int(m), int(t)) for m, t in op.eligible_machines.items())
                for op in job.operations
            ]
            for job in instance.jobs
        ],
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.md5(raw).hexdigest()[:12]


class TrainingCallback(BaseCallback if SB3_AVAILABLE else object):
    def __init__(self, verbose=0, log_interval=100):
        if SB3_AVAILABLE:
            super().__init__(verbose)
        self.log_interval = log_interval
        self.episode_rewards = []
        self.episode_makespans = []
        self.history = []

    def _on_step(self):
        return True

    def _on_rollout_end(self):
        if hasattr(self, 'model') and self.model:
            ep_info = self.model.ep_info_buffer
            if ep_info:
                latest = ep_info[-1]
                self.history.append({
                    "episode": len(self.history),
                    "reward": latest.get("r", 0),
                    "length": latest.get("l", 0)
                })


class PPOScheduler:
    def __init__(self, instance: FJSPInstance,
                 total_timesteps=50000,
                 learning_rate=3e-4,
                 n_steps=2048,
                 batch_size=64,
                 n_epochs=10,
                 gamma=0.99,
                 seed=42):
        if not SB3_AVAILABLE:
            raise ImportError("stable-baselines3 is required for PPO. Install with: pip install stable-baselines3")

        self.instance = instance
        self.total_timesteps = total_timesteps
        self.learning_rate = learning_rate
        self.n_steps = n_steps
        self.batch_size = batch_size
        self.n_epochs = n_epochs
        self.gamma = gamma
        self.seed = seed

    def solve(self, callback=None, pretrained_path=None, use_cache=True):
        raw_env = FJSPMaskedEnv(self.instance)

        def make_env():
            env_i = FJSPMaskedEnv(self.instance)
            if MASKABLE_PPO_AVAILABLE:
                return ActionMasker(env_i, lambda e: e.get_valid_action_mask())
            return env_i

        vec_env = DummyVecEnv([make_env])
        cache_dir = os.path.join(BASE_DIR, "models_cache")
        cache_path = os.path.join(cache_dir, f"maskable_ppo_{_instance_cache_key(self.instance)}.zip")
        load_path = pretrained_path or (cache_path if use_cache and os.path.exists(cache_path) else None)

        algo_cls = MaskablePPO if MASKABLE_PPO_AVAILABLE else PPO
        model = None
        loaded_from_cache = False
        if load_path:
            try:
                model = algo_cls.load(load_path, env=vec_env)
                loaded_from_cache = True
            except Exception:
                model = None

        if model is None:
            model = algo_cls(
                "MlpPolicy",
                vec_env,
                learning_rate=self.learning_rate,
                n_steps=self.n_steps,
                batch_size=self.batch_size,
                n_epochs=self.n_epochs,
                gamma=self.gamma,
                verbose=0,
                seed=self.seed
            )

        training_callback = TrainingCallback()
        train_steps = min(self.total_timesteps, 4096) if loaded_from_cache else self.total_timesteps
        if train_steps > 0:
            model.learn(
                total_timesteps=train_steps,
                callback=training_callback,
                reset_num_timesteps=not loaded_from_cache,
                progress_bar=False
            )

        if use_cache:
            try:
                os.makedirs(cache_dir, exist_ok=True)
                model.save(cache_path)
            except Exception:
                pass

        obs = raw_env.reset()[0]
        done = False
        steps = 0
        max_steps = raw_env.total_ops * 3

        while not done and steps < max_steps:
            valid_mask = raw_env.get_valid_action_mask()
            if MASKABLE_PPO_AVAILABLE:
                action, _ = model.predict(obs, action_masks=valid_mask, deterministic=True)
            else:
                action, _ = model.predict(obs, deterministic=True)

            action = int(action)
            if not valid_mask[action]:
                valid_indices = np.where(valid_mask)[0]
                if len(valid_indices) > 0:
                    action = int(valid_indices[0])
                else:
                    break

            obs, reward, done, truncated, info = raw_env.step(action)
            steps += 1
            if truncated:
                break

        schedule = raw_env.get_schedule()

        history = []
        if training_callback.history:
            for h in training_callback.history:
                history.append(h.get("reward", 0))

        return schedule, history

    def train_and_solve(self, total_timesteps=None, save_path=None, callback=None):
        timesteps = total_timesteps or self.total_timesteps
        self.total_timesteps = timesteps

        schedule, history = self.solve(callback=callback)

        if save_path:
            env = FJSPMaskedEnv(self.instance)
            vec_env = DummyVecEnv([lambda: FJSPMaskedEnv(self.instance)])

        return schedule, history


class PPOGreedyScheduler:
    def __init__(self, instance: FJSPInstance, seed=42):
        self.instance = instance
        self.seed = seed

    def solve(self):
        env = FJSPMaskedEnv(self.instance)
        obs, info = env.reset(seed=self.seed)

        done = False
        steps = 0
        max_steps = env.total_ops * 3

        while not done and steps < max_steps:
            valid_mask = env.get_valid_action_mask()
            valid_indices = np.where(valid_mask)[0]

            if len(valid_indices) == 0:
                break

            best_action = None
            best_score = float('inf')

            for action in valid_indices:
                job_id = action // env.num_machines
                machine_id = action % env.num_machines

                next_op_idx = env.job_next_op[job_id]
                if next_op_idx >= len(env.instance.jobs[job_id].operations):
                    continue

                op = env.instance.jobs[job_id].operations[next_op_idx]
                if machine_id not in op.eligible_machines:
                    continue

                proc_time = op.eligible_machines[machine_id]
                start_time = max(env.machine_avail_time[machine_id], env.job_avail_time[job_id])
                end_time = start_time + proc_time

                if end_time < best_score:
                    best_score = end_time
                    best_action = action

            if best_action is None:
                break

            obs, reward, done, truncated, info = env.step(best_action)
            steps += 1
            if truncated:
                break

        schedule = env.get_schedule()
        return schedule, []
