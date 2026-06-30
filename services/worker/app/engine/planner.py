import json
from openai import OpenAI
from app.config import get_settings
from app.engine.models import PageInventory, TestPlan


class AITestPlanner:
    def __init__(self):
        self.settings = get_settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key) if self.settings.openai_api_key else None

    def plan(self, target_url: str, sitemap: list[dict]) -> TestPlan:
        if not self.client:
            return self._fallback_plan(target_url, sitemap)

        prompt = {
            "target_url": target_url,
            "pages": [
                {
                    "url": node["url"],
                    "metadata": node.get("metadata", {}),
                }
                for node in sitemap[:40]
            ],
            "instruction": "Create a website-agnostic autonomous QA test plan. Return JSON with objective, flows, risks.",
        }
        response = self.client.chat.completions.create(
            model=self.settings.openai_model,
            messages=[
                {"role": "system", "content": "You are a senior QA test architect. Return strict JSON only."},
                {"role": "user", "content": json.dumps(prompt)},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content or "{}")
        return TestPlan(
            objective=data.get("objective", f"Validate core regression risks for {target_url}"),
            flows=data.get("flows", []),
            risks=data.get("risks", []),
        )

    def _fallback_plan(self, target_url: str, sitemap: list[dict]) -> TestPlan:
        flows = [
            {"name": "Visitor navigation", "checks": ["Open each discovered page", "Confirm visible content appears", "Flag pages that look broken to a visitor"]},
            {"name": "Visible component quality", "checks": ["Check links, buttons, forms, tables, icons, and images as a user would see them"]},
            {"name": "User experience health", "checks": ["Detect blank pages, stuck loading states, broken images, overflowing content, and layout issues"]},
        ]
        if any(node.get("metadata", {}).get("forms") for node in sitemap):
            flows.append({"name": "Form behavior", "checks": ["Check that visible form fields and feedback are understandable to users"]})
        return TestPlan(objective=f"Autonomously regression test visible user experience for {target_url}", flows=flows, risks=["Broken navigation", "Unresponsive controls", "Missing images", "Layout issues", "Blank or stuck pages"])


class AIBugAnalyzer:
    def __init__(self):
        self.settings = get_settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key) if self.settings.openai_api_key else None

    def enrich(self, findings: list, inventories: list[PageInventory]) -> list:
        if not self.client or not findings:
            return findings

        payload = {
            "findings": [finding.__dict__ | {"severity": finding.severity.value} for finding in findings],
            "inventory_summary": [{"url": item.url, "title": item.title, "forms": item.forms} for item in inventories[:20]],
            "instruction": "Improve each issue as a client-facing QA finding. Use only user-visible symptoms. Do not mention stack traces, console warnings, HTTP details, code, package names, file paths, tokens, databases, or implementation internals. Return JSON {'bugs': [...]} with severity, title, description, expected_behavior, actual_behavior, steps_to_reproduce, recommendation.",
        }
        response = self.client.chat.completions.create(
            model=self.settings.openai_model,
            messages=[
                {"role": "system", "content": "You are a client-facing QA analyst. Write plain English for business users. Return strict JSON only."},
                {"role": "user", "content": json.dumps(payload)},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content or "{}")
        bugs = data.get("bugs", [])
        for finding, bug in zip(findings, bugs):
            severity = str(bug.get("severity", finding.severity.value)).lower()
            if severity in {"critical", "high", "medium", "low"}:
                finding.severity = type(finding.severity)(severity)
            finding.title = bug.get("title", finding.title)
            finding.description = bug.get("description", finding.description)
            finding.expected_behavior = bug.get("expected_behavior", finding.expected_behavior)
            finding.actual_behavior = bug.get("actual_behavior", finding.actual_behavior)
            finding.steps_to_reproduce = bug.get("steps_to_reproduce", finding.steps_to_reproduce)
            finding.recommendation = bug.get("recommendation", finding.recommendation)
        return findings
