import gymnasium as gym
from gymnasium import spaces
import numpy as np
from core.models import FJSPInstance, Schedule, ScheduledOperation


class FJSPEnv(gym.Env):
    metadata = {"render_modes": ["human"]}

    def __init__(self, instance: FJSPInstance, max_steps=None):
        super().__init__()
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines
        self.total_ops = instance.get_total_operations()
        self.max_steps = max_steps or self.total_ops * 2

        self.job_next_op = None
        self.machine_avail_time = None
        self.job_avail_time = None
        self.scheduled_ops = None
        self.current_time = None
        self.step_count = None
        self.done = None

        self.obs_dim = self.num_jobs * 2 + self.num_machines + self.total_ops + 1
        self.observation_space = spaces.Box(
            low=0, high=1, shape=(self.obs_dim,), dtype=np.float32
        )
        self.action_space = spaces.Discrete(self.num_jobs * self.num_machines)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.job_next_op = np.zeros(self.num_jobs, dtype=np.int32)
        self.machine_avail_time = np.zeros(self.num_machines, dtype=np.float64)
        self.job_avail_time = np.zeros(self.num_jobs, dtype=np.float64)
        self.scheduled_ops = []
        self.current_time = 0.0
        self.step_count = 0
        self.done = False
        return self._get_obs(), self._get_info()

    def _get_obs(self):
        job_progress = self.job_next_op.astype(np.float64)
        max_ops = max(len(j.operations) for j in self.instance.jobs)
        if max_ops > 0:
            job_progress = job_progress / max_ops

        max_time = max(self.machine_avail_time.max(), self.job_avail_time.max(), 1.0)
        machine_state = self.machine_avail_time / max_time
        job_state = self.job_avail_time / max_time

        op_status = np.zeros(self.total_ops, dtype=np.float64)
        idx = 0
        for j in self.instance.jobs:
            for o_idx, op in enumerate(j.operations):
                if o_idx < self.job_next_op[j.job_id]:
                    op_status[idx] = 1.0
                idx += 1

        time_feature = np.array([self.current_time / max(max_time, 1.0)], dtype=np.float64)

        obs = np.concatenate([
            job_progress,
            job_state,
            machine_state,
            op_status,
            time_feature
        ]).astype(np.float32)

        return obs

    def _get_info(self):
        return {
            "makespan": self._calc_makespan(),
            "scheduled": len(self.scheduled_ops),
            "total_ops": self.total_ops,
            "step_count": self.step_count
        }

    def _calc_makespan(self):
        if not self.scheduled_ops:
            return 0
        return max(op.end_time for op in self.scheduled_ops)

    def _get_valid_actions(self):
        valid = np.zeros(self.num_jobs * self.num_machines, dtype=bool)
        for j in range(self.num_jobs):
            next_op_idx = self.job_next_op[j]
            if next_op_idx >= len(self.instance.jobs[j].operations):
                continue
            op = self.instance.jobs[j].operations[next_op_idx]
            for m in op.eligible_machines:
                action = j * self.num_machines + m
                if 0 <= action < self.num_jobs * self.num_machines:
                    valid[action] = True
        return valid

    def _decode_action(self, action):
        job_id = action // self.num_machines
        machine_id = action % self.num_machines
        return job_id, machine_id

    def step(self, action):
        if self.done:
            return self._get_obs(), 0.0, True, False, self._get_info()

        job_id, machine_id = self._decode_action(action)

        next_op_idx = self.job_next_op[job_id]
        if next_op_idx >= len(self.instance.jobs[job_id].operations):
            reward = -10.0
            self.step_count += 1
            if self.step_count >= self.max_steps:
                self.done = True
            return self._get_obs(), reward, self.done, False, self._get_info()

        op = self.instance.jobs[job_id].operations[next_op_idx]
        if machine_id not in op.eligible_machines:
            reward = -10.0
            self.step_count += 1
            if self.step_count >= self.max_steps:
                self.done = True
            return self._get_obs(), reward, self.done, False, self._get_info()

        proc_time = op.eligible_machines[machine_id]
        start_time = max(self.machine_avail_time[machine_id], self.job_avail_time[job_id])
        end_time = start_time + proc_time

        scheduled_op = ScheduledOperation(
            job_id=job_id,
            op_id=next_op_idx,
            machine_id=machine_id,
            start_time=int(start_time),
            end_time=int(end_time)
        )
        self.scheduled_ops.append(scheduled_op)

        self.machine_avail_time[machine_id] = end_time
        self.job_avail_time[job_id] = end_time
        self.job_next_op[job_id] += 1
        self.current_time = max(self.current_time, end_time)
        self.step_count += 1

        all_done = all(
            self.job_next_op[j] >= len(self.instance.jobs[j].operations)
            for j in range(self.num_jobs)
        )

        if all_done:
            self.done = True
            makespan = self._calc_makespan()
            reward = -makespan / 100.0
        else:
            reward = -proc_time / 100.0

        if self.step_count >= self.max_steps:
            self.done = True

        return self._get_obs(), reward, self.done, False, self._get_info()

    def get_schedule(self):
        schedule = Schedule(
            instance_name=self.instance.name,
            algorithm="PPO",
            scheduled_ops=list(self.scheduled_ops)
        )
        schedule.calculate_makespan()
        return schedule

    def render(self):
        if self.scheduled_ops:
            makespan = self._calc_makespan()
            print(f"Step: {self.step_count}, Makespan: {makespan}, Scheduled: {len(self.scheduled_ops)}/{self.total_ops}")
        else:
            print(f"Step: {self.step_count}, No operations scheduled yet")


class FJSPMaskedEnv(FJSPEnv):
    def __init__(self, instance: FJSPInstance, max_steps=None):
        super().__init__(instance, max_steps)
        self._valid_actions_cache = None

    def reset(self, seed=None, options=None):
        obs, info = super().reset(seed=seed, options=options)
        self._valid_actions_cache = self._get_valid_actions()
        return obs, info

    def step(self, action):
        result = super().step(action)
        self._valid_actions_cache = self._get_valid_actions()
        return result

    def get_valid_action_mask(self):
        if self._valid_actions_cache is None:
            self._valid_actions_cache = self._get_valid_actions()
        return self._valid_actions_cache

    def get_random_valid_action(self):
        valid = self.get_valid_action_mask()
        valid_indices = np.where(valid)[0]
        if len(valid_indices) == 0:
            return 0
        return self.np_random.choice(valid_indices)
