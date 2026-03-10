from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.report import Report
from app.models.analysis import Analysis

router = APIRouter()


class ReportRequest(BaseModel):
    workspace_id: str
    analysis_id: Optional[str] = None
    title: str
    format: str = "pdf"  # pdf, pptx, docx


@router.post("/generate")
async def generate_report(body: ReportRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    # Get analysis if provided
    analysis = None
    if body.analysis_id:
        analysis = await db.get(Analysis, body.analysis_id)
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")

    report = Report(
        workspace_id=body.workspace_id,
        analysis_id=body.analysis_id,
        title=body.title,
        format=body.format,
        status="generating",
    )
    db.add(report)
    await db.flush()

    # TODO: Generate report using Agent Redacteur + PDF generator
    # For now, mark as pending
    report.status = "pending"

    return {
        "id": str(report.id),
        "title": report.title,
        "status": report.status,
    }


@router.get("/{report_id}")
async def get_report(report_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    report = await db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": str(report.id),
        "title": report.title,
        "status": report.status,
        "format": report.format,
        "executive_summary": report.executive_summary,
        "recommendations": report.recommendations,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/{report_id}/download")
async def download_report(report_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    report = await db.get(Report, report_id)
    if not report or not report.file_path:
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(report.file_path, filename=f"{report.title}.{report.format}")
