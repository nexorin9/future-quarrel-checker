/**
 * 质控预演器 - 结果视图增强模块
 * 主要功能：问题详情视图、分类筛选、批量分析结果展示
 */

// 问题类型标签映射
const ISSUE_TYPE_LABELS = {
    time_inconsistency: '时间不一致',
    missing_field: '字段缺失',
    logic_conflict: '逻辑冲突',
    referential_integrity: '前后文矛盾',
    signature_issue: '签名问题',
    format_issue: '格式问题',
    examination_treatment: '检查治疗',
    symptom_consistency: '症状一致性',
};

// 分类标签映射
const CATEGORY_LABELS = {
    documentation: '文书',
    clinical: '临床',
    regulatory: '监管',
    medical_management: '医疗管理',
};

// 全局状态
const issueState = {
    currentIssues: [],
    filteredIssues: [],
    selectedIssue: null,
    currentRecordId: null,
};

/**
 * 初始化结果视图
 */
function initResultView() {
    // 绑定分类筛选
    bindFilterEvents();

    // 绑定导出事件
    bindExportEvents();

    // 绑定批量分析事件
    bindBulkEvents();

    // 绑定模态框事件
    bindModalEvents();

    console.log('结果视图模块已初始化');
}

/**
 * 绑定筛选事件
 */
function bindFilterEvents() {
    // 分类筛选
    document.querySelectorAll('.filter-tag').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-tag').forEach(b => b.classList.remove('active'));
            e.target.classList.add('active');
            const filterType = e.target.dataset.filter;
            applyFilter(filterType);
        });
    });

    // 清除筛选
    const clearFiltersBtn = document.getElementById('clearFilters');
    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', () => {
            document.querySelectorAll('.filter-tag').forEach(b => b.classList.remove('active'));
            document.querySelector('.filter-tag[data-filter="all"]').classList.add('active');
            applyFilter('all');
        });
    }

    // 显示/隐藏筛选区域
    const showFiltersBtn = document.getElementById('showFiltersBtn');
    if (showFiltersBtn) {
        showFiltersBtn.addEventListener('click', () => {
            const filterSection = document.getElementById('filterSection');
            filterSection.style.display = filterSection.style.display === 'none' ? 'block' : 'none';
        });
    }
}

/**
 * 绑定导出事件
 */
function bindExportEvents() {
    const exportBtns = {
        excelBtn: handleExportExcel,
    };

    for (const [id, handler] of Object.entries(exportBtns)) {
        const btn = document.getElementById(id);
        if (btn) {
            btn.addEventListener('click', handler);
        }
    }
}

/**
 * 绑定批量分析事件
 */
function bindBulkEvents() {
    // 批量模式切换
    const bulkModeCheckbox = document.getElementById('bulkMode');
    if (bulkModeCheckbox) {
        bulkModeCheckbox.addEventListener('change', (e) => {
            const bulkForm = document.getElementById('bulkUploadForm');
            bulkForm.style.display = e.target.checked ? 'block' : 'none';
        });
    }

    // 批量分析按钮
    const analyzeBulkBtn = document.getElementById('analyzeBulkBtn');
    if (analyzeBulkBtn) {
        analyzeBulkBtn.addEventListener('click', handleBulkAnalyze);
    }
}

/**
 * 绑定模态框事件
 */
function bindModalEvents() {
    // 问题详情模态框
    const issueModal = document.getElementById('issueDetailModal');
    if (issueModal) {
        issueModal.addEventListener('click', (e) => {
            if (e.target === issueModal) {
                closeModal('issueDetailModal');
            }
        });
    }

    // 忽略问题按钮
    const ignoreBtn = document.getElementById('ignoreIssueBtn');
    if (ignoreBtn) {
        ignoreBtn.addEventListener('click', () => {
            console.log('问题已忽略:', issueState.selectedIssue);
            alert('问题已标记为已处理');
            closeModal('issueDetailModal');
        });
    }

    // 确认问题按钮
    const confirmBtn = document.getElementById('confirmIssueBtn');
    if (confirmBtn) {
        confirmBtn.addEventListener('click', () => {
            console.log('问题已确认:', issueState.selectedIssue);
            alert('问题已确认');
            closeModal('issueDetailModal');
        });
    }
}

/**
 * 应用分类筛选
 */
function applyFilter(filterType) {
    if (!issueState.currentIssues.length) return;

    if (filterType === 'all') {
        issueState.filteredIssues = [...issueState.currentIssues];
    } else {
        issueState.filteredIssues = issueState.currentIssues.filter(
            issue => issue.type === filterType
        );
    }

    renderIssues(issueState.filteredIssues);
}

/**
 * 渲染问题列表（支持筛选）
 */
function renderIssues(issues = []) {
    const issuesList = document.getElementById('issuesList');
    const noIssues = document.getElementById('noIssues');
    const issuesCount = document.getElementById('issuesCount');

    issuesList.innerHTML = '';

    if (issues.length === 0) {
        noIssues.style.display = 'block';
        issuesCount.textContent = '0 个问题';
        return;
    }

    noIssues.style.display = 'none';
    issuesCount.textContent = `${issues.length} 个问题`;

    // 更新全局状态
    issueState.currentIssues = issues;
    issueState.filteredIssues = issues;

    // 创建问题卡片
    const cards = issues.map((issue, index) => {
        const card = createIssueCard(issue);
        card.dataset.index = index;
        return card;
    });

    issuesList.append(...cards);
}

/**
 * 创建问题卡片
 */
function createIssueCard(issue) {
    const card = document.createElement('div');
    card.className = `issue-card ${issue.severity || 'minor'}`;
    card.dataset.issueId = issue.issue_id || '';

    const type = issue.type || 'unknown';
    const category = issue.category || '其他';
    const desc = issue.description || '无描述';
    const suggestion = issue.suggestion || '无建议';
    const confidence = issue.confidence || 0;

    const typeLabel = ISSUE_TYPE_LABELS[type] || type.replace(/_/g, ' ');
    const categoryLabel = CATEGORY_LABELS[category] || category;

    // 添加点击事件显示详情
    card.addEventListener('click', (e) => {
        if (!e.target.closest('.issue-detail-btn')) {
            showIssueDetail(issue);
        }
    });

    card.innerHTML = `
        <div class="issue-level ${issue.severity || 'minor'}"></div>
        <div class="issue-header">
            <span class="issue-type ${issue.severity || 'minor'}">
                ${typeLabel}
            </span>
            <span class="issue-category">${categoryLabel}</span>
        </div>
        <div class="issue-content">
            <p class="issue-desc">${desc}</p>
            <div class="issue-suggestion">
                <strong>💡 修改建议</strong>
                ${suggestion}
            </div>
        </div>
        <div class="issue-meta">
            <span class="issue-type-badge">${typeLabel}</span>
            <div class="confidence-bar">
                <div class="confidence-fill" style="width: ${confidence * 100}%; ${getConfidenceColor(confidence)}"></div>
            </div>
            <span class="confidence-text">${(confidence * 100).toFixed(1)}%</span>
            <button class="btn btn-secondary btn-sm issue-detail-btn">详情</button>
        </div>
    `;

    return card;
}

/**
 * 获取置信度颜色
 */
function getConfidenceColor(confidence) {
    if (confidence >= 0.8) return 'background: #27ae60;';
    if (confidence >= 0.6) return 'background: #f39c12;';
    return 'background: #e74c3c;';
}

/**
 * 显示问题详情
 */
function showIssueDetail(issue) {
    issueState.selectedIssue = issue;

    const modal = document.getElementById('issueDetailModal');
    const title = document.getElementById('detailTitle');
    const content = document.getElementById('detailContent');

    // 设置标题
    const typeLabel = ISSUE_TYPE_LABELS[issue.type] || issue.type;
    const severityLabel = {
        critical: '🔴 严重',
        major: '🟡 较重',
        minor: '🟡 轻微',
    }[issue.severity || 'minor'] || '🟡 轻微';

    title.textContent = `${severityLabel} ${typeLabel}`;

    // 设置内容
    content.innerHTML = `
        <div class="detail-section">
            <h4>问题描述</h4>
            <p>${issue.description || '无描述'}</p>
        </div>
        <div class="detail-section">
            <h4>问题详情</h4>
            <ul class="detail-list">
                <li><span>类型:</span> ${typeLabel}</li>
                <li><span>分类:</span> ${CATEGORY_LABELS[issue.category] || issue.category}</li>
                <li><span>置信度:</span> ${(issue.confidence * 100).toFixed(1)}%</li>
                <li><span>严重程度:</span> ${issue.severity || 'minor'}</li>
                <li><span>问题ID:</span> ${issue.issue_id || '-'}</li>
            </ul>
        </div>
        <div class="detail-section">
            <h4>修改建议</h4>
            <div class="detail-suggestion">${issue.suggestion || '无建议'}</div>
        </div>
        ${issue.context ? `
        <div class="detail-section">
            <h4>上下文信息</h4>
            <pre class="detail-context">${issue.context}</pre>
        </div>` : ''}
    `;

    // 显示模态框
    modal.style.display = 'flex';
}

/**
 * 导出 Excel
 */
function handleExportExcel() {
    if (!state.currentResult) {
        alert('没有可导出的结果');
        return;
    }

    alert('Excel 导出功能待实现');
    // TODO: 实现 Excel 导出
}

/**
 * 批量分析
 */
async function handleBulkAnalyze() {
    const bulkInput = document.getElementById('bulkInput');
    const text = bulkInput.value.trim();

    if (!text) {
        alert('请输入批量数据');
        return;
    }

    try {
        const records = JSON.parse(text);
        if (!Array.isArray(records) || records.length === 0) {
            throw new Error('数据格式错误，需要 JSON 数组');
        }

        if (records.length > 100) {
            alert('最多支持 100 个病历');
            return;
        }

        // 设置批量模式
        document.getElementById('bulkMode').checked = true;
        document.getElementById('bulkUploadForm').style.display = 'block';

        // 开始批量分析
        await startBulkAnalysis(records);

    } catch (error) {
        alert(`数据格式错误: ${error.message}`);
    }
}

/**
 * 开始批量分析
 */
async function startBulkAnalysis(records) {
    state.isAnalyzing = true;
    elements.analyzeBtn.disabled = true;
    elements.loadingContainer.style.display = 'block';
    elements.loadingSubtext.textContent = `正在分析 ${records.length} 个病历...`;

    try {
        const results = [];
        const batchSize = 10;
        const totalBatches = Math.ceil(records.length / batchSize);

        for (let i = 0; i < records.length; i += batchSize) {
            const batch = records.slice(i, i + batchSize);
            const batchNum = Math.floor(i / batchSize) + 1;

            elements.loadingSubtext.textContent = `正在分析 ${batchNum}/${totalBatches} 批 (${batch.length} 个病历)...`;

            const batchResults = await Promise.all(batch.map(record =>
                fetch(`${CONFIG.API_BASE_URL}${CONFIG.ANALYZE_ENDPOINT}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        record: {
                            record_id: record.record_id || generateRecordId(),
                            text: record.text || '',
                            patient_id: record.patient_id || 'UNKNOWN',
                            record_type: record.record_type || 'inpatient',
                            timestamp: new Date().toISOString(),
                        },
                        use_llm: false,
                        min_confidence: CONFIG.DEFAULT_CONFIDENCE,
                    }),
                }).then(res => res.ok ? res.json().then(d => d.result) : null)
            ));

            results.push(...batchResults.filter(Boolean));
        }

        // 显示批量结果
        displayBatchResults(results, records.length);

    } catch (error) {
        console.error('批量分析失败:', error);
        showError(`批量分析失败: ${error.message}`);
    } finally {
        state.isAnalyzing = false;
        elements.analyzeBtn.disabled = false;
        elements.loadingContainer.style.display = 'none';
    }
}

/**
 * 显示批量结果
 */
function displayBatchResults(results, totalRecords) {
    const successCount = results.length;
    const errorCount = totalRecords - successCount;

    // 更新统计
    let totalIssues = 0;
    let critical = 0;
    let major = 0;
    let minor = 0;

    results.forEach(r => {
        totalIssues += (r.summary?.total_issues || r.issues?.length || 0);
        critical += (r.summary?.critical || 0);
        major += (r.summary?.major || 0);
        minor += (r.summary?.minor || 0);
    });

    elements.totalIssues.textContent = totalIssues;
    elements.criticalCount.textContent = critical;
    elements.majorCount.textContent = major;
    elements.minorCount.textContent = minor;

    // 显示批量摘要
    const batchSummary = document.getElementById('batchSummary');
    batchSummary.innerHTML = `
        <div class="batch-summary-grid">
            <div class="batch-summary-item">
                <span class="batch-label">总病历数</span>
                <span class="batch-value">${totalRecords}</span>
            </div>
            <div class="batch-summary-item">
                <span class="batch-label">成功分析</span>
                <span class="batch-value success">${successCount}</span>
            </div>
            <div class="batch-summary-item">
                <span class="batch-label">失败</span>
                <span class="batch-value error">${errorCount}</span>
            </div>
            <div class="batch-summary-item">
                <span class="batch-label">总问题数</span>
                <span class="batch-value total">${totalIssues}</span>
            </div>
        </div>
    `;

    // 显示每份病历的详细结果
    const batchList = document.getElementById('batchList');
    batchList.innerHTML = results.map((result, index) => {
        const issuesCount = result.summary?.total_issues || result.issues?.length || 0;
        return `
            <div class="batch-item">
                <div class="batch-item-header">
                    <span class="batch-item-id">病历 ${index + 1}</span>
                    <span class="batch-item-issues">${issuesCount} 个问题</span>
                </div>
                <div class="batch-item-details">
                    ${result.issues?.slice(0, 3).map((issue, i) => `
                        <div class="batch-item-issue">
                            <span class="issue-type-badge ${issue.severity}">
                                ${ISSUE_TYPE_LABELS[issue.type] || issue.type}
                            </span>
                        </div>
                    `).join('')}
                    ${issuesCount > 3 ? `<span class="batch-item-more">+${issuesCount - 3} 等</span>` : ''}
                </div>
            </div>
        `;
    }).join('');

    // 显示批量结果区域
    document.getElementById('batchResults').style.display = 'block';

    // 显示单个病历结果
    if (results.length > 0) {
        state.currentResult = results[0];
        displayResult(results[0], false);
    } else {
        elements.summaryCard.style.display = 'none';
        elements.issuesList.innerHTML = '<p class="no-issues-text">所有病历分析失败</p>';
    }
}

/**
 * 模态框辅助函数
 */
function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.style.display = 'none';
    }
}

// 扩展主模块的功能
const originalDisplayResult = window.displayResult;
window.displayResult = function(result, useLlm) {
    // 调用原始函数
    if (originalDisplayResult) {
        originalDisplayResult(result, useLlm);
    }

    // 重置批量结果
    document.getElementById('batchResults').style.display = 'none';
};

// 导出全局函数供其他模块 use
window.initResultView = initResultView;
window.showIssueDetail = showIssueDetail;
window.applyFilter = applyFilter;
window.createIssueCard = createIssueCard;
window.displayBatchResults = displayBatchResults;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', initResultView);
