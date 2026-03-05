/**
 * Power BI - Multi Page Dashboard
 */

const API_BASE = '';
let currentPage = 'overview';
let globalMonths = 12; // 기본: 최근 12개월(월별 집계/랭킹 기준)

function getMonthsQuery() {
    return `months=${encodeURIComponent(globalMonths)}`;
}

const powerbiCache = {};
async function fetchCached(endpoint, useMonths = true) {
    const key = useMonths ? `${endpoint}_${globalMonths}` : endpoint;
    if (powerbiCache[key] !== undefined) return powerbiCache[key];
    const url = `${API_BASE}/api/powerbi/${endpoint}/${useMonths ? '?' + getMonthsQuery() : ''}`;
    const res = await fetch(url);
    const data = await res.json().catch(() => ({ status: 'error' }));
    powerbiCache[key] = data;
    return data;
}

function filterBarHtml() {
    return `
        <div class="filter-bar">
            <div class="filter-title">필터</div>
            <label for="filter-months">기간</label>
            <select id="filter-months" class="filter-select">
                <option value="3">최근 3개월</option>
                <option value="6">최근 6개월</option>
                <option value="12" selected>최근 12개월</option>
                <option value="24">최근 24개월</option>
                <option value="60">최근 5년</option>
            </select>
            <div class="filter-hint" id="filter-hint">현재 기준: 최근 ${globalMonths}개월</div>
        </div>
    `;
}

function bindFilterBar(onChange) {
    const sel = document.getElementById('filter-months');
    if (!sel) return;
    sel.value = String(globalMonths);
    sel.onchange = () => {
        const v = parseInt(sel.value, 10);
        if (!Number.isNaN(v)) {
            globalMonths = v;
            const hint = document.getElementById('filter-hint');
            if (hint) hint.textContent = `현재 기준: 최근 ${v}개월`;
            try { localStorage.setItem('dashboard_months', String(globalMonths)); } catch (e) {}
            onChange?.();
        }
    };
}

// Page initialization
document.addEventListener('DOMContentLoaded', () => {
    try {
        const saved = localStorage.getItem('dashboard_months');
        const v = saved ? parseInt(saved, 10) : NaN;
        if (!Number.isNaN(v)) globalMonths = v;
    } catch (e) {}
    setupSidebarNavigation();
    loadPage('overview');
});

function setupSidebarNavigation() {
    document.querySelectorAll('.sidebar-item').forEach(item => {
        item.addEventListener('click', () => {
            const page = item.dataset.page;
            
            // Update active state
            document.querySelectorAll('.sidebar-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
            
            loadPage(page);
        });
    });
}

function loadPage(pageName) {
    currentPage = pageName;
    const content = document.getElementById('main-content');
    if (content) content.innerHTML = '<div class="loading" style="padding:2rem;text-align:center;font-size:1rem;">로딩 중...</div>';
    
    const pages = {
        'overview': renderOverview,
        'work': renderWork,
        'quality': renderQuality,
        'ocap': renderOcap,
        'specout': renderSpecout,
        'except_nc': renderExceptNc,
        'except_ir': renderExceptIr,
        'outsource': renderOutsource,
        'delivery': renderDelivery,
        'sales': renderSales,
        'voc': renderVoc,
        'npo': renderNpo,
        'sop': renderSop,
        'customer': renderCustomer,
        'po': renderPo,
        'stock': renderStock,
        'inout': renderInout,
        'product': renderProduct,
        'department': renderDepartment,
        'master': renderMaster
    };
    
    const renderFunc = pages[pageName];
    if (renderFunc) {
        // ECharts 로드 확인
        if (typeof echarts === 'undefined') {
            console.error('ECharts가 로드되지 않았습니다!');
            document.getElementById('main-content').innerHTML = '<div class="loading" style="color:red;">ECharts 라이브러리 로드 실패. 페이지를 새로고침하세요.</div>';
            return;
        }
        renderFunc();
    } else {
        console.error('페이지를 찾을 수 없습니다:', pageName);
    }
}

// =============================================================================
// 1. 일일 운영 현황
// =============================================================================
async function renderOverview() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">운영 현황</div>
            <div class="page-subtitle" id="overview-subtitle">최근 ${globalMonths}개월 기준</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label" id="overview-works-label">최근 ${globalMonths}개월 작업</div>
                <div class="kpi-value" id="kpi-works">-</div>
                <div class="kpi-change" id="kpi-works-change">-</div>
                <div class="kpi-meta" id="kpi-works-total">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">불량 발생</div>
                <div class="kpi-value" id="kpi-defects">-</div>
                <div class="kpi-change" id="kpi-defects-change">-</div>
                <div class="kpi-meta" id="kpi-defect-rate">불량률: -%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">외주 건수</div>
                <div class="kpi-value" id="kpi-outsource">-</div>
                <div class="kpi-change" id="kpi-outsource-change">-</div>
                <div class="kpi-meta" id="kpi-outsource-total">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">완료율</div>
                <div class="kpi-value" id="kpi-completion">-</div>
                <div class="kpi-meta" id="kpi-leadtime">평균 리드타임: -일</div>
            </div>
        </div>

        <div class="table-container">
            <div class="chart-title">최근 작업 목록 (100건)</div>
            <table class="data-table">
                <thead>
                    <tr>
                        <th>바코드</th>
                        <th>고객사</th>
                        <th>부서</th>
                        <th>주문일</th>
                        <th>납기일</th>
                        <th>상태</th>
                    </tr>
                </thead>
                <tbody id="table-works">
                    <tr><td colspan="6" class="loading">로딩 중...</td></tr>
                </tbody>
            </table>
        </div>
    `;
    
    bindFilterBar(() => loadOverviewData());
    await loadOverviewData();
}

async function loadOverviewData() {
    const setKpi = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('daily-kpis');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status !== 'success') {
            const msg = result.error || '데이터를 불러올 수 없습니다.';
            setKpi('kpi-works', '-');
            setKpi('kpi-works-total', msg);
            setKpi('kpi-defects', '-');
            setKpi('kpi-defect-rate', '-');
            setKpi('kpi-outsource', '-');
            setKpi('kpi-outsource-total', '');
            setKpi('kpi-completion', '-');
            setKpi('kpi-leadtime', '');
            loadWorksTable();
            return;
        }
        const data = result.data;
        const monthsLabel = data.months ?? globalMonths;
        setKpi('overview-subtitle', `최근 ${monthsLabel}개월 기준`);
        setKpi('overview-works-label', `최근 ${monthsLabel}개월 작업`);
        setKpi('kpi-works', formatNumber(data.today_works));
        setKpi('kpi-works-total', `전체: ${formatNumber(data.total_works ?? 0)}건`);
        setKpi('kpi-defects', formatNumber(data.today_defects));
        setKpi('kpi-defect-rate', `불량률: ${Number(data.defect_rate ?? 0).toFixed(2)}%`);
        setKpi('kpi-outsource', formatNumber(data.today_outsource));
        setKpi('kpi-outsource-total', `전체: ${formatNumber(data.total_outsource ?? 0)}건`);
        setKpi('kpi-completion', formatPercent(data.completion_rate ?? 0));
        setKpi('kpi-leadtime', `평균 리드타임: ${Number(data.avg_leadtime ?? 0).toFixed(1)}일`);
        setChangeIndicator('kpi-works-change', data.works_change);
        setChangeIndicator('kpi-defects-change', data.defects_change);
        setChangeIndicator('kpi-outsource-change', data.outsource_change);
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('KPI 로드 실패:', error);
        setKpi('kpi-works-total', '로드 실패. 콘솔 확인.');
    }
    loadWorksTable();
}

function loadTrendChart() {
    const chart = echarts.init(document.getElementById('chart-trend'));
    const option = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['작업', '불량', '외주'] },
        grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
        xAxis: { type: 'category', data: generateLast30Days() },
        yAxis: { type: 'value' },
        series: [
            { name: '작업', type: 'line', smooth: true, data: generateRandomData(30, 50, 100), itemStyle: { color: '#0078d4' } },
            { name: '불량', type: 'line', smooth: true, data: generateRandomData(30, 5, 15), itemStyle: { color: '#d13438' } },
            { name: '외주', type: 'line', smooth: true, data: generateRandomData(30, 20, 40), itemStyle: { color: '#107c10' } }
        ]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
}

function loadCustomersChart() {
    const chart = echarts.init(document.getElementById('chart-customers'));
    const option = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
        xAxis: { type: 'value' },
        yAxis: { type: 'category', data: ['삼성전자', 'SK하이닉스', 'LG디스플레이', '현대자동차', '포스코', '두산', '한화', 'CJ', 'LS', '코오롱'] },
        series: [{ type: 'bar', data: [45, 38, 32, 28, 25, 22, 18, 15, 12, 10], itemStyle: { color: '#0078d4' } }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
}

function loadDepartmentsChart() {
    const chart = echarts.init(document.getElementById('chart-departments'));
    const option = {
        tooltip: { trigger: 'item' },
        legend: { orient: 'vertical', left: 'left' },
        series: [{
            type: 'pie',
            radius: '60%',
            data: [
                { value: 35, name: '생산1팀' },
                { value: 28, name: '생산2팀' },
                { value: 22, name: '품질팀' },
                { value: 15, name: '포장팀' }
            ]
        }]
    };
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
}

async function loadWorksTable() {
    const tbody = document.getElementById('table-works');
    if (!tbody) return;
    try {
        const result = await fetchCached('daily-works');
        tbody.innerHTML = '';
        if (result.status === 'success' && result.data && result.data.length > 0) {
            result.data.forEach(row => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${row.barcode || '-'}</td>
                    <td>${row.customer || '-'}</td>
                    <td>${row.department || '-'}</td>
                    <td>${formatDate(row.order_date)}</td>
                    <td>${formatDate(row.delivery_date)}</td>
                    <td>${formatStatus(row.status)}</td>
                `;
                tbody.appendChild(tr);
            });
        } else {
            const msg = result.status === 'error' ? (result.error || '데이터를 불러올 수 없습니다.') : '표시할 작업 데이터가 없습니다.';
            tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:40px;">${msg}</td></tr>`;
        }
    } catch (error) {
        console.error('테이블 로드 실패:', error);
        tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:40px;">로드 실패.</td></tr>';
    }
}

// =============================================================================
// 2. 작업 실적 분석
// =============================================================================
async function renderWork() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">작업 실적 분석</div>
            <div class="page-subtitle">고객사/부서/품목별 작업량 분석</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">총 작업</div>
                <div class="kpi-value" id="kpi-work-total">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">평균 리드타임</div>
                <div class="kpi-value" id="kpi-work-leadtime">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">고객사 수</div>
                <div class="kpi-value" id="kpi-work-customers">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">품목 수</div>
                <div class="kpi-value" id="kpi-work-products">-</div>
            </div>
        </div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">월별 작업 추이</div>
                <div id="chart-work-monthly" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title-row">
                    <div class="chart-title" id="work-breakdown-title">부서별 작업 분포</div>
                    <select id="work-breakdown-dim" class="control-select-sm">
                        <option value="dept" selected>부서</option>
                        <option value="customer">고객사</option>
                        <option value="product">품목</option>
                    </select>
                </div>
                <div id="chart-work-dept" class="chart"></div>
            </div>
        </div>
    `;
    
    bindFilterBar(() => loadWorkData());
    await loadWorkData();
}

async function loadWorkData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('work-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status === 'success') {
            const data = result.data;
            
            document.getElementById('kpi-work-total').textContent = formatNumber(data.total_works);
            document.getElementById('kpi-work-leadtime').textContent = data.avg_leadtime.toFixed(1) + '일';
            document.getElementById('kpi-work-customers').textContent = formatNumber(data.active_customers);
            document.getElementById('kpi-work-products').textContent = formatNumber(data.total_products);
            
            // 월별 추이 (YYYYMMDD 대응 - API에서 _to_date 적용됨)
            const monthlyTrend = (data.monthly_trend || []).filter(m => m.month && m.month !== '데이터 없음');
            const monthlyChart = echarts.init(document.getElementById('chart-work-monthly'));
            monthlyChart.setOption({
                tooltip: { trigger: 'axis' },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { 
                    type: 'category', 
                    data: monthlyTrend.map(m => m.month)
                },
                yAxis: { type: 'value' },
                series: [{
                    type: 'bar',
                    data: monthlyTrend.map(m => m.count),
                    itemStyle: { color: '#0078d4' }
                }]
            });
            
            // 부서별 분포
            const deptChart = echarts.init(document.getElementById('chart-work-dept'));

            function setBreakdown(dim) {
                const titleEl = document.getElementById('work-breakdown-title');
                let items = [];
                let title = '';
                if (dim === 'customer') {
                    items = data.customer_distribution || [];
                    title = '고객사별 작업 분포';
                } else if (dim === 'product') {
                    items = data.product_distribution || [];
                    title = '품목별 작업 분포';
                } else {
                    items = data.dept_distribution || [];
                    title = '부서별 작업 분포';
                }
                if (titleEl) titleEl.textContent = title;

                if (!items.length) {
                    deptChart.clear();
                    deptChart.setOption({
                        title: { text: '해당 조건의 데이터가 없습니다', left: 'center', top: 'middle', textStyle: { color: '#8a8886', fontSize: 14, fontWeight: 500 } }
                    });
                    return;
                }

                deptChart.clear();
                deptChart.setOption({
                    tooltip: { trigger: 'item' },
                    legend: { orient: 'vertical', left: 'left' },
                    series: [{
                        type: 'pie',
                        radius: '60%',
                        data: items.map(d => ({ value: d.count, name: d.name }))
                    }]
                });
            }

            const dimSel = document.getElementById('work-breakdown-dim');
            if (dimSel) {
                dimSel.onchange = () => setBreakdown(dimSel.value);
            }
            setBreakdown('dept');
            
            window.addEventListener('resize', () => {
                monthlyChart.resize();
                deptChart.resize();
            });
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('작업 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 3. 품질 관리
// =============================================================================
async function renderQuality() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">품질 관리</div>
            <div class="page-subtitle">불량 현황 및 유형별 분석</div>
        </div>
        ${filterBarHtml()}
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">총 불량</div>
                <div class="kpi-value" id="kpi-quality-total">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">불량률</div>
                <div class="kpi-value" id="kpi-quality-rate">-</div>
                <div class="kpi-change">목표: 3% 이하</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">주요 불량 유형</div>
                <div class="kpi-value" id="kpi-quality-main-type">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">불량 유형 수</div>
                <div class="kpi-value" id="kpi-quality-types">-</div>
            </div>
        </div>
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">불량 유형별 분포</div>
                <div id="chart-quality-type" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title">월별 불량 추이</div>
                <div id="chart-quality-trend" class="chart"></div>
            </div>
        </div>
    `;
    
    bindFilterBar(() => loadQualityData());
    await loadQualityData();
}

async function loadQualityData() {
    const setEl = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('quality-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status !== 'success' || !result.data) {
            setEl('kpi-quality-total', '-');
            setEl('kpi-quality-rate', result.error || '로드 실패');
            setEl('kpi-quality-types', '-');
            setEl('kpi-quality-main-type', '-');
            return;
        }
        const data = result.data;
        setEl('kpi-quality-total', formatNumber(data.total_defects ?? 0));
        setEl('kpi-quality-rate', formatPercent(data.defect_rate ?? 0));
        setEl('kpi-quality-types', formatNumber((data.defect_types || []).length));
        if (data.defect_types && data.defect_types.length > 0) {
            setEl('kpi-quality-main-type', data.defect_types[0].type || '-');
        }
        const typeChartEl = document.getElementById('chart-quality-type');
        const trendChartEl = document.getElementById('chart-quality-trend');
        if (typeChartEl && (data.defect_types || []).length > 0) {
            const typeChart = echarts.init(typeChartEl);
            typeChart.setOption({
                tooltip: { trigger: 'item' },
                legend: { orient: 'vertical', left: 'left' },
                series: [{
                    type: 'pie',
                    radius: '60%',
                    data: data.defect_types.map(t => ({ value: t.count, name: t.type }))
                }]
            });
            window.addEventListener('resize', () => typeChart.resize());
        }
        if (trendChartEl && (data.monthly_defects || []).length > 0) {
            const trendChart = echarts.init(trendChartEl);
            trendChart.setOption({
                tooltip: { trigger: 'axis' },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'category', data: data.monthly_defects.map(m => m.month) },
                yAxis: { type: 'value' },
                series: [{
                    type: 'line',
                    smooth: true,
                    data: data.monthly_defects.map(m => m.count),
                    itemStyle: { color: '#d13438' },
                    areaStyle: { opacity: 0.3 }
                }]
            });
            window.addEventListener('resize', () => trendChart.resize());
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('품질 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 4. 외주 관리
// =============================================================================
async function renderOutsource() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">외주 관리</div>
            <div class="page-subtitle">외주 업체별 성과 및 납기 관리</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">총 외주 건수</div>
                <div class="kpi-value" id="kpi-outsource-total">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">총 외주 금액</div>
                <div class="kpi-value" id="kpi-outsource-amount">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">외주 업체 수</div>
                <div class="kpi-value" id="kpi-vendor-count">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">평균 외주 단가</div>
                <div class="kpi-value" id="kpi-avg-cost">-</div>
            </div>
        </div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">업체별 작업량 (TOP 10)</div>
                <div id="chart-vendor-ranking" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title">월별 외주 추이</div>
                <div id="chart-outsource-trend" class="chart"></div>
            </div>
        </div>
    `;
    
    bindFilterBar(() => loadOutsourceData());
    await loadOutsourceData();
}

async function loadOutsourceData() {
    const setEl = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('outsource-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status !== 'success') {
            setEl('kpi-outsource-total', '-');
            setEl('kpi-outsource-amount', result.error || '로드 실패');
            setEl('kpi-vendor-count', '-');
            setEl('kpi-avg-cost', '-');
            return;
        }
        const data = result.data;
        const total = data.total_outsource ?? 0;
        const amount = data.total_amount ?? 0;
        setEl('kpi-outsource-total', formatNumber(total));
        setEl('kpi-outsource-amount', '₩' + formatNumber(Math.round(amount)));
        setEl('kpi-vendor-count', formatNumber(data.vendor_count ?? 0));
        const avgCost = total > 0 ? (amount / total) : 0;
        setEl('kpi-avg-cost', '₩' + formatNumber(Math.round(avgCost)));
        const vendorDist = data.vendor_distribution || [];
        const monthlyTrend = data.monthly_trend || [];
        const vendorChartEl = document.getElementById('chart-vendor-ranking');
        if (vendorChartEl) {
            const vendorChart = echarts.init(vendorChartEl);
            vendorChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value' },
                yAxis: { 
                    type: 'category', 
                    data: vendorDist.filter(v => v.name && v.name !== '외주 데이터 없음').map(v => v.name)
                },
                series: [{
                    type: 'bar',
                    data: vendorDist.filter(v => v.name && v.name !== '외주 데이터 없음').map(v => v.count),
                    itemStyle: { color: '#107c10' }
                }]
            });
            window.addEventListener('resize', () => vendorChart.resize());
        }
        const trendChartEl = document.getElementById('chart-outsource-trend');
        if (trendChartEl && monthlyTrend.length > 0) {
            const trendChart = echarts.init(trendChartEl);
            const trendData = monthlyTrend.filter(m => m.month && m.month !== '데이터 없음');
            trendChart.setOption({
                tooltip: { trigger: 'axis' },
                xAxis: { type: 'category', data: trendData.map(m => m.month) },
                yAxis: { type: 'value' },
                series: [{ type: 'line', smooth: true, data: trendData.map(m => m.count), itemStyle: { color: '#107c10' } }]
            });
            window.addEventListener('resize', () => trendChart.resize());
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('외주 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 5. 고객사 분석
// =============================================================================
async function renderCustomer() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">고객사 분석</div>
            <div class="page-subtitle">고객사별 매출 및 작업량 분석</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">전체 고객사</div>
                <div class="kpi-value" id="kpi-total-customers">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">주요 고객사</div>
                <div class="kpi-value">TOP 10</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">고객사별 평균 작업</div>
                <div class="kpi-value" id="kpi-avg-per-customer">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">신규 고객</div>
                <div class="kpi-value">검토 필요</div>
            </div>
        </div>
        <div id="customer-join-health" style="margin: -6px 0 18px; color:#8a8886; font-size:12px;">
            고객사 데이터 연결 상태 확인 중...
        </div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">고객사별 작업량 (TOP 10)</div>
                <div id="chart-customer-ranking" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title">고객사별 불량 건수</div>
                <div id="chart-customer-defects" class="chart"></div>
            </div>
        </div>
    `;
    
    bindFilterBar(() => loadCustomerData());
    await loadCustomerData();
}

async function loadCustomerData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('customer-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status === 'success') {
            const data = result.data;
            
            document.getElementById('kpi-total-customers').textContent = formatNumber(data.total_customers);
            
            const totalWorks = data.customer_ranking.reduce((sum, c) => sum + (c.count || 0), 0);
            const denom = data.active_customers && data.active_customers > 0 ? data.active_customers : data.total_customers;
            document.getElementById('kpi-avg-per-customer').textContent = denom > 0 ? formatNumber(Math.round(totalWorks / denom)) : '-';

            // JOIN 상태 표시(“원래 데이터가 없는지/조인 실패인지” 구분용)
            const jh = data.join_health || {};
            const seqRows = jh.runsheet_rows_with_cust_seq ?? 0;
            const nameRows = jh.runsheet_rows_with_cust_name ?? 0;
            const pct = seqRows > 0 ? ((nameRows / seqRows) * 100).toFixed(1) : '0.0';
            const jhEl = document.getElementById('customer-join-health');
            if (jhEl) {
                jhEl.textContent = `RUNSHEET의 고객사 번호 보유: ${formatNumber(seqRows)}건 / 고객명 매핑 성공: ${formatNumber(nameRows)}건 (${pct}%)`;
            }
            
            // 고객사 작업량
            const rankingChart = echarts.init(document.getElementById('chart-customer-ranking'));
            rankingChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value' },
                yAxis: { 
                    type: 'category', 
                    data: data.customer_ranking.map(c => c.name)
                },
                series: [{
                    type: 'bar',
                    data: data.customer_ranking.map(c => c.count),
                    itemStyle: { color: '#0078d4' }
                }]
            });
            
            // 고객사 불량
            const defectsChart = echarts.init(document.getElementById('chart-customer-defects'));
            defectsChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value' },
                yAxis: { 
                    type: 'category', 
                    data: data.customer_defects.map(c => c.name)
                },
                series: [{
                    type: 'bar',
                    data: data.customer_defects.map(c => c.defects),
                    itemStyle: { color: '#d13438' }
                }]
            });
            
            window.addEventListener('resize', () => {
                rankingChart.resize();
                defectsChart.resize();
            });
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('고객사 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 6. 품목 분석
// =============================================================================
async function renderProduct() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">품목 분석</div>
            <div class="page-subtitle">품목별 작업량 및 수익성 분석</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">전체 품목</div>
                <div class="kpi-value" id="kpi-total-products">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">활성 품목</div>
                <div class="kpi-value">TOP 10</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">품목 유형</div>
                <div class="kpi-value" id="kpi-product-types">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">평균 작업/품목</div>
                <div class="kpi-value" id="kpi-avg-per-product">-</div>
            </div>
        </div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">품목별 작업량 (TOP 10)</div>
                <div id="chart-product-ranking" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title">품목 유형별 분포</div>
                <div id="chart-product-types" class="chart"></div>
            </div>
        </div>
    `;

    bindFilterBar(() => loadProductData());
    await loadProductData();
}

async function loadProductData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('product-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status === 'success') {
            const data = result.data;
            
            document.getElementById('kpi-total-products').textContent = formatNumber(data.total_products);
            document.getElementById('kpi-product-types').textContent = formatNumber(data.type_distribution.length);
            
            const totalWorks = data.product_ranking.reduce((sum, p) => sum + p.count, 0);
            document.getElementById('kpi-avg-per-product').textContent = formatNumber(Math.round(totalWorks / data.total_products));
            
            // 품목 작업량
            const rankingChart = echarts.init(document.getElementById('chart-product-ranking'));
            rankingChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value' },
                yAxis: { 
                    type: 'category', 
                    data: data.product_ranking.map(p => p.name)
                },
                series: [{
                    type: 'bar',
                    data: data.product_ranking.map(p => p.count),
                    itemStyle: { color: '#0078d4' }
                }]
            });
            
            // 품목 유형
            const typesChart = echarts.init(document.getElementById('chart-product-types'));
            typesChart.setOption({
                tooltip: { trigger: 'item' },
                legend: { orient: 'vertical', left: 'left' },
                series: [{
                    type: 'pie',
                    radius: '60%',
                    data: data.type_distribution.map(t => ({
                        value: t.count,
                        name: t.type
                    }))
                }]
            });
            
            window.addEventListener('resize', () => {
                rankingChart.resize();
                typesChart.resize();
            });
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('품목 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 7. 부서 생산성
// =============================================================================
async function renderDepartment() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">부서 생산성</div>
            <div class="page-subtitle">부서별 작업량 및 효율성 분석</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">전체 부서</div>
                <div class="kpi-value" id="kpi-total-depts">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">최고 생산 부서</div>
                <div class="kpi-value" id="kpi-top-dept">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">평균 처리시간</div>
                <div class="kpi-value" id="kpi-avg-processing">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">최단 처리 부서</div>
                <div class="kpi-value" id="kpi-fastest-dept">-</div>
            </div>
        </div>
        <div class="chart-grid">
            <div class="chart-container">
                <div class="chart-title">부서별 작업량</div>
                <div id="chart-dept-workload" class="chart"></div>
            </div>
            <div class="chart-container">
                <div class="chart-title">부서별 평균 처리시간 (일)</div>
                <div id="chart-dept-efficiency" class="chart"></div>
            </div>
        </div>
    `;

    bindFilterBar(() => loadDepartmentData());
    await loadDepartmentData();
}

async function loadDepartmentData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('department-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status === 'success') {
            const data = result.data;
            
            document.getElementById('kpi-total-depts').textContent = formatNumber(data.total_departments);
            
            if (data.dept_workload.length > 0) {
                document.getElementById('kpi-top-dept').textContent = data.dept_workload[0].name;
            }
            
            if (data.dept_efficiency.length > 0) {
                const avgDays = data.dept_efficiency.reduce((sum, d) => sum + d.avg_days, 0) / data.dept_efficiency.length;
                document.getElementById('kpi-avg-processing').textContent = avgDays.toFixed(1) + '일';
                document.getElementById('kpi-fastest-dept').textContent = data.dept_efficiency[0].name;
            }
            
            // 부서별 작업량
            const workloadChart = echarts.init(document.getElementById('chart-dept-workload'));
            workloadChart.setOption({
                tooltip: { trigger: 'item' },
                legend: { orient: 'vertical', left: 'left' },
                series: [{
                    type: 'pie',
                    radius: '60%',
                    data: data.dept_workload.map(d => ({
                        value: d.count,
                        name: d.name
                    }))
                }]
            });
            
            // 부서별 효율성
            const efficiencyChart = echarts.init(document.getElementById('chart-dept-efficiency'));
            efficiencyChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value' },
                yAxis: { 
                    type: 'category', 
                    data: data.dept_efficiency.map(d => d.name)
                },
                series: [{
                    type: 'bar',
                    data: data.dept_efficiency.map(d => d.avg_days),
                    itemStyle: { color: '#0078d4' }
                }]
            });
            
            window.addEventListener('resize', () => {
                workloadChart.resize();
                efficiencyChart.resize();
            });
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('부서 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 8. 납기 관리
// =============================================================================
async function renderDelivery() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">납기 관리</div>
            <div class="page-subtitle">납기 준수율 및 지연 분석</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">납기 준수율</div>
                <div class="kpi-value" id="kpi-ontime-rate">-</div>
                <div class="kpi-change">목표: 95%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">평균 지연일</div>
                <div class="kpi-value" id="kpi-avg-delay">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">총 주문</div>
                <div class="kpi-value" id="kpi-total-orders">-</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">지연 주문</div>
                <div class="kpi-value" id="kpi-delayed-orders">-</div>
            </div>
        </div>
        <div class="chart-grid">
            <div class="chart-container full-width">
                <div class="chart-title">고객사별 납기 준수율 (TOP 10)</div>
                <div id="chart-customer-delivery" class="chart"></div>
            </div>
        </div>
    `;

    bindFilterBar(() => loadDeliveryData());
    await loadDeliveryData();
}

async function loadDeliveryData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const result = await fetchCached('delivery-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (result.status === 'success') {
            const data = result.data;
            
            document.getElementById('kpi-ontime-rate').textContent = formatPercent(data.on_time_rate);
            document.getElementById('kpi-avg-delay').textContent = data.avg_delay.toFixed(1) + '일';
            document.getElementById('kpi-total-orders').textContent = formatNumber(data.total_orders);
            
            const delayed = Math.round(data.total_orders * (100 - data.on_time_rate) / 100);
            document.getElementById('kpi-delayed-orders').textContent = formatNumber(delayed);
            
            // 고객사별 납기 준수율
            const deliveryChart = echarts.init(document.getElementById('chart-customer-delivery'));
            deliveryChart.setOption({
                tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
                grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
                xAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%' } },
                yAxis: { 
                    type: 'category', 
                    data: data.customer_delivery.map(c => c.name)
                },
                series: [{
                    type: 'bar',
                    data: data.customer_delivery.map(c => c.rate),
                    itemStyle: { 
                        color: function(params) {
                            return params.value >= 95 ? '#107c10' : params.value >= 85 ? '#ffa502' : '#d13438';
                        }
                    }
                }]
            });
            
            window.addEventListener('resize', () => {
                deliveryChart.resize();
            });
        }
    } catch (error) {
        if (loadingEl) loadingEl.style.display = 'none';
        console.error('납기 데이터 로드 실패:', error);
    }
}

// =============================================================================
// 9. OCAP
// =============================================================================
async function renderOcap() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header">
            <div class="page-title">OCAP (이상 조치)</div>
            <div class="page-subtitle">이상 발생 시 조치 계획 건수·상태별</div>
        </div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">총 OCAP (기간 내)</div><div class="kpi-value" id="ocap-total">-</div></div>
        </div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">상태별</div><div id="chart-ocap-status" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">유형별</div><div id="chart-ocap-type" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-ocap-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">OCAP 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>바코드</th><th>유형</th><th>상태</th><th>발생일</th><th>등록자</th></tr></thead><tbody id="table-ocap"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadOcapData());
    await loadOcapData();
}
async function loadOcapData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('ocap-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('ocap-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_status && d.by_status.length) {
            const ch = echarts.init(document.getElementById('chart-ocap-status'));
            ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_status.map(x => ({ name: x.name, value: x.count })) }] });
            window.addEventListener('resize', () => ch.resize());
        }
        if (d.by_type && d.by_type.length) {
            const ch = echarts.init(document.getElementById('chart-ocap-type'));
            ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_type.map(x => ({ name: x.name, value: x.count })) }] });
            window.addEventListener('resize', () => ch.resize());
        }
        if (d.monthly && d.monthly.length) {
            const ch = echarts.init(document.getElementById('chart-ocap-monthly'));
            ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] });
            window.addEventListener('resize', () => ch.resize());
        }
        const tbody = document.getElementById('table-ocap');
        if (tbody) {
            tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.barcode || '-'}</td><td>${r.type || '-'}</td><td>${r.status || '-'}</td><td>${formatDate(r.issue_date)}</td><td>${r.user || '-'}</td></tr>`).join('') : '<tr><td colspan="5">데이터 없음</td></tr>';
        }
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

// =============================================================================
// 10. 규격이탈
// =============================================================================
async function renderSpecout() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">규격이탈 (Spec Out)</div><div class="page-subtitle">규격 이탈 발생·조치 결과별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 규격이탈 (기간 내)</div><div class="kpi-value" id="specout-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">조치 결과별</div><div id="chart-specout-result" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-specout-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">규격이탈 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>바코드</th><th>발생일</th><th>측정항목</th><th>조치결과</th></tr></thead><tbody id="table-specout"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadSpecoutData());
    await loadSpecoutData();
}
async function loadSpecoutData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('specout-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('specout-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_result && d.by_result.length) {
            const ch = echarts.init(document.getElementById('chart-specout-result'));
            ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_result.map(x => ({ name: x.name, value: x.count })) }] });
            window.addEventListener('resize', () => ch.resize());
        }
        if (d.monthly && d.monthly.length) {
            const ch = echarts.init(document.getElementById('chart-specout-monthly'));
            ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] });
            window.addEventListener('resize', () => ch.resize());
        }
        const tbody = document.getElementById('table-specout');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.barcode || '-'}</td><td>${formatDate(r.issue_date)}</td><td>${r.measure_item || '-'}</td><td>${r.result || '-'}</td></tr>`).join('') : '<tr><td colspan="4">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

// =============================================================================
// 11. 부적합(NC) / 12. 예외(IR)
// =============================================================================
async function renderExceptNc() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">부적합 (NC)</div><div class="page-subtitle">부적합 처리 건수·유형·상태별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 부적합 (기간 내)</div><div class="kpi-value" id="nc-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">유형별</div><div id="chart-nc-type" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">상태별</div><div id="chart-nc-status" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-nc-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">부적합 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>바코드</th><th>부적합번호</th><th>유형</th><th>상태</th><th>발생일</th></tr></thead><tbody id="table-nc"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadExceptNcData());
    await loadExceptNcData();
}
async function loadExceptNcData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('except-nc-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('nc-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_type && d.by_type.length) { const ch = echarts.init(document.getElementById('chart-nc-type')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_type.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.by_status && d.by_status.length) { const ch = echarts.init(document.getElementById('chart-nc-status')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_status.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.monthly && d.monthly.length) { const ch = echarts.init(document.getElementById('chart-nc-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-nc');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.barcode || '-'}</td><td>${r.ex_no || '-'}</td><td>${r.type || '-'}</td><td>${r.status || '-'}</td><td>${formatDate(r.issue_date)}</td></tr>`).join('') : '<tr><td colspan="5">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderExceptIr() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">예외처리 (IR)</div><div class="page-subtitle">이상 처리 건수·상태별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 예외처리 (기간 내)</div><div class="kpi-value" id="ir-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">상태별</div><div id="chart-ir-status" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-ir-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">예외처리 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>바코드</th><th>번호</th><th>유형</th><th>상태</th><th>발생일</th></tr></thead><tbody id="table-ir"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadExceptIrData());
    await loadExceptIrData();
}
async function loadExceptIrData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('except-ir-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('ir-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_status && d.by_status.length) { const ch = echarts.init(document.getElementById('chart-ir-status')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_status.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.monthly && d.monthly.length) { const ch = echarts.init(document.getElementById('chart-ir-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-ir');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.barcode || '-'}</td><td>${r.ex_no || '-'}</td><td>${r.type || '-'}</td><td>${r.status || '-'}</td><td>${formatDate(r.issue_date)}</td></tr>`).join('') : '<tr><td colspan="5">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

// =============================================================================
// 13. VOC / 14. NPO / 15. SOP
// =============================================================================
async function renderVoc() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">VOC 현황</div><div class="page-subtitle">거래처·VOC 등급별 접수 건수</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 VOC (기간 내)</div><div class="kpi-value" id="voc-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">등급별</div><div id="chart-voc-grade" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">거래처별 TOP10</div><div id="chart-voc-cust" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-voc-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">VOC 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>문서번호</th><th>거래처</th><th>등급</th><th>상태</th><th>등록일</th></tr></thead><tbody id="table-voc"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadVocData());
    await loadVocData();
}
async function loadVocData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('voc-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('voc-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_grade && d.by_grade.length) { const ch = echarts.init(document.getElementById('chart-voc-grade')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_grade.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.by_cust && d.by_cust.length) { const ch = echarts.init(document.getElementById('chart-voc-cust')); ch.setOption({ tooltip: {}, grid: { containLabel: true }, xAxis: { type: 'value' }, yAxis: { type: 'category', data: d.by_cust.map(x => x.name) }, series: [{ type: 'bar', data: d.by_cust.map(x => x.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.monthly && d.monthly.length) { const ch = echarts.init(document.getElementById('chart-voc-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-voc');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.doc_no || '-'}</td><td>${r.cust || '-'}</td><td>${r.grade || '-'}</td><td>${r.status || '-'}</td><td>${formatDate(r.reg_date)}</td></tr>`).join('') : '<tr><td colspan="5">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderNpo() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">NPO (고객 요청)</div><div class="page-subtitle">고객 요청 현황·상태별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 NPO (기간 내)</div><div class="kpi-value" id="npo-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">상태별</div><div id="chart-npo-status" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">고객사별 TOP10</div><div id="chart-npo-cust" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-npo-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">NPO 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>NPO SEQ</th><th>상태</th><th>유형</th><th>제목</th><th>고객</th><th>요청일</th></tr></thead><tbody id="table-npo"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadNpoData());
    await loadNpoData();
}
async function loadNpoData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('npo-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('npo-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_status && d.by_status.length) { const ch = echarts.init(document.getElementById('chart-npo-status')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_status.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.by_customer && d.by_customer.length) { const ch = echarts.init(document.getElementById('chart-npo-cust')); ch.setOption({ tooltip: {}, grid: { containLabel: true }, xAxis: { type: 'value' }, yAxis: { type: 'category', data: d.by_customer.map(x => x.name) }, series: [{ type: 'bar', data: d.by_customer.map(x => x.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.monthly && d.monthly.length) { const ch = echarts.init(document.getElementById('chart-npo-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-npo');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.npo_seq || '-'}</td><td>${r.status || '-'}</td><td>${r.npo_type || '-'}</td><td>${(r.title || '').substring(0,30)}</td><td>${r.customer || '-'}</td><td>${formatDate(r.req_date)}</td></tr>`).join('') : '<tr><td colspan="6">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderSop() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">SOP 현황</div><div class="page-subtitle">표준작업절차·부서별 보유·개정 추이</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">총 SOP (고유)</div><div class="kpi-value" id="sop-total">-</div></div></div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">부서별 SOP 보유</div><div id="chart-sop-dept" class="chart"></div></div>
            <div class="chart-container full-width"><div class="chart-title">월별 개정 추이</div><div id="chart-sop-monthly" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">최근 개정 SOP (50건)</div>
            <table class="data-table"><thead><tr><th>문서번호</th><th>부서</th><th>고객</th><th>품목</th><th>개정번호</th><th>개정일</th></tr></thead><tbody id="table-sop"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadSopData());
    await loadSopData();
}
async function loadSopData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('sop-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('sop-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.by_dept && d.by_dept.length) { const ch = echarts.init(document.getElementById('chart-sop-dept')); ch.setOption({ tooltip: {}, grid: { containLabel: true }, xAxis: { type: 'value' }, yAxis: { type: 'category', data: d.by_dept.map(x => x.name) }, series: [{ type: 'bar', data: d.by_dept.map(x => x.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.monthly_rev && d.monthly_rev.length) { const ch = echarts.init(document.getElementById('chart-sop-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly_rev.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly_rev.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-sop');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.doc_no || '-'}</td><td>${r.dept || '-'}</td><td>${r.cust || '-'}</td><td>${(r.item || '').substring(0,20)}</td><td>${r.rev_no || '-'}</td><td>${formatDate(r.rev_date)}</td></tr>`).join('') : '<tr><td colspan="6">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

// =============================================================================
// 16. 발주 / 17. 매출 / 18. 재고 / 19. 입출고 / 20. 기준정보
// =============================================================================
async function renderPo() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">발주 현황</div><div class="page-subtitle">구매발주 건수·금액·월별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">발주 건수 (기간 내)</div><div class="kpi-value" id="po-count">-</div></div>
            <div class="kpi-card"><div class="kpi-label">발주 금액 합계</div><div class="kpi-value" id="po-amt">-</div></div>
        </div>
        <div class="chart-grid">
            <div class="chart-container full-width"><div class="chart-title">월별 건수·금액</div><div id="chart-po-monthly" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">고객라인별</div><div id="chart-po-custline" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">발주 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>발주번호</th><th>발주일</th><th>고객라인</th><th>품목</th><th>수량</th><th>금액</th></tr></thead><tbody id="table-po"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadPoData());
    await loadPoData();
}
async function loadPoData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('po-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el1 = document.getElementById('po-count'); if (el1) el1.textContent = formatNumber(d.total_count);
        const el2 = document.getElementById('po-amt'); if (el2) el2.textContent = formatNumber(d.total_amt);
        if (d.by_month && d.by_month.length) { const ch = echarts.init(document.getElementById('chart-po-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, legend: { data: ['건수', '금액'] }, xAxis: { type: 'category', data: d.by_month.map(m => m.month) }, yAxis: [{ type: 'value' }, { type: 'value' }], series: [{ name: '건수', type: 'bar', data: d.by_month.map(m => m.count), itemStyle: { color: '#0078d4' } }, { name: '금액', type: 'line', yAxisIndex: 1, data: d.by_month.map(m => m.amount), itemStyle: { color: '#107c10' } }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.by_custline && d.by_custline.length) { const ch = echarts.init(document.getElementById('chart-po-custline')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_custline.map(x => ({ name: x.name, value: x.count })) }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-po');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.po_no || '-'}</td><td>${formatDate(r.po_date)}</td><td>${r.custline || '-'}</td><td>${(r.item || '').substring(0,15)}</td><td>${r.qty || '-'}</td><td>${formatNumber(r.amt)}</td></tr>`).join('') : '<tr><td colspan="6">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderSales() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">매출 현황</div><div class="page-subtitle">인보이스 기준 매출 건수·금액</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">매출 건수 (기간 내)</div><div class="kpi-value" id="sales-count">-</div></div>
            <div class="kpi-card"><div class="kpi-label">매출 금액 합계</div><div class="kpi-value" id="sales-amt">-</div></div>
        </div>
        <div class="chart-grid">
            <div class="chart-container full-width"><div class="chart-title">월별 건수·금액</div><div id="chart-sales-monthly" class="chart"></div></div>
            <div class="chart-container"><div class="chart-title">납품처별 TOP10</div><div id="chart-sales-cust" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">매출 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>인보이스</th><th>일자</th><th>납품처</th><th>품목</th><th>수량</th><th>금액</th></tr></thead><tbody id="table-sales"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadSalesData());
    await loadSalesData();
}
async function loadSalesData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('sales-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el1 = document.getElementById('sales-count'); if (el1) el1.textContent = formatNumber(d.total_count);
        const el2 = document.getElementById('sales-amt'); if (el2) el2.textContent = formatNumber(d.total_amt);
        if (d.by_month && d.by_month.length) { const ch = echarts.init(document.getElementById('chart-sales-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, legend: { data: ['건수', '금액'] }, xAxis: { type: 'category', data: d.by_month.map(m => m.month) }, yAxis: [{ type: 'value' }, { type: 'value' }], series: [{ name: '건수', type: 'bar', data: d.by_month.map(m => m.count), itemStyle: { color: '#0078d4' } }, { name: '금액', type: 'line', yAxisIndex: 1, data: d.by_month.map(m => m.amount), itemStyle: { color: '#107c10' } }] }); window.addEventListener('resize', () => ch.resize()); }
        if (d.by_cust && d.by_cust.length) { const ch = echarts.init(document.getElementById('chart-sales-cust')); ch.setOption({ tooltip: {}, grid: { containLabel: true }, xAxis: { type: 'value' }, yAxis: { type: 'category', data: d.by_cust.map(x => x.name) }, series: [{ type: 'bar', data: d.by_cust.map(x => x.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-sales');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.invoice || '-'}</td><td>${formatDate(r.date)}</td><td>${r.cust || '-'}</td><td>${(r.item || '').substring(0,20)}</td><td>${r.qty || '-'}</td><td>${formatNumber(r.amt)}</td></tr>`).join('') : '<tr><td colspan="6">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderStock() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">재고 현황</div><div class="page-subtitle">사업부별·품목별 현재고·안전재고</div></div>
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="chart-grid">
            <div class="chart-container"><div class="chart-title">사업부별 재고</div><div id="chart-stock-biz" class="chart"></div></div>
        </div>
        <div class="table-container"><div class="chart-title">안전재고 미달 품목 (상위 30)</div>
            <table class="data-table"><thead><tr><th>품목명</th><th>품목코드</th><th>사업부</th><th>현재고</th><th>안전재고</th></tr></thead><tbody id="table-stock-safety"></tbody></table>
        </div>
        <div class="table-container"><div class="chart-title">재고 목록 (상위 100)</div>
            <table class="data-table"><thead><tr><th>사업부</th><th>품목명</th><th>코드</th><th>입고</th><th>출고</th><th>현재고</th><th>안전재고</th></tr></thead><tbody id="table-stock"></tbody></table>
        </div>
    `;
    await loadStockData();
}
async function loadStockData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('stock-stats', false);
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        if (d.by_biz && d.by_biz.length) { const ch = echarts.init(document.getElementById('chart-stock-biz')); ch.setOption({ tooltip: {}, series: [{ type: 'pie', radius: '60%', data: d.by_biz.map(x => ({ name: x.name, value: x.stock })) }] }); window.addEventListener('resize', () => ch.resize()); }
        const t1 = document.getElementById('table-stock-safety'); if (t1) t1.innerHTML = (d.safety_alert || []).length ? d.safety_alert.map(r => `<tr><td>${r.item || '-'}</td><td>${r.item_no || '-'}</td><td>${r.biz || '-'}</td><td>${r.stock || '-'}</td><td>${r.safety || '-'}</td></tr>`).join('') : '<tr><td colspan="5">해당 데이터 없음</td></tr>';
        const t2 = document.getElementById('table-stock'); if (t2) t2.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.biz || '-'}</td><td>${(r.item || '').substring(0,25)}</td><td>${r.item_no || '-'}</td><td>${r.in_qty || '-'}</td><td>${r.out_qty || '-'}</td><td>${r.stock || '-'}</td><td>${r.safety || '-'}</td></tr>`).join('') : '<tr><td colspan="7">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderInout() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">입출고 현황</div><div class="page-subtitle">자재/제품 입출고 건수·월별</div></div>
        ${filterBarHtml()}
        <div id="data-loading-msg" class="loading" style="margin:0.5rem 0;">데이터 로딩 중...</div>
        <div class="kpi-grid"><div class="kpi-card"><div class="kpi-label">입출고 건수 (기간 내)</div><div class="kpi-value" id="inout-total">-</div></div></div>
        <div class="chart-grid"><div class="chart-container full-width"><div class="chart-title">월별 추이</div><div id="chart-inout-monthly" class="chart"></div></div></div>
        <div class="table-container"><div class="chart-title">입출고 목록 (최근 50건)</div>
            <table class="data-table"><thead><tr><th>입출고번호</th><th>일자</th><th>사업부</th><th>거래처</th><th>완료일</th></tr></thead><tbody id="table-inout"></tbody></table>
        </div>
    `;
    bindFilterBar(() => loadInoutData());
    await loadInoutData();
}
async function loadInoutData() {
    const loadingEl = document.getElementById('data-loading-msg');
    try {
        const j = await fetchCached('inout-stats');
        if (loadingEl) loadingEl.style.display = 'none';
        if (j.status !== 'success') return;
        const d = j.data;
        const el = document.getElementById('inout-total'); if (el) el.textContent = formatNumber(d.total);
        if (d.monthly && d.monthly.length) { const ch = echarts.init(document.getElementById('chart-inout-monthly')); ch.setOption({ tooltip: { trigger: 'axis' }, xAxis: { type: 'category', data: d.monthly.map(m => m.month) }, yAxis: { type: 'value' }, series: [{ type: 'bar', data: d.monthly.map(m => m.count), itemStyle: { color: '#0078d4' } }] }); window.addEventListener('resize', () => ch.resize()); }
        const tbody = document.getElementById('table-inout');
        if (tbody) tbody.innerHTML = (d.table_rows || []).length ? d.table_rows.map(r => `<tr><td>${r.inout_no || '-'}</td><td>${formatDate(r.date)}</td><td>${r.biz || '-'}</td><td>${r.cust || '-'}</td><td>${formatDate(r.complete)}</td></tr>`).join('') : '<tr><td colspan="5">데이터 없음</td></tr>';
    } catch (e) { if (loadingEl) loadingEl.style.display = 'none'; console.error(e); }
}

async function renderMaster() {
    const content = document.getElementById('main-content');
    content.innerHTML = `
        <div class="page-header"><div class="page-title">기준정보 요약</div><div class="page-subtitle">품목·부서·협력사·거래처·공정 건수</div></div>
        <div class="kpi-grid" id="master-kpis"></div>
        <div class="chart-grid" id="master-tables"></div>
    `;
    await loadMasterData();
}
async function loadMasterData() {
    try {
        const j = await fetchCached('master-summary', false);
        if (j.status !== 'success') return;
        const d = j.data;
        const counts = d.counts || {};
        const kpiEl = document.getElementById('master-kpis');
        if (kpiEl) {
            const labels = { PRODUCT: '품목', DEPT: '부서', VENDOR: '협력사', CUST: '거래처', PROC: '공정' };
            kpiEl.innerHTML = Object.entries(counts).map(([t, n]) => `<div class="kpi-card"><div class="kpi-label">${labels[t] || t}</div><div class="kpi-value">${formatNumber(n)}</div></div>`).join('');
        }
        const tablesEl = document.getElementById('master-tables');
        if (tablesEl && d.tables && d.tables.length) {
            tablesEl.innerHTML = d.tables.map(t => `
                <div class="table-container full-width">
                    <div class="chart-title">${t.table} (상위 100)</div>
                    <table class="data-table"><thead><tr><th>${t.col}</th></tr></thead><tbody>${(t.rows || []).map(row => `<tr><td>${row[0] != null ? row[0] : '-'}</td></tr>`).join('')}</tbody></table>
                </div>
            `).join('');
        }
    } catch (e) { console.error(e); }
}

// =============================================================================
// Utility Functions
// =============================================================================
function generateLast30Days() {
    const days = [];
    for (let i = 29; i >= 0; i--) {
        const date = new Date();
        date.setDate(date.getDate() - i);
        days.push(`${date.getMonth() + 1}/${date.getDate()}`);
    }
    return days;
}

function generateRandomData(count, min, max) {
    return Array.from({length: count}, () => Math.floor(Math.random() * (max - min + 1)) + min);
}

function formatNumber(num) {
    if (num === null || num === undefined) return '-';
    return num.toLocaleString();
}

function formatPercent(num) {
    if (num === null || num === undefined) return '-';
    return num.toFixed(1) + '%';
}

function formatDate(dateStr) {
    if (!dateStr) return '-';
    return dateStr.substring(0, 10);
}

function formatStatus(status) {
    const statusMap = {
        '1': '완료',
        '0': '진행중',
        '-1': '대기'
    };
    return statusMap[status] || status || '-';
}

function setChangeIndicator(elementId, change) {
    const el = document.getElementById(elementId);
    if (!el || change === null || change === undefined) return;
    
    const className = change >= 0 ? 'positive' : 'negative';
    const symbol = change >= 0 ? '▲' : '▼';
    el.className = `kpi-change ${className}`;
    el.textContent = `${symbol} ${Math.abs(change).toFixed(1)}% (전주 대비)`;
}
