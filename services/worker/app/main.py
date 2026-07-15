import asyncio
import json
import logging
from redis.asyncio import Redis
from app.config import get_settings
from app.engine.browser_crawler import BrowserCrawler
from app.engine.crawler import AutonomousCrawler
from app.engine.executor import PlaywrightTestExecutor
from app.engine.models import AuthInput
from app.engine.planner import AIBugAnalyzer, AITestPlanner
from app.integrations.jira import JiraClient
from app.reporting.reports import ReportGenerator
from app.repository import Repository

logger = logging.getLogger(__name__)


async def run_once(run_id: str) -> None:
    settings = get_settings()
    repo = Repository()
    run = repo.get_run(run_id)
    repo.mark(run_id, "running")

    auth = AuthInput(**run["auth_config"]) if run.get("auth_config") else None
    crawler = AutonomousCrawler(settings.max_pages, settings.max_depth)
    sitemap = crawler.crawl(run["target_url"], run.get("exclusions"), run.get("priority_pages"))
    sitemap = await BrowserCrawler(settings.max_pages, settings.max_depth).expand(run["target_url"], sitemap, run.get("exclusions"))
    repo.save_sitemap(run_id, sitemap)

    plan = AITestPlanner().plan(run["target_url"], sitemap)
    inventories, findings, auth_result = await PlaywrightTestExecutor(settings.artifact_dir).execute(run_id, run["target_url"], sitemap, auth)
    findings = AIBugAnalyzer().enrich(findings, inventories)

    jira = JiraClient()
    for bug in findings:
        try:
            bug.jira_key = await jira.create_ticket(bug)
        except Exception:
            bug.jira_key = None

    reports = ReportGenerator(settings.artifact_dir).generate(run_id, run["target_url"], plan, inventories, findings, auth_result)
    repo.save_bugs(run_id, findings)
    repo.save_screenshots(run_id, inventories)
    repo.save_reports(run_id, reports)
    repo.mark(
        run_id,
        "completed",
        {
            "pages": len(inventories),
            "passed": max(len(inventories) - len(findings), 0),
            "failed": len(findings),
            "bugs": len(findings),
            "consoleErrors": sum(len(item.console_errors) for item in inventories),
            "apiErrors": sum(len(item.network_failures) for item in inventories),
            "screenshots": len([item for item in inventories if item.screenshot_path]),
        },
    )


async def worker_loop() -> None:
    settings = get_settings()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    while True:
        _, raw = await redis.brpop(settings.worker_queue)
        message = json.loads(raw)
        try:
            await run_once(message["run_id"])
        except Exception:
            logger.exception("Test run failed", extra={"run_id": message.get("run_id")})
            try:
                Repository().mark(message["run_id"], "failed")
            except Exception:
                logger.exception("Could not mark failed test run", extra={"run_id": message.get("run_id")})


if __name__ == "__main__":
    asyncio.run(worker_loop())
