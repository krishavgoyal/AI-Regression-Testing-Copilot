from datetime import datetime, timezone
import json
from sqlalchemy import create_engine, text
from app.config import get_settings


class Repository:
    def __init__(self):
        self.engine = create_engine(get_settings().sync_database_url, pool_pre_ping=True)

    def get_run(self, run_id: str) -> dict:
        with self.engine.begin() as conn:
            row = conn.execute(text("select * from test_runs where id = :id"), {"id": run_id}).mappings().first()
            if not row:
                raise ValueError(f"Run {run_id} not found")
            return dict(row)

    def mark(self, run_id: str, status: str, totals: dict | None = None) -> None:
        now = datetime.now(timezone.utc)
        field = ", started_at = :now" if status == "running" else ", completed_at = :now" if status in ["completed", "failed"] else ""
        sql = f"update test_runs set status = :status{field}, totals = coalesce(cast(:totals as jsonb), totals) where id = :id"
        with self.engine.begin() as conn:
            conn.execute(text(sql), {"id": run_id, "status": status, "now": now, "totals": json.dumps(totals) if totals is not None else None})

    def save_sitemap(self, run_id: str, sitemap: list[dict]) -> None:
        with self.engine.begin() as conn:
            for node in sitemap:
                conn.execute(
                    text("insert into site_maps (id, test_run_id, url, parent_url, depth, metadata_json) values (gen_random_uuid(), :run_id, :url, :parent_url, :depth, cast(:metadata as jsonb))"),
                    {"run_id": run_id, "url": node["url"], "parent_url": node.get("parent_url"), "depth": node["depth"], "metadata": json.dumps(node.get("metadata", {}))},
                )

    def save_bugs(self, run_id: str, bugs: list) -> None:
        with self.engine.begin() as conn:
            for bug in bugs:
                conn.execute(
                    text("""
                        insert into bugs (id, test_run_id, severity, title, description, expected_behavior, actual_behavior, steps_to_reproduce, recommendation, evidence, jira_key)
                        values (gen_random_uuid(), :run_id, :severity, :title, :description, :expected, :actual, cast(:steps as jsonb), :recommendation, cast(:evidence as jsonb), :jira_key)
                    """),
                    {
                        "run_id": run_id,
                        "severity": bug.severity.value,
                        "title": bug.title,
                        "description": bug.description,
                        "expected": bug.expected_behavior,
                        "actual": bug.actual_behavior,
                        "steps": json.dumps(bug.steps_to_reproduce),
                        "recommendation": bug.recommendation,
                        "evidence": json.dumps(bug.evidence),
                        "jira_key": getattr(bug, "jira_key", None),
                    },
                )

    def save_reports(self, run_id: str, reports: dict[str, str]) -> None:
        with self.engine.begin() as conn:
            for report_type, path in reports.items():
                conn.execute(
                    text("insert into reports (id, test_run_id, report_type, path) values (gen_random_uuid(), :run_id, :type, :path)"),
                    {"run_id": run_id, "type": report_type, "path": path},
                )

    def save_screenshots(self, run_id: str, inventories: list) -> None:
        with self.engine.begin() as conn:
            for item in inventories:
                if not item.screenshot_path:
                    continue
                conn.execute(
                    text("insert into screenshots (id, test_run_id, url, path, diff_score) values (gen_random_uuid(), :run_id, :url, :path, :diff_score)"),
                    {"run_id": run_id, "url": item.url, "path": item.screenshot_path, "diff_score": None},
                )
