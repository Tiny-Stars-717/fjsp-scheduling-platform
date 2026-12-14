import sys
import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from contextlib import asynccontextmanager
import base64
import hashlib
import hmac
import json
import time
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List, Dict

from config import BASE_DIR
from db.database import (
    init_db, save_instance, get_instance, list_instances, delete_instance,
    clear_all_data, save_schedule, get_schedule, list_schedules,
    create_user, get_user_by_username, authenticate_user, get_unique_instance_name
)
from core.parser import load_benchmark, list_benchmarks, create_mk01_data, create_sample_data, parse_fjs_robust
from core.models import FJSPInstance, Schedule
from core.spt import SPTScheduler, MFTScheduler
from core.ga import GAScheduler
from core.vns import VNSScheduler
from core.ppo import PPOScheduler, PPOGreedyScheduler
from core.dynamic import DynamicEventHandler, create_urgent_job_from_template
from utils.analysis import ResultAnalyzer


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        create_mk01_data()
    except Exception:
        pass
    try:
        create_sample_data()
    except Exception:
        pass
    yield


app = FastAPI(title="FJSP智能排产系统API", version="2.0.0", lifespan=lifespan)

TOKEN_SECRET = os.environ.get("FJSP_AUTH_SECRET", "fjsp_local_dev_secret")
TOKEN_TTL_SECONDS = 86400


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: dict) -> str:
    payload = {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(TOKEN_SECRET.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> Optional[dict]:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            TOKEN_SECRET.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url_decode(sig_b64), expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def require_roles(*allowed_roles: str):
    def _dep(authorization: Optional[str] = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="未登录或缺少认证令牌")
        token = authorization[7:].strip()
        payload = verify_access_token(token)
        if not payload:
            raise HTTPException(status_code=401, detail="登录令牌无效或已过期，请重新登录")
        if payload.get("role") not in allowed_roles:
            raise HTTPException(status_code=403, detail="权限不足，当前角色无权执行此操作")
        return payload
    return _dep

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SolveRequest(BaseModel):
    instance_id: int
    algorithm: str
    params: Optional[Dict] = None


class UrgentOrderEntry(BaseModel):
    job_type: int
    event_time: int = 10


class UrgentOrderRequest(BaseModel):
    schedule_id: int
    urgent_orders: List[UrgentOrderEntry]


class FailureEntry(BaseModel):
    machine_id: int
    failure_time: int = 10
    repair_duration: int = 5


class MachineFailureRequest(BaseModel):
    schedule_id: int
    failures: List[FailureEntry]


class CombinedEventRequest(BaseModel):
    schedule_id: int
    urgent_orders: List[UrgentOrderEntry]
    failures: List[FailureEntry]


class UploadInstanceRequest(BaseModel):
    name: str
    data: Dict


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    role: Optional[str] = 'operator'


ROLE_LABELS = {
    'admin': '系统管理员',
    'planner': '调度计划员',
    'operator': '操作工',
    'guest': '游客'
}


@app.post("/api/auth/login")
def login(request: LoginRequest):
    user = authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "role_label": ROLE_LABELS.get(user["role"], user["role"]),
        "token": create_access_token(user),
    }


@app.post("/api/auth/register")
def register(request: RegisterRequest):
    if request.role not in ('admin', 'planner', 'operator'):
        raise HTTPException(status_code=400, detail="无效的角色类型")
    existing = get_user_by_username(request.username)
    if existing:
        raise HTTPException(status_code=409, detail="用户名已存在")
    user_id = create_user(request.username, request.password, request.role)
    if not user_id:
        raise HTTPException(status_code=500, detail="注册失败")
    user = get_user_by_username(request.username)
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "role_label": ROLE_LABELS.get(user["role"], user["role"]),
        "token": create_access_token(user),
    }


@app.get("/api/auth/me")
def get_current_user(username: Optional[str] = None):
    if not username:
        raise HTTPException(status_code=401, detail="未登录")
    user = get_user_by_username(username)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "role_label": ROLE_LABELS.get(user["role"], user["role"]),
        "token": create_access_token(user),
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "message": "FJSP智能排产系统API", "version": "2.0.0"}


@app.get("/api/benchmarks")
def get_benchmarks():
    benchmarks = list_benchmarks()
    return {"benchmarks": benchmarks}


@app.post("/api/benchmarks/load/{name}")
def load_benchmark_instance(name: str, _user: dict = Depends(require_roles("admin", "planner"))):
    try:
        instance = load_benchmark(name)
        unique_name = get_unique_instance_name(instance.name)
        instance.name = unique_name
        data_dict = instance.to_dict()
        instance_id = save_instance(
            name=unique_name,
            source=instance.source,
            num_jobs=instance.num_jobs,
            num_machines=instance.num_machines,
            avg_machines_per_op=instance.avg_machines_per_op,
            data_json=json.dumps(data_dict)
        )
        return {
            "instance_id": instance_id,
            "name": unique_name,
            "renamed": unique_name != name,
            "num_jobs": instance.num_jobs,
            "num_machines": instance.num_machines,
            "total_ops": instance.get_total_operations()
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/instances")
def get_instances():
    instances = list_instances()
    return {"instances": instances}


@app.get("/api/instances/{instance_id}")
def get_instance_detail(instance_id: int):
    instance_data = get_instance(instance_id)
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")
    return instance_data


@app.post("/api/instances/upload")
def upload_instance(request: UploadInstanceRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    try:
        instance = FJSPInstance.from_dict(request.data)
        unique_name = get_unique_instance_name(request.name)
        instance_id = save_instance(
            name=unique_name,
            source="upload",
            num_jobs=instance.num_jobs,
            num_machines=instance.num_machines,
            avg_machines_per_op=instance.avg_machines_per_op,
            data_json=json.dumps(request.data)
        )
        return {"instance_id": instance_id, "name": unique_name, "renamed": unique_name != request.name}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/solve")
def solve(request: SolveRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    instance_data = get_instance(request.instance_id)
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")

    instance = FJSPInstance.from_dict(json.loads(instance_data["data_json"]))

    try:
        if request.algorithm == "SPT":
            scheduler = SPTScheduler(instance)
            schedule = scheduler.solve()
            history = []
        elif request.algorithm == "MFT":
            scheduler = MFTScheduler(instance)
            schedule = scheduler.solve()
            history = []
        elif request.algorithm == "GA":
            params = request.params or {}
            scheduler = GAScheduler(
                instance,
                pop_size=params.get("pop_size", 100),
                generations=params.get("generations", 200),
                crossover_rate=params.get("crossover_rate", 0.8),
                mutation_rate=params.get("mutation_rate", 0.15)
            )
            schedule, history = scheduler.solve()
        elif request.algorithm == "VNS":
            params = request.params or {}
            scheduler = VNSScheduler(
                instance,
                max_iterations=params.get("max_iterations", 500)
            )
            schedule, history = scheduler.solve()
        elif request.algorithm == "PPO":
            params = request.params or {}
            scheduler = PPOGreedyScheduler(instance)
            schedule, history = scheduler.solve()
        elif request.algorithm == "PPO-Train":
            params = request.params or {}
            scheduler = PPOScheduler(
                instance,
                total_timesteps=params.get("total_timesteps", 20000)
            )
            schedule, history = scheduler.solve()
        else:
            raise HTTPException(status_code=400, detail=f"Unknown algorithm: {request.algorithm}")

        schedule_id = save_schedule(
            instance_id=request.instance_id,
            algorithm=request.algorithm,
            makespan=schedule.makespan,
            schedule_json=schedule.to_dict(),
            params_json=request.params
        )

        return {
            "schedule_id": schedule_id,
            "algorithm": schedule.algorithm,
            "makespan": schedule.makespan,
            "num_scheduled_ops": len(schedule.scheduled_ops),
            "history": history[:100] if history else []
        }
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"Missing dependency: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/instances/{instance_id}")
def delete_instance_api(instance_id: int, _user: dict = Depends(require_roles("admin"))):
    instance_data = get_instance(instance_id)
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")
    try:
        delete_instance(instance_id)
        return {"message": "Instance deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/schedules/{schedule_id}")
def delete_schedule_api(schedule_id: int, _user: dict = Depends(require_roles("admin", "planner"))):
    try:
        from db.database import delete_schedule
        delete_schedule(schedule_id)
        return {"message": "Schedule deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/schedules")
def clear_schedules_api(instance_id: Optional[int] = None, _user: dict = Depends(require_roles("admin", "planner"))):
    try:
        import sqlite3
        from db.database import get_connection, _reset_autoincrement
        conn = get_connection()
        c = conn.cursor()
        if instance_id:
            c.execute("DELETE FROM dynamic_events WHERE schedule_id IN (SELECT id FROM schedules WHERE instance_id = ?)", (instance_id,))
            c.execute("DELETE FROM schedules WHERE instance_id = ?", (instance_id,))
        else:
            c.execute("DELETE FROM dynamic_events")
            c.execute("DELETE FROM schedules")
        conn.commit()
        _reset_autoincrement(conn, "schedules")
        _reset_autoincrement(conn, "dynamic_events")
        conn.close()
        return {"message": "Schedules cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/clear_all")
def clear_all_data_api(_user: dict = Depends(require_roles("admin"))):
    try:
        clear_all_data()
        return {"message": "All data cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/schedules")
def get_schedules(instance_id: Optional[int] = None):
    schedules = list_schedules(instance_id)
    return {"schedules": schedules}


@app.get("/api/schedules/{schedule_id}")
def get_schedule_detail(schedule_id: int):
    schedule_data = get_schedule(schedule_id)
    if not schedule_data:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return schedule_data


@app.post("/api/dynamic/urgent")
def handle_urgent_order(request: UrgentOrderRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    schedule_data = get_schedule(request.schedule_id)
    if not schedule_data:
        raise HTTPException(status_code=404, detail="Schedule not found")

    instance_data = get_instance(schedule_data["instance_id"])
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")

    instance = FJSPInstance.from_dict(json.loads(instance_data["data_json"]))
    original_schedule = Schedule.from_dict(json.loads(schedule_data["schedule_json"]))

    urgent_jobs = []
    event_times = []
    current_num_jobs = instance.num_jobs
    for entry in request.urgent_orders:
        urgent_job = create_urgent_job_from_template(instance, entry.job_type, current_num_jobs)
        urgent_jobs.append(urgent_job)
        event_times.append(entry.event_time)
        current_num_jobs += 1

    handler = DynamicEventHandler(instance)
    new_schedule, _, _ = handler.handle_urgent_orders(original_schedule, urgent_jobs, event_times)

    new_schedule_id = save_schedule(
        instance_id=schedule_data["instance_id"],
        algorithm=f"{original_schedule.algorithm}+Urgent",
        makespan=new_schedule.makespan,
        schedule_json=new_schedule.to_dict()
    )

    return {
        "schedule_id": new_schedule_id,
        "original_makespan": original_schedule.makespan,
        "new_makespan": new_schedule.makespan,
        "makespan_increase": new_schedule.makespan - original_schedule.makespan,
        "urgent_orders": [{"job_type": e.job_type, "event_time": e.event_time} for e in request.urgent_orders]
    }


@app.post("/api/dynamic/failure")
def handle_machine_failure(request: MachineFailureRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    schedule_data = get_schedule(request.schedule_id)
    if not schedule_data:
        raise HTTPException(status_code=404, detail="Schedule not found")

    instance_data = get_instance(schedule_data["instance_id"])
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")

    instance = FJSPInstance.from_dict(json.loads(instance_data["data_json"]))
    original_schedule = Schedule.from_dict(json.loads(schedule_data["schedule_json"]))

    failures = []
    for entry in request.failures:
        failures.append({
            "machine_id": entry.machine_id,
            "failure_time": entry.failure_time,
            "repair_time": entry.failure_time + entry.repair_duration
        })

    handler = DynamicEventHandler(instance)
    new_schedule, event_infos = handler.handle_machine_failures(
        original_schedule, failures
    )

    new_schedule_id = save_schedule(
        instance_id=schedule_data["instance_id"],
        algorithm=f"{original_schedule.algorithm}+Failure",
        makespan=new_schedule.makespan,
        schedule_json=new_schedule.to_dict()
    )

    return {
        "schedule_id": new_schedule_id,
        "original_makespan": original_schedule.makespan,
        "new_makespan": new_schedule.makespan,
        "makespan_increase": new_schedule.makespan - original_schedule.makespan,
        "event_infos": event_infos
    }


@app.post("/api/dynamic/combined")
def handle_combined_event(request: CombinedEventRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    schedule_data = get_schedule(request.schedule_id)
    if not schedule_data:
        raise HTTPException(status_code=404, detail="Schedule not found")

    instance_data = get_instance(schedule_data["instance_id"])
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")

    instance = FJSPInstance.from_dict(json.loads(instance_data["data_json"]))
    original_schedule = Schedule.from_dict(json.loads(schedule_data["schedule_json"]))

    urgent_jobs = []
    urgent_event_times = []
    current_num_jobs = instance.num_jobs
    for entry in request.urgent_orders:
        urgent_job = create_urgent_job_from_template(instance, entry.job_type, current_num_jobs)
        urgent_jobs.append(urgent_job)
        urgent_event_times.append(entry.event_time)
        current_num_jobs += 1

    failures = []
    for entry in request.failures:
        failures.append({
            "machine_id": entry.machine_id,
            "failure_time": entry.failure_time,
            "repair_time": entry.failure_time + entry.repair_duration
        })

    handler = DynamicEventHandler(instance)
    combined_schedule, urgent_schedule, urgent_jobs_info, failure_infos = handler.handle_combined_events(
        original_schedule, urgent_jobs, urgent_event_times, failures
    )

    new_schedule_id = save_schedule(
        instance_id=schedule_data["instance_id"],
        algorithm=f"{original_schedule.algorithm}+Combined",
        makespan=combined_schedule.makespan,
        schedule_json=combined_schedule.to_dict()
    )

    return {
        "schedule_id": new_schedule_id,
        "original_makespan": original_schedule.makespan,
        "urgent_makespan": urgent_schedule.makespan,
        "new_makespan": combined_schedule.makespan,
        "makespan_increase": combined_schedule.makespan - original_schedule.makespan,
        "urgent_increase": urgent_schedule.makespan - original_schedule.makespan,
        "failure_increase": combined_schedule.makespan - urgent_schedule.makespan,
        "urgent_orders": [{"job_type": e.job_type, "event_time": e.event_time} for e in request.urgent_orders],
        "failure_infos": failure_infos
    }


@app.get("/api/analysis/{instance_id}")
def analyze_instance(instance_id: int):
    instance_data = get_instance(instance_id)
    if not instance_data:
        raise HTTPException(status_code=404, detail="Instance not found")

    instance = FJSPInstance.from_dict(json.loads(instance_data["data_json"]))
    schedules_data = list_schedules(instance_id)

    schedules = []
    for sd in schedules_data:
        schedules.append(Schedule.from_dict(json.loads(sd["schedule_json"])))

    analyzer = ResultAnalyzer(instance)
    report = analyzer.generate_report(schedules)

    return report


class ExportRequest(BaseModel):
    format: str # 'xlsx' or 'docx'
    custom_path: Optional[str] = None

@app.post("/api/schedules/{schedule_id}/export")
def export_schedule(schedule_id: int, request: ExportRequest, _user: dict = Depends(require_roles("admin", "planner"))):
    try:
        from utils.exporter import generate_excel_report, generate_word_report
        from fastapi.responses import FileResponse
        import urllib.parse
        import datetime
        
        # 1. Fetch schedule from DB
        schedule_data = get_schedule(schedule_id)
        if not schedule_data:
            raise HTTPException(status_code=404, detail="Schedule not found")
            
        # 2. Fetch instance from DB
        instance_data = get_instance(schedule_data["instance_id"])
        if not instance_data:
            raise HTTPException(status_code=404, detail="Instance not found")
            
        # 3. Determine folder & filename
        filename = f"方案#{schedule_id}_{schedule_data['algorithm']}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        if request.format.lower() == 'xlsx':
            filename += ".xlsx"
        else:
            filename += ".docx"
            
        base_exports_dir = os.path.realpath(os.path.join(BASE_DIR, "exports"))
        if request.custom_path and request.custom_path.strip():
            custom = request.custom_path.strip()
            if os.path.isabs(custom) or ".." in custom.replace("\\", "/").split("/"):
                raise HTTPException(status_code=400, detail="导出路径仅允许位于项目 exports 目录内的相对子目录")
            export_dir = os.path.realpath(os.path.join(base_exports_dir, custom))
            if os.path.commonpath([base_exports_dir, export_dir]) != base_exports_dir:
                raise HTTPException(status_code=400, detail="导出路径仅允许位于项目 exports 目录内")
        else:
            export_dir = base_exports_dir
            
        # Create directory if it doesn't exist
        os.makedirs(export_dir, exist_ok=True)
        
        filepath = os.path.join(export_dir, filename)
        
        # 4. Generate report
        if request.format.lower() == 'xlsx':
            generate_excel_report(schedule_data, instance_data, filepath)
        else:
            generate_word_report(schedule_data, instance_data, filepath)
            
        # Return response with file download stream & file info
        encoded_filename = urllib.parse.quote(filename)
        headers = {
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            "Access-Control-Expose-Headers": "X-Exported-Path, Content-Disposition",
            "X-Exported-Path": urllib.parse.quote(filepath.replace("\\", "/")) # send path back to frontend safely
        }
        
        return FileResponse(
            filepath,
            media_type="application/octet-stream",
            headers=headers
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
