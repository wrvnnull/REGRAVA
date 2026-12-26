"""Regression tests for issue #26: breaking_contract_changes metric + head SHA."""

import asyncio
from pathlib import Path

import app.services.pr_analysis_service as pr_module
from app.services.pr_analysis_service import PRAnalysisService

BASE = """
from pydantic import BaseModel

class Item(BaseModel):
    id: int
    name: str
"""

HEAD = """
from pydantic import BaseModel

class Item(BaseModel):
    id: int
"""


def test_pr_analysis_populates_breaking_metric_and_uses_head_sha(monkeypatch):
    captured = {}

    async def fake_get_pr_files(user_id, repo_name, pr_number):
        return {
            "title": "Remove name",
            "author": "tester",
            "base_ref": "main",
            "head_ref": "feature-branch",
            "head_sha": "abc123headsha",
            "files": [
                {
                    "filename": "app/models.py",
                    "base_content": BASE,
                    "head_content": HEAD,
                }
            ],
        }

    async def fake_frontend_files(user_id, repo_full_name, head_sha):
        captured["head_sha"] = head_sha
        return {}

    monkeypatch.setattr(pr_module.github_service, "get_pull_request_files", fake_get_pr_files)
    monkeypatch.setattr(pr_module.github_service, "get_repository_frontend_files", fake_frontend_files)
    monkeypatch.setattr(pr_module.db, "save_pr_analysis", lambda **kwargs: captured.update(kwargs))

    result = asyncio.run(PRAnalysisService().analyze_pull_request("u1", "owner/repo", 26))

    assert captured["head_sha"] == "abc123headsha"
    assert result["metrics"]["breaking_contract_changes"] >= 1
    assert captured["metrics"]["breaking_contract_changes"] == result["metrics"]["breaking_contract_changes"]


def test_both_services_emit_breaking_contract_changes_metric():
    services = Path(__file__).resolve().parents[1] / "app" / "services"
    for name in ("pr_analysis_service.py", "regrava_review_service.py"):
        source = (services / name).read_text(encoding="utf-8")
        assert '"breaking_contract_changes": breaking_contract_changes_cnt' in source, name
