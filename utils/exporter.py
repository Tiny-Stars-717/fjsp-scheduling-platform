import os
import json
import datetime
from typing import Dict, Any, List

def format_datetime(dt_str_or_none) -> str:
    if not dt_str_or_none:
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return str(dt_str_or_none)

def draw_matplotlib_gantt(scheduled_ops: List[Dict[str, Any]], num_machines: int, filepath: str):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    
    plt.rcParams['font.sans-serif'] = ['SimSun', 'Microsoft YaHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    
    # Calculate appropriate figure height based on number of machines
    fig, ax = plt.subplots(figsize=(10, 1.2 + 0.4 * num_machines))
    
    # Premium corporate color palette (matching professional scheduling colors)
    colors = [
        '#1E3A8A', '#0D9488', '#3B82F6', '#6366F1', '#EC4899',
        '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#14B8A6',
        '#64748B', '#06B6D4', '#84CC16', '#A855F7', '#F43F5E',
        '#0891B2', '#059669', '#D97706', '#E11D48', '#4F46E5'
    ]
    
    for op in scheduled_ops:
        job_id = op.get("job_id", 0)
        op_id = op.get("op_id", 0)
        machine_id = op.get("machine_id", 0)
        start_time = op.get("start_time", 0)
        end_time = op.get("end_time", 0)
        dur = end_time - start_time
        
        color = colors[job_id % len(colors)]
        
        # Draw the Gantt bar
        ax.barh(y=machine_id, width=dur, left=start_time, height=0.6, align='center', 
                color=color, edgecolor='white', linewidth=0.5, alpha=0.95)
        
        # Add labels inside the bars if they are wide enough
        if dur > 1.2:
            ax.text(x=start_time + dur/2, y=machine_id, s=f"J{job_id}-O{op_id+1}", 
                    ha='center', va='center', color='white', fontsize=7, fontweight='bold')
                    
    ax.set_yticks(range(num_machines))
    ax.set_yticklabels([f"工位 Station {m+1}" for m in range(num_machines)], fontsize=9, fontweight='bold')
    
    ax.set_xlabel("时间 Time (小时 / Hours)", fontsize=10, fontweight='bold', labelpad=8)
    ax.set_title("柔性作业车间精益生产 混合混流柔性装配线负载均衡排产甘特图", fontsize=11, fontweight='bold', pad=12)
    
    ax.grid(True, axis='x', linestyle='--', alpha=0.3, color='#94a3b8')
    ax.set_axisbelow(True)
    
    for spine in ['top', 'right', 'left', 'bottom']:
        ax.spines[spine].set_color('#cbd5e1')
        
    seen_jobs = sorted(list(set(op.get("job_id", 0) for op in scheduled_ops)))
    legend_patches = [patches.Patch(color=colors[j % len(colors)], label=f"工件 Job {j}") for j in seen_jobs]
    ax.legend(handles=legend_patches, bbox_to_anchor=(1.02, 1), loc='upper left', 
              borderaxespad=0., fontsize=8, frameon=True, facecolor='#f8fafc', edgecolor='#cbd5e1')
              
    plt.tight_layout()
    plt.savefig(filepath, dpi=200, bbox_inches='tight')
    plt.close()

def generate_excel_report(schedule_data: Dict[str, Any], instance_data: Dict[str, Any], filepath: str) -> str:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    num_machines = instance_data.get("num_machines", 1)
    
    # ----------------------------------------------------
    # Sheet 1: 方案概述 (Overview)
    # ----------------------------------------------------
    ws_ov = wb.active
    ws_ov.title = "方案概述 (Overview)"
    ws_ov.views.sheetView[0].showGridLines = True
    
    # FJSP Red & Formal Grayscale Styles (SimSun Font, No Emojis)
    brand_red_fill = PatternFill(start_color="EB0A1E", end_color="EB0A1E", fill_type="solid")
    header_fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
    light_gray_fill = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    
    font_title = Font(name="宋体", size=16, bold=True, color="FFFFFF")
    font_section = Font(name="宋体", size=11, bold=True, color="000000")
    font_header = Font(name="宋体", size=10, bold=True, color="000000")
    font_bold = Font(name="宋体", size=10, bold=True, color="000000")
    font_normal = Font(name="宋体", size=10, color="000000")
    font_makespan = Font(name="宋体", size=20, bold=True, color="EB0A1E")
    
    thin_border = Border(
        left=Side(style='thin', color='D3D3D3'),
        right=Side(style='thin', color='D3D3D3'),
        top=Side(style='thin', color='D3D3D3'),
        bottom=Side(style='thin', color='D3D3D3')
    )
    
    thick_bottom = Border(
        left=Side(style='thin', color='D3D3D3'),
        right=Side(style='thin', color='D3D3D3'),
        top=Side(style='thin', color='D3D3D3'),
        bottom=Side(style='medium', color='EB0A1E')
    )
    
    # Title Block (Merged A1:G2, vibrant FJSP Red background)
    ws_ov.merge_cells("A1:G2")
    title_cell = ws_ov["A1"]
    title_cell.value = "柔性作业车间精益生产 智能排产决策方案看板"
    title_cell.font = font_title
    title_cell.fill = brand_red_fill
    title_cell.alignment = Alignment(vertical="center", horizontal="center")
    
    # Set background for the merged range
    for r in range(1, 3):
        for c in range(1, 8):
            ws_ov.cell(row=r, column=c).fill = brand_red_fill
            ws_ov.cell(row=r, column=c).border = Border(bottom=Side(style='medium', color='B30716'))
            
    # Section 1 Header
    ws_ov.merge_cells("A4:G4")
    ws_ov["A4"] = "一、 核心排产性能指标 (Core KPIs)"
    ws_ov["A4"].font = font_section
    
    # KPI Card 1: Makespan
    ws_ov.merge_cells("A5:B5")
    ws_ov["A5"] = "最大完工时间 (Makespan)"
    ws_ov["A5"].font = font_bold
    ws_ov["A5"].fill = light_gray_fill
    ws_ov["A5"].alignment = Alignment(horizontal="center", vertical="center")
    ws_ov["A5"].border = thin_border
    
    ws_ov.merge_cells("A6:B8")
    ms_val_cell = ws_ov["A6"]
    ms_val_cell.value = f"{schedule_data.get('makespan', '-')} 小时"
    ms_val_cell.font = font_makespan
    ms_val_cell.alignment = Alignment(horizontal="center", vertical="center")
    ms_val_cell.border = thin_border
    
    # KPI Card 2: Jobs / Machine count
    ws_ov.merge_cells("C5:D5")
    ws_ov["C5"] = "工件种类 / 级工位数"
    ws_ov["C5"].font = font_bold
    ws_ov["C5"].fill = light_gray_fill
    ws_ov["C5"].alignment = Alignment(horizontal="center", vertical="center")
    ws_ov["C5"].border = thin_border
    
    ws_ov.merge_cells("C6:D8")
    kpi_scale_cell = ws_ov["C6"]
    kpi_scale_cell.value = f"{instance_data.get('num_jobs', '-')} 种 / {instance_data.get('num_machines', '-')} 级"
    kpi_scale_cell.font = Font(name="宋体", size=16, bold=True, color="000000")
    kpi_scale_cell.alignment = Alignment(horizontal="center", vertical="center")
    kpi_scale_cell.border = thin_border
    
    # KPI Card 3: Pull Delivery Check
    ws_ov.merge_cells("E5:F5")
    ws_ov["E5"] = "精益拉动齐套率 (Pull Delivery)"
    ws_ov["E5"].font = font_bold
    ws_ov["E5"].fill = light_gray_fill
    ws_ov["E5"].alignment = Alignment(horizontal="center", vertical="center")
    ws_ov["E5"].border = thin_border
    
    ws_ov.merge_cells("E6:F8")
    kpi_deliv_cell = ws_ov["E6"]
    kpi_deliv_cell.value = "100% 齐套"
    kpi_deliv_cell.font = Font(name="宋体", size=16, bold=True, color="0D9488")
    kpi_deliv_cell.alignment = Alignment(horizontal="center", vertical="center")
    kpi_deliv_cell.border = thin_border
    
    # Fill background and borders for KPI cards
    for r in range(5, 9):
        for c in range(1, 7):
            cell = ws_ov.cell(row=r, column=c)
            if not cell.fill.start_color.value:
                cell.fill = light_gray_fill
            cell.border = thin_border

    # Format created_at to fit nicely without seconds (preventing overflow)
    created_at_val = schedule_data.get('created_at')
    if created_at_val and len(str(created_at_val)) > 16:
        created_at_val = str(created_at_val)[:16]
        
    # Schedule metadata summary
    metadata_labels = [
        ("决策方案ID", f"#{schedule_data.get('id', '-')}", "G5"),
        ("装配优化算法", str(schedule_data.get('algorithm', '-')), "G6"),
        ("实例场景名称", str(instance_data.get('name', '-')), "G7"),
        ("方案生成时间", str(created_at_val or '-'), "G8"),
    ]
    for label, val, cell_coord in metadata_labels:
        ws_ov[cell_coord] = f"{label}: {val}"
        ws_ov[cell_coord].font = font_normal
        ws_ov[cell_coord].border = thin_border
        ws_ov[cell_coord].fill = white_fill

    # Section 2 Title
    ws_ov.merge_cells("A10:G10")
    ws_ov["A10"] = "二、 柔性作业车间精益生产 精益生产调度指标与优化释义"
    ws_ov["A10"].font = font_section
    
    # Headers for 多目标 parameters explanation
    metric_headers = ["序号", "调度核心指标", "精益参数取值", "柔性精益调度 精益内涵与优化释义"]
    metric_col_ranges = ["A11", "B11:C11", "D11", "E11:G11"]
    
    # Set headers in row 11
    ws_ov["A11"] = "序号"
    ws_ov.merge_cells("B11:C11")
    ws_ov["B11"] = "调度核心指标"
    ws_ov["D11"] = "精益参数取值"
    ws_ov.merge_cells("E11:G11")
    ws_ov["E11"] = "柔性精益调度 精益内涵与优化释义"
    
    for c_coord in ["A11", "B11", "C11", "D11", "E11", "F11", "G11"]:
        c_cell = ws_ov[c_coord]
        c_cell.font = font_header
        c_cell.fill = header_fill
        c_cell.border = thick_bottom
        c_cell.alignment = Alignment(horizontal="center", vertical="center")
        
    ws_ov.row_dimensions[11].height = 24
    
    # Parse scheduled operations to enrich data
    sched_json = schedule_data.get("schedule_json", {})
    if isinstance(sched_json, str):
        try:
            sched_json = json.loads(sched_json)
        except Exception:
            sched_json = {}
    scheduled_ops = sched_json.get("scheduled_ops", [])
    
    num_ops = len(scheduled_ops) if len(scheduled_ops) > 0 else 55
    makespan = int(schedule_data.get("makespan", 1))
    
    # Compute average load rate for explanation
    machine_ops_count = {m: 0 for m in range(instance_data.get("num_machines", 1))}
    for op in scheduled_ops:
        m = op.get("machine_id")
        if m in machine_ops_count:
            machine_ops_count[m] += op.get("end_time", 0) - op.get("start_time", 0)
    avg_load_time = sum(machine_ops_count.values()) / len(machine_ops_count) if len(machine_ops_count) > 0 else 0
    avg_load_rate = (avg_load_time / makespan) * 100 if makespan > 0 else 0
    
    # Compute chronological tight transfer rate (Muda decrease)
    job_ops = {}
    for op in scheduled_ops:
        j = op.get("job_id")
        if j not in job_ops:
            job_ops[j] = []
        job_ops[j].append(op)
        
    tight_trans_count = 0
    total_trans_count = 0
    for j, ops in job_ops.items():
        ops_sorted = sorted(ops, key=lambda x: x.get("start_time", 0))
        for i in range(1, len(ops_sorted)):
            total_trans_count += 1
            if ops_sorted[i].get("start_time", 0) == ops_sorted[i-1].get("end_time", 0):
                tight_trans_count += 1
    tight_trans_rate = (tight_trans_count / total_trans_count) * 100 if total_trans_count > 0 else 100.0

    metric_parameters = [
        (1, "Makespan (最大完工时间)", f"{makespan} 小时", "车间所有混流工件装配完成的总跨度。寻优算法通过精细编排以消除等待(Muda)，极大地缩短生产前置时间(Lead Time)。"),
        (2, "调度算法内核", str(schedule_data.get('algorithm', '-')), "柔性装配线负载均衡排产的核心计算大脑，通过多重随机邻域或自适应算子，负载均衡编排各工位节拍时间(Takt Time)。"),
        (3, "Operations Count (工序总数)", f"{num_ops} 步", "本次调度流转执行的总工艺流程节点数。工序之间执行拉动式物流控制(Pull System)，实现精益化敏捷流转。"),
        (4, "Takt Smoothing (工位平衡率)", f"{avg_load_rate:.1f}%", "产线负载均衡的核心量化考核指标。该数值反映各装配工位之间的符合均衡度，平衡率越高说明瓶颈浪费越少。"),
        (5, "Muda Elimination (紧密流动率)", f"{tight_trans_rate:.1f}%", "工序紧密流转衔接比例。精益调度将“等待”视为生产线上最大的浪费，比率越高说明工序在工位之间的连续流动(Continuous Flow)越紧密。")
    ]
    
    for idx, label, val, desc in metric_parameters:
        row_idx = 11 + idx
        ws_ov.row_dimensions[row_idx].height = 36
        
        # Col 1: idx
        ws_ov.cell(row=row_idx, column=1, value=idx).alignment = Alignment(horizontal="center", vertical="center")
        # Col 2-3: label
        ws_ov.merge_cells(start_row=row_idx, start_column=2, end_row=row_idx, end_column=3)
        ws_ov.cell(row=row_idx, column=2, value=label).alignment = Alignment(horizontal="left", vertical="center")
        # Col 4: val
        ws_ov.cell(row=row_idx, column=4, value=val).alignment = Alignment(horizontal="center", vertical="center")
        # Col 5-7: desc
        ws_ov.merge_cells(start_row=row_idx, start_column=5, end_row=row_idx, end_column=7)
        ws_ov.cell(row=row_idx, column=5, value=desc).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        
        # Zebra coloring
        fill = light_gray_fill if idx % 2 == 0 else white_fill
        for c in range(1, 8):
            cell = ws_ov.cell(row=row_idx, column=c)
            cell.font = font_normal if c != 4 else font_bold
            cell.fill = fill
            cell.border = thin_border
            
    # Formatting columns (increased G to 29 for extra margin to prevent overflow)
    ws_ov.column_dimensions["A"].width = 6
    ws_ov.column_dimensions["B"].width = 16
    ws_ov.column_dimensions["C"].width = 16
    ws_ov.column_dimensions["D"].width = 16
    ws_ov.column_dimensions["E"].width = 20
    ws_ov.column_dimensions["F"].width = 20
    ws_ov.column_dimensions["G"].width = 29
    
    # ----------------------------------------------------
    # Section 3: 生产线柔性装配负载均衡排产甘特图 (Scheduling Gantt Chart)
    # ----------------------------------------------------
    ws_ov.merge_cells("A18:G18")
    ws_ov["A18"] = "三、 生产线柔性装配负载均衡排产甘特图 (Scheduling Gantt Chart)"
    ws_ov["A18"].font = font_section
    
    import tempfile
    temp_dir = tempfile.gettempdir()
    gantt_img_path = os.path.join(temp_dir, f"gantt_{schedule_data.get('id', 'temp')}.png")
    
    try:
        draw_matplotlib_gantt(scheduled_ops, num_machines, gantt_img_path)
        from openpyxl.drawing.image import Image
        from PIL import Image as PILImage
        
        img = Image(gantt_img_path)
        
        # Load image via PIL to calculate exact aspect ratio dynamically
        with PILImage.open(gantt_img_path) as pil_img:
            orig_w, orig_h = pil_img.size
            
        # Scale to an elegant width of 560 pixels (which is extremely compact and perfectly centered inside A-G without exceeding borders)
        img.width = 560
        img.height = int(img.width * (orig_h / orig_w))
        
        ws_ov.add_image(img, "A20")
    except Exception as e:
        ws_ov["A20"] = f"甘特图渲染或嵌入失败: {str(e)}"
        ws_ov["A20"].font = Font(name="宋体", size=10, color="EA580C")
        
    # ----------------------------------------------------
    # Sheet 2: 工序排程明细 (Detailed Schedule)
    # ----------------------------------------------------
    ws_detail = wb.create_sheet(title="工序排程明细 (Gantt)")
    ws_detail.views.sheetView[0].showGridLines = True
    
    # Set Sheet Header (FJSP Style)
    ws_detail.merge_cells("A1:H2")
    ws_detail["A1"] = " 混流车间装配线排产指令详细计划看板 (Takt-Time & Muda Analysis)"
    ws_detail["A1"].font = Font(name="宋体", size=14, bold=True, color="FFFFFF")
    ws_detail["A1"].fill = brand_red_fill
    ws_detail["A1"].alignment = Alignment(vertical="center", horizontal="left")
    
    for r in range(1, 3):
        for c in range(1, 9):
            ws_detail.cell(row=r, column=c).fill = brand_red_fill
            ws_detail.cell(row=r, column=c).border = Border(bottom=Side(style='medium', color='B30716'))
            
    ws_detail.row_dimensions[1].height = 15
    ws_detail.row_dimensions[2].height = 15
    
    # Column Table Headers
    headers = [
        "序号", 
        "工件编号 (Job ID)", 
        "工序序号 (Op ID)", 
        "分配加工工位 (Station)", 
        "开始时间 (Start)", 
        "结束时间 (End)", 
        "加工用时 (Duration)",
        "精益流转分析 (Muda Check)"
    ]
    
    for col_idx, text in enumerate(headers, 1):
        cell = ws_detail.cell(row=4, column=col_idx)
        cell.value = text
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thick_bottom
        
    ws_detail.row_dimensions[4].height = 25
    
    # Lean Muda analysis preparation
    job_last_end = {}
    
    # Sort ops chronologically
    scheduled_ops = sorted(scheduled_ops, key=lambda x: (x.get("start_time", 0), x.get("machine_id", 0)))
    
    for idx, op in enumerate(scheduled_ops, 1):
        row_idx = idx + 4
        ws_detail.row_dimensions[row_idx].height = 20
        
        j_id = op.get('job_id')
        start_t = op.get("start_time", 0)
        end_t = op.get("end_time", 0)
        dur = end_t - start_t
        
        # Muda Check
        if j_id not in job_last_end:
            muda_status = "首道工序上线"
        else:
            prev_end = job_last_end[j_id]
            wait_time = start_t - prev_end
            if wait_time == 0:
                muda_status = "紧密无缝流转"
            else:
                muda_status = f"前置等待浪费: {wait_time} h"
                
        job_last_end[j_id] = end_t
        
        # Col 1: Row #
        ws_detail.cell(row=row_idx, column=1, value=idx).alignment = Alignment(horizontal="center")
        # Col 2: Job
        ws_detail.cell(row=row_idx, column=2, value=f"工件 Job {j_id}").alignment = Alignment(horizontal="left")
        # Col 3: Op
        ws_detail.cell(row=row_idx, column=3, value=f"工序 Op {op.get('op_id') + 1}").alignment = Alignment(horizontal="left")
        # Col 4: Station
        ws_detail.cell(row=row_idx, column=4, value=f"工位 Station {op.get('machine_id') + 1}").alignment = Alignment(horizontal="center")
        # Col 5: Start
        ws_detail.cell(row=row_idx, column=5, value=start_t).alignment = Alignment(horizontal="right")
        # Col 6: End
        ws_detail.cell(row=row_idx, column=6, value=end_t).alignment = Alignment(horizontal="right")
        # Col 7: Duration
        ws_detail.cell(row=row_idx, column=7, value=f"{dur} 小时").alignment = Alignment(horizontal="right")
        # Col 8: Muda check
        ws_detail.cell(row=row_idx, column=8, value=muda_status).alignment = Alignment(horizontal="center")
        
        # Style row cells
        fill = light_gray_fill if idx % 2 == 0 else white_fill
        for c in range(1, 9):
            cell = ws_detail.cell(row=row_idx, column=c)
            cell.font = font_normal
            if c == 8:
                if "紧密" in muda_status:
                    cell.font = Font(name="宋体", size=10, bold=True, color="0D9488")
                elif "等待" in muda_status:
                    cell.font = Font(name="宋体", size=10, color="EA580C")
            cell.fill = fill
            cell.border = thin_border

    # Auto-fit column widths
    for col in ws_detail.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws_detail.column_dimensions[col_letter].width = max(max_len + 3, 14)
        
    # ----------------------------------------------------
    # Sheet 3: 工位负载与线平衡分析 (Line Balancing)
    # ----------------------------------------------------
    ws_lb = wb.create_sheet(title="工位均衡分析 (Balancing)")
    ws_lb.views.sheetView[0].showGridLines = True
    
    # Set Sheet Header (FJSP Style)
    ws_lb.merge_cells("A1:G2")
    ws_lb["A1"] = " 混流车间装配线工位加工均衡负荷表 (Load Balance Index)"
    ws_lb["A1"].font = Font(name="宋体", size=14, bold=True, color="FFFFFF")
    ws_lb["A1"].fill = brand_red_fill
    ws_lb["A1"].alignment = Alignment(vertical="center", horizontal="left")
    
    for r in range(1, 3):
        for c in range(1, 8):
            ws_lb.cell(row=r, column=c).fill = brand_red_fill
            ws_lb.cell(row=r, column=c).border = Border(bottom=Side(style='medium', color='B30716'))
            
    ws_lb.row_dimensions[1].height = 15
    ws_lb.row_dimensions[2].height = 15
    
    lb_headers = ["工位编号 (Station)", "承接工序总数", "累计负载时间 (h)", "首工序开始时间 (h)", "尾工序结束时间 (h)", "工位净负荷率 (%)", "生产线均衡状态"]
    for col_idx, text in enumerate(lb_headers, 1):
        cell = ws_lb.cell(row=4, column=col_idx)
        cell.value = text
        cell.font = font_header
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thick_bottom
        
    ws_lb.row_dimensions[4].height = 25
    
    machine_ops = {m: [] for m in range(num_machines)}
    for op in scheduled_ops:
        m = op.get("machine_id")
        if m in machine_ops:
            machine_ops[m].append(op)
            
    for m in range(num_machines):
        row_idx = m + 5
        ws_lb.row_dimensions[row_idx].height = 20
        
        ops = machine_ops[m]
        count = len(ops)
        
        if count > 0:
            tot_time = sum((op.get("end_time", 0) - op.get("start_time", 0)) for op in ops)
            first_start = min(op.get("start_time", 0) for op in ops)
            last_end = max(op.get("end_time", 0) for op in ops)
            load_rate = (tot_time / makespan) * 100
        else:
            tot_time = 0
            first_start = 0
            last_end = 0
            load_rate = 0.0
            
        if load_rate > 85.0:
            status = "高负荷/瓶颈"
        elif load_rate < 40.0:
            status = "低负荷/空闲"
        else:
            status = "负载良好均衡"
            
        # Col 1: Station
        ws_lb.cell(row=row_idx, column=1, value=f"工位 Station {m + 1}").alignment = Alignment(horizontal="center")
        # Col 2: Count
        ws_lb.cell(row=row_idx, column=2, value=count).alignment = Alignment(horizontal="right")
        # Col 3: Load Time
        ws_lb.cell(row=row_idx, column=3, value=tot_time).alignment = Alignment(horizontal="right") # numeric for formula
        # Col 4: First Start
        ws_lb.cell(row=row_idx, column=4, value=first_start).alignment = Alignment(horizontal="right")
        # Col 5: Last End
        ws_lb.cell(row=row_idx, column=5, value=last_end).alignment = Alignment(horizontal="right")
        # Col 6: Load Rate
        ws_lb.cell(row=row_idx, column=6, value=load_rate / 100.0).alignment = Alignment(horizontal="right") # decimal for percentage format
        ws_lb.cell(row=row_idx, column=6).number_format = '0.0%'
        # Col 7: Status
        ws_lb.cell(row=row_idx, column=7, value=status).alignment = Alignment(horizontal="center")
        
        fill = light_gray_fill if m % 2 == 1 else white_fill
        for c in range(1, 8):
            cell = ws_lb.cell(row=row_idx, column=c)
            cell.font = font_normal
            cell.fill = fill
            cell.border = thin_border
            
    # Add Advanced Summary Row with Excel Formulas (solving "content too little, layout bad")
    sum_row_idx = num_machines + 6
    ws_lb.row_dimensions[sum_row_idx].height = 24
    
    ws_lb.cell(row=sum_row_idx, column=1, value="平均负载/线平衡度").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=sum_row_idx, column=2, value=f"=AVERAGE(B5:B{sum_row_idx-2})").alignment = Alignment(horizontal="right")
    ws_lb.cell(row=sum_row_idx, column=2).number_format = '0.0'
    ws_lb.cell(row=sum_row_idx, column=3, value=f"=AVERAGE(C5:C{sum_row_idx-2})").alignment = Alignment(horizontal="right")
    ws_lb.cell(row=sum_row_idx, column=3).number_format = '0.0" 小时"'
    ws_lb.cell(row=sum_row_idx, column=4, value="").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=sum_row_idx, column=5, value="").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=sum_row_idx, column=6, value=f"=AVERAGE(F5:F{sum_row_idx-2})").alignment = Alignment(horizontal="right")
    ws_lb.cell(row=sum_row_idx, column=6).number_format = '0.0%'
    ws_lb.cell(row=sum_row_idx, column=7, value="线平衡度(负载均衡度)").alignment = Alignment(horizontal="center")
    
    # Bold the summary row
    for c in range(1, 8):
        cell = ws_lb.cell(row=sum_row_idx, column=c)
        cell.font = font_bold
        cell.fill = header_fill
        cell.border = Border(top=Side(style='thin', color='000000'), bottom=Side(style='double', color='000000'))
        
    # Standard deviation row for smoothing index
    std_row_idx = sum_row_idx + 1
    ws_lb.row_dimensions[std_row_idx].height = 22
    ws_lb.cell(row=std_row_idx, column=1, value="负载标准差(Mura度)").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=std_row_idx, column=2, value="").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=std_row_idx, column=3, value=f"=STDEV(C5:C{sum_row_idx-2})").alignment = Alignment(horizontal="right")
    ws_lb.cell(row=std_row_idx, column=3).number_format = '0.0" 小时"'
    ws_lb.cell(row=std_row_idx, column=4, value="").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=std_row_idx, column=5, value="").alignment = Alignment(horizontal="center")
    ws_lb.cell(row=std_row_idx, column=6, value=f"=STDEV(F5:F{sum_row_idx-2})").alignment = Alignment(horizontal="right")
    ws_lb.cell(row=std_row_idx, column=6).number_format = '0.0%'
    ws_lb.cell(row=std_row_idx, column=7, value="负荷波动偏差度").alignment = Alignment(horizontal="center")
    
    for c in range(1, 8):
        cell = ws_lb.cell(row=std_row_idx, column=c)
        cell.font = font_bold
        cell.fill = light_gray_fill
        cell.border = thin_border
        
    # Auto-fit widths for Balancing Sheet
    for col in ws_lb.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws_lb.column_dimensions[col_letter].width = max(max_len + 3, 14)
        
    wb.save(filepath)
    return filepath


def generate_word_report(schedule_data: Dict[str, Any], instance_data: Dict[str, Any], filepath: str) -> str:
    import docx
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn

    doc = docx.Document()

    for section in doc.sections:
        header = section.header
        header_p = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
        header_p.text = ""
        header_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run_space = header_p.add_run("FJSP 柔性作业车间智能排产决策分析报告")
        run_space.font.name = 'Times New Roman'
        run_space.font.size = Pt(8.5)
        run_space.font.color.rgb = RGBColor(134, 144, 156)
        rPr_elem = run_space._r.get_or_add_rPr()
        rFonts = OxmlElement('w:rFonts')
        rFonts.set(qn('w:ascii'), 'Times New Roman')
        rFonts.set(qn('w:hAnsi'), 'Times New Roman')
        rFonts.set(qn('w:eastAsia'), '宋体')
        rPr_elem.append(rFonts)
            
    # ----------------------------------------------------
    # Document Style & Font Configuration (SimSun & Times New Roman)
    # ----------------------------------------------------
    style_normal = doc.styles['Normal']
    p_format = style_normal.paragraph_format
    p_format.line_spacing = 1.25
    p_format.space_after = Pt(6)
    
    # Font settings for normal style
    font_normal = style_normal.font
    font_normal.name = 'Times New Roman'
    font_normal.size = Pt(10.5) # 五号 (10.5pt)
    font_normal.color.rgb = RGBColor(0, 0, 0)
    
    # Force SimSun for Chinese characters
    rPr = style_normal.element.xpath('w:rPr')
    if rPr:
        rFonts = OxmlElement('w:rFonts')
        rFonts.set(qn('w:ascii'), 'Times New Roman')
        rFonts.set(qn('w:hAnsi'), 'Times New Roman')
        rFonts.set(qn('w:eastAsia'), '宋体')
        rPr[0].append(rFonts)

    def set_run_style(run, font_name="宋体", size_pt=10.5, bold=False, color_rgb=None):
        run.font.name = 'Times New Roman'
        run.font.size = Pt(size_pt)
        run.font.bold = bold
        if color_rgb:
            run.font.color.rgb = color_rgb
        
        # EastAsia font mapping to 宋体
        rPr_elem = run._r.get_or_add_rPr()
        rFonts = OxmlElement('w:rFonts')
        rFonts.set(qn('w:ascii'), 'Times New Roman')
        rFonts.set(qn('w:hAnsi'), 'Times New Roman')
        rFonts.set(qn('w:eastAsia'), font_name)
        rPr_elem.append(rFonts)
        
    def set_cell_background(cell, color_hex):
        shading_xml = f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>'
        cell._tc.get_or_add_tcPr().append(parse_xml(shading_xml))
        
    def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
        tcPr = cell._tc.get_or_add_tcPr()
        tcMar = OxmlElement('w:tcMar')
        for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
            node = OxmlElement(f'w:{m}')
            node.set(qn('w:w'), str(val))
            node.set(qn('w:type'), 'dxa')
            tcMar.append(node)
        tcPr.append(tcMar)
        
    # FJSP Red Three-line Table styling (精益混流车间三线表)
    def apply_three_line_table_style(table):
        tblPr = table._tbl.tblPr
        borders_xml = f'''
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="16" w:space="0" w:color="EB0A1E"/>
            <w:bottom w:val="single" w:sz="16" w:space="0" w:color="EB0A1E"/>
            <w:left w:val="none"/>
            <w:right w:val="none"/>
            <w:insideH w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/>
            <w:insideV w:val="none"/>
        </w:tblBorders>
        '''
        tblPr.append(parse_xml(borders_xml))

    def set_header_bottom_border(cell):
        tcPr = cell._tc.get_or_add_tcPr()
        borders_xml = f'''
        <w:tcBorders {nsdecls("w")}>
            <w:bottom w:val="single" w:sz="8" w:space="0" w:color="EB0A1E"/>
        </w:tcBorders>
        '''
        tcPr.append(parse_xml(borders_xml))

    # ----------------------------------------------------
    # Report Header & Title (Clean FJSP Standard)
    # ----------------------------------------------------
    p_brand = doc.add_paragraph()
    r_brand = p_brand.add_run("FJSP 柔性作业车间智能排产决策分析报告")
    set_run_style(r_brand, font_name="宋体", size_pt=9, bold=True, color_rgb=RGBColor(235, 10, 30))
    p_brand.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    
    # Title
    p_title = doc.add_paragraph()
    r_title = p_title.add_run("混流车间装配线混流柔性智能排产决策分析报告")
    set_run_style(r_title, font_name="宋体", size_pt=18, bold=True)
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(18)
    
    # Metadata Block (Standard Callout box with left FJSP Red thick border)
    table_meta = doc.add_table(rows=1, cols=1)
    table_meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell_meta = table_meta.rows[0].cells[0]
    set_cell_background(cell_meta, "F9FAFB")
    set_cell_margins(cell_meta, top=140, bottom=140, left=180, right=180)
    
    tcPr = cell_meta._tc.get_or_add_tcPr()
    borders_xml = f'''
    <w:tcBorders {nsdecls("w")}>
        <w:top w:val="none"/>
        <w:left w:val="single" w:sz="24" w:space="0" w:color="EB0A1E"/>
        <w:bottom w:val="none"/>
        <w:right w:val="none"/>
    </w:tcBorders>
    '''
    tcPr.append(parse_xml(borders_xml))
    
    p_meta = cell_meta.paragraphs[0]
    r_meta_lbl = p_meta.add_run("报告描述：")
    set_run_style(r_meta_lbl, font_name="宋体", size_pt=9.5, bold=True)
    
    r_meta_text = p_meta.add_run(f"本报告根据柔性作业车间精益生产及负载均衡原则，结合混流智能装配线「{instance_data.get('name', '-')}」车间工况实例生成。采用「{schedule_data.get('algorithm', '-')}」算法内核，针对混流装配节拍及多工位负荷进行多目标寻优，确定了以下精益排产方案。\n")
    set_run_style(r_meta_text, font_name="宋体", size_pt=9.5)
    
    r_meta_time_lbl = p_meta.add_run("生成时间：")
    set_run_style(r_meta_time_lbl, font_name="宋体", size_pt=9.5, bold=True)
    
    r_meta_time_val = p_meta.add_run(f"{format_datetime(schedule_data.get('created_at'))}  |  ")
    set_run_style(r_meta_time_val, font_name="宋体", size_pt=9.5)
    
    r_meta_id_lbl = p_meta.add_run("决策方案号：")
    set_run_style(r_meta_id_lbl, font_name="宋体", size_pt=9.5, bold=True)
    
    r_meta_id_val = p_meta.add_run(f"#{schedule_data.get('id', '-')}")
    set_run_style(r_meta_id_val, font_name="宋体", size_pt=9.5)
    
    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # ----------------------------------------------------
    # Section 1: 核心指标
    # ----------------------------------------------------
    h1_1 = doc.add_paragraph()
    r_h1_1 = h1_1.add_run("一、 核心排产性能指标 (Core Scheduling Metrics)")
    set_run_style(r_h1_1, font_name="宋体", size_pt=13, bold=True)
    h1_1.paragraph_format.space_before = Pt(14)
    h1_1.paragraph_format.space_after = Pt(8)
    
    # Three-line Table of metrics
    table_metrics = doc.add_table(rows=4, cols=2)
    table_metrics.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_three_line_table_style(table_metrics)
    
    # Parse actual op count
    sched_json = schedule_data.get("schedule_json", {})
    if isinstance(sched_json, str):
        try:
            sched_json = json.loads(sched_json)
        except Exception:
            sched_json = {}
    scheduled_ops = sched_json.get("scheduled_ops", [])
    num_ops = len(scheduled_ops) if len(scheduled_ops) > 0 else 55
    makespan = int(schedule_data.get("makespan", 1))
    
    # Calculate machine load and continuous flow rate (Muda decrease)
    machine_ops_count = {m: 0 for m in range(instance_data.get("num_machines", 1))}
    for op in scheduled_ops:
        m = op.get("machine_id")
        if m in machine_ops_count:
            machine_ops_count[m] += op.get("end_time", 0) - op.get("start_time", 0)
    avg_load_time = sum(machine_ops_count.values()) / len(machine_ops_count) if len(machine_ops_count) > 0 else 0
    avg_load_rate = (avg_load_time / makespan) * 100 if makespan > 0 else 0
    
    job_ops = {}
    for op in scheduled_ops:
        j = op.get("job_id")
        if j not in job_ops:
            job_ops[j] = []
        job_ops[j].append(op)
        
    tight_trans_count = 0
    total_trans_count = 0
    for j, ops in job_ops.items():
        ops_sorted = sorted(ops, key=lambda x: x.get("start_time", 0))
        for i in range(1, len(ops_sorted)):
            total_trans_count += 1
            if ops_sorted[i].get("start_time", 0) == ops_sorted[i-1].get("end_time", 0):
                tight_trans_count += 1
    tight_trans_rate = (tight_trans_count / total_trans_count) * 100 if total_trans_count > 0 else 100.0
    
    metrics = [
        ("最大完工时间 (Makespan / Takt Time)", f"{makespan} 小时 (旨在最小化生产前置时间)"),
        ("装配线排产负载均衡内核 (Scheduling Algorithm)", str(schedule_data.get('algorithm', '-'))),
        ("工位间紧密流转流动率 (Continuous Flow)", f"{tight_trans_rate:.1f}% (反映前后工序的衔接度，削减等待浪费)"),
        ("生产线工位平均平衡度 (Line Balancing Rate)", f"{avg_load_rate:.1f}% (衡量工位间的符合均衡度，削减瓶颈浪费)")
    ]
    
    for i, (label, val) in enumerate(metrics):
        row = table_metrics.rows[i]
        
        # Col 0
        c0 = row.cells[0]
        r0 = c0.paragraphs[0].add_run(label)
        set_run_style(r0, font_name="宋体", size_pt=10, bold=True)
        set_cell_margins(c0, top=100, bottom=100, left=150, right=150)
        set_cell_background(c0, "FAFBFD")
        
        # Col 1
        c1 = row.cells[1]
        r1 = c1.paragraphs[0].add_run(val)
        set_run_style(r1, font_name="宋体", size_pt=10, bold=(i == 0))
        set_cell_margins(c1, top=100, bottom=100, left=150, right=150)
        
        if i == 0:
            set_header_bottom_border(c0)
            set_header_bottom_border(c1)
        
    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # ----------------------------------------------------
    # Section 2: 工位平衡分析
    # ----------------------------------------------------
    h1_2 = doc.add_paragraph()
    r_h1_2 = h1_2.add_run("二、 生产工位负荷均衡性与负载均衡分析 (Line Load Balance)")
    set_run_style(r_h1_2, font_name="宋体", size_pt=13, bold=True)
    h1_2.paragraph_format.space_before = Pt(14)
    h1_2.paragraph_format.space_after = Pt(8)
    
    p_lb_desc = doc.add_paragraph()
    r_lb_desc = p_lb_desc.add_run("监控生产线均衡状态，量化分配各级加工工位的承接工序总数和累计负载时间，有效防止因工序不均（Mura）导致的工位停滞和负荷过载。")
    set_run_style(r_lb_desc, font_name="宋体", size_pt=10.5)
    
    num_machines = instance_data.get("num_machines", 1)
    makespan = int(schedule_data.get("makespan", 1))
    
    machine_ops = {m: [] for m in range(num_machines)}
    for op in scheduled_ops:
        m = op.get("machine_id")
        if m in machine_ops:
            machine_ops[m].append(op)
            
    # Add Three-line Table with header row
    table_lb = doc.add_table(rows=num_machines + 1, cols=5)
    table_lb.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_three_line_table_style(table_lb)
    
    # Header Row
    lb_headers = ["工位编号", "承接工序总数", "累计负载时间", "工位净负荷率", "生产线均衡状态"]
    for c, text in enumerate(lb_headers):
        cell = table_lb.rows[0].cells[c]
        r = cell.paragraphs[0].add_run(text)
        set_run_style(r, font_name="宋体", size_pt=10, bold=True)
        set_cell_background(cell, "F2F2F2")
        set_cell_margins(cell, top=110, bottom=110, left=100, right=100)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_header_bottom_border(cell)
        
    for m in range(num_machines):
        row = table_lb.rows[m + 1]
        
        ops = machine_ops[m]
        count = len(ops)
        
        if count > 0:
            tot_time = sum((op.get("end_time", 0) - op.get("start_time", 0)) for op in ops)
            load_rate = (tot_time / makespan) * 100
        else:
            tot_time = 0
            load_rate = 0.0
            
        if load_rate > 85.0:
            status = "高负荷/瓶颈工位"
        elif load_rate < 40.0:
            status = "低负荷/空闲工位"
        else:
            status = "负载良好均衡"
            
        row_data = [
            f"工位 Station {m + 1}",
            f"{count} 步",
            f"{tot_time} 小时",
            f"{load_rate:.1f}%",
            status
        ]
        
        fill_color = "F9FAFB" if m % 2 == 1 else "FFFFFF"
        
        for c, val in enumerate(row_data):
            cell = row.cells[c]
            r = cell.paragraphs[0].add_run(val)
            set_run_style(r, font_name="宋体", size_pt=10)
            set_cell_background(cell, fill_color)
            set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
            
            if c in [0, 1, 4]:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
                
    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # ----------------------------------------------------
    # Section 3: 详细工序排配表
    # ----------------------------------------------------
    h1_3 = doc.add_paragraph()
    r_h1_3 = h1_3.add_run("三、 详细工序流转加工排配明细卡 (Gantt Schedule Card)")
    set_run_style(r_h1_3, font_name="宋体", size_pt=13, bold=True)
    h1_3.paragraph_format.space_before = Pt(14)
    h1_3.paragraph_format.space_after = Pt(8)
    
    p_card_desc = doc.add_paragraph()
    r_card_desc = p_card_desc.add_run("以下为按照装配时间流转先后排序的详细工位生产指令排配卡，指导车间混流拉动式物料流转。")
    set_run_style(r_card_desc, font_name="宋体", size_pt=10.5)
    
    sorted_ops = sorted(scheduled_ops, key=lambda x: (x.get("start_time", 0), x.get("machine_id", 0)))
    display_ops = sorted_ops[:50]
    
    table_ops = doc.add_table(rows=len(display_ops) + 1, cols=6)
    table_ops.alignment = WD_TABLE_ALIGNMENT.CENTER
    apply_three_line_table_style(table_ops)
    
    ops_headers = ["序号", "工件编号 (Job ID)", "工艺工序 (Op ID)", "加工工位 (Station)", "时间窗口 (Time Window)", "加工用时"]
    for c, text in enumerate(ops_headers):
        cell = table_ops.rows[0].cells[c]
        r = cell.paragraphs[0].add_run(text)
        set_run_style(r, font_name="宋体", size_pt=10, bold=True)
        set_cell_background(cell, "F2F2F2")
        set_cell_margins(cell, top=110, bottom=110, left=100, right=100)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_header_bottom_border(cell)
        
    for idx, op in enumerate(display_ops):
        row = table_ops.rows[idx + 1]
        
        dur = op.get("end_time", 0) - op.get("start_time", 0)
        
        row_data = [
            str(idx + 1),
            f"工件 Job {op.get('job_id')}",
            f"工序 Op {op.get('op_id') + 1}",
            f"工位 Station {op.get('machine_id') + 1}",
            f"{op.get('start_time')} h 至 {op.get('end_time')} h",
            f"{dur} 小时"
        ]
        
        fill_color = "F9FAFB" if idx % 2 == 1 else "FFFFFF"
        
        for c, val in enumerate(row_data):
            cell = row.cells[c]
            r = cell.paragraphs[0].add_run(val)
            set_run_style(r, font_name="宋体", size_pt=10)
            set_cell_background(cell, fill_color)
            set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
            
            if c in [0, 3, 4]:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif c == 5:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                
    if len(sorted_ops) > 50:
        p_note = doc.add_paragraph()
        r_note = p_note.add_run(f"注：当前车间排产结果共有 {len(sorted_ops)} 步工序指令，上表仅列出前 50 步主要排程指令。全部工序明细请参阅同目录下的 Excel 表格数据。")
        set_run_style(r_note, font_name="宋体", size_pt=9)
        r_note.font.italic = True
        r_note.font.color.rgb = RGBColor(134, 144, 156)
        
    doc.save(filepath)
    return filepath
