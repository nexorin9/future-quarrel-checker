# 质控预演器 (Future Quarrel Checker)

质控预演器是一个将病历质控从"事后检查"转为"实时辅助"的智能工具。它在医生书写病历时预测未来会被质控科挑出的问题并实时提示，帮助提高病历质量，减少返工。

## 功能特点

- **实时质控预测**：在病历书写过程中实时检测潜在质控问题
- **规则引擎**：基于预定义规则检测常见质控问题（时间不一致、逻辑冲突、字段缺失等）
- **AI 增强**：集成大语言模型进行智能质控问题预测
- **CLI 工具**：命令行界面，支持单文件和批量分析
- **Web API**：FastAPI 提供 RESTful 接口，方便集成到 HIS 等系统
- **Web 界面**：简单的单页应用，支持上传病历和查看结果
- **多格式导出**：支持 JSON、Markdown、Excel 等格式导出报告

## 技术栈

- **后端**：Python 3.8+
- **Web 框架**：FastAPI
- **数据验证**：Pydantic
- **CLI**：Click
- **LLM 集成**：OpenAI API、阿里通义千问

## 安装

```bash
cd future-quarrel-checker

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填写 API key
```

## 使用

### CLI 使用

```bash
# 单文件分析
python -m src.cli analyze --input data/examples/sample_abnormal.json --output result.json

# 批量分析
python -m src.cli batch --input data/examples/ --output results/

# 使用 LLM 增强
python -m src.cli analyze --input sample.json --use-llm --model gpt-4
```

### CLI 演示脚本

项目提供了一些演示脚本，位于 `scripts/` 目录：

```bash
# 单文件分析演示
python scripts/demo_single.py data/examples/sample_abnormal.json

# 批量分析演示
python scripts/demo_batch.py data/examples/ --output output/batch_results.jsonl

# LLM 增强分析演示（需要配置 API Key）
python scripts/demo_llm.py data/examples/sample_abnormal.json --provider openai
```

### Web API

```bash
# 启动 API 服务
python scripts/run_server.py

# 启动 API + Web 界面
python scripts/run_server_with_ui.py
```

访问 `http://localhost:8000` 查看 Web 界面。

### Web 服务说明

使用 `run_server_with_ui.py` 脚本可以启动带有 Web 界面的服务：

- **主页面**: http://localhost:8000/
- **API 文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health
- **分析接口**: POST http://localhost:8000/analyze
- **批量分析**: POST http://localhost:8000/analyze/batch

启动后直接在浏览器中打开 Web 界面即可使用。

### API 文档

启动服务后访问 `http://localhost:8000/docs` 查看Swagger API 文档。

## 项目结构

```
future-quarrel-checker/
├── src/
│   ├── cli/          # CLI 工具
│   ├── core/         # 核心逻辑（规则引擎）
│   ├── api/          # Web API
│   ├── models/       # 数据模型
│   ├── utils/        # 工具函数
│   ├── llm/          # LLM 集成
│   ├── loaders/      # 数据加载器
│   ├── engine/       # 分析引擎
│   └── exporters/    # 报告导出
├── data/
│   ├── examples/     # 示例数据
│   └── validators/   # 质控规则示例
├── templates/        # Web 模板
├── static/           # 静态资源
├── rules/            # 质控规则定义
├── prompts/          # LLM prompt 模板
├── scripts/          # 演示脚本
└── tests/            # 单元测试
```

## 示例

见 `data/examples/` 目录中的示例病历文件。

## 常见问题（FAQ）

### 如何关闭 LLM 功能？

使用 `--use-llm false` 参数或不加 `--use-llm` 参数即可仅使用规则引擎。

```bash
python -m src.cli analyze --input sample.json --use-llm false
```

### LLM 调用失败怎么办？

1. 检查 `.env` 中的 API Key 是否正确
2. 检查网络连接是否正常
3. 确认 API 配额是否充足
4. 查看 errors/ 目录中的详细错误日志

### 如何自定义质控规则？

在 `rules/` 目录中添加新的规则文件，规则会自动加载。

### 网页界面打不开？

1. 确认服务已启动：`python scripts/run_server_with_ui.py`
2. 检查端口 8000 是否被占用
3. 重启服务

## 故障排查

### 错误：`ModuleNotFoundError: No module named 'src'`

**原因**：未在项目根目录运行命令。

**解决**：确保当前目录为 `future-quarrel-checker/`。

### 错误：`API_KEY not found`

**原因**：未配置 `.env` 文件。

**解决**：
```bash
cp .env.example .env
# 编辑 .env 填写 API 密钥
```

### 错误：端口 8000 已被占用

**解决**：
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <进程ID> /F

# Linux/Mac
lsof -i :8000
kill -9 <进程ID>
```

### 分析结果为空？

**可能原因**：
1. 病历文本太短，没有可检测的问题
2. 所有问题置信度低于 `--min-confidence` 阈值
3. 病历格式不正确

**检查**：
```bash
# 使用详细日志
python -m src.cli analyze --input sample.json --verbose

# 查看日志文件
cat logs/quality_checker.log
```

### Python 版本不兼容

**要求**：Python 3.8+

**检查**：
```bash
python --version
```

## 支持文档

- [安装指南](docs/installation.md) - 详细的安装步骤
- [使用指南](docs/usage.md) - 完整的使用说明
- [API 文档](docs/api.md) - Web API 接口文档

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |

## 许可证

MIT License
