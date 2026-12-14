# 柔性作业车间智能排产系统 (FJSP Intelligent Scheduling Platform)

> 基于多目标负载均衡与动态异常响应理念设计的柔性作业车间智能排产与调度决策平台。  
> *项目完成于 2026 年 5 月，近期完成工程结构整理与文档完善后开源。*

---

## 核心特性

- **五种调度算法引擎对比**：
  - 启发式规则：**SPT**（最短加工时间优先）、**MFT**（最小完工时间优先）
  - 元启发式算法：**GA**（双段编码遗传算法，支持交叉/变异/精英保留）、**VNS**（6 种邻域结构的变邻域搜索，含关键路径邻域）
  - 强化学习：**PPO**（基于 Gymnasium `FJSPMaskedEnv` 环境与 `sb3-contrib` **`MaskablePPO`** 的合法动作掩码训练，支持 `models_cache/` 模型权重缓存增量复用及贪心推理模式）
- **动态异常重排产**：
  - 支持**急单插入**、**设备故障**以及**复合扰动事件**的实时重排，自动锁定已开始工序并对未完成工序进行局部/全局重调度，输出重排前后对比指标。
- **交互式可视化看板**：
  - 原生前端单页应用 + **本地化 Apache ECharts**，提供交互式甘特图、设备负载均衡分析、多算法 Makespan / 利用率对比视图。
- **前后端一体化 & 安全权限**：
  - FastAPI 直接托管前端静态资源，内置 **HMAC-SHA256 Bearer Token** 鉴权与 `admin` / `planner` / `operator` 角色校验；导出接口严格限制于 `exports/` 目录内防止路径穿越。
- **一键报表导出**：
  - 支持将排产方案导出为格式化的 **Excel (`.xlsx`)** 与 **Word (`.docx`)** 分析报告（含甘特图嵌入与设备利用率统计）。

---

## 界面预览

### 智能算法调度与多方案对比
![智能算法调度](docs/images/scheduler.png)

### 交互式排产甘特图
![排产甘特图](docs/images/gantt.png)

### 工位负荷与负载均衡分析
![工位负荷分析](docs/images/analysis.png)

---

## 技术栈与目录结构

| 层级 | 技术选型 |
| :--- | :--- |
| 前端 | HTML5 + CSS3 + 原生 JavaScript + Apache ECharts |
| 后端 | Python + FastAPI + Uvicorn + Pydantic |
| 数据库 | SQLite（首次启动自动建表并初始化测试账号与基准实例） |
| 算法与强化学习 | NumPy + Gymnasium + Stable-Baselines3 + sb3-contrib (MaskablePPO) |
| 报表与图表导出 | Matplotlib + OpenPyXL + python-docx + Pillow |

```text
fjsp-scheduling-platform/
├── api.py                  # FastAPI 后端服务入口
├── config.py               # 路径与全局配置
├── requirements.txt        # Python 依赖清单
├── start.bat               # Windows 一键启动脚本（需先激活环境）
├── core/
│   ├── models.py           # FJSP 数据模型 (Instance, Job, Operation, Schedule)
│   ├── parser.py           # .fjs 标准基准文件解析器
│   ├── spt.py              # SPT / MFT 启发式调度器
│   ├── ga.py               # 遗传算法调度器
│   ├── vns.py              # 变邻域搜索调度器
│   ├── ppo.py              # PPO 强化学习调度器与贪心推理
│   ├── fjsp_env.py         # FJSP Gymnasium 强化学习环境
│   └── dynamic.py          # 急单/设备故障动态重排产处理器
├── db/
│   └── database.py         # SQLite 持久化与用户权限管理
├── utils/
│   ├── analysis.py         # 调度指标分析
│   ├── visualization.py    # 图表绘制工具
│   └── exporter.py         # Excel / Word 报告生成器
├── data/
│   └── benchmarks/         # 内置基准算例 (mk01.fjs, sample.fjs)
└── frontend/               # 前端静态资源与交互看板
```

---

## 快速开始

### 1. 创建并激活虚拟环境（推荐 Python 3.10）

```bash
conda create -n fjsp python=3.10 -y
conda activate fjsp
pip install -r requirements.txt
```

### 2. 启动服务

- **方式 A（Windows 一键启动，需在已激活 `fjsp` 环境的终端运行）**：
  ```bat
  start.bat
  ```
- **方式 B（单命令直接启动）**：
  ```bash
  python api.py
  ```

启动后访问浏览器：`http://localhost:8000`（后端 API 文档：`http://localhost:8000/docs`）。

### 3. 默认演示账号

首次启动会自动初始化 `fjsp.db` 与以下演示账号：

| 角色 | 用户名 | 密码 |
| :--- | :--- | :--- |
| 系统管理员 | `admin` | `admin` |
| 调度计划员 | `planner` | `planner` |
| 操作工 | `operator` | `operator` |
