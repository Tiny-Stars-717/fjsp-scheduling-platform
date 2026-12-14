
const API_BASE = (window.location.origin && window.location.origin.startsWith('http')) ? window.location.origin : 'http://localhost:8000';

function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.auth && state.auth.user && state.auth.user.token && !headers.has('Authorization')) {
        headers.set('Authorization', `Bearer ${state.auth.user.token}`);
    }
    return fetch(url, { ...options, headers });
}

const state = {
    benchmarks: [],
    instances: [],
    schedules: [],
    currentInstance: null,
    currentInstanceId: null,
    activeSchedule: null,
    activeScheduleId: null,
    selectedTab: 'instances-tab',
    weightMakespan: 34,
    weightBalance: 33,
    weightLoad: 33,
    charts: {
        utilization: null,
        worktimeStack: null,
        overload: null,
        pareto: null
    },
    ganttZoom: {},
    auth: {
        user: null,
        role: 'guest'
    }
};

document.addEventListener('DOMContentLoaded', () => {
    initAuth();
});

function initAuth() {
    const saved = localStorage.getItem('fjsp_user');
    if (saved) {
        try {
            const user = JSON.parse(saved);
            if (!user || !user.token) {
                localStorage.removeItem('fjsp_user');
                showLoginOverlay();
                return;
            }
            state.auth.user = user;
            state.auth.role = user.role;
            updateUserProfileUI();
            hideLoginOverlay();
            initApp();
        } catch (e) {
            showLoginOverlay();
        }
    } else {
        showLoginOverlay();
    }
}

function showLoginOverlay() {
    const overlay = document.getElementById('login-overlay');
    if (overlay) overlay.classList.remove('hidden');
    document.getElementById('user-profile-badge').style.display = 'none';
}

function hideLoginOverlay() {
    const overlay = document.getElementById('login-overlay');
    if (overlay) overlay.classList.add('hidden');
}

function updateUserProfileUI() {
    const badge = document.getElementById('user-profile-badge');
    const avatar = document.getElementById('user-avatar');
    const nameEl = document.getElementById('user-display-name');
    const roleEl = document.getElementById('user-role-label');
    if (state.auth.user) {
        badge.style.display = 'flex';
        avatar.textContent = state.auth.user.username.charAt(0).toUpperCase();
        nameEl.textContent = state.auth.user.username;
        const roleMap = { admin: '系统管理员', planner: '调度计划员', operator: '操作工', guest: '游客' };
        roleEl.textContent = roleMap[state.auth.role] || state.auth.role;
    } else {
        badge.style.display = 'none';
    }
}

function switchAuthTab(tab) {
    const loginTab = document.getElementById('login-tab-login');
    const registerTab = document.getElementById('login-tab-register');
    const loginForm = document.getElementById('auth-login-form');
    const registerForm = document.getElementById('auth-register-form');
    if (tab === 'login') {
        loginTab.classList.add('active');
        registerTab.classList.remove('active');
        loginForm.style.display = '';
        registerForm.style.display = 'none';
    } else {
        loginTab.classList.remove('active');
        registerTab.classList.add('active');
        loginForm.style.display = 'none';
        registerForm.style.display = '';
    }
}

function togglePassword(inputId, btn) {
    const input = document.getElementById(inputId);
    if (input.type === 'password') {
        input.type = 'text';
    } else {
        input.type = 'password';
    }
}

async function handleLogin() {
    const username = document.getElementById('login-username').value.trim();
    const password = document.getElementById('login-password').value;
    if (!username || !password) {
        showAuthAlert('请输入用户名和密码', 'warning');
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        if (!res.ok) {
            const data = await res.json();
            showAuthAlert(data.detail || '登录失败', 'danger');
            return;
        }
        const user = await res.json();
        state.auth.user = user;
        state.auth.role = user.role;
        localStorage.setItem('fjsp_user', JSON.stringify(user));
        updateUserProfileUI();
        hideLoginOverlay();
        showAuthAlert(`欢迎回来，${user.role_label} ${user.username}`, 'success');
        initApp();
    } catch (e) {
        showAuthAlert('无法连接到服务器', 'danger');
    }
}

async function handleRegister() {
    const username = document.getElementById('reg-username').value.trim();
    const password = document.getElementById('reg-password').value;
    const role = document.getElementById('reg-role').value;
    if (!username || !password) {
        showAuthAlert('请输入用户名和密码', 'warning');
        return;
    }
    if (password.length < 3) {
        showAuthAlert('密码至少3个字符', 'warning');
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/api/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password, role })
        });
        if (!res.ok) {
            const data = await res.json();
            showAuthAlert(data.detail || '注册失败', 'danger');
            return;
        }
        const user = await res.json();
        state.auth.user = user;
        state.auth.role = user.role;
        localStorage.setItem('fjsp_user', JSON.stringify(user));
        updateUserProfileUI();
        hideLoginOverlay();
        showAuthAlert(`注册成功，欢迎 ${user.role_label} ${user.username}`, 'success');
        initApp();
    } catch (e) {
        showAuthAlert('无法连接到服务器', 'danger');
    }
}

function enterGuestMode() {
    state.auth.user = null;
    state.auth.role = 'guest';
    localStorage.removeItem('fjsp_user');
    updateUserProfileUI();
    hideLoginOverlay();
    const badge = document.getElementById('user-profile-badge');
    badge.style.display = 'flex';
    document.getElementById('user-avatar').textContent = 'G';
    document.getElementById('user-display-name').textContent = '游客';
    document.getElementById('user-role-label').textContent = '游客体验模式';
    showAuthAlert('已进入游客体验模式，仅支持只读预览', 'warning');
    initApp();
}

function handleLogout() {
    state.auth.user = null;
    state.auth.role = 'guest';
    localStorage.removeItem('fjsp_user');
    updateUserProfileUI();
    showLoginOverlay();
}

function checkPermission(action) {
    const role = state.auth.role;
    if (role === 'admin') return true;
    if (role === 'planner') {
        if (action === 'clear_all' || action === 'delete_instance') return false;
        return true;
    }
    if (role === 'operator' || role === 'guest') {
        if (action === 'load_instance' || action === 'solve' || action === 'clear_all' || action === 'delete_instance' || action === 'delete_schedule' || action === 'dynamic_event' || action === 'export') {
            const roleLabel = role === 'guest' ? '游客' : '操作工';
            showAuthAlert(`权限不足: ${roleLabel}仅支持只读预览，请登录计划员或管理员账号`, 'danger');
            return false;
        }
        return true;
    }
    return false;
}

function showAuthAlert(message, type = 'danger') {
    const container = document.getElementById('auth-alert-container');
    if (!container) return;
    const iconPaths = {
        danger: '<path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>',
        success: '<path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/>',
        warning: '<path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/>'
    };
    const alert = document.createElement('div');
    alert.className = `auth-alert ${type}`;
    alert.innerHTML = `<svg viewBox="0 0 24 24" class="auth-alert-icon">${iconPaths[type] || iconPaths.danger}</svg><span>${message}</span>`;
    container.appendChild(alert);
    setTimeout(() => {
        alert.style.opacity = '0';
        alert.style.transform = 'translateX(40px)';
        alert.style.transition = 'all 0.3s ease';
        setTimeout(() => alert.remove(), 300);
    }, 4000);
}

let _eventHandlersBound = false;

async function initApp() {
    setupTabNavigation();
    if (!_eventHandlersBound) {
        setupEventHandlers();
        _eventHandlersBound = true;
    }
    setupResizeHandlers();
    
    showLoader();
    try {
        await Promise.all([
            fetchBenchmarks(),
            refreshInstancesList()
        ]);
        
        if (state.instances.length > 0) {
            await selectInstance(state.instances[0].id);
        }
    } catch (err) {
        console.error("Initialization error:", err);
        showNotification("无法连接到排产服务器后端，请确认一键启动服务已开启！", 'danger');
    } finally {
        hideLoader();
    }
}

function setupTabNavigation() {
    const tabs = document.querySelectorAll('.tab-btn');
    const pages = document.querySelectorAll('.tab-page');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetPageId = tab.getAttribute('data-tab');
            
            if (targetPageId !== 'instances-tab' && !state.currentInstanceId) {
                showNotification("请先在「实例管理」中选择或加载一个工作排产实例", 'warning');
                return;
            }
            
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            
            pages.forEach(p => p.classList.remove('active'));
            const activePage = document.getElementById(targetPageId);
            activePage.classList.add('active');
            
            state.selectedTab = targetPageId;
            
            handleTabChange(targetPageId);
        });
    });
}

function setupEventHandlers() {
    document.getElementById('btn-logout').addEventListener('click', handleLogout);

    document.getElementById('login-username').addEventListener('keydown', (e) => { if (e.key === 'Enter') handleLogin(); });
    document.getElementById('login-password').addEventListener('keydown', (e) => { if (e.key === 'Enter') handleLogin(); });
    document.getElementById('reg-username').addEventListener('keydown', (e) => { if (e.key === 'Enter') handleRegister(); });
    document.getElementById('reg-password').addEventListener('keydown', (e) => { if (e.key === 'Enter') handleRegister(); });

    document.getElementById('btn-load-benchmark').addEventListener('click', loadSelectedBenchmark);
    document.getElementById('btn-create-sample').addEventListener('click', createSampleData);
    document.getElementById('btn-clear-all').addEventListener('click', clearAllDatabase);
    
    document.getElementById('btn-clear-schedules').addEventListener('click', clearInstanceSchedules);
    
    const uploadZone = document.getElementById('upload-zone');
    const fileInput = document.getElementById('instance-file-input');
    uploadZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileUpload);
    
    document.getElementById('btn-start-solve').addEventListener('click', runSchedulingAlgorithm);
    
    document.getElementById('gantt-schedule-select').addEventListener('change', (e) => {
        if (e.target.value) {
            loadScheduleDetails(parseInt(e.target.value));
        }
    });
    
    const sliderMakespan = document.getElementById('weight-makespan');
    const sliderBalance = document.getElementById('weight-balance');
    const sliderLoad = document.getElementById('weight-load');
    
    function handleWeightSliderChange() {
        state.weightMakespan = parseInt(sliderMakespan.value);
        state.weightBalance = parseInt(sliderBalance.value);
        state.weightLoad = parseInt(sliderLoad.value);
        renderParetoFrontDashboard();
    }
    
    sliderMakespan.addEventListener('input', handleWeightSliderChange);
    sliderBalance.addEventListener('input', handleWeightSliderChange);
    sliderLoad.addEventListener('input', handleWeightSliderChange);
    
    document.getElementById('btn-activate-recom').addEventListener('click', activateRecommendedSchedule);
    
    document.getElementById('btn-submit-urgent').addEventListener('click', submitDynamicUrgentJob);
    document.getElementById('btn-submit-failure').addEventListener('click', submitDynamicMachineFailure);
    document.getElementById('btn-submit-combined').addEventListener('click', submitDynamicCombinedEvent);
    
    document.getElementById('btn-add-urgent').addEventListener('click', () => addUrgentOrderRow('urgent-orders-list'));
    document.getElementById('btn-add-failure').addEventListener('click', () => addFailureEntryRow('failure-entries-list'));
    document.getElementById('btn-add-combined-urgent').addEventListener('click', () => addUrgentOrderRow('combined-urgent-orders-list'));
    document.getElementById('btn-add-combined-failure').addEventListener('click', () => addFailureEntryRow('combined-failure-entries-list'));
    
    document.getElementById('algorithm-select').addEventListener('change', renderDynamicAlgorithmParams);
}

function setupResizeHandlers() {
    window.addEventListener('resize', () => {
        Object.keys(state.charts).forEach(key => {
            if (state.charts[key]) {
                state.charts[key].resize();
            }
        });
    });
}

function handleTabChange(tabId) {
    if (tabId === 'kanban-tab') {
        setTimeout(() => {
            renderGanttChart();
            renderUtilizationChart();
            renderWorktimeStackChart();
        }, 100);
    } else if (tabId === 'overload-tab') {
        setTimeout(() => {
            renderOverloadDashboard();
        }, 100);
    } else if (tabId === 'multi-obj-tab') {
        setTimeout(() => {
            renderParetoFrontDashboard();
        }, 100);
    } else if (tabId === 'dynamic-tab') {
        refreshDynamicSchedulesDropdown();
    }
}


async function fetchBenchmarks() {
    const res = await apiFetch(`${API_BASE}/api/benchmarks`);
    const data = await res.json();
    state.benchmarks = data.benchmarks;
    
    const select = document.getElementById('benchmark-select');
    select.innerHTML = '';
    
    if (state.benchmarks.length === 0) {
        select.innerHTML = '<option disabled>无可用基准，请新建</option>';
        return;
    }
    
    state.benchmarks.forEach(name => {
        const option = document.createElement('option');
        option.value = name;
        option.textContent = `标准混流工况 - ${name}`;
        select.appendChild(option);
    });
}

async function refreshInstancesList() {
    const res = await apiFetch(`${API_BASE}/api/instances`);
    const data = await res.json();
    state.instances = data.instances;
    
    const tbody = document.querySelector('#instances-table tbody');
    tbody.innerHTML = '';
    
    if (state.instances.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">暂无已加载实例，请从左侧生成或加载</td></tr>';
        document.getElementById('current-instance-bar').style.display = 'none';
        state.currentInstance = null;
        state.currentInstanceId = null;
        return;
    }
    
    state.instances.forEach((inst, idx) => {
        const tr = document.createElement('tr');
        if (inst.id === state.currentInstanceId) {
            tr.style.backgroundColor = 'var(--brand-red-light)';
        }
        
        tr.innerHTML = `
            <td><strong title="数据库ID: #${inst.id}">#${idx + 1}</strong></td>
            <td><span class="badge">${inst.name}</span></td>
            <td>${inst.num_jobs} 个工件</td>
            <td>${inst.num_machines} 台工位</td>
            <td><small class="text-muted">${formatDate(inst.created_at)}</small></td>
            <td>
                <button class="btn btn-secondary btn-sm" onclick="selectInstance(${inst.id})">载入</button>
                <button class="btn btn-danger btn-sm" onclick="deleteInstance(${inst.id})">删除</button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

async function selectInstance(instanceId) {
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/instances/${instanceId}`);
        const data = await res.json();
        
        state.currentInstanceId = data.id;
        state.currentInstance = JSON.parse(data.data_json);
        
        document.getElementById('current-instance-bar').style.display = 'flex';
        document.getElementById('current-instance-name').textContent = data.name;
        document.getElementById('inst-detail-name').textContent = data.name;
        
        document.getElementById('inst-tag-jobs').textContent = `${data.num_jobs} 种混流工件`;
        document.getElementById('inst-tag-machines').textContent = `${data.num_machines} 级加工工位`;
        
        const totalOps = state.currentInstance.jobs.reduce((sum, j) => sum + j.operations.length, 0);
        document.getElementById('inst-tag-ops').textContent = `总工艺路线工序: ${totalOps} 步`;
        document.getElementById('inst-tag-flex').textContent = `工位平均柔性度: ${data.avg_machines_per_op.toFixed(1)} 台/工序`;
        
        document.getElementById('instance-detail-card').style.display = 'block';
        renderProcessRoutingDetails();
        
        await refreshSchedulesList();
        
        refreshGanttSchedulesDropdown();
        
        showNotification(`混流车间 ${data.name} 柔性车间工况实例已装载完毕！`, 'success');
        refreshInstancesList();
    } catch (err) {
        console.error(err);
        showNotification("载入实例失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function loadSelectedBenchmark() {
    if (!checkPermission('load_instance')) return;
    const select = document.getElementById('benchmark-select');
    const name = select.value;
    if (!name) {
        showNotification("请先选择一个产品组合基准", 'warning');
        return;
    }
    
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/benchmarks/load/${name}`, {
            method: 'POST'
        });
        const data = await res.json();
        if (!res.ok) {
            showNotification(data.detail || "加载基准失败", 'danger');
            return;
        }
        showNotification(data.renamed ? `基准实例已自动重命名为 ${data.name}` : `成功从基准库加载产品拓扑: ${data.name}`, 'success');
        await refreshInstancesList();
        await selectInstance(data.instance_id);
    } catch (err) {
        console.error(err);
        showNotification("加载基准失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function createSampleData() {
    if (!checkPermission('load_instance')) return;
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/benchmarks/load/MK01`, {
            method: 'POST'
        });
        const data = await res.json();
        if (!res.ok) {
            showNotification(data.detail || "生成样本失败", 'danger');
            return;
        }
        showNotification(data.renamed ? `样本工况已自动重命名为 ${data.name}` : `成功创建标准混流智能制造样本工况!`, 'success');
        await refreshInstancesList();
        await selectInstance(data.instance_id);
    } catch (err) {
        console.error(err);
        showNotification("生成样本失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function clearAllDatabase() {
    if (!checkPermission('clear_all')) return;
    if (!confirm("确定要清空数据库中的所有工件实例和历史排产调度方案吗？此操作无法撤销。")) {
        return;
    }
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/clear_all`, {
            method: 'POST'
        });
        const data = await res.json();
        showNotification(`${data.message}`, 'warning');
        state.currentInstance = null;
        state.currentInstanceId = null;
        state.schedules = [];
        state.activeSchedule = null;
        state.activeScheduleId = null;
        
        await refreshInstancesList();
        refreshSchedulesTable();
    } catch (err) {
        console.error(err);
        showNotification("清空失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function deleteInstance(id) {
    if (!checkPermission('delete_instance')) return;
    if (!confirm(`确定删除编号 #${id} 的车间实例吗？`)) {
        return;
    }
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/instances/${id}`, {
            method: 'DELETE'
        });
        const data = await res.json();
        showNotification(`${data.message}`, 'warning');
        
        if (state.currentInstanceId === id) {
            state.currentInstance = null;
            state.currentInstanceId = null;
            state.schedules = [];
            state.activeSchedule = null;
            state.activeScheduleId = null;
            document.getElementById('current-instance-bar').style.display = 'none';
            document.getElementById('instance-detail-card').style.display = 'none';
        }
        
        await refreshInstancesList();
    } catch (err) {
        console.error(err);
        showNotification("删除实例失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function handleFileUpload(e) {
    if (!checkPermission('load_instance')) {
        e.target.value = '';
        return;
    }
    const file = e.target.files[0];
    if (!file) return;
    
    const reader = new FileReader();
    reader.onload = async (event) => {
        try {
            let uploadBody = {};
            if (file.name.endsWith('.json')) {
                const parsed = JSON.parse(event.target.result);
                uploadBody = {
                    name: file.name.replace('.json', ''),
                    data: parsed
                };
            } else {
                showNotification("目前上传仅支持标准 FJSP JSON工艺描述卡，请确认格式", 'warning');
                return;
            }
            
            showLoader();
            const res = await apiFetch(`${API_BASE}/api/instances/upload`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(uploadBody)
            });
            
            const data = await res.json();
            if (!res.ok) {
                showNotification(data.detail || "上传解析失败", 'danger');
                return;
            }
            showNotification(`成功上传车间工艺拓扑: ${data.name}`, 'success');
            await refreshInstancesList();
            await selectInstance(data.instance_id);
        } catch (err) {
            console.error(err);
            showNotification("上传解析失败，请确保格式正确", 'danger');
        } finally {
            hideLoader();
        }
    };
    reader.readAsText(file);
}

function isDynamicSchedule(algoName) {
    if (!algoName) return false;
    return algoName.includes('+Urgent') || 
           algoName.includes('+Failure') || 
           algoName.includes('+Combined') ||
           algoName.includes('+急单') || 
           algoName.includes('+故障') ||
           algoName.includes('+急单响应') ||
           algoName.includes('+故障响应') ||
           algoName.includes('+组合响应') ||
           algoName.includes('响应');
}

async function deleteSchedule(id) {
    if (!checkPermission('delete_schedule')) return;
    if (!confirm(`确定删除编号 #${id} 的排产调度方案吗？`)) {
        return;
    }
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/schedules/${id}`, {
            method: 'DELETE'
        });
        const data = await res.json();
        
        if (res.ok) {
            showNotification(`${data.message || '方案已成功删除'}`, 'warning');
        } else {
            showNotification(`删除失败: ${data.detail || '接口可能未就绪，请尝试重启 start.bat'}`, 'danger');
        }
        
        if (state.activeScheduleId === id) {
            state.activeSchedule = null;
            state.activeScheduleId = null;
        }
        
        await refreshSchedulesList();
    } catch (err) {
        console.error(err);
        showNotification("网络连接异常，删除方案失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function clearInstanceSchedules() {
    if (!state.currentInstanceId) {
        showNotification("没有选中的车间工况实例", 'warning');
        return;
    }
    if (!confirm("确定要清空当前实例下的所有历史排产调度方案吗？此操作不可逆！")) {
        return;
    }
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/schedules?instance_id=${state.currentInstanceId}`, {
            method: 'DELETE'
        });
        const data = await res.json();
        
        if (res.ok) {
            showNotification(`${data.message || '当前实例的所有排产方案已清空'}`, 'warning');
        } else {
            showNotification(`清空失败: ${data.detail || '接口可能未就绪，请尝试重启 start.bat'}`, 'danger');
        }
        
        state.activeSchedule = null;
        state.activeScheduleId = null;
        
        await refreshSchedulesList();
    } catch (err) {
        console.error(err);
        showNotification("网络连接异常，清空排产方案失败", 'danger');
    } finally {
        hideLoader();
    }
}

function initGanttZoom(wrapperId, renderFn) {
    if (!state.ganttZoom[wrapperId]) {
        state.ganttZoom[wrapperId] = { viewStart: null, viewEnd: null, selectMode: false };
    }
    const zoom = state.ganttZoom[wrapperId];

    const scrollContainer = document.getElementById(wrapperId)?.closest('.gantt-scroll-container');
    if (!scrollContainer) return;

    let existingToolbar = scrollContainer.previousElementSibling;
    if (existingToolbar && existingToolbar.classList.contains('gantt-zoom-toolbar')) {
        existingToolbar.remove();
    }

    const toolbar = document.createElement('div');
    toolbar.className = 'gantt-zoom-toolbar';

    const selectBtn = document.createElement('button');
    selectBtn.className = 'zoom-btn' + (zoom.selectMode ? ' active' : '');
    selectBtn.innerHTML = '框选放大';
    selectBtn.onclick = () => {
        zoom.selectMode = !zoom.selectMode;
        selectBtn.classList.toggle('active', zoom.selectMode);
        const overlay = scrollContainer.querySelector('.gantt-select-overlay');
        if (overlay) overlay.classList.toggle('active', zoom.selectMode);
    };

    const resetBtn = document.createElement('button');
    resetBtn.className = 'zoom-btn';
    resetBtn.innerHTML = '重置缩放';
    resetBtn.onclick = () => {
        zoom.viewStart = null;
        zoom.viewEnd = null;
        zoom.selectMode = false;
        selectBtn.classList.remove('active');
        const overlay = scrollContainer.querySelector('.gantt-select-overlay');
        if (overlay) overlay.classList.remove('active');
        renderFn();
    };

    const infoSpan = document.createElement('span');
    infoSpan.className = 'zoom-info';
    if (zoom.viewStart !== null && zoom.viewEnd !== null) {
        infoSpan.textContent = `视图范围: ${zoom.viewStart}h - ${zoom.viewEnd}h`;
    } else {
        infoSpan.textContent = '完整视图';
    }

    toolbar.appendChild(selectBtn);
    toolbar.appendChild(resetBtn);
    toolbar.appendChild(infoSpan);
    scrollContainer.parentNode.insertBefore(toolbar, scrollContainer);

    let overlay = scrollContainer.querySelector('.gantt-select-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'gantt-select-overlay' + (zoom.selectMode ? ' active' : '');
        scrollContainer.appendChild(overlay);

        let selRect = null;
        let startX = 0;

        overlay.addEventListener('mousedown', (e) => {
            if (!zoom.selectMode) return;
            e.preventDefault();
            const rect = overlay.getBoundingClientRect();
            startX = e.clientX - rect.left;
            if (selRect) selRect.remove();
            selRect = document.createElement('div');
            selRect.className = 'gantt-select-rect';
            selRect.style.left = startX + 'px';
            selRect.style.top = '0';
            selRect.style.width = '0';
            selRect.style.height = '100%';
            overlay.appendChild(selRect);
        });

        overlay.addEventListener('mousemove', (e) => {
            if (!selRect) return;
            const rect = overlay.getBoundingClientRect();
            const curX = e.clientX - rect.left;
            const left = Math.min(startX, curX);
            const width = Math.abs(curX - startX);
            selRect.style.left = left + 'px';
            selRect.style.width = width + 'px';
        });

        const finishSelect = (e) => {
            if (!selRect) return;
            const rect = overlay.getBoundingClientRect();
            const curX = e.clientX - rect.left;
            const left = Math.min(startX, curX);
            const width = Math.abs(curX - startX);

            if (width < 10) {
                selRect.remove();
                selRect = null;
                return;
            }

            const wrapper = document.getElementById(wrapperId);
            const timelineEl = wrapper?.querySelector('.gantt-row-timeline');
            if (!timelineEl) {
                selRect.remove();
                selRect = null;
                return;
            }
            const timelineWidth = timelineEl.offsetWidth;

            const currentViewStart = zoom.viewStart !== null ? zoom.viewStart : 0;
            const currentViewEnd = zoom.viewEnd !== null ? zoom.viewEnd : getGanttMakespan(wrapperId);
            const currentViewSpan = currentViewEnd - currentViewStart;

            const timeLeft = currentViewStart + (left / timelineWidth) * currentViewSpan;
            const timeRight = currentViewStart + ((left + width) / timelineWidth) * currentViewSpan;

            const makespan = getGanttMakespan(wrapperId);
            zoom.viewStart = Math.max(0, Math.round(timeLeft));
            zoom.viewEnd = Math.min(makespan, Math.round(timeRight));

            if (zoom.viewEnd - zoom.viewStart < 1) {
                zoom.viewEnd = zoom.viewStart + 1;
            }

            selRect.remove();
            selRect = null;
            zoom.selectMode = false;
            selectBtn.classList.remove('active');
            overlay.classList.remove('active');

            renderFn();
        };

        overlay.addEventListener('mouseup', finishSelect);
        overlay.addEventListener('mouseleave', (e) => {
            if (selRect) finishSelect(e);
        });
    }
}

function getGanttMakespan(wrapperId) {
    const zoom = state.ganttZoom[wrapperId];
    if (!zoom) return 1;
    if (zoom._makespan) return zoom._makespan;
    return 1;
}

function renderCustomGanttChart(schedule, wrapperId) {
    const wrapper = document.getElementById(wrapperId);
    wrapper.innerHTML = '';
    
    if (!schedule || !state.currentInstance) {
        wrapper.innerHTML = '<div class="text-center padding-lg text-muted">暂无重排产数据</div>';
        return;
    }
    
    const numMachines = state.currentInstance.num_machines;
    const ops = schedule.scheduled_ops;
    const sortedOps = [...ops].sort((a, b) => a.start_time - b.start_time);
    const makespan = schedule.makespan || 1;

    if (!state.ganttZoom[wrapperId]) {
        state.ganttZoom[wrapperId] = { viewStart: null, viewEnd: null, selectMode: false };
    }
    const zoom = state.ganttZoom[wrapperId];
    zoom._makespan = makespan;
    if (zoom.viewEnd !== null && zoom.viewEnd > makespan) zoom.viewEnd = makespan;
    if (zoom.viewStart !== null && zoom.viewStart >= makespan) { zoom.viewStart = null; zoom.viewEnd = null; }

    const viewStart = zoom.viewStart !== null ? zoom.viewStart : 0;
    const viewEnd = zoom.viewEnd !== null ? zoom.viewEnd : makespan;
    const viewSpan = viewEnd - viewStart;

    const containerWidth = wrapper.clientWidth || 900;
    const labelWidth = 100;
    const timelineWidth = Math.max(containerWidth - labelWidth - 40, 700);
    const pixelsPerUnit = timelineWidth / viewSpan;
    
    const ruler = document.createElement('div');
    ruler.className = 'gantt-ruler';
    
    const rulerCorner = document.createElement('div');
    rulerCorner.className = 'gantt-ruler-corner';
    ruler.appendChild(rulerCorner);
    
    const rulerTicks = document.createElement('div');
    rulerTicks.className = 'gantt-ruler-ticks';
    ruler.appendChild(rulerTicks);
    
    const tickInterval = Math.max(1, Math.round(viewSpan / 10));
    for (let t = viewStart; t <= viewEnd; t += tickInterval) {
        const tick = document.createElement('div');
        tick.className = 'ruler-tick';
        tick.style.left = `${(t - viewStart) * pixelsPerUnit}px`;
        
        const label = document.createElement('span');
        label.className = 'ruler-tick-label';
        label.textContent = `${t}h`;
        tick.appendChild(label);
        
        rulerTicks.appendChild(tick);
    }
    wrapper.appendChild(ruler);
    
    const jobColors = [
        '#2A62C6', '#EB0A1E', '#0D9488', '#EA580C', '#7C3AED',
        '#F59E0B', '#10B981', '#EC4899', '#6366F1', '#8B5CF6'
    ];
    
    for (let m = 0; m < numMachines; m++) {
        const row = document.createElement('div');
        row.className = 'gantt-row';
        
        const rowLabel = document.createElement('div');
        rowLabel.className = 'gantt-row-label';
        rowLabel.innerHTML = `工位 M${m}`;
        row.appendChild(rowLabel);
        
        const timeline = document.createElement('div');
        timeline.className = 'gantt-row-timeline';
        row.appendChild(timeline);
        
        const machineOps = sortedOps.filter(op => op.machine_id === m);
        
        machineOps.forEach(op => {
            if (op.end_time <= viewStart || op.start_time >= viewEnd) return;

            const block = document.createElement('div');
            block.className = 'gantt-block';
            
            const clampStart = Math.max(op.start_time, viewStart);
            const clampEnd = Math.min(op.end_time, viewEnd);
            const startX = (clampStart - viewStart) * pixelsPerUnit;
            const width = (clampEnd - clampStart) * pixelsPerUnit;
            
            block.style.left = `${startX}px`;
            block.style.width = `${Math.max(width, 2)}px`;
            
            const color = jobColors[op.job_id % jobColors.length];
            block.style.backgroundColor = color;
            
            block.innerHTML = `
                <div class="gantt-block-inner">
                    <span class="gantt-block-title">J${op.job_id}-Op${op.op_id}</span>
                    <span class="gantt-block-time">${op.start_time}-${op.end_time}</span>
                </div>
            `;
            
            block.addEventListener('mouseenter', (e) => {
                const blocks = wrapper.querySelectorAll('.gantt-block');
                blocks.forEach(b => {
                    const titleText = b.querySelector('.gantt-block-title').textContent;
                    const currentJobId = parseInt(titleText.split('-')[0].replace('J', ''));
                    if (currentJobId === op.job_id) {
                        b.classList.add('highlighted');
                    } else {
                        b.classList.add('dimmed');
                    }
                });
            });
            
            block.addEventListener('mouseleave', () => {
                const blocks = wrapper.querySelectorAll('.gantt-block');
                blocks.forEach(b => b.classList.remove('highlighted', 'dimmed'));
            });
            
            timeline.appendChild(block);
        });
        
        wrapper.appendChild(row);
    }

    zoom._schedule = schedule;
    initGanttZoom(wrapperId, () => renderCustomGanttChart(zoom._schedule, wrapperId));
}

async function refreshSchedulesList() {
    if (!state.currentInstanceId) return;
    
    const res = await apiFetch(`${API_BASE}/api/schedules?instance_id=${state.currentInstanceId}`);
    const data = await res.json();
    state.schedules = data.schedules;
    
    refreshSchedulesTable();
    
    if (state.schedules.length > 0 && !state.activeScheduleId) {
        await loadScheduleDetails(state.schedules[state.schedules.length - 1].id);
    }
}

function refreshSchedulesTable() {
    const tbody = document.querySelector('#schedules-table tbody');
    tbody.innerHTML = '';
    
    const normalSchedules = state.schedules.filter(s => !isDynamicSchedule(s.algorithm));
    
    if (normalSchedules.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">尚未生成任何方案。请从左侧选择算法并执行排产计算。</td></tr>';
        return;
    }
    
    normalSchedules.forEach((sched, index) => {
        const tr = document.createElement('tr');
        const isActive = (sched.id === state.activeScheduleId);
        
        if (isActive) {
            tr.classList.add('active-row');
        }
        
        const algoClass = getAlgoBadgeClass(sched.algorithm);
        
        let numOps = 0;
        try {
            const sJson = typeof sched.schedule_json === 'string' ? JSON.parse(sched.schedule_json) : sched.schedule_json;
            if (sJson && sJson.scheduled_ops) {
                numOps = sJson.scheduled_ops.length;
            }
        } catch (e) {
            numOps = 30; // fallback
        }
        
        tr.innerHTML = `
            <td><span class="scheme-token ${isActive ? 'active' : ''}" title="方案ID: #${sched.id}">#${index + 1}</span></td>
            <td><span class="algo-badge ${algoClass}">${sched.algorithm}</span></td>
            <td class="text-center">
                <div class="makespan-value">
                    ${sched.makespan} <span class="makespan-unit">h</span>
                </div>
            </td>
            <td>
                <span class="ops-pill">
                    <span class="ops-dot"></span>
                    ${numOps} 步 <span class="ops-label">(全负荷)</span>
                </span>
            </td>
            <td>
                <span class="time-meta">
                    <svg viewBox="0 0 24 24" class="time-icon"><path d="M11.99 2C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zM12 20c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8zm.5-13H11v6l5.25 3.15.75-1.23-4.5-2.67z"/></svg>
                    ${formatDate(sched.created_at)}
                </span>
            </td>
            <td>
                <div class="btn-group-row">
                    ${isActive ? `
                        <button class="btn-activate active" disabled>
                            <svg viewBox="0 0 24 24" style="width:12px;height:12px;fill:currentColor;"><path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/></svg>
                            当前激活
                        </button>
                    ` : `
                        <button class="btn-activate" onclick="activateSchedule(${sched.id})">
                            <svg viewBox="0 0 24 24" style="width:12px;height:12px;fill:currentColor;"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 14.5v-9l6 4.5-6 4.5z"/></svg>
                            激活看板
                        </button>
                    `}
                    <button class="btn-export-premium" onclick="openExportModal(${sched.id})">
                        <svg viewBox="0 0 24 24" style="width:12px;height:12px;fill:currentColor;"><path d="M19 12v7H5v-7H3v7c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2v-7h-2zm-6 .67l2.59-2.58L17 11.5l-5 5-5-5 1.41-1.41L11 12.67V3h2v9.67z"/></svg>
                        导出
                    </button>
                    <button class="btn-delete-premium" onclick="deleteSchedule(${sched.id})">
                        <svg viewBox="0 0 24 24" style="width:12px;height:12px;fill:currentColor;"><path d="M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z"/></svg>
                        删除
                    </button>
                </div>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

async function activateSchedule(id) {
    await loadScheduleDetails(id);
    showNotification(`已成功在全站激活第 #${id} 号调度决策方案！`, 'success');
    refreshSchedulesTable();
}

async function loadScheduleDetails(id) {
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/schedules/${id}`);
        const data = await res.json();
        
        state.activeScheduleId = data.id;
        state.activeSchedule = JSON.parse(data.schedule_json);
        state.activeSchedule.makespan = data.makespan;
        state.activeSchedule.algorithm = data.algorithm;
        state.activeSchedule.id = data.id;
        
        document.getElementById('gantt-schedule-select').value = id;
        
        if (state.selectedTab === 'kanban-tab') {
            renderGanttChart();
            renderUtilizationChart();
            renderWorktimeStackChart();
        } else if (state.selectedTab === 'overload-tab') {
            renderOverloadDashboard();
        } else if (state.selectedTab === 'multi-obj-tab') {
            renderParetoFrontDashboard();
        }
    } catch (err) {
        console.error(err);
        showNotification("载入方案明细失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function runSchedulingAlgorithm() {
    if (!checkPermission('solve')) return;
    if (!state.currentInstanceId) {
        showNotification("请先在「实例管理」中载入排产工况实例", 'warning');
        return;
    }
    
    const algorithm = document.getElementById('algorithm-select').value;
    const params = getAlgorithmParams();
    
    const solveBtn = document.getElementById('btn-start-solve');
    const solveText = document.getElementById('btn-solve-text');
    const solveLoader = document.getElementById('btn-solve-loader');
    const progressContainer = document.getElementById('solving-progress-container');
    const progressFill = document.getElementById('solving-progress-bar');
    const progressPercent = document.getElementById('solving-progress-percent');
    
    solveBtn.disabled = true;
    solveText.textContent = "精益算力核心计算中...";
    solveLoader.style.display = 'inline-block';
    
    document.getElementById('solve-success-animation').style.display = 'none';
    
    progressContainer.style.display = 'block';
    let progress = 0;
    const interval = setInterval(() => {
        if (progress < 90) {
            progress += Math.floor(Math.random() * 8) + 2;
            if (progress > 90) progress = 90;
            progressFill.style.width = `${progress}%`;
            progressPercent.textContent = `${progress}%`;
        }
    }, 150);
    
    try {
        const res = await apiFetch(`${API_BASE}/api/solve`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                instance_id: state.currentInstanceId,
                algorithm: algorithm,
                params: params
            })
        });
        
        const data = await res.json();
        
        clearInterval(interval);
        progressFill.style.width = `100%`;
        progressPercent.textContent = `100%`;
        
        setTimeout(async () => {
            progressContainer.style.display = 'none';
            solveBtn.disabled = false;
            solveText.textContent = "启动生产线负载均衡排产";
            solveLoader.style.display = 'none';
            
            const banner = document.getElementById('solve-success-animation');
            document.getElementById('success-makespan-title').innerHTML = `调度优化完毕！最佳完工时间: <strong style="color:var(--brand-red)">${data.makespan}</strong> h`;
            banner.style.display = 'flex';
            
            showNotification(`求解成功! 算法: ${data.algorithm}, 完工用时: ${data.makespan}h`, 'success');
            
            await refreshSchedulesList();
            await loadScheduleDetails(data.schedule_id);
            refreshGanttSchedulesDropdown();
        }, 600);
        
    } catch (err) {
        clearInterval(interval);
        progressContainer.style.display = 'none';
        solveBtn.disabled = false;
        solveText.textContent = "启动生产线负载均衡排产";
        solveLoader.style.display = 'none';
        
        console.error(err);
        showNotification("算法排产寻优失败，请检查后端计算模块", 'danger');
    }
}

function renderDynamicAlgorithmParams() {
    const algo = document.getElementById('algorithm-select').value;
    const panel = document.getElementById('algo-params-panel');
    
    if (algo === 'GA') {
        panel.innerHTML = `
            <h5 class="margin-bottom-xs" style="font-weight:700; color:var(--text-secondary)">混合遗传算法参数自适应配置</h5>
            <div class="grid-2col margin-top-sm no-margin">
                <div class="form-group">
                    <label for="ga-pop">进化种群大小 (Pop Size)</label>
                    <input type="number" id="ga-pop" class="form-control" value="80" min="10" max="300">
                </div>
                <div class="form-group">
                    <label for="ga-gen">迭代代数 (Generations)</label>
                    <input type="number" id="ga-gen" class="form-control" value="150" min="10" max="1000">
                </div>
            </div>
            <div class="grid-2col no-margin">
                <div class="form-group">
                    <label for="ga-cross">多点交叉率 (Crossover)</label>
                    <input type="number" id="ga-cross" class="form-control" value="0.8" step="0.05" min="0.4" max="1.0">
                </div>
                <div class="form-group">
                    <label for="ga-mut">启发式变异率 (Mutation)</label>
                    <input type="number" id="ga-mut" class="form-control" value="0.15" step="0.01" min="0.01" max="0.5">
                </div>
            </div>
        `;
    } else if (algo === 'VNS') {
        panel.innerHTML = `
            <h5 class="margin-bottom-xs" style="font-weight:700; color:var(--text-secondary)">变邻域局部多维搜索参数</h5>
            <div class="form-group margin-top-sm">
                <label for="vns-iter">最大邻域迭代极限次数 (Max Iterations)</label>
                <input type="number" id="vns-iter" class="form-control" value="400" min="50" max="3000">
            </div>
        `;
    } else if (algo === 'PPO-Train') {
        panel.innerHTML = `
            <h5 class="margin-bottom-xs" style="font-weight:700; color:var(--text-secondary)">PPO 深度强化学习在线神经网络训练</h5>
            <div class="form-group margin-top-sm">
                <label for="ppo-steps">神经网络训练步数 (Train Steps)</label>
                <input type="number" id="ppo-steps" class="form-control" value="15000" step="5000" min="5000" max="100000">
            </div>
            <p class="text-sm text-muted">提示: 在线强化学习神经网络训练开销较大，系统将在后台自动加载稳定基线(Stable Baselines 3)进行网络拟合。</p>
        `;
    } else {
        panel.innerHTML = '<p class="text-muted text-sm">此启发式规则无需复杂迭代参数，自适应匹配生产工序时间。</p>';
    }
}

function getAlgorithmParams() {
    const algo = document.getElementById('algorithm-select').value;
    if (algo === 'GA') {
        return {
            pop_size: parseInt(document.getElementById('ga-pop').value),
            generations: parseInt(document.getElementById('ga-gen').value),
            crossover_rate: parseFloat(document.getElementById('ga-cross').value),
            mutation_rate: parseFloat(document.getElementById('ga-mut').value)
        };
    } else if (algo === 'VNS') {
        return {
            max_iterations: parseInt(document.getElementById('vns-iter').value)
        };
    } else if (algo === 'PPO-Train') {
        return {
            total_timesteps: parseInt(document.getElementById('ppo-steps').value)
        };
    }
    return {};
}


function refreshGanttSchedulesDropdown() {
    const selects = [
        document.getElementById('gantt-schedule-select'),
        document.getElementById('urgent-base-schedule'),
        document.getElementById('failure-base-schedule'),
        document.getElementById('combined-base-schedule')
    ];
    
    const normalSchedules = state.schedules.filter(s => !isDynamicSchedule(s.algorithm));
    
    selects.forEach(select => {
        if (!select) return;
        select.innerHTML = '';
        if (normalSchedules.length === 0) {
            select.innerHTML = '<option value="" disabled selected>暂无方案可用</option>';
            return;
        }
        normalSchedules.forEach(sched => {
            const option = document.createElement('option');
            option.value = sched.id;
            option.textContent = `#${sched.id} - ${sched.algorithm} (Makespan: ${sched.makespan}h)`;
            select.appendChild(option);
        });
        if (state.activeScheduleId && !isDynamicSchedule(state.activeSchedule.algorithm)) {
            select.value = state.activeScheduleId;
        }
    });
}

function renderGanttChart() {
    const wrapper = document.getElementById('gantt-chart-wrapper');
    wrapper.innerHTML = '';
    
    if (!state.activeSchedule || !state.currentInstance) {
        wrapper.innerHTML = '<div class="text-center padding-lg text-muted">请先载入实例并选择方案以渲染甘特看板</div>';
        return;
    }
    
    const numMachines = state.currentInstance.num_machines;
    const schedule = state.activeSchedule;
    const ops = schedule.scheduled_ops;
    const makespan = schedule.makespan || 1;
    
    const statsContainer = document.getElementById('gantt-summary-stats');
    const uScores = computeWorkstationLoadMetrics(schedule, numMachines);
    const avgU = uScores.reduce((sum, x) => sum + x.utilization, 0) / numMachines;
    
    const uVals = uScores.map(x => x.utilization);
    const meanU = uVals.reduce((sum, x) => sum + x, 0) / numMachines;
    const variance = uVals.reduce((sum, x) => sum + Math.pow(x - meanU, 2), 0) / numMachines;
    const stdDev = Math.sqrt(variance);
    const cv = meanU > 0 ? stdDev / meanU : 1;
    const balanceScore = Math.max(0, 100 * (1 - cv));
    
    statsContainer.innerHTML = `
        <div class="gantt-stat-card">
            <span class="gantt-stat-label">完工效率 (Makespan)</span>
            <span class="gantt-stat-val makespan-highlight">${makespan} h</span>
        </div>
        <div class="gantt-stat-card">
            <span class="gantt-stat-label">工位平均负荷</span>
            <span class="gantt-stat-val" style="color:var(--color-green)">${avgU.toFixed(1)}%</span>
        </div>
        <div class="gantt-stat-card">
            <span class="gantt-stat-label">负载均衡度 </span>
            <span class="gantt-stat-val" style="color:var(--color-purple)">${balanceScore.toFixed(1)}%</span>
        </div>
    `;

    if (!state.ganttZoom['gantt-chart-wrapper']) {
        state.ganttZoom['gantt-chart-wrapper'] = { viewStart: null, viewEnd: null, selectMode: false };
    }
    const zoom = state.ganttZoom['gantt-chart-wrapper'];
    zoom._makespan = makespan;
    if (zoom.viewEnd !== null && zoom.viewEnd > makespan) zoom.viewEnd = makespan;
    if (zoom.viewStart !== null && zoom.viewStart >= makespan) { zoom.viewStart = null; zoom.viewEnd = null; }

    const viewStart = zoom.viewStart !== null ? zoom.viewStart : 0;
    const viewEnd = zoom.viewEnd !== null ? zoom.viewEnd : makespan;
    const viewSpan = viewEnd - viewStart;
    
    const containerWidth = wrapper.clientWidth || 900;
    const labelWidth = 100;
    const timelineWidth = Math.max(containerWidth - labelWidth - 40, 700);
    const pixelsPerUnit = timelineWidth / viewSpan;
    
    const ruler = document.createElement('div');
    ruler.className = 'gantt-ruler';
    
    const rulerCorner = document.createElement('div');
    rulerCorner.className = 'gantt-ruler-corner';
    ruler.appendChild(rulerCorner);
    
    const rulerTicks = document.createElement('div');
    rulerTicks.className = 'gantt-ruler-ticks';
    ruler.appendChild(rulerTicks);
    
    const tickInterval = Math.max(1, Math.round(viewSpan / 10));
    for (let t = viewStart; t <= viewEnd; t += tickInterval) {
        const tick = document.createElement('div');
        tick.className = 'ruler-tick';
        tick.style.left = `${(t - viewStart) * pixelsPerUnit}px`;
        
        const label = document.createElement('span');
        label.className = 'ruler-tick-label';
        label.textContent = `${t}h`;
        tick.appendChild(label);
        
        rulerTicks.appendChild(tick);
    }
    wrapper.appendChild(ruler);
    
    const jobColors = [
        '#2A62C6', '#EB0A1E', '#0D9488', '#EA580C', '#7C3AED',
        '#F59E0B', '#10B981', '#EC4899', '#6366F1', '#8B5CF6'
    ];
    
    for (let m = 0; m < numMachines; m++) {
        const row = document.createElement('div');
        row.className = 'gantt-row';
        
        const rowLabel = document.createElement('div');
        rowLabel.className = 'gantt-row-label';
        rowLabel.innerHTML = `工位 M${m}`;
        row.appendChild(rowLabel);
        
        const timeline = document.createElement('div');
        timeline.className = 'gantt-row-timeline';
        row.appendChild(timeline);
        
        const machineOps = ops.filter(op => op.machine_id === m);
        
        machineOps.forEach(op => {
            if (op.end_time <= viewStart || op.start_time >= viewEnd) return;

            const block = document.createElement('div');
            block.className = 'gantt-block';
            
            const clampStart = Math.max(op.start_time, viewStart);
            const clampEnd = Math.min(op.end_time, viewEnd);
            const startX = (clampStart - viewStart) * pixelsPerUnit;
            const width = (clampEnd - clampStart) * pixelsPerUnit;
            
            block.style.left = `${startX}px`;
            block.style.width = `${Math.max(width, 2)}px`;
            
            const color = jobColors[op.job_id % jobColors.length];
            block.style.backgroundColor = color;
            
            block.innerHTML = `
                <div class="gantt-block-inner">
                    <span class="gantt-block-title">J${op.job_id}-Op${op.op_id}</span>
                    <span class="gantt-block-time">${op.start_time}-${op.end_time}</span>
                </div>
            `;
            
            block.addEventListener('mouseenter', (e) => highlightJobBlocks(op.job_id, op, e));
            block.addEventListener('mouseleave', () => clearJobBlocksHighlight());
            
            timeline.appendChild(block);
        });
        
        wrapper.appendChild(row);
    }

    initGanttZoom('gantt-chart-wrapper', renderGanttChart);
}

function highlightJobBlocks(jobId, op, e) {
    const blocks = document.querySelectorAll('.gantt-block');
    blocks.forEach(block => {
        const titleText = block.querySelector('.gantt-block-title').textContent;
        const currentJobId = parseInt(titleText.split('-')[0].replace('J', ''));
        
        if (currentJobId === jobId) {
            block.classList.add('highlighted');
        } else {
            block.classList.add('dimmed');
        }
    });
    
    const tooltip = document.getElementById('gantt-tooltip');
    const duration = op.end_time - op.start_time;
    
    tooltip.innerHTML = `
        <h5>混流生产任务详情 (J${op.job_id})</h5>
        <p>工件代号: <strong>Job #${op.job_id}</strong></p>
        <p>装配工序: <strong>第 ${op.op_id} 序 (Op ${op.op_id})</strong></p>
        <p>指定工位: <strong>工位 M${op.machine_id}</strong></p>
        <p>时间跨度: <strong>${op.start_time}h 至 ${op.end_time}h</strong></p>
        <p>装配时长: <strong>${duration} h</strong></p>
    `;
    
    tooltip.style.display = 'block';
    
    const rect = e.target.closest('.gantt-block').getBoundingClientRect();
    const tooltipWidth = tooltip.offsetWidth;
    const tooltipHeight = tooltip.offsetHeight;
    
    let tipLeft = rect.right + 8;
    if (tipLeft + tooltipWidth > window.innerWidth) {
        tipLeft = rect.left - tooltipWidth - 8;
    }
    let tipTop = rect.top + rect.height / 2 - tooltipHeight / 2;
    if (tipTop < 4) tipTop = 4;
    if (tipTop + tooltipHeight > window.innerHeight) {
        tipTop = window.innerHeight - tooltipHeight - 4;
    }
    
    tooltip.style.left = `${tipLeft}px`;
    tooltip.style.top = `${tipTop}px`;
}

function clearJobBlocksHighlight() {
    const blocks = document.querySelectorAll('.gantt-block');
    blocks.forEach(block => {
        block.classList.remove('highlighted', 'dimmed');
    });
    document.getElementById('gantt-tooltip').style.display = 'none';
}

function renderProcessRoutingDetails() {
    const container = document.getElementById('routing-details-container');
    container.innerHTML = '';
    
    if (!state.currentInstance) return;
    
    state.currentInstance.jobs.forEach(job => {
        const card = document.createElement('div');
        card.className = 'routing-job-card animate-fade';
        
        let opsHtml = '';
        job.operations.forEach(op => {
            const compatList = Object.entries(op.eligible_machines)
                .map(([m, t]) => `M${m}:${t}h`)
                .join(' | ');
            opsHtml += `
                <div class="routing-op-item">
                    <span class="op-label">工序-${op.op_id}</span>
                    <span class="op-vals">[${compatList}]</span>
                </div>
            `;
        });
        
        card.innerHTML = `
            <div class="routing-job-header">
                <span>混流工件 - JOB #${job.job_id}</span>
                <span class="badge">${job.operations.length} 道工艺</span>
            </div>
            ${opsHtml}
        `;
        container.appendChild(card);
    });
}


function renderUtilizationChart() {
    const chartDom = document.getElementById('machine-util-chart');
    if (state.charts.utilization) {
        state.charts.utilization.dispose();
    }
    
    if (!state.activeSchedule || !state.currentInstance) return;
    
    const numMachines = state.currentInstance.num_machines;
    const metrics = computeWorkstationLoadMetrics(state.activeSchedule, numMachines);
    
    const mNames = metrics.map(x => `M${x.machine_id}`);
    const uVals = metrics.map(x => parseFloat(x.utilization.toFixed(1)));
    
    const chart = echarts.init(chartDom);
    state.charts.utilization = chart;
    
    const option = {
        tooltip: {
            trigger: 'axis',
            formatter: '{b} 饱和率: {c}%',
            axisPointer: { type: 'shadow' }
        },
        grid: { left: '4%', right: '4%', bottom: '8%', top: '10%', containLabel: true },
        xAxis: {
            type: 'category',
            data: mNames,
            axisLine: { lineStyle: { color: '#86909C' } }
        },
        yAxis: {
            type: 'value',
            max: 100,
            axisLabel: { formatter: '{value}%' },
            splitLine: { lineStyle: { color: '#E6ECF4' } }
        },
        series: [{
            data: uVals,
            type: 'bar',
            barWidth: '40%',
            itemStyle: {
                color: function(params) {
                    const idx = params.dataIndex;
                    const m = metrics[idx];
                    if (m.status === 'critical') return '#DC2626';
                    if (m.status === 'warning') return '#EA580C';
                    return '#0D9488';
                },
                borderRadius: [4, 4, 0, 0]
            }
        }]
    };
    
    chart.setOption(option);
}

function renderWorktimeStackChart() {
    const chartDom = document.getElementById('worktime-stack-chart');
    if (state.charts.worktimeStack) {
        state.charts.worktimeStack.dispose();
    }
    
    if (!state.activeSchedule || !state.currentInstance) return;
    
    const numMachines = state.currentInstance.num_machines;
    const metrics = computeWorkstationLoadMetrics(state.activeSchedule, numMachines);
    
    const mNames = metrics.map(x => `M${x.machine_id}`);
    const workTimes = metrics.map(x => x.work_time);
    const idleTimes = metrics.map(x => x.idle_time);
    
    const chart = echarts.init(chartDom);
    state.charts.worktimeStack = chart;
    
    const option = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: '4%', right: '4%', bottom: '8%', top: '10%', containLabel: true },
        xAxis: {
            type: 'category',
            data: mNames,
            axisLine: { lineStyle: { color: '#86909C' } }
        },
        yAxis: {
            type: 'value',
            name: '累计时间 (h)',
            splitLine: { lineStyle: { color: '#E6ECF4' } }
        },
        series: [
            {
                name: '实际装配工时',
                type: 'bar',
                stack: 'load',
                emphasis: { focus: 'series' },
                data: workTimes,
                itemStyle: {
                    color: function(params) {
                        const m = metrics[params.dataIndex];
                        if (m.status === 'critical') return '#DC2626';
                        if (m.status === 'warning') return '#EA580C';
                        return '#0D9488';
                    },
                    borderRadius: [0, 0, 0, 0]
                }
            },
            {
                name: '空闲等待工时',
                type: 'bar',
                stack: 'load',
                emphasis: { focus: 'series' },
                data: idleTimes,
                itemStyle: { color: '#2A62C6', borderRadius: [4, 4, 0, 0] }
            }
        ]
    };
    
    chart.setOption(option);
}


function renderOverloadDashboard() {
    if (!state.activeSchedule || !state.currentInstance) return;
    
    const numMachines = state.currentInstance.num_machines;
    const metrics = computeWorkstationLoadMetrics(state.activeSchedule, numMachines);
    
    const critical = metrics.filter(m => m.status === 'critical').length;
    const warning = metrics.filter(m => m.status === 'warning').length;
    const normal = metrics.filter(m => m.status === 'normal').length;
    
    document.getElementById('overload-total-m').textContent = numMachines;
    document.getElementById('overload-critical-count').textContent = critical;
    document.getElementById('overload-warning-count').textContent = warning;
    document.getElementById('overload-normal-count').textContent = normal;
    
    renderOverloadEChart(metrics);
    
    renderOverloadLedgerTable(metrics);
    
    render负载均衡ExpertAdvice(metrics);
}

function renderOverloadEChart(metrics) {
    const chartDom = document.getElementById('overload-bar-chart');
    if (state.charts.overload) {
        state.charts.overload.dispose();
    }
    
    const chart = echarts.init(chartDom);
    state.charts.overload = chart;
    
    const mNames = metrics.map(x => `工位 M${x.machine_id}`);
    const maxContinuous = metrics.map(x => x.max_continuous);
    
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: { type: 'shadow' },
            formatter: function(params) {
                const p = params[0];
                return `${p.name}<br/>最大连续工时: <strong>${p.value}h</strong>`;
            }
        },
        grid: { left: '4%', right: '4%', bottom: '8%', top: '10%', containLabel: true },
        xAxis: {
            type: 'category',
            data: mNames,
            axisLine: { lineStyle: { color: '#86909C' } }
        },
        yAxis: {
            type: 'value',
            name: '最大连续工时 (h)',
            splitLine: { lineStyle: { color: '#E6ECF4' } }
        },
        series: [{
            name: '最大连续工时',
            type: 'bar',
            barWidth: '40%',
            data: maxContinuous,
            itemStyle: {
                color: function(params) {
                    const m = metrics[params.dataIndex];
                    if (m.status === 'critical') return '#DC2626';
                    if (m.status === 'warning') return '#EA580C';
                    return '#0D9488';
                },
                borderRadius: [4, 4, 0, 0]
            },
            label: {
                show: true,
                position: 'top',
                formatter: '{c}h',
                fontSize: 11,
                color: '#5A6270'
            },
            markLine: {
                silent: true,
                lineStyle: { color: '#EA580C', type: 'dashed', width: 2 },
                data: [
                    { yAxis: 24, name: '重负荷线(24h)' },
                    { yAxis: 48, name: '超负荷线(48h)', lineStyle: { color: '#DC2626', type: 'dashed', width: 2 } }
                ]
            }
        }]
    };
    
    chart.setOption(option);
}

function renderOverloadLedgerTable(metrics) {
    const tbody = document.querySelector('#overload-ledger-table tbody');
    tbody.innerHTML = '';
    
    metrics.forEach(m => {
        const tr = document.createElement('tr');
        
        let statusBadge = '';
        let progressColor = '';
        
        if (m.status === 'critical') {
            statusBadge = '<span class="overload-badge-pill critical"><span class="overload-indicator-dot critical"></span>超负荷</span>';
            progressColor = 'var(--color-red)';
        } else if (m.status === 'warning') {
            statusBadge = '<span class="overload-badge-pill warning"><span class="overload-indicator-dot warning"></span>重负荷</span>';
            progressColor = 'var(--color-orange)';
        } else {
            statusBadge = '<span class="overload-badge-pill normal"><span class="overload-indicator-dot normal"></span>良好均衡</span>';
            progressColor = 'var(--color-green)';
        }
        
        tr.innerHTML = `
            <td><strong>工位 M${m.machine_id}</strong></td>
            <td>${statusBadge}</td>
            <td><strong class="color-red">${m.work_time} h</strong></td>
            <td><strong>${m.max_continuous} h</strong></td>
            <td>${m.idle_time} h</td>
            <td>${m.num_ops} 步</td>
            <td><strong>${m.utilization.toFixed(1)}%</strong></td>
            <td>
                <div class="ledger-progress-bg">
                    <div class="ledger-progress-fill" style="width: ${m.utilization}%; background-color: ${progressColor}"></div>
                </div>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

function render负载均衡ExpertAdvice(metrics) {
    const box = document.getElementById('expert-advisor-box');
    box.innerHTML = '';
    
    const overloaded = metrics.filter(m => m.status === 'critical');
    const heavyLoaded = metrics.filter(m => m.status === 'warning');
    const underloaded = metrics.filter(m => m.utilization < 40);
    
    if (overloaded.length === 0 && heavyLoaded.length === 0) {
        box.innerHTML = `
            <div class="advisor-item system-good animate-fade">
                <div class="advisor-icon"></div>
                <div class="advisor-content">
                    <h5>装配线负载均衡指标达标</h5>
                    <p>当前激活方案下没有发现超负荷或重负荷工位，各工位饱合率在良性节拍区间以内。生产节拍(Takt Time)平稳，没有发生Andon停机隐患。</p>
                    <span class="advisor-suggest-pill">产线负载均衡达成率高</span>
                </div>
            </div>
        `;
        return;
    }
    
    overloaded.forEach(m => {
        const item = document.createElement('div');
        item.className = 'advisor-item system-danger animate-fade';
        
        let candidateStr = 'M0, M2';
        if (underloaded.length > 0) {
            candidateStr = underloaded.map(u => `M${u.machine_id}`).join(', ');
        }
        
        item.innerHTML = `
            <div class="advisor-icon"></div>
            <div class="advisor-content">
                <h5>装配工位 M${m.machine_id} 超负荷Andon警报</h5>
                <p>该工位最大连续工作时间已达 <strong class="color-red">${m.max_continuous}h</strong>，已跨越48h安全红线！存在严重的半成品(WIP)积压停线隐患。</p>
                <p class="text-sm text-secondary"><strong>建议优化方案</strong>: 尝试调整装配线工艺分派。工艺卡中可分派工位包含 <strong>${candidateStr}</strong>，可使用【混合遗传算法(GA)】设置更大代数，或调节【负载均衡权重】提高整体负荷均衡度来消除此瓶颈点。</p>
                <span class="advisor-suggest-pill">瓶颈过载预警</span>
            </div>
        `;
        box.appendChild(item);
    });
    
    heavyLoaded.forEach(m => {
        const item = document.createElement('div');
        item.className = 'advisor-item system-warning animate-fade';
        
        let candidateStr = 'M0, M2';
        if (underloaded.length > 0) {
            candidateStr = underloaded.map(u => `M${u.machine_id}`).join(', ');
        }
        
        item.innerHTML = `
            <div class="advisor-icon"></div>
            <div class="advisor-content">
                <h5>装配工位 M${m.machine_id} 重负荷预警</h5>
                <p>该工位最大连续工作时间为 <strong class="color-orange">${m.max_continuous}h</strong>，处于24~48h重负荷区间。虽未突破红色警戒线，但持续重负荷可能导致节拍漂移、在制品堆积及操作员疲劳。建议进行预防性负载均衡调整。</p>
                <p class="text-sm text-secondary"><strong>建议优化方案</strong>: 可考虑将部分工序分流至低负荷工位 <strong>${candidateStr}</strong>，或使用【变邻域搜索(VNS)】进一步优化工序分配，提升负载均衡负载均衡度。</p>
                <span class="advisor-suggest-pill" style="background:var(--color-orange-light, #FFF7ED); color:var(--color-orange);">预防性负载均衡建议</span>
            </div>
        `;
        box.appendChild(item);
    });
}

function computeWorkstationLoadMetrics(schedule, numMachines) {
    const makespan = schedule.makespan || 1;
    const ops = schedule.scheduled_ops;
    
    const loads = [];
    for (let m = 0; m < numMachines; m++) {
        const mOps = ops.filter(op => op.machine_id === m);
        const workTime = mOps.reduce((sum, op) => sum + (op.end_time - op.start_time), 0);
        
        const sortedOps = [...mOps].sort((a, b) => a.start_time - b.start_time);
        let maxContinuous = 0;
        if (sortedOps.length > 0) {
            let segStart = sortedOps[0].start_time;
            let segEnd = sortedOps[0].end_time;
            for (let i = 1; i < sortedOps.length; i++) {
                if (sortedOps[i].start_time <= segEnd) {
                    segEnd = Math.max(segEnd, sortedOps[i].end_time);
                } else {
                    maxContinuous = Math.max(maxContinuous, segEnd - segStart);
                    segStart = sortedOps[i].start_time;
                    segEnd = sortedOps[i].end_time;
                }
            }
            maxContinuous = Math.max(maxContinuous, segEnd - segStart);
        }
        
        const utilization = (workTime / makespan) * 100;
        const idleTime = makespan - workTime;
        
        let status = 'normal';
        if (maxContinuous > 48) status = 'critical';
        else if (maxContinuous > 24) status = 'warning';
        
        loads.push({
            machine_id: m,
            work_time: workTime,
            max_continuous: maxContinuous,
            idle_time: idleTime,
            num_ops: mOps.length,
            utilization: utilization,
            status: status
        });
    }
    return loads;
}


function renderParetoFrontDashboard() {
    if (state.schedules.length === 0 || !state.currentInstance) return;
    
    const numMachines = state.currentInstance.num_machines;
    
    const normalSchedules = state.schedules.filter(s => !isDynamicSchedule(s.algorithm));
    if (normalSchedules.length === 0) return;
    
    const chartData = normalSchedules.map(sched => {
        const scheduleObj = JSON.parse(sched.schedule_json);
        scheduleObj.makespan = sched.makespan;
        
        const uScores = computeWorkstationLoadMetrics(scheduleObj, numMachines);
        const uVals = uScores.map(x => x.utilization);
        
        const meanU = uVals.reduce((sum, x) => sum + x, 0) / numMachines;
        const variance = uVals.reduce((sum, x) => sum + Math.pow(x - meanU, 2), 0) / numMachines;
        const stdDev = Math.sqrt(variance);
        const cv = meanU > 0 ? stdDev / meanU : 1;
        const balanceScore = Math.max(0, 100 * (1 - cv));
        
        const maxContinuousVals = uScores.map(x => x.max_continuous);
        const maxContMax = Math.max(...maxContinuousVals);
        const loadSafetyScore = Math.max(0, 100 * (1 - maxContMax / 72));
        
        return {
            id: sched.id,
            algorithm: sched.algorithm,
            makespan: sched.makespan,
            balanceScore: parseFloat(balanceScore.toFixed(1)),
            loadSafetyScore: parseFloat(loadSafetyScore.toFixed(1)),
            avgUtil: parseFloat((uVals.reduce((sum, x) => sum + x, 0) / numMachines).toFixed(1)),
            maxSpread: parseFloat((Math.max(...uVals) - Math.min(...uVals)).toFixed(1)),
            schedRaw: sched
        };
    });
    
    renderParetoScatterChart(chartData);
    
    updateOptimizationWeightValues(chartData);
    
    renderMultiObjectiveGridTable(chartData);
}

function renderParetoScatterChart(chartData) {
    const chartDom = document.getElementById('pareto-scatter-chart');
    if (state.charts.pareto) {
        state.charts.pareto.dispose();
    }
    
    const chart = echarts.init(chartDom);
    state.charts.pareto = chart;
    
    const scatterSeries = chartData.map(d => {
        const isActive = d.id === state.activeScheduleId;
        return {
            name: `${d.algorithm} (#${d.id})`,
            type: 'scatter',
            data: [[d.makespan, d.balanceScore, d.id]],
            symbolSize: isActive ? 28 : 18,
            itemStyle: {
                color: isActive ? '#EB0A1E' : '#2A62C6',
                borderWidth: isActive ? 4 : 0,
                borderColor: '#FFF',
                shadowBlur: 10,
                shadowColor: 'rgba(0, 0, 0, 0.2)'
            },
            label: {
                show: true,
                formatter: d.algorithm,
                position: 'top',
                color: '#1E232A',
                fontWeight: 'bold'
            }
        };
    });
    
    const option = {
        tooltip: {
            trigger: 'item',
            formatter: function(params) {
                const info = chartData.find(d => d.id === params.data[2]);
                return `
                    <div style="font-weight:700; color:var(--brand-red)">方案 #${info.id} (${info.algorithm})</div>
                    <div class="divider" style="margin:6px 0"></div>
                    完工时间: <strong>${info.makespan}h</strong> (越小越好)<br>
                    负载均衡均衡度: <strong>${info.balanceScore}%</strong> (越大越好)<br>
                    负荷安全度: <strong>${info.loadSafetyScore}%</strong> (越大越好)<br>
                    工位平均负荷: <strong>${info.avgUtil}%</strong>
                `;
            }
        },
        grid: { left: '5%', right: '5%', bottom: '10%', top: '10%', containLabel: true },
        xAxis: {
            name: '完工时间 Makespan (h) [越左越好]',
            nameLocation: 'middle',
            nameGap: 30,
            type: 'value',
            splitLine: { lineStyle: { color: '#E6ECF4' } }
        },
        yAxis: {
            name: '平准均衡 负载均衡 (%) [越上越好]',
            type: 'value',
            min: 0,
            max: 100,
            splitLine: { lineStyle: { color: '#E6ECF4' } }
        },
        series: scatterSeries
    };
    
    chart.on('click', function (params) {
        if (params.data && params.data[2]) {
            activateSchedule(params.data[2]);
        }
    });
    
    chart.setOption(option);
}

function updateOptimizationWeightValues(precalcData) {
    const data = precalcData || getPrecalculatedMultiObjStats();
    if (data.length === 0) return;
    
    const wM = state.weightMakespan;
    const wB = state.weightBalance;
    const wL = state.weightLoad;
    const wSum = wM + wB + wL || 1;
    
    const normWM = wM / wSum;
    const normWB = wB / wSum;
    const normWL = wL / wSum;
    
    document.getElementById('weight-makespan-val').textContent = `${Math.round(normWM * 100)}%`;
    document.getElementById('weight-balance-val').textContent = `${Math.round(normWB * 100)}%`;
    document.getElementById('weight-load-val').textContent = `${Math.round(normWL * 100)}%`;
    
    const makespans = data.map(d => d.makespan);
    const maxMakespan = Math.max(...makespans) || 1;
    
    let bestScore = -1;
    let recommended = null;
    
    data.forEach(d => {
        const normMakespan = 1 - (d.makespan / maxMakespan);
        const normBalance = d.balanceScore / 100;
        const normLoad = d.loadSafetyScore / 100;
        
        const compositeScore = normWM * normMakespan + normWB * normBalance + normWL * normLoad;
        d.compositeScoreVal = parseFloat((compositeScore * 100).toFixed(1));
        
        if (d.compositeScoreVal > bestScore) {
            bestScore = d.compositeScoreVal;
            recommended = d;
        }
    });
    
    if (recommended) {
        document.getElementById('recom-algo-name').textContent = `${recommended.algorithm} (#${recommended.id})`;
        document.getElementById('recom-makespan').textContent = `${recommended.makespan}h`;
        document.getElementById('recom-balance').textContent = `${recommended.balanceScore}%`;
        document.getElementById('recom-load').textContent = `${recommended.loadSafetyScore}%`;
        document.getElementById('recom-total-score').textContent = `${recommended.compositeScoreVal} 分`;
        
        document.getElementById('btn-activate-recom').onclick = () => activateSchedule(recommended.id);
    }
}

function renderMultiObjectiveGridTable(data) {
    const tbody = document.querySelector('#multi-obj-matrix-table tbody');
    tbody.innerHTML = '';
    
    data.forEach(d => {
        const tr = document.createElement('tr');
        if (d.id === state.activeScheduleId) {
            tr.style.backgroundColor = 'rgba(124, 58, 237, 0.05)';
        }
        
        tr.innerHTML = `
            <td><strong>#${d.id} - ${d.algorithm}</strong></td>
            <td>${d.makespan} h</td>
            <td><strong class="color-purple">${d.balanceScore}%</strong></td>
            <td><strong style="color:#0D9488">${d.loadSafetyScore}%</strong></td>
            <td>${d.avgUtil}%</td>
            <td>${d.maxSpread}h</td>
            <td><span class="badge" style="background-color:var(--color-purple-light); color:var(--color-purple); font-weight:700">${d.compositeScoreVal !== undefined ? d.compositeScoreVal : '--'} 分</span></td>
        `;
        tbody.appendChild(tr);
    });
}

function getPrecalculatedMultiObjStats() {
    if (!state.currentInstance) return [];
    const numMachines = state.currentInstance.num_machines;
    
    const normalSchedules = state.schedules.filter(s => !isDynamicSchedule(s.algorithm));
    
    return normalSchedules.map(sched => {
        const scheduleObj = JSON.parse(sched.schedule_json);
        scheduleObj.makespan = sched.makespan;
        
        const uScores = computeWorkstationLoadMetrics(scheduleObj, numMachines);
        const uVals = uScores.map(x => x.utilization);
        
        const meanU = uVals.reduce((sum, x) => sum + x, 0) / numMachines;
        const variance = uVals.reduce((sum, x) => sum + Math.pow(x - meanU, 2), 0) / numMachines;
        const stdDev = Math.sqrt(variance);
        const cv = meanU > 0 ? stdDev / meanU : 1;
        const balanceScore = Math.max(0, 100 * (1 - cv));
        
        const maxContinuousVals = uScores.map(x => x.max_continuous);
        const maxContMax = Math.max(...maxContinuousVals);
        const loadSafetyScore = Math.max(0, 100 * (1 - maxContMax / 72));
        
        return {
            id: sched.id,
            algorithm: sched.algorithm,
            makespan: sched.makespan,
            balanceScore: parseFloat(balanceScore.toFixed(1)),
            loadSafetyScore: parseFloat(loadSafetyScore.toFixed(1)),
            avgUtil: parseFloat((uVals.reduce((sum, x) => sum + x, 0) / numMachines).toFixed(1)),
            maxSpread: parseFloat((Math.max(...uVals) - Math.min(...uVals)).toFixed(1)),
            schedRaw: sched
        };
    });
}

function activateRecommendedSchedule() {
}


function refreshDynamicSchedulesDropdown() {
    refreshGanttSchedulesDropdown();
}

function getJobOptionsHtml() {
    if (!state.currentInstance || !state.currentInstance.jobs) return '';
    return state.currentInstance.jobs.map((j, i) => 
        `<option value="${i}">工件 ${i} (${j.operations ? j.operations.length : 0} 道工序)</option>`
    ).join('');
}

function getMachineOptionsHtml() {
    if (!state.currentInstance) return '';
    let html = '';
    for (let m = 0; m < state.currentInstance.num_machines; m++) {
        html += `<option value="${m}">工位 M${m}</option>`;
    }
    return html;
}

let urgentRowCounter = 0;
let failureRowCounter = 0;

function addUrgentOrderRow(containerId) {
    const container = document.getElementById(containerId);
    const rowId = `urgent-row-${++urgentRowCounter}`;
    const jobOptions = getJobOptionsHtml();
    
    const row = document.createElement('div');
    row.id = rowId;
    row.className = 'dynamic-entry-row';
    row.style.cssText = 'display:flex;gap:8px;align-items:flex-end;margin-bottom:8px;padding:8px;background:var(--color-bg-alt, #f8f9fa);border-radius:6px;border:1px solid var(--color-border, #e0e0e0);';
    row.innerHTML = `
        <div style="flex:1;">
            <label style="font-size:12px;color:var(--color-text-secondary);">工件类型</label>
            <select class="form-control urgent-job-type" style="font-size:13px;">${jobOptions}</select>
        </div>
        <div style="flex:1;">
            <label style="font-size:12px;color:var(--color-text-secondary);">插单时间点(h)</label>
            <input type="number" class="form-control urgent-event-time" value="10" min="0" max="999" style="font-size:13px;">
        </div>
        <button type="button" class="btn btn-sm" style="background:var(--color-red-light, #ffe0e0);color:var(--color-red, #d32f2f);padding:4px 10px;font-size:12px;white-space:nowrap;" onclick="this.parentElement.remove()">✕ 移除</button>
    `;
    container.appendChild(row);
}

function addFailureEntryRow(containerId) {
    const container = document.getElementById(containerId);
    const rowId = `failure-row-${++failureRowCounter}`;
    const machineOptions = getMachineOptionsHtml();
    
    const row = document.createElement('div');
    row.id = rowId;
    row.className = 'dynamic-entry-row';
    row.style.cssText = 'display:flex;gap:8px;align-items:flex-end;margin-bottom:8px;padding:8px;background:var(--color-bg-alt, #f8f9fa);border-radius:6px;border:1px solid var(--color-border, #e0e0e0);';
    row.innerHTML = `
        <div style="flex:1;">
            <label style="font-size:12px;color:var(--color-text-secondary);">故障工位</label>
            <select class="form-control failure-machine-id" style="font-size:13px;">${machineOptions}</select>
        </div>
        <div style="flex:1;">
            <label style="font-size:12px;color:var(--color-text-secondary);">故障起始时间(h)</label>
            <input type="number" class="form-control failure-event-time" value="10" min="0" max="999" style="font-size:13px;">
        </div>
        <div style="flex:1;">
            <label style="font-size:12px;color:var(--color-text-secondary);">修复用时(h)</label>
            <input type="number" class="form-control failure-repair-duration" value="10" min="1" max="999" style="font-size:13px;">
        </div>
        <button type="button" class="btn btn-sm" style="background:var(--color-red-light, #ffe0e0);color:var(--color-red, #d32f2f);padding:4px 10px;font-size:12px;white-space:nowrap;" onclick="this.parentElement.remove()">✕ 移除</button>
    `;
    container.appendChild(row);
}

function collectUrgentOrders(containerId) {
    const container = document.getElementById(containerId);
    const rows = container.querySelectorAll('.dynamic-entry-row');
    const orders = [];
    rows.forEach(row => {
        const jobType = parseInt(row.querySelector('.urgent-job-type').value);
        const eventTime = parseInt(row.querySelector('.urgent-event-time').value);
        orders.push({ job_type: jobType, event_time: eventTime });
    });
    return orders;
}

function collectFailureEntries(containerId) {
    const container = document.getElementById(containerId);
    const rows = container.querySelectorAll('.dynamic-entry-row');
    const entries = [];
    rows.forEach(row => {
        const machineId = parseInt(row.querySelector('.failure-machine-id').value);
        const failureTime = parseInt(row.querySelector('.failure-event-time').value);
        const repairDuration = parseInt(row.querySelector('.failure-repair-duration').value);
        entries.push({ machine_id: machineId, failure_time: failureTime, repair_duration: repairDuration });
    });
    return entries;
}

async function submitDynamicUrgentJob() {
    if (!checkPermission('dynamic_event')) return;
    const baseId = document.getElementById('urgent-base-schedule').value;
    const urgentOrders = collectUrgentOrders('urgent-orders-list');
    
    if (!baseId) {
        showNotification("请先在左侧选择基准排产调度方案", 'warning');
        return;
    }
    if (urgentOrders.length === 0) {
        showNotification("请至少添加一条急单", 'warning');
        return;
    }
    
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/dynamic/urgent`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                schedule_id: parseInt(baseId),
                urgent_orders: urgentOrders
            })
        });
        
        const data = await res.json();
        
        document.getElementById('urgent-comparison-card').style.display = 'block';
        document.getElementById('urgent-compare-title').textContent = `急单插入 Andon 平准重优化评估 (Urgent Rescheduling)`;
        
        document.getElementById('urgent-comp-original-makespan').textContent = `${data.original_makespan} h`;
        document.getElementById('urgent-comp-new-makespan').textContent = `${data.new_makespan} h`;
        
        const inc = data.makespan_increase;
        const diffBadge = document.getElementById('urgent-comp-diff-makespan');
        diffBadge.textContent = inc >= 0 ? `+${inc} h` : `${inc} h`;
        diffBadge.style.backgroundColor = inc > 0 ? 'var(--color-red-light)' : 'var(--color-green-light)';
        diffBadge.style.color = inc > 0 ? 'var(--color-red)' : 'var(--color-green)';
        
        const urgentDesc = data.urgent_orders.map(o => `工件${o.job_type}@${o.event_time}h`).join(', ');
        document.getElementById('urgent-timeline-step1-desc').textContent = `Andon警报: 中插加急工单 [${urgentDesc}]`;
        document.getElementById('urgent-timeline-step2-desc').textContent = `锁定车间流水线，隔离已执行工序，对加急工艺并线`;
        document.getElementById('urgent-timeline-step3-desc').textContent = `进行实时重排产，完工时间变化了 ${inc >= 0 ? '+' : ''}${inc}h`;
        
        showNotification(`加急工单中插响应完毕！重优化 Makespan: ${data.new_makespan}h`, 'success');
        
        await refreshSchedulesList();
        
        try {
            const scheduleRes = await apiFetch(`${API_BASE}/api/schedules/${data.schedule_id}`);
            const scheduleData = await scheduleRes.json();
            const newSchedule = JSON.parse(scheduleData.schedule_json);
            newSchedule.makespan = scheduleData.makespan;
            newSchedule.algorithm = scheduleData.algorithm;
            newSchedule.id = scheduleData.id;
            renderCustomGanttChart(newSchedule, 'urgent-gantt-chart-wrapper');
        } catch (chartErr) {
            console.error("Error loading rescheduled Gantt chart:", chartErr);
        }
    } catch (err) {
        console.error(err);
        showNotification("动态中插排产失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function submitDynamicMachineFailure() {
    if (!checkPermission('dynamic_event')) return;
    const baseId = document.getElementById('failure-base-schedule').value;
    const failureEntries = collectFailureEntries('failure-entries-list');
    
    if (!baseId) {
        showNotification("请先在左侧选择基准排产方案", 'warning');
        return;
    }
    if (failureEntries.length === 0) {
        showNotification("请至少添加一条故障", 'warning');
        return;
    }
    
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/dynamic/failure`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                schedule_id: parseInt(baseId),
                failures: failureEntries
            })
        });
        
        const data = await res.json();
        
        document.getElementById('failure-comparison-card').style.display = 'block';
        
        const failureDesc = data.event_infos.map(e => `M${e.failed_machine}@${e.failure_time}h(修${e.downtime}h)`).join(', ');
        document.getElementById('failure-compare-title').textContent = `设备故障 动态响应 响应评估 [${failureDesc}]`;
        
        document.getElementById('failure-comp-original-makespan').textContent = `${data.original_makespan} h`;
        document.getElementById('failure-comp-new-makespan').textContent = `${data.new_makespan} h`;
        
        const inc = data.makespan_increase;
        const diffBadge = document.getElementById('failure-comp-diff-makespan');
        diffBadge.textContent = inc >= 0 ? `+${inc} h` : `${inc} h`;
        diffBadge.style.backgroundColor = inc > 0 ? 'var(--color-red-light)' : 'var(--color-green-light)';
        diffBadge.style.color = inc > 0 ? 'var(--color-red)' : 'var(--color-green)';
        
        document.getElementById('failure-timeline-step1-desc').textContent = `Andon停线: 检测到设备故障 [${failureDesc}]`;
        document.getElementById('failure-timeline-step2-desc').textContent = `动态启动: 隔离故障工位，锁定完工缓存工件`;
        document.getElementById('failure-timeline-step3-desc').textContent = `滚动调度: 将受影响工序重分配至其余候选工位，增加 ${inc}h 开销`;
        
        showNotification(`设备停机动态响应重排产成功！`, 'success');
        
        await refreshSchedulesList();
        
        try {
            const scheduleRes = await apiFetch(`${API_BASE}/api/schedules/${data.schedule_id}`);
            const scheduleData = await scheduleRes.json();
            const newSchedule = JSON.parse(scheduleData.schedule_json);
            newSchedule.makespan = scheduleData.makespan;
            newSchedule.algorithm = scheduleData.algorithm;
            newSchedule.id = scheduleData.id;
            renderCustomGanttChart(newSchedule, 'failure-gantt-chart-wrapper');
        } catch (chartErr) {
            console.error("Error loading rescheduled Gantt chart:", chartErr);
        }
    } catch (err) {
        console.error(err);
        showNotification("停机动态响应重求解失败", 'danger');
    } finally {
        hideLoader();
    }
}

async function submitDynamicCombinedEvent() {
    if (!checkPermission('dynamic_event')) return;
    const baseId = document.getElementById('combined-base-schedule').value;
    const urgentOrders = collectUrgentOrders('combined-urgent-orders-list');
    const failureEntries = collectFailureEntries('combined-failure-entries-list');
    
    if (!baseId) {
        showNotification("请先选择基准排产方案", 'warning');
        return;
    }
    if (urgentOrders.length === 0 && failureEntries.length === 0) {
        showNotification("请至少添加一条急单或一条故障", 'warning');
        return;
    }
    
    showLoader();
    try {
        const res = await apiFetch(`${API_BASE}/api/dynamic/combined`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                schedule_id: parseInt(baseId),
                urgent_orders: urgentOrders,
                failures: failureEntries
            })
        });
        
        const data = await res.json();
        
        document.getElementById('combined-comparison-card').style.display = 'block';
        document.getElementById('combined-compare-title').textContent = `急单+故障 双重扰动组合响应评估 (Combined Rescheduling)`;
        
        document.getElementById('combined-comp-original-makespan').textContent = `${data.original_makespan} h`;
        document.getElementById('combined-comp-new-makespan').textContent = `${data.new_makespan} h`;
        
        const totalInc = data.makespan_increase;
        const diffBadge = document.getElementById('combined-comp-diff-makespan');
        diffBadge.textContent = totalInc >= 0 ? `+${totalInc} h` : `${totalInc} h`;
        diffBadge.style.backgroundColor = totalInc > 0 ? 'var(--color-red-light)' : 'var(--color-green-light)';
        diffBadge.style.color = totalInc > 0 ? 'var(--color-red)' : 'var(--color-green)';
        
        const urgentDesc = (data.urgent_orders || []).map(o => `工件${o.job_type}@${o.event_time}h`).join(', ');
        const failureDesc = (data.failure_infos || []).map(e => `M${e.failed_machine}@${e.failure_time}h(修${e.downtime}h)`).join(', ');
        
        document.getElementById('combined-timeline-step1-desc').textContent = 
            `Andon警报: 检测到急单 [${urgentDesc || '无'}] + 设备故障 [${failureDesc || '无'}]`;
        document.getElementById('combined-timeline-step2-desc').textContent = 
            `加急工艺并线，同时隔离故障工位，预计修复`;
        document.getElementById('combined-timeline-step3-desc').textContent = 
            `综合双重约束全局重排产: 急单影响 +${data.urgent_increase}h，故障额外 +${data.failure_increase}h，合计 +${totalInc}h`;
        
        showNotification(`双重扰动组合响应完毕！重优化 Makespan: ${data.new_makespan}h`, 'success');
        
        await refreshSchedulesList();
        
        try {
            const scheduleRes = await apiFetch(`${API_BASE}/api/schedules/${data.schedule_id}`);
            const scheduleData = await scheduleRes.json();
            const newSchedule = JSON.parse(scheduleData.schedule_json);
            newSchedule.makespan = scheduleData.makespan;
            newSchedule.algorithm = scheduleData.algorithm;
            newSchedule.id = scheduleData.id;
            renderCustomGanttChart(newSchedule, 'combined-gantt-chart-wrapper');
        } catch (chartErr) {
            console.error("Error loading rescheduled Gantt chart:", chartErr);
        }
    } catch (err) {
        console.error(err);
        showNotification("组合响应重求解失败", 'danger');
    } finally {
        hideLoader();
    }
}


function getAlgoBadgeClass(algo) {
    if (algo.startsWith('SPT')) return 'algo-badge-spt';
    if (algo.startsWith('MFT')) return 'algo-badge-mft';
    if (algo.startsWith('GA')) return 'algo-badge-ga';
    if (algo.startsWith('VNS')) return 'algo-badge-vns';
    return 'algo-badge-ppo';
}

function showLoader() {
    let loader = document.getElementById('app-global-loader');
    if (!loader) {
        loader = document.createElement('div');
        loader.id = 'app-global-loader';
        loader.style.position = 'fixed';
        loader.style.top = '0';
        loader.style.left = '0';
        loader.style.width = '100vw';
        loader.style.height = '4px';
        loader.style.backgroundColor = 'rgba(235, 10, 30, 0.1)';
        loader.style.zIndex = '9999';
        
        const bar = document.createElement('div');
        bar.style.width = '30%';
        bar.style.height = '100%';
        bar.style.backgroundColor = 'var(--brand-red)';
        bar.style.animation = 'shimmer 1.5s infinite linear';
        bar.style.background = 'linear-gradient(90deg, var(--brand-red) 0%, var(--accent-blue) 100%)';
        
        const style = document.createElement('style');
        style.textContent = `
            @keyframes shimmer {
                0% { transform: translateX(-100%); }
                100% { transform: translateX(330%); }
            }
        `;
        document.head.appendChild(style);
        
        loader.appendChild(bar);
        document.body.appendChild(loader);
    }
    loader.style.display = 'block';
}

function hideLoader() {
    const loader = document.getElementById('app-global-loader');
    if (loader) loader.style.display = 'none';
}

function showNotification(msg, type = 'info') {
    const boxId = 'notification-alert-box';
    let box = document.getElementById(boxId);
    
    if (!box) {
        box = document.createElement('div');
        box.id = boxId;
        box.style.position = 'fixed';
        box.style.bottom = '56px';
        box.style.right = '24px';
        box.style.display = 'flex';
        box.style.flexDirection = 'column';
        box.style.gap = '8px';
        box.style.zIndex = '9999';
        document.body.appendChild(box);
    }
    
    const card = document.createElement('div');
    card.className = 'animate-slide-up';
    card.style.minWidth = '300px';
    card.style.maxWidth = '450px';
    card.style.backgroundColor = 'white';
    card.style.borderRadius = '8px';
    card.style.padding = '12px 18px';
    card.style.boxShadow = '0 10px 30px rgba(0,0,0,0.15)';
    card.style.fontSize = '13px';
    card.style.fontWeight = '600';
    card.style.display = 'flex';
    card.style.alignItems = 'center';
    card.style.gap = '10px';
    card.style.transition = 'all 0.3s';
    
    let borderC = 'var(--accent-blue)';
    if (type === 'success') borderC = 'var(--color-green)';
    if (type === 'warning') borderC = 'var(--color-orange)';
    if (type === 'danger') borderC = 'var(--color-red)';
    
    card.style.borderLeft = `5px solid ${borderC}`;
    card.textContent = msg;
    
    box.appendChild(card);
    
    setTimeout(() => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(10px)';
        setTimeout(() => card.remove(), 300);
    }, 4500);
}

function formatDate(dateStr) {
    if (!dateStr) return '--';
    const date = new Date(dateStr.replace(' ', 'T'));
    return `${date.getMonth() + 1}/${date.getDate()} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
}

// --- Custom Export Modal Functions ---
function openExportModal(scheduleId) {
    document.getElementById('export-schedule-id').value = scheduleId;
    document.getElementById('export-custom-path').value = '';
    selectExportFormat('xlsx'); // default format
    document.getElementById('export-modal').style.display = 'flex';
}

function closeExportModal() {
    document.getElementById('export-modal').style.display = 'none';
}

function selectExportFormat(fmt) {
    document.getElementById('export-selected-format').value = fmt;
    
    // Toggle active class on format cards
    const cards = {
        xlsx: document.getElementById('format-card-xlsx'),
        docx: document.getElementById('format-card-docx')
    };
    
    if (fmt === 'xlsx') {
        cards.xlsx.classList.add('active');
        cards.docx.classList.remove('active');
    } else {
        cards.docx.classList.add('active');
        cards.xlsx.classList.remove('active');
    }
}

async function submitExportSchedule() {
    if (!checkPermission('export')) return;
    const id = document.getElementById('export-schedule-id').value;
    const format = document.getElementById('export-selected-format').value;
    const customPath = document.getElementById('export-custom-path').value.trim();
    
    closeExportModal();
    showLoader();
    
    try {
        const payload = {
            format: format,
            custom_path: customPath || null
        };
        
        const response = await apiFetch(`${API_BASE}/api/schedules/${id}/export`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });
        
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || '导出排产数据失败');
        }
        
        // Retrieve exported file path from headers
        let rawExportedPath = response.headers.get('X-Exported-Path') || '';
        let exportedPath = decodeURIComponent(rawExportedPath);
        
        // Trigger browser download of the returned stream
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        
        // Extract filename from response headers if possible
        const contentDisposition = response.headers.get('Content-Disposition') || '';
        let filename = `方案#${id}_export.${format}`;
        const match = contentDisposition.match(/filename\*=UTF-8''(.+)/);
        if (match && match[1]) {
            filename = decodeURIComponent(match[1]);
        }
        
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
        
        // Pop up gorgeous premium notification showing both path and download success
        let successMsg = `🎉 成功导出方案明细！\n📁 本地保存路径: ${exportedPath || 'exports 文件夹'}`;
        showNotification(successMsg, 'success');
        
    } catch (err) {
        console.error(err);
        showNotification(`❌ 导出失败: ${err.message}`, 'danger');
    } finally {
        hideLoader();
    }
}
