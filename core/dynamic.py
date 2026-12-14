import copy
import numpy as np
import random
from core.models import FJSPInstance, Job, Operation, Schedule, ScheduledOperation
from core.spt import SPTScheduler, MFTScheduler
from core.ga import GAScheduler
from core.vns import VNSScheduler


def get_earliest_start_on_machine(m, S, proc_time, failures):
    current_start = S
    while True:
        overlap = False
        for fail in failures:
            if fail["machine_id"] == m:
                f_start = fail["failure_time"]
                f_end = fail["repair_time"]
                if current_start < f_end and current_start + proc_time > f_start:
                    current_start = max(current_start, f_end)
                    overlap = True
                    break
        if not overlap:
            break
    return current_start


class DynamicEventHandler:
    def __init__(self, instance: FJSPInstance, algorithm="SPT"):
        self.instance = instance
        self._algo = algorithm
        self.algorithm = algorithm

    def extract_base_algorithm(self, algo_name: str) -> str:
        if not algo_name:
            return "SPT"
        if "GA" in algo_name:
            return "GA"
        if "VNS" in algo_name:
            return "VNS"
        if "MFT" in algo_name:
            return "MFT"
        if "PPO" in algo_name:
            return "PPO"
        return "SPT"

    def handle_urgent_order(self, original_schedule: Schedule, urgent_job: Job, event_time: int):
        new_schedule, _, _ = self.handle_urgent_orders(original_schedule, [urgent_job], [event_time])
        return new_schedule, urgent_job

    def handle_machine_failure(self, original_schedule: Schedule, failed_machine: int, failure_time: int, repair_time: int):
        failures = [{"machine_id": failed_machine, "failure_time": failure_time, "repair_time": repair_time}]
        new_schedule, event_infos = self.handle_machine_failures(original_schedule, failures)
        event_info = event_infos[0] if event_infos else {}
        return new_schedule, event_info

    def handle_urgent_orders(self, original_schedule: Schedule, urgent_jobs: list, event_times: list):
        self.algorithm = self.extract_base_algorithm(original_schedule.algorithm or self._algo)
        current_instance = self.instance
        current_schedule = original_schedule
        all_urgent_jobs = []

        for i, (urgent_job, event_time) in enumerate(zip(urgent_jobs, event_times)):
            new_instance = FJSPInstance(
                name=current_instance.name + f"_urgent{i}",
                source=current_instance.source,
                num_jobs=current_instance.num_jobs + 1,
                num_machines=current_instance.num_machines,
                avg_machines_per_op=current_instance.avg_machines_per_op,
                jobs=current_instance.jobs + [urgent_job]
            )

            completed_ops = []
            in_progress_ops = []
            pending_ops = []

            for op in current_schedule.scheduled_ops:
                if op.end_time <= event_time:
                    completed_ops.append(op)
                elif op.start_time < event_time:
                    in_progress_ops.append(op)
                else:
                    pending_ops.append(op)

            event_times_dict = {uj.job_id: et for uj, et in zip(urgent_jobs[:i+1], event_times[:i+1])}

            makespan, rescheduled_ops = self._reschedule_ops(
                instance=new_instance,
                fixed_ops=completed_ops + in_progress_ops,
                pending_ops=pending_ops,
                urgent_jobs=[urgent_job],
                failures=[],
                event_times_dict=event_times_dict
            )

            all_ops = completed_ops + in_progress_ops + rescheduled_ops

            result_schedule = Schedule(
                instance_name=new_instance.name,
                algorithm=f"{self.algorithm}+Urgent",
                scheduled_ops=all_ops
            )
            result_schedule.calculate_makespan()

            current_instance = new_instance
            current_schedule = result_schedule
            all_urgent_jobs.append(urgent_job)

        return current_schedule, all_urgent_jobs, current_instance

    def handle_machine_failures(self, original_schedule: Schedule, failures: list, instance: FJSPInstance = None):
        self.algorithm = self.extract_base_algorithm(original_schedule.algorithm or self._algo)
        current_schedule = original_schedule
        current_instance = instance or self.instance
        all_event_info = []

        for failure in failures:
            failed_machine = failure["machine_id"]
            failure_time = failure["failure_time"]
            repair_time = failure["repair_time"]

            fixed_ops = []
            affected_ops = []
            pending_ops = []

            for op in current_schedule.scheduled_ops:
                if op.end_time <= failure_time:
                    fixed_ops.append(op)
                elif op.start_time < failure_time:
                    if op.machine_id == failed_machine:
                        fixed_ops.append(ScheduledOperation(
                            job_id=op.job_id,
                            op_id=op.op_id,
                            machine_id=op.machine_id,
                            start_time=op.start_time,
                            end_time=failure_time
                        ))
                        affected_ops.append(op)
                    else:
                        fixed_ops.append(op)
                elif op.machine_id == failed_machine and op.start_time < repair_time:
                    affected_ops.append(op)
                else:
                    pending_ops.append(op)

            reschedule_list = []
            for op in affected_ops:
                op_copy = copy.deepcopy(op)
                op_copy.original_start_time = max(op.start_time, failure_time)
                reschedule_list.append(op_copy)

            for op in pending_ops:
                op_copy = copy.deepcopy(op)
                op_copy.original_start_time = op.start_time
                reschedule_list.append(op_copy)

            current_failures = failures[:failures.index(failure)+1]

            makespan, rescheduled_ops = self._reschedule_ops(
                instance=current_instance,
                fixed_ops=fixed_ops,
                pending_ops=reschedule_list,
                urgent_jobs=[],
                failures=current_failures,
                event_times_dict={}
            )

            all_ops = fixed_ops + rescheduled_ops

            result_schedule = Schedule(
                instance_name=current_instance.name,
                algorithm=f"{self.algorithm}+Failure",
                scheduled_ops=all_ops
            )
            result_schedule.calculate_makespan()

            current_schedule = result_schedule
            all_event_info.append({
                "failed_machine": failed_machine,
                "failure_time": failure_time,
                "repair_time": repair_time,
                "downtime": repair_time - failure_time
            })

        return current_schedule, all_event_info

    def handle_combined_events(self, original_schedule: Schedule, urgent_jobs: list, urgent_event_times: list, failures: list):
        urgent_schedule, urgent_jobs_info, updated_instance = self.handle_urgent_orders(
            original_schedule, urgent_jobs, urgent_event_times
        )

        combined_schedule, failure_info = self.handle_machine_failures(
            urgent_schedule, failures, instance=updated_instance
        )

        return combined_schedule, urgent_schedule, urgent_jobs_info, failure_info

    def _reschedule_ops(self, instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict):
        algo = self.algorithm
        if "GA" in algo:
            return self.solve_ga(instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict)
        elif "VNS" in algo:
            return self.solve_vns(instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict)
        elif "MFT" in algo:
            return self.solve_greedy(instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict, mode="MFT")
        else:
            return self.solve_greedy(instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict, mode="SPT")

    def solve_greedy(self, instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict, mode="SPT"):
        machine_avail = {}
        job_avail = {}
        for op in fixed_ops:
            m = op.machine_id
            if m not in machine_avail or op.end_time > machine_avail[m]:
                machine_avail[m] = op.end_time
            j = op.job_id
            if j not in job_avail or op.end_time > job_avail[j]:
                job_avail[j] = op.end_time

        jobs_ops_to_schedule = {}
        for op in pending_ops:
            j = op.job_id
            if j not in jobs_ops_to_schedule:
                jobs_ops_to_schedule[j] = []
            op_def = copy.deepcopy(instance.jobs[op.job_id].operations[op.op_id])
            op_def.original_start_time = op.original_start_time if hasattr(op, 'original_start_time') else op.start_time
            jobs_ops_to_schedule[j].append(op_def)

        for j, ops in jobs_ops_to_schedule.items():
            ops.sort(key=lambda x: x.op_id)

        for job in urgent_jobs:
            j = job.job_id
            jobs_ops_to_schedule[j] = copy.deepcopy(job.operations)

        job_next_op_idx = {j: 0 for j in jobs_ops_to_schedule}
        scheduled_ops = []

        total_ops = sum(len(ops) for ops in jobs_ops_to_schedule.values())

        for _ in range(total_ops):
            candidates = []
            for j, ops in jobs_ops_to_schedule.items():
                op_idx = job_next_op_idx[j]
                if op_idx >= len(ops):
                    continue
                op_def = ops[op_idx]

                for m, proc_time in op_def.eligible_machines.items():
                    S_min = job_avail.get(j, 0.0)
                    S_min = max(S_min, machine_avail.get(m, 0.0))

                    if hasattr(op_def, 'original_start_time'):
                        S_min = max(S_min, op_def.original_start_time)
                    if j in event_times_dict and op_def.op_id == 0:
                        S_min = max(S_min, event_times_dict[j])

                    start_time = get_earliest_start_on_machine(m, S_min, proc_time, failures)
                    end_time = start_time + proc_time
                    candidates.append((j, op_def, m, proc_time, start_time, end_time))

            if not candidates:
                break

            if mode == "SPT":
                candidates.sort(key=lambda x: (x[3], x[5]))
            elif mode == "MFT":
                candidates.sort(key=lambda x: x[5])
            else:
                candidates.sort(key=lambda x: (x[3], x[5]))

            j, op_def, m, proc_time, start_time, end_time = candidates[0]

            scheduled_op = ScheduledOperation(
                job_id=j,
                op_id=op_def.op_id,
                machine_id=m,
                start_time=int(start_time),
                end_time=int(end_time)
            )
            scheduled_ops.append(scheduled_op)

            machine_avail[m] = end_time
            job_avail[j] = end_time
            job_next_op_idx[j] += 1

        all_ops = fixed_ops + scheduled_ops
        makespan = max(op.end_time for op in all_ops) if all_ops else 0
        return makespan, scheduled_ops

    def solve_ga(self, instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict, pop_size=50, generations=100):
        jobs_ops_to_schedule = {}
        for op in pending_ops:
            j = op.job_id
            if j not in jobs_ops_to_schedule:
                jobs_ops_to_schedule[j] = []
            op_def = copy.deepcopy(instance.jobs[op.job_id].operations[op.op_id])
            op_def.original_start_time = op.original_start_time if hasattr(op, 'original_start_time') else op.start_time
            jobs_ops_to_schedule[j].append(op_def)

        for j, ops in jobs_ops_to_schedule.items():
            ops.sort(key=lambda x: x.op_id)

        for job in urgent_jobs:
            j = job.job_id
            jobs_ops_to_schedule[j] = copy.deepcopy(job.operations)

        sorted_ops_to_schedule = []
        job_op_indices = {}
        for j in sorted(jobs_ops_to_schedule.keys()):
            for op_def in jobs_ops_to_schedule[j]:
                job_op_indices[(j, op_def.op_id)] = len(sorted_ops_to_schedule)
                sorted_ops_to_schedule.append(op_def)

        num_ops = len(sorted_ops_to_schedule)
        if num_ops == 0:
            all_ops = fixed_ops
            makespan = max(op.end_time for op in all_ops) if all_ops else 0
            return makespan, []

        op_machine_options = [sorted(op.eligible_machines.keys()) for op in sorted_ops_to_schedule]

        os_template = []
        for j, ops in jobs_ops_to_schedule.items():
            os_template.extend([j] * len(ops))

        rng = random.Random(42)

        def random_chromosome():
            os_seq = list(os_template)
            rng.shuffle(os_seq)
            ms_seq = [rng.choice(options) for options in op_machine_options]
            return os_seq, ms_seq

        def decode_chrom(os_seq, ms_seq):
            machine_avail = {}
            job_avail = {}
            for op in fixed_ops:
                m = op.machine_id
                if m not in machine_avail or op.end_time > machine_avail[m]:
                    machine_avail[m] = op.end_time
                j = op.job_id
                if j not in job_avail or op.end_time > job_avail[j]:
                    job_avail[j] = op.end_time

            job_next_op_idx = {j: 0 for j in jobs_ops_to_schedule}
            scheduled_ops = []

            for job_id in os_seq:
                op_idx = job_next_op_idx[job_id]
                op_def = jobs_ops_to_schedule[job_id][op_idx]

                global_idx = job_op_indices[(job_id, op_def.op_id)]
                machine_id = ms_seq[global_idx]
                proc_time = op_def.eligible_machines[machine_id]

                S_min = job_avail.get(job_id, 0.0)
                S_min = max(S_min, machine_avail.get(machine_id, 0.0))

                if hasattr(op_def, 'original_start_time'):
                    S_min = max(S_min, op_def.original_start_time)
                if job_id in event_times_dict and op_def.op_id == 0:
                    S_min = max(S_min, event_times_dict[job_id])

                start_time = get_earliest_start_on_machine(machine_id, S_min, proc_time, failures)
                end_time = start_time + proc_time

                scheduled_op = ScheduledOperation(
                    job_id=job_id,
                    op_id=op_def.op_id,
                    machine_id=machine_id,
                    start_time=int(start_time),
                    end_time=int(end_time)
                )
                scheduled_ops.append(scheduled_op)

                machine_avail[machine_id] = end_time
                job_avail[job_id] = end_time
                job_next_op_idx[job_id] += 1

            all_ops = fixed_ops + scheduled_ops
            makespan = max(op.end_time for op in all_ops) if all_ops else 0
            return makespan, scheduled_ops

        population = []
        for _ in range(pop_size):
            chrom = random_chromosome()
            fit, _ = decode_chrom(chrom[0], chrom[1])
            population.append((chrom, fit))

        population.sort(key=lambda x: x[1])
        best_chrom = population[0][0]
        best_fit = population[0][1]

        def crossover_os(p1, p2):
            size = len(p1)
            pt1 = rng.randint(0, size - 1) if size > 1 else 0
            pt2 = rng.randint(pt1, size - 1) if size > 1 else 0
            child1 = [None] * size
            child2 = [None] * size
            child1[pt1:pt2] = p1[pt1:pt2]
            child2[pt1:pt2] = p2[pt1:pt2]

            def fill(child, parent, p1_idx, p2_idx):
                counts = {}
                for val in child[p1_idx:p2_idx]:
                    counts[val] = counts.get(val, 0) + 1
                remaining = []
                seen = {}
                for val in parent:
                    seen[val] = seen.get(val, 0) + 1
                    if seen[val] > counts.get(val, 0):
                        remaining.append(val)
                idx = 0
                for i in range(len(child)):
                    if child[i] is None:
                        child[i] = remaining[idx]
                        idx += 1
            fill(child1, p2, pt1, pt2)
            fill(child2, p1, pt1, pt2)
            return child1, child2

        def crossover_ms(p1, p2):
            pt = rng.randint(0, len(p1) - 1) if len(p1) > 1 else 0
            return p1[:pt] + p2[pt:], p2[:pt] + p1[pt:]

        def mutate_os(os_seq):
            seq = list(os_seq)
            if rng.random() < 0.15:
                i1 = rng.randint(0, len(seq) - 1)
                i2 = rng.randint(0, len(seq) - 1)
                seq[i1], seq[i2] = seq[i2], seq[i1]
            return seq

        def mutate_ms(ms_seq):
            seq = list(ms_seq)
            for i in range(len(seq)):
                if rng.random() < 0.15:
                    opts = op_machine_options[i]
                    if len(opts) > 1:
                        seq[i] = rng.choice([m for m in opts if m != seq[i]])
            return seq

        for gen in range(generations):
            new_pop = population[:max(1, int(pop_size * 0.1))]
            while len(new_pop) < pop_size:
                p1_idx = rng.randint(0, len(population) - 1)
                p2_idx = rng.randint(0, len(population) - 1)
                p1_os, p1_ms = population[p1_idx][0]
                p2_os, p2_ms = population[p2_idx][0]

                if rng.random() < 0.8:
                    c1_os, c2_os = crossover_os(p1_os, p2_os)
                    c1_ms, c2_ms = crossover_ms(p1_ms, p2_ms)
                else:
                    c1_os, c2_os = list(p1_os), list(p2_os)
                    c1_ms, c2_ms = list(p1_ms), list(p2_ms)

                c1_os = mutate_os(c1_os)
                c1_ms = mutate_ms(c1_ms)
                c2_os = mutate_os(c2_os)
                c2_ms = mutate_ms(c2_ms)

                f1, _ = decode_chrom(c1_os, c1_ms)
                f2, _ = decode_chrom(c2_os, c2_ms)

                new_pop.append(((c1_os, c1_ms), f1))
                if len(new_pop) < pop_size:
                    new_pop.append(((c2_os, c2_ms), f2))

            population = new_pop
            population.sort(key=lambda x: x[1])
            if population[0][1] < best_fit:
                best_fit = population[0][1]
                best_chrom = population[0][0]

        final_makespan, final_ops = decode_chrom(best_chrom[0], best_chrom[1])
        return final_makespan, final_ops

    def solve_vns(self, instance, fixed_ops, pending_ops, urgent_jobs, failures, event_times_dict, max_iterations=200):
        jobs_ops_to_schedule = {}
        for op in pending_ops:
            j = op.job_id
            if j not in jobs_ops_to_schedule:
                jobs_ops_to_schedule[j] = []
            op_def = copy.deepcopy(instance.jobs[op.job_id].operations[op.op_id])
            op_def.original_start_time = op.original_start_time if hasattr(op, 'original_start_time') else op.start_time
            jobs_ops_to_schedule[j].append(op_def)

        for j, ops in jobs_ops_to_schedule.items():
            ops.sort(key=lambda x: x.op_id)

        for job in urgent_jobs:
            j = job.job_id
            jobs_ops_to_schedule[j] = copy.deepcopy(job.operations)

        sorted_ops_to_schedule = []
        job_op_indices = {}
        for j in sorted(jobs_ops_to_schedule.keys()):
            for op_def in jobs_ops_to_schedule[j]:
                job_op_indices[(j, op_def.op_id)] = len(sorted_ops_to_schedule)
                sorted_ops_to_schedule.append(op_def)

        num_ops = len(sorted_ops_to_schedule)
        if num_ops == 0:
            all_ops = fixed_ops
            makespan = max(op.end_time for op in all_ops) if all_ops else 0
            return makespan, []

        op_machine_options = [sorted(op.eligible_machines.keys()) for op in sorted_ops_to_schedule]

        os_template = []
        for j, ops in jobs_ops_to_schedule.items():
            os_template.extend([j] * len(ops))

        rng = random.Random(42)

        def decode_chrom(os_seq, ms_seq):
            machine_avail = {}
            job_avail = {}
            for op in fixed_ops:
                m = op.machine_id
                if m not in machine_avail or op.end_time > machine_avail[m]:
                    machine_avail[m] = op.end_time
                j = op.job_id
                if j not in job_avail or op.end_time > job_avail[j]:
                    job_avail[j] = op.end_time

            job_next_op_idx = {j: 0 for j in jobs_ops_to_schedule}
            scheduled_ops = []

            for job_id in os_seq:
                op_idx = job_next_op_idx[job_id]
                op_def = jobs_ops_to_schedule[job_id][op_idx]

                global_idx = job_op_indices[(job_id, op_def.op_id)]
                machine_id = ms_seq[global_idx]
                proc_time = op_def.eligible_machines[machine_id]

                S_min = job_avail.get(job_id, 0.0)
                S_min = max(S_min, machine_avail.get(machine_id, 0.0))

                if hasattr(op_def, 'original_start_time'):
                    S_min = max(S_min, op_def.original_start_time)
                if job_id in event_times_dict and op_def.op_id == 0:
                    S_min = max(S_min, event_times_dict[job_id])

                start_time = get_earliest_start_on_machine(machine_id, S_min, proc_time, failures)
                end_time = start_time + proc_time

                scheduled_op = ScheduledOperation(
                    job_id=job_id,
                    op_id=op_def.op_id,
                    machine_id=machine_id,
                    start_time=int(start_time),
                    end_time=int(end_time)
                )
                scheduled_ops.append(scheduled_op)

                machine_avail[machine_id] = end_time
                job_avail[job_id] = end_time
                job_next_op_idx[job_id] += 1

            all_ops = fixed_ops + scheduled_ops
            makespan = max(op.end_time for op in all_ops) if all_ops else 0
            return makespan, scheduled_ops

        curr_os = list(os_template)
        rng.shuffle(curr_os)
        curr_ms = [rng.choice(opts) for opts in op_machine_options]
        curr_fit, curr_ops = decode_chrom(curr_os, curr_ms)

        best_os, best_ms = list(curr_os), list(curr_ms)
        best_fit = curr_fit
        best_ops = curr_ops

        def swap_os(os_seq, k=1):
            seq = list(os_seq)
            for _ in range(k):
                i1 = rng.randint(0, len(seq) - 1)
                i2 = rng.randint(0, len(seq) - 1)
                seq[i1], seq[i2] = seq[i2], seq[i1]
            return seq

        def insert_os(os_seq, k=1):
            seq = list(os_seq)
            for _ in range(k):
                i1 = rng.randint(0, len(seq) - 1)
                i2 = rng.randint(0, len(seq) - 1)
                val = seq.pop(i1)
                seq.insert(i2, val)
            return seq

        def change_ms(ms_seq, k=1):
            seq = list(ms_seq)
            for _ in range(k):
                idx = rng.randint(0, len(seq) - 1)
                opts = op_machine_options[idx]
                if len(opts) > 1:
                    seq[idx] = rng.choice([m for m in opts if m != seq[idx]])
            return seq

        neighborhoods = [
            lambda os, ms: (swap_os(os, 1), ms),
            lambda os, ms: (insert_os(os, 1), ms),
            lambda os, ms: (os, change_ms(ms, 1)),
            lambda os, ms: (swap_os(os, 2), ms),
            lambda os, ms: (os, change_ms(ms, 2)),
        ]

        k = 0
        iteration = 0
        while iteration < max_iterations:
            if k >= len(neighborhoods):
                k = 0
            nb_func = neighborhoods[k]
            new_os, new_ms = nb_func(curr_os, curr_ms)
            new_fit, new_ops = decode_chrom(new_os, new_ms)

            if new_fit < curr_fit:
                curr_os, curr_ms = new_os, new_ms
                curr_fit = new_fit
                curr_ops = new_ops
                k = 0
                if new_fit < best_fit:
                    best_fit = new_fit
                    best_os, best_ms = list(new_os), list(new_ms)
                    best_ops = new_ops
            else:
                k += 1
            iteration += 1

        return best_fit, best_ops

    def _get_scheduler(self, instance):
        if self.algorithm == "GA":
            return GAScheduler(instance, pop_size=50, generations=100)
        elif self.algorithm == "VNS":
            return VNSScheduler(instance, max_iterations=200)
        else:
            return SPTScheduler(instance)


def create_urgent_job(num_ops: int, num_machines: int, rng=None):
    from core.models import Job, Operation
    if rng is None:
        rng = random.Random(42)
    elif hasattr(rng, 'randint'):
        pass
    else:
        rng = random.Random(42)

    urgent_job = Job(job_id=-1)
    for op_id in range(num_ops):
        num_eligible = rng.randint(1, max(1, num_machines))
        eligible_m = rng.sample(range(num_machines), num_eligible)
        eligible_machines = {}
        for m in eligible_m:
            eligible_machines[m] = rng.randint(2, 15)

        op = Operation(
            job_id=-1,
            op_id=op_id,
            eligible_machines=eligible_machines
        )
        urgent_job.operations.append(op)
    return urgent_job


def create_urgent_job_from_template(instance: FJSPInstance, job_type: int, new_job_id: int):
    template_job = instance.jobs[job_type]
    urgent_job = Job(job_id=new_job_id)
    for op in template_job.operations:
        new_op = Operation(
            job_id=new_job_id,
            op_id=op.op_id,
            eligible_machines=copy.deepcopy(op.eligible_machines)
        )
        urgent_job.operations.append(new_op)
    return urgent_job
