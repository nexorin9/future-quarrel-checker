# Quality Control Repetition Checker (Future Quarrel Checker)

Quality Control Repetition Checker is an intelligent tool that transforms medical record quality control from "post-event inspection" to "real-time assistance". It predicts potential quality control issues that may be flagged by the quality control department during doctors' medical record writing and provides real-time prompts, helping to improve medical record quality and reduce rework.

## Features

- **Real-time Quality Control Prediction**: Detects potential quality control issues in real-time during medical record writing
- **Rule Engine**: Detects common quality control issues based on predefined rules (time inconsistencies, logical conflicts, missing fields, etc.)
- **AI Enhancement**: Integrates large language models for intelligent quality control issue prediction
- **CLI Tool**: Command-line interface supporting single file and batch analysis
- **Web API**: FastAPI provides RESTful interfaces for easy integration into HIS and other systems
- **Web Interface**: Simple single-page application supporting medical record upload and result viewing
- **Multi-format Export**: Supports exporting reports in JSON, Markdown, Excel, and other formats

## Technology Stack

- **Backend**: Python 3.8+
- **Web Framework**: FastAPI
- **Data Validation**: Pydantic
- **CLI**: Click
- **LLM Integration**: OpenAI API, Alibaba Tongyi Qianwen

## Installation

```bash
cd future-quarrel-checker

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and fill in API keys
```

## Usage

### CLI Usage

```bash
# Single file analysis
python -m src.cli analyze --input data/examples/sample_abnormal.json --output result.json

# Batch analysis
python -m src.cli batch --input data/examples/ --output results/

# Use LLM enhancement
python -m src.cli analyze --input sample.json --use-llm --model gpt-4
```

### CLI Demo Scripts

The project provides some demo scripts located in the `scripts/` directory:

```bash
# Single file analysis demo
python scripts/demo_single.py data/examples/sample_abnormal.json

# Batch analysis demo
python scripts/demo_batch.py data/examples/ --output output/batch_results.jsonl

# LLM enhancement analysis demo (requires API Key configuration)
python scripts/demo_llm.py data/examples/sample_abnormal.json --provider openai
```

### Web API

```bash
# Start API service
python scripts/run_server.py

# Start API + Web interface
python scripts/run_server_with_ui.py
```

Visit `http://localhost:8000` to view the Web interface.

### Web Service Instructions

Using the `run_server_with_ui.py` script starts a service with a Web interface:

- **Home Page**: http://localhost:8000/
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Analysis Endpoint**: POST http://localhost:8000/analyze
- **Batch Analysis**: POST http://localhost:8000/analyze/batch

After startup, simply open the Web interface in your browser to use it.

### API Documentation

After starting the service, visit `http://localhost:8000/docs` to view the Swagger API documentation.

## Project Structure

```
future-quarrel-checker/
├── src/
│   ├── cli/          # CLI tools
│   ├── core/         # Core logic (rule engine)
│   ├── api/          # Web API
│   ├── models/       # Data models
│   ├── utils/        # Utility functions
│   ├── llm/          # LLM integration
│   ├── loaders/      # Data loaders
│   ├── engine/       # Analysis engine
│   └── exporters/    # Report exporters
├── data/
│   ├── examples/     # Example data
│   └── validators/   # Quality control rules examples
├── templates/        # Web templates
├── static/           # Static resources
├── rules/            # Quality control rule definitions
├── prompts/          # LLM prompt templates
├── scripts/          # Demo scripts
└── tests/            # Unit tests
```

## Examples

See the example medical record files in the `data/examples/` directory.

## Frequently Asked Questions (FAQ)

### How to disable LLM functionality?

Use the `--use-llm false` parameter or simply omit the `--use-llm` parameter to use only the rule engine.

```bash
python -m src.cli analyze --input sample.json --use-llm false
```

### What to do if LLM calls fail?

1. Check if the API Key in `.env` is correct
2. Check if the network connection is normal
3. Confirm if the API quota is sufficient
4. View detailed error logs in the `errors/` directory

### How to customize quality control rules?

Add new rule files in the `rules/` directory; rules will be automatically loaded.

### Web page cannot be opened?

1. Confirm the service is running: `python scripts/run_server_with_ui.py`
2. Check if port 8000 is occupied
3. Restart the service

## Troubleshooting

### Error: `ModuleNotFoundError: No module named 'src'`

**Cause**: Command not run in project root directory.

**Solution**: Ensure current directory is `future-quarrel-checker/`.

### Error: `API_KEY not found`

**Cause**: `.env` file not configured.

**Solution**:
```bash
cp .env.example .env
# Edit .env and fill in API keys
```

### Error: Port 8000 is already occupied

**Solution**:
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/Mac
lsof -i :8000
kill -9 <PID>
```

### Analysis result is empty?

**Possible causes**:
1. Medical record text is too short with no detectable issues
2. All issues have confidence below the `--min-confidence` threshold
3. Medical record format is incorrect

**Check**:
```bash
# Use verbose logging
python -m src.cli analyze --input sample.json --verbose

# View log file
cat logs/quality_checker.log
```

### Python version compatibility

**Requirement**: Python 3.8+

**Check**:
```bash
python --version
```

## Support Documentation

- [Installation Guide](docs/installation.md) - Detailed installation steps
- [Usage Guide](docs/usage.md) - Complete usage instructions
- [API Documentation](docs/api.md) - Web API interface documentation

---

## Support Author

If you find this project helpful, welcome to support with a reward!
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Currency | Address |
|----------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |

## License

MIT License
