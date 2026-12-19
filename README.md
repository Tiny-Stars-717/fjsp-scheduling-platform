# 多算法智能调度与决策优化平台 (FJSP Intelligent Scheduling Platform)

> 面向多任务调度与资源分配，基于柔性作业车间调度问题（FJSP）实现多算法对比、动态重调度与交互式可视化。
> *项目完成于 2026 年 5 月，近期完成工程结构整理与文档完善后开源。*

---

## 核心特性

- **五种调度算法引擎对比**：
  - 启发式规则：**SPT**（最短加工时间优先）、**MFT**（最小完工时间优先）
  - 元启发式算法：**GA**（双段编码遗传算法，支持交叉/变异/精英保留）、**VNS**（6 种邻域结构的变邻域搜索，含关键路径邻域）
  - 强化学习：**PPO**（基于 Gymnasium `FJSPMaskedEnv` 环境与 `sb3-contrib` **`MaskablePPO`** 的合法动作掩码训练，支持 `models_cache/` 模型权重缓存增量复用及贪心推理模式）
- **动态重调度**：
  - 支持**急单插入**、**设备故障**以及**复合扰动事件**的实时重排，保留已完成工序并重排受影响及待执行任务，输出重排前后对比指标。静态求解支持五种算法，PPO 方案遇到动态事件时使用 SPT 规则重排。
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


## 算例验证

在仓库根目录运行 `python benchmark.py`，可检查工序完整性、先后顺序、设备选择、加工时长及设备互斥。以下为自带算例的总工期（Makespan），GA 和 VNS 依次使用随机种子 42、43、44。

| 算例 | SPT | MFT | GA | VNS |
|---|---:|---:|---|---|
| sample | 4 | 4 | 4 / 4 / 4 | 4 / 4 / 4 |
| mk01 | 86 | 67 | 54 / 51 / 55 | 73 / 54 / 67 |

在 mk01 的 50 道工序上，种子 42 下 GA 较 MFT 缩短总工期 19.4%，三次平均缩短 20.4%。PPO 需要单独设置训练预算，未纳入本次对比。

### 动作掩码验证

在 `mk01` 算例上，检查 `FJSPMaskedEnv` 的动作掩码是否与 `step()` 的实际执行结果一致。每个动作表示一个工件与一台设备的组合。

[验证脚本](validate_action_mask.py) · [历史结果（JSON）](docs/action_mask_results.json)

| 随机轨迹 | 每轮决策步 | 每步候选动作 | 检查总数 | 可执行 | 不可执行 | 掩码与执行结果不一致 |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 50 | 60 | 30,000 | 8,718 | 21,282 | 0 |

使用随机种子 0–9。每一步在独立环境副本上逐个尝试全部候选动作，以排程中是否新增一道工序判断动作是否可执行。检查结束后，原环境只随机执行一个可行动作，继续下一步。

这 3 万次检查覆盖 500 个决策步，未发现误放行或误屏蔽。该实验检验采样轨迹上的环境一致性，不衡量 PPO 策略的收益或泛化能力。

安装依赖后，在包含原有 `mk01` 算例的仓库根目录执行 `python validate_action_mask.py`。请保留 Python 断言（不要使用 `-O`）。末行依次输出可执行、不可执行和总检查次数。
