from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.workspace import Workspace

router = APIRouter()


class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


@router.get("/")
async def list_workspaces(user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user["id"]))
    workspaces = result.scalars().all()
    return [
        {
            "id": str(w.id),
            "name": w.name,
            "description": w.description,
            "plan": w.plan,
            "created_at": w.created_at.isoformat(),
        }
        for w in workspaces
    ]


@router.post("/")
async def create_workspace(body: WorkspaceCreate, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    workspace = Workspace(name=body.name, description=body.description, owner_id=user["id"])
    db.add(workspace)
    await db.flush()
    return {"id": str(workspace.id), "name": workspace.name}


@router.get("/{workspace_id}")
async def get_workspace(workspace_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    workspace = await db.get(Workspace, workspace_id)
    if not workspace or workspace.owner_id != user["id"]:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "description": workspace.description,
        "plan": workspace.plan,
        "created_at": workspace.created_at.isoformat(),
    }


@router.delete("/{workspace_id}")
async def delete_workspace(workspace_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    workspace = await db.get(Workspace, workspace_id)
    if not workspace or workspace.owner_id != user["id"]:
        raise HTTPException(status_code=404, detail="Workspace not found")
    await db.delete(workspace)
    return {"message": "Workspace deleted"}
