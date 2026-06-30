import httpx
from app.config import get_settings
from app.engine.models import BugFinding


class JiraClient:
    def __init__(self):
        self.settings = get_settings()

    async def create_ticket(self, bug: BugFinding) -> str | None:
        if not all([self.settings.jira_base_url, self.settings.jira_email, self.settings.jira_api_token, self.settings.jira_project_key]):
            return None
        payload = {
            "fields": {
                "project": {"key": self.settings.jira_project_key},
                "summary": f"[{bug.severity.value.upper()}] {bug.title}",
                "description": self._description(bug),
                "issuetype": {"name": "Bug"},
                "labels": ["ai-regression-copilot"],
            }
        }
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{self.settings.jira_base_url.rstrip('/')}/rest/api/2/issue",
                auth=(self.settings.jira_email, self.settings.jira_api_token),
                json=payload,
            )
            response.raise_for_status()
            return response.json().get("key")

    def _description(self, bug: BugFinding) -> str:
        steps = "\n".join(f"# {step}" for step in bug.steps_to_reproduce)
        return f"""Severity: {bug.severity.value}

Description:
{bug.description}

Expected Behaviour:
{bug.expected_behavior}

Actual Behaviour:
{bug.actual_behavior}

Steps to Reproduce:
{steps}

Recommendation:
{bug.recommendation}

Evidence:
{bug.evidence}
"""
