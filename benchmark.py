"""Offline makespan comparison with feasibility checks. Run from repository root."""
from pathlib import Path
from statistics import mean

from core.ga import GAScheduler
from core.parser import load_benchmark
from core.spt import MFTScheduler, SPTScheduler
from core.vns import VNSScheduler


def validate(instance, schedule):
    ops = schedule.scheduled_ops
    by_id = {(o.job_id, o.op_id): o for o in ops}
    if len(ops) != len(by_id) or len(ops) != instance.get_total_operations():
        raise ValueError("Duplicate or missing operation")
    for j, job in enumerate(instance.jobs):
        end = 0
        for k, spec in enumerate(job.operations):
            op = by_id[j, k]
            duration = spec.eligible_machines.get(op.machine_id)
            if op.start_time < end or not duration or op.end_time - op.start_time != duration:
                raise ValueError(f"Invalid precedence, machine or duration at {j}/{k}")
            end = op.end_time
    for m in range(instance.num_machines):
        end = 0
        for op in sorted((o for o in ops if o.machine_id == m), key=lambda o: o.start_time):
            if op.start_time < end:
                raise ValueError(f"Machine {m} overlap")
            end = op.end_time
    return schedule.calculate_makespan()


def main():
    for name in ("sample", "mk01"):
        if not (Path(__file__).parent / "data" / "benchmarks" / (name + ".fjs")).exists():
            print(name, "skipped: file absent")
            continue
        instance = load_benchmark(name)
        for rule in (SPTScheduler, MFTScheduler):
            print(name, rule.__name__, validate(instance, rule(instance).solve()))
        for solver in (GAScheduler, VNSScheduler):
            values = [validate(instance, solver(instance, seed=s).solve()[0])
                      for s in (42, 43, 44)]
            print(name, solver.__name__, values, "mean", round(mean(values), 2))


if __name__ == "__main__":
    main()
