"""Plan generation and retrieval endpoints.

POST /clients/{id}/generate-plan → compute macros, call LLM, persist plan
GET  /clients/{id}/plans         → scoped history (newest first)
GET  /plans/{id}                 → single plan detail
"""

from io import BytesIO
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import client_scope, get_current_user
from app.database import get_session
from app.models.client import Client
from app.models.plan import NutritionPlan
from app.models.user import User
from app.schemas.plan import GeneratePlanRequest, PlanRead
from app.services.excel_export import build_plan_workbook
from app.services.llm import generate_plan
from app.services.macro_engine import calculate_macros
from app.services.plan_render import render_plan_text, sum_macros

router = APIRouter(tags=["plans"])


@router.post("/clients/{client_id}/generate-plan", response_model=PlanRead, status_code=201)
async def generate_client_plan(
    client_id: UUID,
    body: GeneratePlanRequest,
    user: User = Depends(get_current_user),
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    client = await session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    if scope is not None and client_id not in scope:
        raise HTTPException(status_code=403, detail="Access denied")

    targets = calculate_macros(
        weight_kg=client.weight_kg or 70.0,
        goal=client.goal or "maintenance",
        cal_override=body.cal_override,
        protein_override=body.protein_override,
        carb_override=body.carb_override,
        fat_override=body.fat_override,
    )

    client_info = {
        "goal": client.goal,
        "diet_type": client.diet_type,
        "meals_per_day": client.meals_per_day,
        "medical_condition": client.medical_condition,
        "intake": client.intake,  # passes food preferences, allergies, etc. to the LLM
    }
    client_name = f"{client.first_name} {client.last_name}"
    try:
        content, model_used = await generate_plan(client_name, targets, client_info)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    plan_text = render_plan_text(client_name, targets, client_info, content)
    plan_data = {
        **content.model_dump(),
        "totals": sum_macros(content),
    }

    plan = NutritionPlan(
        client_id=client_id,
        created_by=user.id,
        week_no=body.week_no,
        cal_target=targets.cal_target,
        protein_g=targets.protein_g,
        carb_g=targets.carb_g,
        fat_g=targets.fat_g,
        plan_text=plan_text,
        plan_data=plan_data,
        input_snapshot={
            "weight_kg": client.weight_kg,
            "goal": client.goal,
            "diet_type": client.diet_type,
            "cal_override": body.cal_override,
            "protein_override": body.protein_override,
            "carb_override": body.carb_override,
            "fat_override": body.fat_override,
        },
        model_used=model_used,
    )
    session.add(plan)
    await session.commit()
    await session.refresh(plan)
    return plan


@router.get("/clients/{client_id}/plans", response_model=List[PlanRead])
async def list_client_plans(
    client_id: UUID,
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    if scope is not None and client_id not in scope:
        raise HTTPException(status_code=403, detail="Access denied")

    result = await session.execute(
        select(NutritionPlan)
        .where(NutritionPlan.client_id == client_id)
        .order_by(NutritionPlan.created_at.desc())
    )
    return result.scalars().all()


@router.get("/plans/{plan_id}", response_model=PlanRead)
async def get_plan(
    plan_id: UUID,
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    plan = await session.get(NutritionPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    if scope is not None and plan.client_id not in scope:
        raise HTTPException(status_code=403, detail="Access denied")
    return plan


@router.get("/plans/{plan_id}/export-excel")
async def export_plan_excel(
    plan_id: UUID,
    scope: Optional[List[UUID]] = Depends(client_scope),
    session: AsyncSession = Depends(get_session),
):
    plan = await session.get(NutritionPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    if scope is not None and plan.client_id not in scope:
        raise HTTPException(status_code=403, detail="Access denied")

    client = await session.get(Client, plan.client_id)
    workbook_bytes = build_plan_workbook(client, plan)
    filename = f"{client.first_name}_{client.last_name}_plan_week{plan.week_no}.xlsx"

    return StreamingResponse(
        BytesIO(workbook_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
