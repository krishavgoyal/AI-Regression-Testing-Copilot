import json
from pathlib import Path
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.dependencies import current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import Bug, Report, Screenshot, SiteMapNode, TestRun, User
from app.schemas.dtos import BugRead, TestRunCreate, TestRunRead
from app.services.queue import enqueue_test_run

router = APIRouter(prefix="/test-runs", tags=["test-runs"])


@router.post("", response_model=TestRunRead)
async def create_run(payload: TestRunCreate, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> TestRun:
    run = TestRun(
        user_id=user.id,
        target_url=str(payload.target_url),
        auth_config=payload.auth_config.model_dump(mode="json") if payload.auth_config else None,
        exclusions=payload.exclusions,
        priority_pages=[str(page) for page in payload.priority_pages],
        totals={"pages": 0, "passed": 0, "failed": 0, "bugs": 0, "consoleErrors": 0, "apiErrors": 0},
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)
    await enqueue_test_run(str(run.id))
    return run


@router.get("", response_model=list[TestRunRead])
async def list_runs(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[TestRun]:
    result = await db.scalars(select(TestRun).where(TestRun.user_id == user.id).order_by(desc(TestRun.created_at)).limit(50))
    return list(result)


@router.get("/{run_id}", response_model=TestRunRead)
async def get_run(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> TestRun:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/{run_id}/bugs", response_model=list[BugRead])
async def list_bugs(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[Bug]:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    result = await db.scalars(select(Bug).where(Bug.test_run_id == run_id))
    return list(result)


@router.get("/{run_id}/reports")
async def list_reports(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    reports = await db.scalars(select(Report).where(Report.test_run_id == run_id))
    return [{"id": str(report.id), "type": report.report_type, "download_url": f"/test-runs/{run_id}/reports/{report.id}/download"} for report in reports]


@router.post("/{run_id}/reports/generate")
async def generate_reports(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    reports = list(await db.scalars(select(Report).where(Report.test_run_id == run_id)))
    if reports:
        return {"status": "cached", "reports": [{"id": str(report.id), "type": report.report_type} for report in reports]}
    if run.status != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Reports are generated after the run completes")
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No report artifacts were found for this completed run. Re-run the test to regenerate reports.")


@router.get("/{run_id}/reports/view")
async def view_report(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    reports = list(await db.scalars(select(Report).where(Report.test_run_id == run_id)))
    json_report = next((report for report in reports if report.report_type == "json"), None)
    if not json_report:
        raise HTTPException(status_code=404, detail="JSON report not found")
    path = _safe_artifact_path(json_report.path)
    if not path.exists():
        if not json_report.content:
            raise HTTPException(status_code=404, detail="JSON report file not found")
        return json.loads(json_report.content.decode("utf-8"))
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/{run_id}/reports/{report_id}/download")
async def download_report(run_id: UUID, report_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> FileResponse:
    run = await db.get(TestRun, run_id)
    report = await db.get(Report, report_id)
    if not run or run.user_id != user.id or not report or report.test_run_id != run_id:
        raise HTTPException(status_code=404, detail="Report not found")
    path = _safe_artifact_path(report.path)
    media_types = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "json": "application/json"}
    media_type = media_types.get(report.report_type, "application/octet-stream")
    if path.exists():
        return FileResponse(path, media_type=media_type, filename=path.name)
    if not report.content:
        raise HTTPException(status_code=404, detail="Report file not found")
    return Response(
        content=report.content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{path.name}"'},
    )


@router.delete("/{run_id}/reports/{report_id}")
async def delete_report(run_id: UUID, report_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    run = await db.get(TestRun, run_id)
    report = await db.get(Report, report_id)
    if not run or run.user_id != user.id or not report or report.test_run_id != run_id:
        raise HTTPException(status_code=404, detail="Report not found")
    path = _safe_artifact_path(report.path)
    if path.exists():
        path.unlink()
    await db.delete(report)
    await db.commit()
    return {"status": "deleted"}


@router.get("/{run_id}/screenshots")
async def list_screenshots(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    screenshots = await db.scalars(select(Screenshot).where(Screenshot.test_run_id == run_id))
    return [{"id": str(item.id), "url": item.url, "download_url": f"/test-runs/{run_id}/screenshots/{item.id}/download"} for item in screenshots]


@router.get("/{run_id}/screenshots/{screenshot_id}/download")
async def download_screenshot(run_id: UUID, screenshot_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> FileResponse:
    run = await db.get(TestRun, run_id)
    screenshot = await db.get(Screenshot, screenshot_id)
    if not run or run.user_id != user.id or not screenshot or screenshot.test_run_id != run_id:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    path = _safe_artifact_path(screenshot.path)
    if path.exists():
        return FileResponse(path, media_type="image/png", filename=path.name)
    if not screenshot.content:
        raise HTTPException(status_code=404, detail="Screenshot file not found")
    return Response(
        content=screenshot.content,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{path.name}"'},
    )


@router.get("/{run_id}/site-map")
async def get_site_map(run_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    run = await db.get(TestRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Run not found")
    nodes = await db.scalars(select(SiteMapNode).where(SiteMapNode.test_run_id == run_id).order_by(SiteMapNode.depth, SiteMapNode.url))
    return [{"url": node.url, "parent_url": node.parent_url, "depth": node.depth, "metadata": node.metadata_json} for node in nodes]


def _safe_artifact_path(raw_path: str) -> Path:
    settings = get_settings()
    path = Path(raw_path)
    if not path.is_absolute():
        path = settings.artifact_dir / path
    try:
        path.relative_to(settings.artifact_dir)
    except ValueError:
        raise HTTPException(status_code=400, detail="Artifact path is outside the configured artifact directory")
    return path
