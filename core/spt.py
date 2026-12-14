from core.models import FJSPInstance, Schedule, ScheduledOperation
import numpy as np


class SPTScheduler:
    def __init__(self, instance: FJSPInstance):
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines

    def solve(self):
        machine_avail = np.zeros(self.num_machines, dtype=np.float64)
        job_avail = np.zeros(self.num_jobs, dtype=np.float64)
        job_next_op = np.zeros(self.num_jobs, dtype=np.int32)
        scheduled_ops = []

        total_ops = self.instance.get_total_operations()

        for _ in range(total_ops):
            candidates = []
            for j in range(self.num_jobs):
                op_idx = job_next_op[j]
                if op_idx >= len(self.instance.jobs[j].operations):
                    continue
                op = self.instance.jobs[j].operations[op_idx]
                for m, proc_time in op.eligible_machines.items():
                    start_time = max(machine_avail[m], job_avail[j])
                    end_time = start_time + proc_time
                    candidates.append((j, op_idx, m, proc_time, start_time, end_time))

            if not candidates:
                break

            candidates.sort(key=lambda x: (x[3], x[5]))
            j, op_idx, m, proc_time, start_time, end_time = candidates[0]

            scheduled_ops.append(ScheduledOperation(
                job_id=j,
                op_id=op_idx,
                machine_id=m,
                start_time=int(start_time),
                end_time=int(end_time)
            ))

            machine_avail[m] = end_time
            job_avail[j] = end_time
            job_next_op[j] += 1

        schedule = Schedule(
            instance_name=self.instance.name,
            algorithm="SPT",
            scheduled_ops=scheduled_ops
        )
        schedule.calculate_makespan()
        return schedule


class MFTScheduler:
    def __init__(self, instance: FJSPInstance):
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines

    def solve(self):
        machine_avail = np.zeros(self.num_machines, dtype=np.float64)
        job_avail = np.zeros(self.num_jobs, dtype=np.float64)
        job_next_op = np.zeros(self.num_jobs, dtype=np.int32)
        scheduled_ops = []

        total_ops = self.instance.get_total_operations()

        for _ in range(total_ops):
            candidates = []
            for j in range(self.num_jobs):
                op_idx = job_next_op[j]
                if op_idx >= len(self.instance.jobs[j].operations):
                    continue
                op = self.instance.jobs[j].operations[op_idx]
                best_m = min(op.eligible_machines, key=op.eligible_machines.get)
                proc_time = op.eligible_machines[best_m]
                start_time = max(machine_avail[best_m], job_avail[j])
                end_time = start_time + proc_time
                candidates.append((j, op_idx, best_m, proc_time, start_time, end_time))

            if not candidates:
                break

            candidates.sort(key=lambda x: x[5])
            j, op_idx, m, proc_time, start_time, end_time = candidates[0]

            scheduled_ops.append(ScheduledOperation(
                job_id=j,
                op_id=op_idx,
                machine_id=m,
                start_time=int(start_time),
                end_time=int(end_time)
            ))

            machine_avail[m] = end_time
            job_avail[j] = end_time
            job_next_op[j] += 1

        schedule = Schedule(
            instance_name=self.instance.name,
            algorithm="MFT",
            scheduled_ops=scheduled_ops
        )
        schedule.calculate_makespan()
        return schedule
