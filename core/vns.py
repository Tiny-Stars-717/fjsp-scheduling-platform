import numpy as np
from core.models import FJSPInstance, Schedule, ScheduledOperation


class VNSScheduler:
    def __init__(self, instance: FJSPInstance, max_iterations=500, seed=42):
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines
        self.max_iterations = max_iterations
        self.rng = np.random.RandomState(seed)

        self.total_ops = instance.get_total_operations()
        self.op_machine_options = []
        for job in instance.jobs:
            for op in job.operations:
                self.op_machine_options.append(sorted(op.eligible_machines.keys()))

        self.job_op_indices = []
        idx = 0
        for job in instance.jobs:
            indices = list(range(idx, idx + len(job.operations)))
            self.job_op_indices.append(indices)
            idx += len(job.operations)

    def _random_solution(self):
        os_seq = []
        for j in range(self.num_jobs):
            num_ops = len(self.instance.jobs[j].operations)
            os_seq.extend([j] * num_ops)
        self.rng.shuffle(os_seq)

        ms_seq = []
        for options in self.op_machine_options:
            ms_seq.append(self.rng.choice(options))

        return os_seq, ms_seq

    def _decode(self, os_seq, ms_seq):
        machine_avail = np.zeros(self.num_machines, dtype=np.float64)
        job_avail = np.zeros(self.num_jobs, dtype=np.float64)
        job_op_counter = np.zeros(self.num_jobs, dtype=np.int32)
        scheduled_ops = []

        for job_id in os_seq:
            op_idx = job_op_counter[job_id]
            op = self.instance.jobs[job_id].operations[op_idx]
            global_op_idx = self.job_op_indices[job_id][op_idx]
            machine_id = ms_seq[global_op_idx]

            proc_time = op.eligible_machines[machine_id]
            start_time = max(machine_avail[machine_id], job_avail[job_id])
            end_time = start_time + proc_time

            scheduled_ops.append(ScheduledOperation(
                job_id=job_id,
                op_id=op_idx,
                machine_id=machine_id,
                start_time=int(start_time),
                end_time=int(end_time)
            ))

            machine_avail[machine_id] = end_time
            job_avail[job_id] = end_time
            job_op_counter[job_id] += 1

        makespan = max(op.end_time for op in scheduled_ops) if scheduled_ops else 0
        return makespan, scheduled_ops

    def _neighborhood_swap_os(self, os_seq, k=1):
        seq = list(os_seq)
        for _ in range(k):
            idx1 = self.rng.randint(0, len(seq))
            idx2 = self.rng.randint(0, len(seq))
            seq[idx1], seq[idx2] = seq[idx2], seq[idx1]
        return seq

    def _neighborhood_insert_os(self, os_seq, k=1):
        seq = list(os_seq)
        for _ in range(k):
            idx1 = self.rng.randint(0, len(seq))
            idx2 = self.rng.randint(0, len(seq))
            val = seq.pop(idx1)
            seq.insert(idx2, val)
        return seq

    def _neighborhood_change_ms(self, ms_seq, k=1):
        seq = list(ms_seq)
        indices = self.rng.choice(len(seq), min(k, len(seq)), replace=False)
        for i in indices:
            options = self.op_machine_options[i]
            if len(options) > 1:
                current = seq[i]
                others = [m for m in options if m != current]
                seq[i] = self.rng.choice(others)
        return seq

    def _neighborhood_critical_path(self, os_seq, ms_seq):
        makespan, scheduled_ops = self._decode(os_seq, ms_seq)

        critical_ops = [op for op in scheduled_ops if op.end_time == makespan]
        if not critical_ops:
            return os_seq, ms_seq

        new_os = list(os_seq)
        new_ms = list(ms_seq)

        crit_op = critical_ops[self.rng.randint(0, len(critical_ops))]
        global_idx = self.job_op_indices[crit_op.job_id][crit_op.op_id]
        options = self.op_machine_options[global_idx]
        if len(options) > 1:
            others = [m for m in options if m != crit_op.machine_id]
            new_ms[global_idx] = self.rng.choice(others)

        return new_os, new_ms

    def solve(self, initial_schedule=None, callback=None):
        if initial_schedule and initial_schedule.scheduled_ops:
            os_seq, ms_seq = self._schedule_to_chromosome(initial_schedule)
        else:
            os_seq, ms_seq = self._random_solution()

        best_makespan, best_ops = self._decode(os_seq, ms_seq)
        best_os, best_ms = list(os_seq), list(ms_seq)

        curr_os, curr_ms = list(os_seq), list(ms_seq)
        curr_makespan = best_makespan

        neighborhoods = [
            lambda os, ms: (self._neighborhood_swap_os(os, k=1), ms),
            lambda os, ms: (self._neighborhood_insert_os(os, k=1), ms),
            lambda os, ms: (os, self._neighborhood_change_ms(ms, k=1)),
            lambda os, ms: self._neighborhood_critical_path(os, ms),
            lambda os, ms: (self._neighborhood_swap_os(os, k=2), ms),
            lambda os, ms: (os, self._neighborhood_change_ms(ms, k=2)),
        ]

        k = 0
        iteration = 0
        history = []

        while iteration < self.max_iterations:
            if k >= len(neighborhoods):
                k = 0

            nb_func = neighborhoods[k]
            new_os, new_ms = nb_func(curr_os, curr_ms)
            new_makespan, new_ops = self._decode(new_os, new_ms)

            if new_makespan < curr_makespan:
                curr_os, curr_ms = new_os, new_ms
                curr_makespan = new_makespan
                k = 0

                if new_makespan < best_makespan:
                    best_makespan = new_makespan
                    best_os, best_ms = list(new_os), list(new_ms)
                    best_ops = new_ops
            else:
                k += 1

            history.append(best_makespan)

            if callback and iteration % 50 == 0:
                callback(iteration, best_makespan)

            iteration += 1

        schedule = Schedule(
            instance_name=self.instance.name,
            algorithm="VNS",
            scheduled_ops=best_ops
        )
        schedule.makespan = best_makespan
        return schedule, history

    def _schedule_to_chromosome(self, schedule):
        os_seq = []
        ms_seq = [0] * self.total_ops

        job_ops = {}
        for op in schedule.scheduled_ops:
            if op.job_id not in job_ops:
                job_ops[op.job_id] = []
            job_ops[op.job_id].append(op)

        for j in range(self.num_jobs):
            if j in job_ops:
                for op in job_ops[j]:
                    os_seq.append(j)
                    global_idx = self.job_op_indices[op.job_id][op.op_id]
                    ms_seq[global_idx] = op.machine_id

        return os_seq, ms_seq
