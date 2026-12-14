from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import numpy as np


@dataclass
class Operation:
    job_id: int
    op_id: int
    eligible_machines: Dict[int, int] = field(default_factory=dict)

    def __repr__(self):
        return f"Op(J{self.job_id},O{self.op_id},Machines={list(self.eligible_machines.keys())})"


@dataclass
class Job:
    job_id: int
    operations: List[Operation] = field(default_factory=list)

    def __repr__(self):
        return f"Job(J{self.job_id},Ops={len(self.operations)})"


@dataclass
class FJSPInstance:
    name: str
    source: str
    num_jobs: int
    num_machines: int
    avg_machines_per_op: float
    jobs: List[Job] = field(default_factory=list)

    def get_operation(self, job_id, op_id):
        return self.jobs[job_id].operations[op_id]

    def get_total_operations(self):
        return sum(len(j.operations) for j in self.jobs)

    def get_max_operations(self):
        return max(len(j.operations) for j in self.jobs)

    def to_dict(self):
        data = {
            "name": self.name,
            "source": self.source,
            "num_jobs": int(self.num_jobs),
            "num_machines": int(self.num_machines),
            "avg_machines_per_op": float(self.avg_machines_per_op),
            "jobs": []
        }
        for job in self.jobs:
            job_data = {
                "job_id": int(job.job_id),
                "operations": []
            }
            for op in job.operations:
                op_data = {
                    "job_id": int(op.job_id),
                    "op_id": int(op.op_id),
                    "eligible_machines": {str(int(k)): int(v) for k, v in op.eligible_machines.items()}
                }
                job_data["operations"].append(op_data)
            data["jobs"].append(job_data)
        return data

    @classmethod
    def from_dict(cls, data):
        instance = cls(
            name=data["name"],
            source=data.get("source", ""),
            num_jobs=data["num_jobs"],
            num_machines=data["num_machines"],
            avg_machines_per_op=data.get("avg_machines_per_op", 0.0),
            jobs=[]
        )
        for job_data in data["jobs"]:
            job = Job(job_id=job_data["job_id"])
            for op_data in job_data["operations"]:
                eligible = {int(k): v for k, v in op_data["eligible_machines"].items()}
                op = Operation(
                    job_id=op_data["job_id"],
                    op_id=op_data["op_id"],
                    eligible_machines=eligible
                )
                job.operations.append(op)
            instance.jobs.append(job)
        return instance


@dataclass
class ScheduledOperation:
    job_id: int
    op_id: int
    machine_id: int
    start_time: int
    end_time: int

    def __repr__(self):
        return f"SchedOp(J{self.job_id},O{self.op_id},M{self.machine_id},{self.start_time}-{self.end_time})"


@dataclass
class Schedule:
    instance_name: str
    algorithm: str
    scheduled_ops: List[ScheduledOperation] = field(default_factory=list)
    makespan: int = 0

    def calculate_makespan(self):
        if self.scheduled_ops:
            self.makespan = int(max(op.end_time for op in self.scheduled_ops))
        return self.makespan

    def get_machine_schedules(self):
        machine_schedules = {}
        for op in self.scheduled_ops:
            if op.machine_id not in machine_schedules:
                machine_schedules[op.machine_id] = []
            machine_schedules[op.machine_id].append(op)
        for mid in machine_schedules:
            machine_schedules[mid].sort(key=lambda x: x.start_time)
        return machine_schedules

    def get_job_schedules(self):
        job_schedules = {}
        for op in self.scheduled_ops:
            if op.job_id not in job_schedules:
                job_schedules[op.job_id] = []
            job_schedules[op.job_id].append(op)
        for jid in job_schedules:
            job_schedules[jid].sort(key=lambda x: x.op_id)
        return job_schedules

    def get_machine_utilization(self, num_machines):
        if self.makespan == 0:
            self.calculate_makespan()
        machine_schedules = self.get_machine_schedules()
        utilization = {}
        for m in range(num_machines):
            work_time = sum(op.end_time - op.start_time for op in machine_schedules.get(m, []))
            utilization[m] = work_time / self.makespan if self.makespan > 0 else 0
        return utilization

    def to_dict(self):
        return {
            "instance_name": self.instance_name,
            "algorithm": self.algorithm,
            "makespan": int(self.makespan),
            "scheduled_ops": [
                {
                    "job_id": int(op.job_id),
                    "op_id": int(op.op_id),
                    "machine_id": int(op.machine_id),
                    "start_time": int(op.start_time),
                    "end_time": int(op.end_time)
                }
                for op in self.scheduled_ops
            ]
        }

    @classmethod
    def from_dict(cls, data):
        schedule = cls(
            instance_name=data["instance_name"],
            algorithm=data["algorithm"],
            makespan=data["makespan"]
        )
        for op_data in data["scheduled_ops"]:
            schedule.scheduled_ops.append(ScheduledOperation(
                job_id=op_data["job_id"],
                op_id=op_data["op_id"],
                machine_id=op_data["machine_id"],
                start_time=op_data["start_time"],
                end_time=op_data["end_time"]
            ))
        return schedule
