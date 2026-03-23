# 使用指南

## CLI 工具使用

### 基本用法

```bash
# 查看帮助
python -m src.cli --help

# 单文件分析
python -m src.cli analyze --input data/examples/sample_abnormal.json --output result.json

# 批量分析目录下所有文件
python -m src.cli batch --input data/examples/ --output results/

# 使用 LLM 增强分析（需要配置 API Key）
python -m src.cli analyze --input sample.json --use-llm --model gpt-4o-mini

# 设置置信度阈值
python -m src.cli analyze --input sample.json --min-confidence 0.7
```

### 分析命令参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--input` | 输入文件路径或目录 | 必填 |
| `--output` | 输出文件路径或目录 | stdout |
| `--format` | 输出格式：json、md、excel | json |
| `--use-llm` | 启用 LLM 增强分析 | false |
| `--model` | LLM 模型名称 | gpt-4o-mini |
| `--min-confidence` | 最小置信度阈值 | 0.6 |
| `--verbose` | 显示详细日志 | false |

### 输出格式

#### JSON 格式
```json
{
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
  }
}
```

#### Markdown 格式
```bash
python -m src.cli analyze --input sample.json --format md --output report.md
```

#### Excel 格式
```bash
python -m src.cli batch --input data/examples/ --format excel --output results.xlsx
```

## Web API 使用

### 启动服务

```bash
# 仅启动 API 服务
python scripts/run_server.py

# 启动 API + Web 界面
python scripts/run_server_with_ui.py
```

### API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/analyze` | POST | 分析单个病历 |
| `/analyze/batch` | POST | 批量分析病历 |
| `/docs` | GET | Swagger API 文档 |
| `/redoc` | GET | ReDoc API 文档 |

### API 请求示例

```bash
# 单文件分析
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

## Web 界面使用

1. 启动服务：`python scripts/run_server_with_ui.py`
2. 打开浏览器访问：http://localhost:8000
3. 上传病历文件（JSON 格式）
4. 查看质控问题预测结果

## 演示脚本

```bash
# 单文件分析演示
python scripts/demo_single.py data/examples/sample_abnormal.json

# 批量分析演示
python scripts/demo_batch.py data/examples/ --output output/batch_results.jsonl

# LLM 增强演示（需要配置 API Key）
python scripts/demo_llm.py data/examples/sample_abnormal.json --provider openai
```

## 质控问题类型

| 类型 | 描述 | 严重程度 |
|------|------|----------|
| `time_inconsistency` | 时间描述不一致 | major |
| `logic_conflict` | 逻辑矛盾（如诊断与症状不匹配） | critical |
| `missing_field` | 必填字段缺失 | major |
| `referential_integrity` | 前后文术语矛盾 | minor |
| `format_error` | 格式不符合规范 | minor |
| `signature_error` | 签名问题（缺少、时间错误） | major |

## 配置文件说明

### .env 文件

| 变量 | 说明 | 必填 |
|------|------|------|
| `OPENAI_API_KEY` | OpenAI API 密钥 | 否（LLM 功能需要） |
| `OPENAI_MODEL` | OpenAI 模型名称 | 否 |
| `DASHSCOPE_API_KEY` | 阿里通义千问 API 密钥 | 否（LLM 功能需要） |
| `DASHSCOPE_MODEL` | 通义千问模型名称 | 否 |
| `QC_API_KEY` | API 认证密钥 | 否 |

## 输出示例

### 运行日志
```
[INFO] 2026-03-23 21:00:00 - 加载病历: data/examples/sample_abnormal.json
[INFO] 2026-03-23 21:00:01 - 运行规则引擎...
[INFO] 2026-03-23 21:00:02 - 发现 3 个潜在问题
[INFO] 2026-03-23 21:00:02 - 分析完成，结果输出到: result.json
```

### 质控报告摘要
```
病历 ID: RC001
患者 ID: PT001
分析时间: 2026-03-23 21:00:00

质控问题摘要:
  - 严重: 0
  - 主要: 2
  - 次要: 1
  - 总计: 3
```
