# API 文档

本项目使用 FastAPI 自动生成的交互式 API 文档。

## 访问文档

启动服务后，访问以下地址查看 API 文档：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## API 端点

### 系统端点

#### GET /health
健康检查端点，用于验证服务是否正常运行。

**响应示例**:
```json
{
  "status": "ok",
  "version": "0.1.0",
  "timestamp": "2026-03-23 12:00:00"
}
```

**测试**:
```bash
curl http://localhost:8000/health
```

---

### 分析端点

#### POST /analyze
分析单个病历，返回质控问题预测结果。

**请求头**:
```
Content-Type: application/json
```

**请求体**:
```json
{
  "record": {
    "record_id": "RC001",
    "patient_id": "PT001",
    "record_type": "inpatient",
    "text": "患者男性，65岁，因'胸痛3天'入院...",
    "timestamp": "2026-03-23T10:00:00"
  },
  "use_llm": false,
  "model": "gpt-4o-mini",
  "min_confidence": 0.6
}
```

**参数说明**:

| 参数 | 类型 | 必填 | 说明 | 默认值 |
|------|------|------|------|--------|
| `record` | object | 是 | 病历对象 | - |
| `record.record_id` | string | 是 | 病历唯一标识 | - |
| `record.patient_id` | string | 是 | 患者唯一标识 | - |
| `record.record_type` | string | 是 | 病历类型（inpatient/outpatient/emergency） | - |
| `record.text` | string | 是 | 病历文本内容 | - |
| `record.timestamp` | string | 是 | 时间戳（ISO 8601） | - |
| `use_llm` | boolean | 否 | 是否启用 LLM 增强分析 | `false` |
| `model` | string | 否 | LLM 模型名称 | `gpt-4o-mini` |
| `min_confidence` | float | 否 | 最小置信度阈值（0-1） | `0.6` |

**响应示例**:
```json
{
  "success": true,
  "result": {
    "result_id": "res-001",
    "record_id": "RC001",
    "issues": [
      {
        "issue_id": "issue-001",
        "type": "time_inconsistency",
        "severity": "major",
        "category": "时间不一致",
        "description": "主诉记录为胸痛3天，但现病史中提到症状始于5天前",
        "suggestion": "请核对并统一时间描述",
        "confidence": 0.85
      }
    ],
    "summary": {
      "total_issues": 1,
      "critical": 0,
      "major": 1,
      "minor": 0
    },
    "timestamp": "2026-03-23T10:05:00"
  }
}
```

**错误响应**:

**400 Bad Request** - 请求参数错误
```json
{
  "detail": "Invalid request body"
}
```

**422 Unprocessable Entity** - 参数验证失败
```json
{
  "detail": [
    {
      "loc": ["body", "record", "text"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

**503 Service Unavailable** - LLM 服务不可用
```json
{
  "success": false,
  "error": "LLM service is unavailable",
  "result": null
}
```

**使用示例**:
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "record": {
      "record_id": "RC001",
      "patient_id": "PT001",
      "record_type": "inpatient",
      "text": "患者男性，65岁，因胸痛3天入院...",
      "timestamp": "2026-03-23T10:00:00"
    },
    "use_llm": false
  }'
```

---

#### POST /analyze/batch
批量分析多个病历。

**请求体**:
```json
{
  "records": [
    {
      "record_id": "RC001",
      "patient_id": "PT001",
      "record_type": "inpatient",
      "text": "病历文本...",
      "timestamp": "2026-03-23T10:00:00"
    }
  ],
  "use_llm": false,
  "model": "gpt-4o-mini"
}
```

**响应示例**:
```json
{
  "success": true,
  "results": [
    {
      "result_id": "res-001",
      "record_id": "RC001",
      "issues": [],
      "summary": {
        "total_issues": 0,
        "critical": 0,
        "major": 0,
        "minor": 0
      },
      "timestamp": "2026-03-23T10:05:00"
    }
  ],
  "summary": {
    "total_records": 1,
    "success_count": 1,
    "error_count": 0,
    "total_issues": 0,
    "critical": 0,
    "major": 0,
    "minor": 0
  }
}
```

---

## 认证

如需启用 API 认证，在环境变量中设置：

```bash
QC_API_KEY=your-secure-api-key
```

然后在请求头中添加：

```
X-API-Key: your-secure-api-key
```

**测试认证**:
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{"record": {...}}'
```

## 错误代码

| 代码 | 说明 | 解决方法 |
|------|------|----------|
| 400 | 请求参数错误 | 检查请求体格式 |
| 401 | API 密钥认证失败 | 检查 X-API-Key 头 |
| 422 | 参数验证失败 | 检查必需字段是否填写 |
| 429 | 速率限制超出 | 降低请求频率 |
| 500 | 服务器内部错误 | 查看服务日志 |
| 503 | LLM 服务不可用 | 检查 API Key 和网络 |

## 速率限制

默认限制：**100 请求/分钟**

如需调整，请修改 `src/api/config.py` 中的配置：
```python
api_config.rate_limit = 200  # 改为 200 请求/分钟
```

## CORS

默认允许所有来源的请求（开发环境）。

如需限制，请修改 `src/api/config.py`：
```python
api_config.cors_origins = [
    "https://your-domain.com",
    "https://hospital-system.com"
]
```

## 客户端示例

### Python
```python
import requests

response = requests.post(
    "http://localhost:8000/analyze",
    json={
        "record": {
            "record_id": "RC001",
            "patient_id": "PT001",
            "record_type": "inpatient",
            "text": "患者男性，65岁...",
            "timestamp": "2026-03-23T10:00:00"
        },
        "use_llm": False
    }
)

print(response.json())
```

### JavaScript
```javascript
fetch('http://localhost:8000/analyze', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    record: {
      record_id: 'RC001',
      patient_id: 'PT001',
      record_type: 'inpatient',
      text: '患者男性，65岁...',
      timestamp: '2026-03-23T10:00:00'
    },
    use_llm: false
  })
})
.then(r => r.json())
.then(console.log);
```

## Webhooks（可选）

可配置 Webhook 在分析完成后推送结果：

```env
QC_WEBHOOK_URL=https://your-system.com/api/webhooks/quality
QC_WEBHOOK_SECRET=your-secret-key
```
