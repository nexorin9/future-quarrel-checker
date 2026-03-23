# 病历质控预演报告

**报告生成时间**: {{timestamp}}

## 患者信息

| 项目 | 内容 |
|------|------|
| 患者ID | {{patient_id}} |
| 病历ID | {{record_id}} |
| 病历类型 | {{record_type}} |
| 患者姓名 | {{patient_name}} |
| 患者年龄 | {{patient_age}} |
| 患者性别 | {{patient_sex}} |
| 入院日期 | {{admission_date}} |
| 出院日期 | {{discharge_date}} |

## 质控问题概览

**总问题数**: {{total_issues}}

### 严重程度分布

| 严重程度 | 数量 |
|----------|------|
| 严重 (Critical) | {{critical_count}} |
| 主要 (Major) | {{major_count}} |
| 次要 (Minor) | {{minor_count}} |
| 建议 (Suggestion) | {{suggestion_count}} |

## 详细问题列表

{{#each issues}}
### {{issue.issue_id}} - {{issue.severity}} [{{issue.type}}]

**问题分类**: {{issue.category}}

**描述**:
{{issue.description}}

**修改建议**:
{{issue.suggestion}}

**置信度**: {{confidence_format issue.confidence}}

**受影响文本**:
`{{issue.affected_text}}`

{{/each}}

## 分析统计

| 项目 | 值 |
|------|------|
| 分析耗时 | {{analysis_duration_ms}} ms |
| LLM 调用次数 | {{llm_calls}} |
| 总 Token 消耗 | {{total_tokens}} |

---

*此报告由 Future Quarrel Checker 生成*
