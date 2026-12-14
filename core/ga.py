import numpy as np
from copy import deepcopy
from core.models import FJSPInstance, Schedule, ScheduledOperation


class GAScheduler:
    def __init__(self, instance: FJSPInstance,
                 pop_size=100, generations=200,
                 crossover_rate=0.8, mutation_rate=0.15,
                 elite_ratio=0.1, seed=42):
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines
        self.pop_size = pop_size
        self.generations = generations
        self.crossover_rate = crossover_rate
        self.mutation_rate = mutation_rate
        self.elite_ratio = elite_ratio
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

    def _random_chromosome(self):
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

    def _fitness(self, os_seq, ms_seq):
        makespan, _ = self._decode(os_seq, ms_seq)
        return makespan

    def _crossover_os(self, parent1, parent2):
        size = len(parent1)
        point1 = self.rng.randint(0, size)
        point2 = self.rng.randint(point1, size)

        child1 = [None] * size
        child2 = [None] * size

        child1[point1:point2] = parent1[point1:point2]
        child2[point1:point2] = parent2[point1:point2]

        self._fill_remaining(child1, parent2, point1, point2)
        self._fill_remaining(child2, parent1, point1, point2)

        return child1, child2

    def _fill_remaining(self, child, parent, p1, p2):
        segment_counts = {}
        for j in child[p1:p2]:
            segment_counts[j] = segment_counts.get(j, 0) + 1

        remaining = []
        seen_counts = {}
        for j in parent:
            seen_counts[j] = seen_counts.get(j, 0) + 1
            if seen_counts[j] > segment_counts.get(j, 0):
                remaining.append(j)

        idx = 0
        for i in range(len(child)):
            if child[i] is None:
                child[i] = remaining[idx]
                idx += 1

    def _crossover_ms(self, parent1, parent2):
        size = len(parent1)
        point = self.rng.randint(0, size)
        child1 = parent1[:point] + parent2[point:]
        child2 = parent2[:point] + parent1[point:]
        return child1, child2

    def _mutate_os(self, os_seq):
        seq = list(os_seq)
        if self.rng.random() < self.mutation_rate:
            idx1 = self.rng.randint(0, len(seq))
            idx2 = self.rng.randint(0, len(seq))
            seq[idx1], seq[idx2] = seq[idx2], seq[idx1]
        return seq

    def _mutate_ms(self, ms_seq):
        seq = list(ms_seq)
        for i in range(len(seq)):
            if self.rng.random() < self.mutation_rate:
                options = self.op_machine_options[i]
                if len(options) > 1:
                    current = seq[i]
                    others = [m for m in options if m != current]
                    seq[i] = self.rng.choice(others)
        return seq

    def solve(self, callback=None):
        population = []
        for _ in range(self.pop_size):
            chrom = self._random_chromosome()
            fitness = self._fitness(chrom[0], chrom[1])
            population.append((chrom, fitness))

        population.sort(key=lambda x: x[1])

        elite_count = max(1, int(self.pop_size * self.elite_ratio))
        best_chrom = population[0][0]
        best_fitness = population[0][1]

        history = []

        for gen in range(self.generations):
            new_population = population[:elite_count]

            while len(new_population) < self.pop_size:
                idx1 = self.rng.randint(0, len(population))
                idx2 = self.rng.randint(0, len(population))

                p1_os, p1_ms = population[idx1][0]
                p2_os, p2_ms = population[idx2][0]

                if self.rng.random() < self.crossover_rate:
                    c1_os, c2_os = self._crossover_os(p1_os, p2_os)
                    c1_ms, c2_ms = self._crossover_ms(p1_ms, p2_ms)
                else:
                    c1_os, c2_os = list(p1_os), list(p2_os)
                    c1_ms, c2_ms = list(p1_ms), list(p2_ms)

                c1_os = self._mutate_os(c1_os)
                c1_ms = self._mutate_ms(c1_ms)
                c2_os = self._mutate_os(c2_os)
                c2_ms = self._mutate_ms(c2_ms)

                f1 = self._fitness(c1_os, c1_ms)
                f2 = self._fitness(c2_os, c2_ms)

                new_population.append(((c1_os, c1_ms), f1))
                if len(new_population) < self.pop_size:
                    new_population.append(((c2_os, c2_ms), f2))

            population = new_population
            population.sort(key=lambda x: x[1])

            if population[0][1] < best_fitness:
                best_fitness = population[0][1]
                best_chrom = population[0][0]

            history.append(best_fitness)

            if callback and gen % 10 == 0:
                callback(gen, best_fitness)

        makespan, scheduled_ops = self._decode(best_chrom[0], best_chrom[1])
        schedule = Schedule(
            instance_name=self.instance.name,
            algorithm="GA",
            scheduled_ops=scheduled_ops
        )
        schedule.makespan = makespan
        return schedule, history
