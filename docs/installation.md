# 安装指南

## 系统要求

- Python 3.8 或更高版本
- pip（Python 包管理器）
- 100MB 可用磁盘空间

## 快速安装

### 1. 克隆或下载项目

```bash
cd future-quarrel-checker
```

### 2. 创建虚拟环境（推荐）

**Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

复制示例配置文件：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填写所需的 API密钥：

```env
# OpenAI API（可选，用于 LLM 增强功能）
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-4o-mini

# 阿里通义千问 API（可选，用于 LLM 增强功能）
DASHSCOPE_API_KEY=your-dashscope-api-key-here
DASHSCOPE_MODEL=qwen-max

# API 认证密钥（可选）
QC_API_KEY=your-secure-api-key
```

### 5. 验证安装

```bash
python -m src.cli --help
```

应显示 CLI 工具的帮助信息。

## Docker 安装（可选）

如需使用 Docker：

```bash
# 构建镜像
docker build -t future-quarrel-checker .

# 运行容器
docker run -p 8000:8000 --env-file .env future-quarrel-checker
```

## 验证安装

运行示例病历分析：

```bash
python -m src.cli analyze --input data/examples/sample_abnormal.json --output result.json
```

检查 `result.json` 文件是否成功生成。

## 常见问题

参见 [故障排查](#故障排查) 章节。
