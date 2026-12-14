import os
from core.models import FJSPInstance, Job, Operation
from config import BENCHMARK_DIR


def parse_fjs(filepath):
    name = os.path.splitext(os.path.basename(filepath))[0]
    with open(filepath, 'r') as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]

    first_line = lines[0].split()
    num_jobs = int(first_line[0])
    num_machines = int(first_line[1])
    avg_machines = float(first_line[2]) if len(first_line) > 2 else 0.0

    jobs = []
    idx = 1

    for job_id in range(num_jobs):
        if idx >= len(lines):
            break
        parts = lines[idx].split()
        num_ops = int(parts[0])
        job = Job(job_id=job_id)

        pos = 1
        for op_id in range(num_ops):
            if pos >= len(parts):
                idx += 1
                if idx >= len(lines):
                    break
                parts = lines[idx].split()
                pos = 0

            num_eligible = int(parts[pos])
            pos += 1
            eligible_machines = {}

            for _ in range(num_eligible):
                while pos + 1 >= len(parts):
                    idx += 1
                    if idx >= len(lines):
                        break
                    parts = lines[idx].split()
                    pos = 0
                if pos + 1 < len(parts):
                    machine = int(parts[pos]) - 1
                    time = int(parts[pos + 1])
                    eligible_machines[machine] = time
                    pos += 2

            op = Operation(job_id=job_id, op_id=op_id, eligible_machines=eligible_machines)
            job.operations.append(op)

        jobs.append(job)
        idx += 1

    instance = FJSPInstance(
        name=name,
        source=os.path.basename(filepath),
        num_jobs=num_jobs,
        num_machines=num_machines,
        avg_machines_per_op=avg_machines,
        jobs=jobs
    )
    return instance


def parse_fjs_robust(filepath):
    name = os.path.splitext(os.path.basename(filepath))[0]
    with open(filepath, 'r') as f:
        content = f.read()

    tokens = content.split()
    token_idx = 0

    def next_token():
        nonlocal token_idx
        if token_idx < len(tokens):
            val = tokens[token_idx]
            token_idx += 1
            return val
        return None

    num_jobs = int(next_token())
    num_machines = int(next_token())
    avg_machines = float(next_token()) if token_idx < len(tokens) else 0.0

    jobs = []
    for job_id in range(num_jobs):
        num_ops = int(next_token())
        job = Job(job_id=job_id)

        for op_id in range(num_ops):
            num_eligible = int(next_token())
            eligible_machines = {}
            for _ in range(num_eligible):
                machine = int(next_token()) - 1
                time = int(next_token())
                eligible_machines[machine] = time
            op = Operation(job_id=job_id, op_id=op_id, eligible_machines=eligible_machines)
            job.operations.append(op)

        jobs.append(job)

    instance = FJSPInstance(
        name=name,
        source=os.path.basename(filepath),
        num_jobs=num_jobs,
        num_machines=num_machines,
        avg_machines_per_op=avg_machines,
        jobs=jobs
    )
    return instance


def load_benchmark(name):
    filepath = os.path.join(BENCHMARK_DIR, f"{name}.fjs")
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Benchmark file not found: {filepath}")
    return parse_fjs_robust(filepath)


def list_benchmarks():
    if not os.path.exists(BENCHMARK_DIR):
        return []
    files = [f for f in os.listdir(BENCHMARK_DIR) if f.endswith('.fjs')]
    return [os.path.splitext(f)[0] for f in sorted(files)]


def create_mk01_data():
    import random
    rng = random.Random(42)
    num_jobs = 10
    num_machines = 6
    lines = [f'{num_jobs} {num_machines} 2']
    for j in range(num_jobs):
        num_ops = rng.choice([5, 6])
        ops_data = [str(num_ops)]
        for o in range(num_ops):
            num_eligible = rng.choice([2, 3])
            ops_data.append(str(num_eligible))
            machines = rng.sample(range(1, num_machines + 1), num_eligible)
            for m in machines:
                time = rng.randint(1, 10)
                ops_data.extend([str(m), str(time)])
        lines.append(' '.join(ops_data))
    content = '\n'.join(lines)
    filepath = os.path.join(BENCHMARK_DIR, "mk01.fjs")
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w') as f:
        f.write(content)
    return filepath


def create_sample_data():
    import random
    rng = random.Random(123)
    num_jobs = 3
    num_machines = 4
    lines = [f'{num_jobs} {num_machines} 2']
    for j in range(num_jobs):
        num_ops = rng.choice([2, 3])
        ops_data = [str(num_ops)]
        for o in range(num_ops):
            num_eligible = rng.choice([2, 3])
            ops_data.append(str(num_eligible))
            machines = rng.sample(range(1, num_machines + 1), num_eligible)
            for m in machines:
                time = rng.randint(1, 8)
                ops_data.extend([str(m), str(time)])
        lines.append(' '.join(ops_data))
    content = '\n'.join(lines)
    filepath = os.path.join(BENCHMARK_DIR, "sample.fjs")
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w') as f:
        f.write(content)
    return filepath
