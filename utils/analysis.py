import numpy as np
from core.models import Schedule, FJSPInstance
from utils.visualization import (
    create_gantt_chart, create_machine_utilization_chart,
    create_comparison_chart, create_convergence_chart,
    create_job_timeline_chart
)


class ResultAnalyzer:
    def __init__(self, instance: FJSPInstance):
        self.instance = instance

    def analyze_schedule(self, schedule: Schedule):
        makespan = schedule.makespan
        num_machines = self.instance.num_machines
        utilization = schedule.get_machine_utilization(num_machines)
        avg_utilization = np.mean(list(utilization.values()))

        machine_schedules = schedule.get_machine_schedules()
        total_idle = 0
        for m in range(num_machines):
            ops = machine_schedules.get(m, [])
            ops.sort(key=lambda x: x.start_time)
            prev_end = 0
            for op in ops:
                total_idle += max(0, op.start_time - prev_end)
                prev_end = op.end_time
            total_idle += max(0, makespan - prev_end)

        job_schedules = schedule.get_job_schedules()
        job_completion = {}
        for j in range(self.instance.num_jobs):
            ops = job_schedules.get(j, [])
            if ops:
                job_completion[j] = max(op.end_time for op in ops)
            else:
                job_completion[j] = 0

        total_processing = sum(
            op.end_time - op.start_time for op in schedule.scheduled_ops
        )

        return {
            "algorithm": schedule.algorithm,
            "makespan": makespan,
            "avg_utilization": avg_utilization,
            "utilization": utilization,
            "total_idle_time": total_idle,
            "total_processing_time": total_processing,
            "job_completion": job_completion,
            "num_scheduled_ops": len(schedule.scheduled_ops),
            "total_ops": self.instance.get_total_operations()
        }

    def compare_schedules(self, schedules: list):
        results = []
        for schedule in schedules:
            analysis = self.analyze_schedule(schedule)
            results.append(analysis)

        if results:
            best_makespan = min(r["makespan"] for r in results)
            for r in results:
                r["gap"] = ((r["makespan"] - best_makespan) / best_makespan) * 100 if best_makespan > 0 else 0

        return results

    def generate_gantt(self, schedule: Schedule):
        return create_gantt_chart(schedule, self.instance.num_machines)

    def generate_utilization_chart(self, schedule: Schedule):
        return create_machine_utilization_chart(schedule, self.instance.num_machines)

    def generate_comparison_chart(self, schedules: list):
        return create_comparison_chart(schedules, self.instance.name)

    def generate_convergence_chart(self, histories: dict):
        return create_convergence_chart(histories)

    def generate_job_timeline(self, schedule: Schedule):
        return create_job_timeline_chart(schedule, self.instance.num_jobs)

    def generate_report(self, schedules: list):
        comparison = self.compare_schedules(schedules)

        report = {
            "instance": self.instance.name,
            "num_jobs": self.instance.num_jobs,
            "num_machines": self.instance.num_machines,
            "total_operations": self.instance.get_total_operations(),
            "algorithms": comparison,
            "best_algorithm": min(comparison, key=lambda x: x["makespan"])["algorithm"] if comparison else None,
            "best_makespan": min(r["makespan"] for r in comparison) if comparison else None
        }

        return report
