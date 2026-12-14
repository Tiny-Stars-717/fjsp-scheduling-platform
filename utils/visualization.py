import plotly.graph_objects as go
from plotly.subplots import make_subplots
from core.models import Schedule
import numpy as np


JOB_COLORS = [
    '#1a1a2e', '#16213e', '#0f3460', '#533483', '#e94560',
    '#2d3436', '#636e72', '#b2bec3', '#0984e3', '#00b894',
    '#fdcb6e', '#e17055', '#74b9ff', '#a29bfe', '#fab1a0',
    '#81ecec', '#55efc4', '#ffeaa7', '#dfe6e9', '#fd79a8'
]


def create_gantt_chart(schedule: Schedule, num_machines: int, title=None):
    fig = go.Figure()

    machine_schedules = schedule.get_machine_schedules()

    for machine_id in range(num_machines):
        ops = machine_schedules.get(machine_id, [])
        for op in ops:
            color = JOB_COLORS[op.job_id % len(JOB_COLORS)]
            duration = op.end_time - op.start_time

            fig.add_trace(go.Bar(
                x=[duration],
                y=[f"机器{machine_id}"],
                base=[op.start_time],
                orientation='h',
                marker_color=color,
                marker_line=dict(width=1, color='white'),
                text=f"工件{op.job_id}-工序{op.op_id}",
                textposition='inside',
                hovertemplate=(
                    f"机器: 机器{machine_id}<br>"
                    f"工件: 工件{op.job_id}, 工序: 工序{op.op_id}<br>"
                    f"开始: {op.start_time}<br>"
                    f"结束: {op.end_time}<br>"
                    f"时长: {duration}<extra></extra>"
                ),
                showlegend=False,
                name=f"工件{op.job_id}"
            ))

    seen_jobs = set()
    for op in schedule.scheduled_ops:
        if op.job_id not in seen_jobs:
            seen_jobs.add(op.job_id)
            fig.add_trace(go.Scatter(
                x=[None], y=[None],
                mode='markers',
                marker=dict(size=12, color=JOB_COLORS[op.job_id % len(JOB_COLORS)]),
                name=f"工件 {op.job_id}",
                showlegend=True
            ))

    chart_title = title or f"甘特图 - {schedule.instance_name} ({schedule.algorithm}) 最大完工时间={schedule.makespan}"
    fig.update_layout(
        title=dict(
            text=chart_title,
            font=dict(size=16, color='#1a1a2e', family='Arial, sans-serif')
        ),
        xaxis_title="时间",
        yaxis_title="机器",
        barmode='overlay',
        height=max(400, num_machines * 50 + 100),
        legend_title="工件",
        template="plotly_white",
        font=dict(family='Arial, sans-serif', color='#475569'),
        plot_bgcolor='white',
        paper_bgcolor='white',
        margin=dict(l=80, r=40, t=80, b=60),
        modebar=dict(remove=["lasso", "select", "autoScale", "resetScale", "zoomIn", "zoomOut", "pan", "toImage"]),
        dragmode=False
    )

    fig.update_xaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )

    return fig


def create_machine_utilization_chart(schedule: Schedule, num_machines: int):
    utilization = schedule.get_machine_utilization(num_machines)

    machines = [f"机器{m}" for m in range(num_machines)]
    util_values = [utilization[m] * 100 for m in range(num_machines)]

    colors = ['#1a1a2e' if v >= 80 else '#16213e' if v >= 60 else '#0f3460' if v >= 40 else '#636e72' for v in util_values]

    fig = go.Figure(go.Bar(
        x=machines,
        y=util_values,
        marker_color=colors,
        text=[f"{v:.1f}%" for v in util_values],
        textposition='auto',
        textfont=dict(color='white', size=12)
    ))

    fig.update_layout(
        title=dict(
            text="机器利用率",
            font=dict(size=16, color='#1a1a2e', family='Arial, sans-serif')
        ),
        xaxis_title="机器",
        yaxis_title="利用率 (%)",
        yaxis_range=[0, 110],
        template="plotly_white",
        font=dict(family='Arial, sans-serif', color='#475569'),
        plot_bgcolor='white',
        paper_bgcolor='white',
        margin=dict(l=60, r=40, t=80, b=60),
        modebar=dict(remove=["lasso", "select", "autoScale", "resetScale", "zoomIn", "zoomOut", "pan", "toImage"]),
        dragmode=False
    )

    fig.update_xaxes(
        showgrid=False,
        linecolor='#e2e8f0',
        linewidth=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )

    return fig


def create_comparison_chart(schedules: list, instance_name: str):
    names = [s.algorithm for s in schedules]
    makespans = [s.makespan for s in schedules]

    colors = ['#1a1a2e', '#16213e', '#0f3460', '#533483', '#e94560']

    fig = go.Figure(go.Bar(
        x=names,
        y=makespans,
        marker_color=colors[:len(names)],
        text=makespans,
        textposition='auto',
        textfont=dict(color='white', size=12)
    ))

    fig.update_layout(
        title=dict(
            text=f"算法对比 - {instance_name}",
            font=dict(size=16, color='#1a1a2e', family='Arial, sans-serif')
        ),
        xaxis_title="算法",
        yaxis_title="最大完工时间",
        template="plotly_white",
        font=dict(family='Arial, sans-serif', color='#475569'),
        plot_bgcolor='white',
        paper_bgcolor='white',
        margin=dict(l=60, r=40, t=80, b=60),
        modebar=dict(remove=["lasso", "select", "autoScale", "resetScale", "zoomIn", "zoomOut", "pan", "toImage"]),
        dragmode=False
    )

    fig.update_xaxes(
        showgrid=False,
        linecolor='#e2e8f0',
        linewidth=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )

    return fig


def create_convergence_chart(histories: dict, title="算法收敛曲线"):
    fig = go.Figure()

    colors = ['#1a1a2e', '#16213e', '#0f3460', '#533483', '#e94560']

    for idx, (algo_name, history) in enumerate(histories.items()):
        color = colors[idx % len(colors)]
        fig.add_trace(go.Scatter(
            y=history,
            mode='lines',
            name=algo_name,
            line=dict(color=color, width=2)
        ))

    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=16, color='#1a1a2e', family='Arial, sans-serif')
        ),
        xaxis_title="迭代/回合",
        yaxis_title="最大完工时间",
        template="plotly_white",
        font=dict(family='Arial, sans-serif', color='#475569'),
        plot_bgcolor='white',
        paper_bgcolor='white',
        margin=dict(l=60, r=40, t=80, b=60),
        legend=dict(
            bgcolor='rgba(255,255,255,0.9)',
            bordercolor='#e2e8f0',
            borderwidth=1
        ),
        modebar=dict(remove=["lasso", "select", "autoScale", "resetScale", "zoomIn", "zoomOut", "pan", "toImage"]),
        dragmode=False
    )

    fig.update_xaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )

    return fig


def create_job_timeline_chart(schedule: Schedule, num_jobs: int):
    fig = go.Figure()

    job_schedules = schedule.get_job_schedules()

    for job_id in range(num_jobs):
        ops = job_schedules.get(job_id, [])
        for op in ops:
            color = JOB_COLORS[op.machine_id % len(JOB_COLORS)]
            duration = op.end_time - op.start_time

            fig.add_trace(go.Bar(
                x=[duration],
                y=[f"工件{job_id}"],
                base=[op.start_time],
                orientation='h',
                marker_color=color,
                marker_line=dict(width=1, color='white'),
                text=f"机器{op.machine_id}",
                textposition='inside',
                hovertemplate=(
                    f"工件: 工件{op.job_id}, 工序: 工序{op.op_id}<br>"
                    f"机器: 机器{op.machine_id}<br>"
                    f"开始: {op.start_time}, 结束: {op.end_time}<extra></extra>"
                ),
                showlegend=False
            ))

    fig.update_layout(
        title=dict(
            text=f"工件时间线 - {schedule.instance_name}",
            font=dict(size=16, color='#1a1a2e', family='Arial, sans-serif')
        ),
        xaxis_title="时间",
        yaxis_title="工件",
        barmode='overlay',
        height=max(400, num_jobs * 50 + 100),
        template="plotly_white",
        font=dict(family='Arial, sans-serif', color='#475569'),
        plot_bgcolor='white',
        paper_bgcolor='white',
        margin=dict(l=80, r=40, t=80, b=60),
        modebar=dict(remove=["lasso", "select", "autoScale", "resetScale", "zoomIn", "zoomOut", "pan", "toImage"]),
        dragmode=False
    )

    fig.update_xaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )
    fig.update_yaxes(
        showgrid=True,
        gridwidth=1,
        gridcolor='#f1f5f9',
        linecolor='#e2e8f0',
        linewidth=1
    )

    return fig
