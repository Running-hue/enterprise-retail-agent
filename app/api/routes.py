import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.dependencies import WorkflowCallable, get_database_path, get_workflow
from app.api.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse, MetadataResponse
from app.api.services import database_is_ready, load_metadata, resolve_download, state_to_response
from app.config import CHART_DIR, REPORT_DIR
from app.config import get_agent_mode


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")


@router.get("/health", response_model=HealthResponse)
def health(database_path: Path = Depends(get_database_path), workflow: WorkflowCallable = Depends(get_workflow)) -> HealthResponse:
    database_ready = database_is_ready(database_path)
    workflow_ready = callable(workflow)
    return HealthResponse(status="ok" if database_ready and workflow_ready else "degraded", database_ready=database_ready, workflow_ready=workflow_ready, agent_mode=get_agent_mode())


@router.get("/metadata", response_model=MetadataResponse)
def metadata(database_path: Path = Depends(get_database_path)) -> MetadataResponse:
    try:
        return MetadataResponse.model_validate(load_metadata(database_path))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest, workflow: WorkflowCallable = Depends(get_workflow), database_path: Path = Depends(get_database_path)) -> AnalyzeResponse:
    if not database_is_ready(database_path):
        return AnalyzeResponse(status="failed", errors=["零售数据库不可用。"])
    try:
        state = workflow(request.query, request.report_required, database_path)
        return AnalyzeResponse.model_validate(state_to_response(state))
    except Exception as exc:
        logger.error("Workflow execution failed: %s", type(exc).__name__)
        return AnalyzeResponse(status="failed", errors=["后端执行失败，请检查服务日志。"])


def _download(filename: str, root: Path, suffixes: set[str], media_type: str) -> FileResponse:
    try:
        path = resolve_download(filename, root, suffixes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在。")
    return FileResponse(path, media_type=media_type, filename=path.name)


@router.get("/reports/{filename}")
def report(filename: str) -> FileResponse:
    return _download(filename, REPORT_DIR, {".docx"}, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@router.get("/charts/{filename}")
def chart(filename: str) -> FileResponse:
    suffix = Path(filename).suffix.lower()
    media = "image/png" if suffix == ".png" else "image/jpeg"
    return _download(filename, CHART_DIR, {".png", ".jpg", ".jpeg"}, media)
