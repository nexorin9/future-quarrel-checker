"""
API 端点测试
"""

import pytest
from fastapi.testclient import TestClient
import json
from datetime import datetime

# 添加项目根目录到 Python 路径
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class CustomJSONEncoder(json.JSONEncoder):
    """自定义 JSON 编码器，处理 datetime 类型"""

    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


def to_json(data):
    """将数据转换为 JSON 字符串"""
    return json.dumps(data, cls=CustomJSONEncoder)


from src.api.main import app
from src.models.schemas import MedicalRecord

# 创建测试客户端
client = TestClient(app)


class TestAPIEndpoints:
    """测试 API 端点"""

    def test_health_endpoint(self):
        """测试健康检查端点"""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "timestamp" in data

    def test_health_endpoint_returns_correct_format(self):
        """测试健康检查端点返回格式"""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "timestamp" in data

    def test_analyze_endpoint_success(self):
        """测试分析端点成功情况"""
        record_data = {
            "record_id": "RC001",
            "patient_id": "PT001",
            "record_type": "inpatient",
            "text": "患者男性，65岁，因'胸痛3天'入院。诊断：冠心病。",
        }

        response = client.post("/analyze", json={
            "record": record_data,
            "use_llm": False,
            "min_confidence": 0.5,
        })

        assert response.status_code == 200

        data = response.json()
        assert "success" in data
        assert data["success"] is True
        assert "result" in data
        assert "issues" in data["result"]

    def test_analyze_endpoint_missing_record(self):
        """测试分析端点缺少记录"""
        response = client.post("/analyze", json={
            "use_llm": False,
        })

        # 应该返回 422（验证错误）
        assert response.status_code == 422

    def test_analyze_endpoint_empty_text(self):
        """测试分析端点空文本"""
        record_data = {
            "record_id": "RC001",
            "patient_id": "PT001",
            "record_type": "inpatient",
            "text": "",  # 空文本 - 这应该是验证错误
        }

        response = client.post("/analyze", json={
            "record": record_data,
            "use_llm": False,
        })

        # API 应该返回 422 验证错误（空文本不满足 min_length=1）
        assert response.status_code == 422

    def test_analyze_endpoint_with_llm(self):
        """测试启用 LLM 的分析端点"""
        record_data = {
            "record_id": "RC001",
            "patient_id": "PT001",
            "record_type": "inpatient",
            "text": "病历内容示例",
        }

        response = client.post("/analyze", json={
            "record": record_data,
            "use_llm": True,
            "model": "gpt-4o-mini",
        })

        # 由于没有配置 API key，应该返回错误或降级到规则引擎
        # 我们验证响应格式
        assert response.status_code in [200, 503, 400]

    def test_batch_analyze_endpoint(self):
        """测试批量分析端点"""
        records = [
            {
                "record_id": "RC001",
                "patient_id": "PT001",
                "record_type": "inpatient",
                "text": "病历内容1",
            },
            {
                "record_id": "RC002",
                "patient_id": "PT002",
                "record_type": "outpatient",
                "text": "病历内容2",
            },
        ]

        response = client.post("/analyze/batch", json={
            "records": records,
            "use_llm": False,
        })

        assert response.status_code == 200

        data = response.json()
        assert "success" in data
        assert "results" in data
        assert "summary" in data
        assert len(data["results"]) == 2

    def test_batch_analyze_empty(self):
        """测试批量分析端点空列表"""
        response = client.post("/analyze/batch", json={
            "records": [],
        })

        # 应该返回验证错误
        assert response.status_code == 422

    def test_openapi_schema(self):
        """测试 OpenAPI 架构"""
        response = client.get("/openapi.json")
        assert response.status_code == 200

        data = response.json()
        assert "paths" in data
        assert "/health" in data["paths"]
        assert "/analyze" in data["paths"]

    def test_docs_page(self):
        """测试文档页面"""
        # ReDoc 文档页面
        response = client.get("/docs")
        assert response.status_code == 200
        # 应该包含 HTML 内容
        assert "<html" in response.text.lower() or response.headers["content-type"].startswith("text/html")

    def test_cors_enabled(self):
        """测试 CORS 是否启用"""
        response = client.options("/health", headers={
            "Origin": "http://example.com",
            "Access-Control-Request-Method": "POST",
        })

        # 应该允许跨域请求
        assert response.status_code == 200

    def test_api_version(self):
        """测试 API 版本"""
        response = client.get("/openapi.json")
        data = response.json()

        assert "info" in data
        assert "version" in data["info"]
        # 版本应为语义化版本
        version = data["info"]["version"]
        assert version.count(".") >= 1  # 至少包含一个点
