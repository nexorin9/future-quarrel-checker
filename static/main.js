/**
 * 质控预演器 - 前端逻辑
 * 主要功能：病历上传、分析、结果展示
 */

// 全局配置
const CONFIG = {
    // API 配置
    API_BASE_URL: window.location.origin,
    ANALYZE_ENDPOINT: '/analyze',

    // 默认配置
    DEFAULT_MODEL: 'gpt-4o-mini',
    DEFAULT_CONFIDENCE: 0.6,

    // UI 配置
    ANIMATION_DURATION: 300,
};

// 状态管理
const state = {
    analysisMode: 'rule-based', // 'rule-based' or 'llm'
    isAnalyzing: false,
    currentResult: null,
    patientInfo: {},
};

// DOM 元素缓存
const elements = {
    uploadForm: document.getElementById('uploadForm'),
    recordId: document.getElementById('recordId'),
    patientId: document.getElementById('patientId'),
    recordType: document.getElementById('recordType'),
    recordText: document.getElementById('recordText'),
    useLlm: document.getElementById('useLlm'),
    model: document.getElementById('model'),
    modelSelect: document.getElementById('modelSelect'),
    apiKey: document.getElementById('apiKey'),
    analyzeBtn: document.getElementById('analyzeBtn'),
    resultSection: document.getElementById('resultSection'),
    loadingContainer: document.getElementById('loadingContainer'),
    summaryCard: document.getElementById('summaryCard'),
    issuesList: document.getElementById('issuesList'),
    noIssues: document.getElementById('noIssues'),
    exportJsonBtn: document.getElementById('exportJsonBtn'),
    exportMdBtn: document.getElementById('exportMdBtn'),
    resetBtn: document.getElementById('resetBtn'),

    // 结果展示元素
    totalIssues: document.getElementById('totalIssues'),
    criticalCount: document.getElementById('criticalCount'),
    majorCount: document.getElementById('majorCount'),
    minorCount: document.getElementById('minorCount'),
    infoRecordId: document.getElementById('infoRecordId'),
    infoPatientId: document.getElementById('infoPatientId'),
    infoRecordType: document.getElementById('infoRecordType'),
    infoTimestamp: document.getElementById('infoTimestamp'),
    infoAnalysisMode: document.getElementById('infoAnalysisMode'),

    // 模态框
    aboutModal: document.getElementById('aboutModal'),
};

/**
 * 初始化事件监听器
 */
function init() {
    // 表单提交
    elements.uploadForm.addEventListener('submit', handleFormSubmit);

    // LLM 切换
    elements.useLlm.addEventListener('change', handleLlmToggle);

    // 按钮事件
    elements.analyzeBtn.addEventListener('click', async (e) => {
        e.preventDefault();
        await handleFormSubmit();
    });

    elements.exportJsonBtn.addEventListener('click', handleExportJson);
    elements.exportMdBtn.addEventListener('click', handleExportMd);
    elements.resetBtn.addEventListener('click', handleReset);

    // 模态框事件
    document.querySelectorAll('.modal-close').forEach(btn => {
        btn.addEventListener('click', closeModal);
    });

    // 点击模态框外部关闭
    elements.aboutModal.addEventListener('click', (e) => {
        if (e.target === elements.aboutModal) {
            closeModal();
        }
    });

    console.log('质控预演器已初始化');
}

/**
 * 处理表单提交
 */
async function handleFormSubmit(e) {
    if (e) e.preventDefault();

    if (state.isAnalyzing) return;

    // 验证输入
    if (!validateForm()) {
        return;
    }

    // 收集表单数据
    const formData = collectFormData();

    // 开始分析
    await startAnalysis(formData);
}

/**
 * 验证表单
 */
function validateForm() {
    const recordText = elements.recordText.value.trim();

    if (!recordText) {
        alert('请输入病历文本');
        elements.recordText.focus();
        return false;
    }

    if (recordText.length < 10) {
        alert('病历文本太短，请提供更详细的信息');
        return false;
    }

    return true;
}

/**
 * 收集表单数据
 */
function collectFormData() {
    const useLlm = elements.useLlm.checked;

    return {
        record_id: elements.recordId.value.trim() || generateRecordId(),
        patient_id: elements.patientId.value.trim() || 'UNKNOWN',
        record_type: elements.recordType.value,
        text: elements.recordText.value.trim(),
        use_llm: useLlm,
        model: useLlm ? elements.model.value : null,
        api_key: useLlm ? elements.apiKey.value.trim() : null,
        min_confidence: CONFIG.DEFAULT_CONFIDENCE,
    };
}

/**
 * 生成随机病历 ID
 */
function generateRecordId() {
    const prefix = 'RC';
    const timestamp = Date.now().toString(36).toUpperCase();
    const random = Math.random().toString(36).substring(2, 8).toUpperCase();
    return `${prefix}${timestamp}${random}`;
}

/**
 * 开始分析
 */
async function startAnalysis(data) {
    state.isAnalyzing = true;
    state.patientInfo = {
        recordId: data.record_id,
        patientId: data.patient_id,
        recordType: data.record_type,
    };

    // 更新 UI
    elements.analyzeBtn.disabled = true;
    elements.analyzeBtn.innerHTML = '⏳ 分析中...';
    elements.resultSection.style.display = 'block';
    elements.loadingContainer.style.display = 'block';
    elements.issuesList.innerHTML = '';
    elements.summaryCard.style.display = 'none';

    try {
        // 调用 API
        const response = await fetch(`${CONFIG.API_BASE_URL}${CONFIG.ANALYZE_ENDPOINT}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-API-Key': data.api_key || '',
            },
            body: JSON.stringify({
                record: {
                    record_id: data.record_id,
                    patient_id: data.patient_id,
                    record_type: data.record_type,
                    text: data.text,
                    timestamp: new Date().toISOString(),
                },
                use_llm: data.use_llm,
                model: data.model,
                min_confidence: data.min_confidence,
            }),
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.detail || `API 错误: ${response.status}`);
        }

        const result = await response.json();

        if (!result.success) {
            throw new Error(result.message || '分析失败');
        }

        // 显示结果
        displayResult(result.result, data.use_llm);

    } catch (error) {
        console.error('分析失败:', error);
        showError(`分析失败: ${error.message}`);
    } finally {
        state.isAnalyzing = false;
        elements.analyzeBtn.disabled = false;
        elements.analyzeBtn.innerHTML = '🔍 开始分析';
        elements.loadingContainer.style.display = 'none';
    }
}

/**
 * 显示分析结果
 */
function displayResult(result, useLlm) {
    state.currentResult = result;
    state.analysisMode = useLlm ? 'LLM 增强' : '规则引擎';

    // 更新统计信息
    updateSummary(result);

    // 渲染问题列表
    renderIssues(result.issues);

    // 更新病历信息
    updateRecordInfo(result);

    // 隐藏加载，显示结果
    elements.loadingContainer.style.display = 'none';
    elements.summaryCard.style.display = 'block';

    // 平滑滚动到结果区域
    setTimeout(() => {
        elements.resultSection.scrollIntoView({ behavior: 'smooth' });
    }, 100);
}

/**
 * 更新统计信息
 */
function updateSummary(result) {
    const summary = result.summary || {};
    const total = summary.total_issues || result.issues.length;
    const critical = summary.critical || 0;
    const major = summary.major || 0;
    const minor = summary.minor || 0;

    elements.totalIssues.textContent = total;
    elements.criticalCount.textContent = critical;
    elements.majorCount.textContent = major;
    elements.minorCount.textContent = minor;

    // 总数颜色变化
    elements.totalIssues.style.color = total > 0 ? '#ff6b6b' : '#27ae60';
}

/**
 * 渲染问题列表
 */
function renderIssues(issues = []) {
    elements.issuesList.innerHTML = '';

    if (issues.length === 0) {
        elements.noIssues.style.display = 'block';
        return;
    }

    elements.noIssues.style.display = 'none';

    const issueCards = issues.map(issue => createIssueCard(issue));
    elements.issuesList.append(...issueCards);
}

/**
 * 创建问题卡片
 */
function createIssueCard(issue) {
    const card = document.createElement('div');
    card.className = `issue-card ${issue.severity || 'minor'}`;

    const type = issue.type || 'unknown';
    const category = issue.category || '其他';
    const desc = issue.description || '无描述';
    const suggestion = issue.suggestion || '无建议';
    const confidence = issue.confidence || 0;

    // 根据问题类型设置图标和标签
    const issueTypeLabels = {
        time_inconsistency: '时间不一致',
        missing_field: '字段缺失',
        logic_conflict: '逻辑冲突',
        referential_integrity: '前后文矛盾',
        signature_issue: '签名问题',
        format_issue: '格式问题',
        examination_treatment: '检查治疗',
        symptom_consistency: '症状一致性',
    };

    const typeLabel = issueTypeLabels[type] || type.replace(/_/g, ' ');

    // 将_displayResult导出为window函数供result-view.js使用
    window._displayResult = displayResult;

    card.innerHTML = `
        <div class="issue-level ${issue.severity || 'minor'}"></div>
        <div class="issue-header">
            <span class="issue-type ${issue.severity || 'minor'}">
                ${typeLabel}
            </span>
            <span class="issue-category">${category}</span>
        </div>
        <div class="issue-content">
            <p class="issue-desc">${desc}</p>
            <div class="issue-suggestion">
                <strong>💡 修改建议</strong>
                ${suggestion}
            </div>
        </div>
        <div class="issue-meta">
            <span>置信度: ${formatConfidence(confidence)}</span>
            <div class="confidence-bar">
                <div class="confidence-fill" style="width: ${confidence * 100}%"></div>
            </div>
            <span>${issue.issue_id || '-'}</span>
        </div>
    `;

    return card;
}

/**
 * 更新病历信息
 */
function updateRecordInfo(result) {
    elements.infoRecordId.textContent = state.patientInfo.recordId || '-';
    elements.infoPatientId.textContent = state.patientInfo.patientId || '-';
    elements.infoRecordType.textContent = getRecordTypeLabel(state.patientInfo.recordType) || '-';
    elements.infoTimestamp.textContent = result.timestamp ? formatDateTime(result.timestamp) : '-';
    elements.infoAnalysisMode.textContent = state.analysisMode;
}

/**
 * 获取病历类型标签
 */
function getRecordTypeLabel(type) {
    const labels = {
        inpatient: '住院病历',
        outpatient: '门诊病历',
        emergency: '急诊病历',
        observation: '观察室病历',
    };
    return labels[type] || type;
}

/**
 * 格式化置信度
 */
function formatConfidence(value) {
    return `${(value * 100).toFixed(1)}%`;
}

/**
 * 格式化日期时间
 */
function formatDateTime(isoString) {
    if (!isoString) return '-';
    const date = new Date(isoString);
    const now = new Date();
    const diff = now - date;

    if (diff < 60000) return '刚刚';
    if (diff < 3600000) return `${Math.floor(diff / 60000)} 分钟前`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)} 小时前`;

    return date.toLocaleString('zh-CN');
}

/**
 * 格式化日期
 */
function formatDate(isoString) {
    if (!isoString) return '-';
    return new Date(isoString).toLocaleDateString('zh-CN');
}

/**
 * 显示错误信息
 */
function showError(message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.style.cssText = `
        background: #ffebee;
        color: #c62828;
        padding: 16px;
        border-radius: var(--radius);
        margin: 20px 0;
        border-left: 4px solid #c62828;
    `;
    errorDiv.textContent = `❌ ${message}`;

    elements.uploadForm.insertBefore(errorDiv, elements.uploadForm.firstChild);

    setTimeout(() => {
        errorDiv.style.opacity = '0';
        setTimeout(() => errorDiv.remove(), 300);
    }, 5000);
}

/**
 * 处理 LLM 切换
 */
function handleLlmToggle() {
    const useLlm = elements.useLlm.checked;
    elements.modelSelect.style.display = useLlm ? 'block' : 'none';

    if (!useLlm && elements.apiKey.value) {
        // 保留 API key，但提示用户
        console.log('LLM 已禁用，API key 仍保存');
    }
}

/**
 * 处理重置
 */
function handleReset() {
    elements.uploadForm.reset();
    elements.resultSection.style.display = 'none';
    elements.issuesList.innerHTML = '';
    elements.noIssues.style.display = 'none';

    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * 导出 JSON
 */
function handleExportJson() {
    if (!state.currentResult) {
        alert('没有可导出的结果');
        return;
    }

    const json = JSON.stringify(state.currentResult, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);

    const a = document.createElement('a');
    a.href = url;
    a.download = `quarrel-check-result-${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

/**
 * 导出 Markdown
 */
function handleExportMd() {
    if (!state.currentResult) {
        alert('没有可导出的结果');
        return;
    }

    const result = state.currentResult;
    const issues = result.issues || [];

    let md = `# 质控预演器分析报告\n\n`;
    md += `**生成时间**: ${result.timestamp || new Date().toISOString()}\n`;
    md += `**分析模式**: ${state.analysisMode}\n\n`;

    md += `## 病历信息\n`;
    md += `- **病历编号**: ${state.patientInfo.recordId || '-'}\n`;
    md += `- **患者编号**: ${state.patientInfo.patientId || '-'}\n`;
    md += `- **病历类型**: ${state.patientInfo.recordType || '-'}\n\n`;

    md += `## 统计概览\n`;
    const summary = result.summary || {};
    md += `- **总问题数**: ${summary.total_issues || issues.length}\n`;
    md += `- **严重**: ${summary.critical || 0}\n`;
    md += `- **较重**: ${summary.major || 0}\n`;
    md += `- **轻微**: ${summary.minor || 0}\n\n`;

    md += `## 质控问题\n\n`;

    if (issues.length === 0) {
        md += `🎉 恭喜！未发现明显质控问题。\n`;
    } else {
        issues.forEach((issue, index) => {
            const severityEmoji = {
                critical: '🔴 严重',
                major: '🟡 较重',
                minor: '🟡 轻微',
            }[issue.severity || 'minor'] || '🟡 轻微';

            md += `### ${index + 1}. ${severityEmoji} ${issue.type || 'unknown'}\n`;
            md += `- **问题描述**: ${issue.description || '无'}\n`;
            md += `- **修改建议**: ${issue.suggestion || '无'}\n`;
            md += `- **置信度**: ${(issue.confidence * 100).toFixed(1)}%\n`;
            md += `- **分类**: ${issue.category || '其他'}\n\n`;
        });
    }

    const blob = new Blob([md], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);

    const a = document.createElement('a');
    a.href = url;
    a.download = `quarrel-check-result-${Date.now()}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

/**
 * 显示关于对话框
 */
function showAbout() {
    elements.aboutModal.style.display = 'flex';
}

/**
 * 关闭模态框
 */
function closeModal() {
    elements.aboutModal.style.display = 'none';
}

// 自动初始化
document.addEventListener('DOMContentLoaded', init);
