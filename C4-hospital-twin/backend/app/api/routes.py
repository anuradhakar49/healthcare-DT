"""REST API routes: simulation control/state, hospital layout, and the AI
endpoints (forecast, anomalies, recommendations)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.ai.manager import ai_manager
from app.models.schemas import ControlAction
from app.runtime import runner, state

router = APIRouter(prefix="/api", tags=["hospital-digital-twin"])


@router.get("/layout")
def get_layout():
    """Static hospital layout (floors, departments, bed counts, 3D
    positions) — used by the frontend to draw the digital twin scene."""
    return runner.hospital.layout


@router.get("/state")
def get_state():
    """Latest simulation snapshot (same payload pushed over the WebSocket)."""
    snapshot = state.get_snapshot()
    if snapshot is None:
        raise HTTPException(status_code=503, detail="Simulation not started yet — POST /api/control {action: start}")
    return snapshot


@router.get("/history/{department_id}")
def get_history(department_id: str, hours: float = 24):
    if department_id not in runner.hospital.departments:
        raise HTTPException(status_code=404, detail=f"Unknown department '{department_id}'")
    samples = state.get_history(department_id)
    cutoff = runner.env.now - hours * 60
    filtered = [s for s in samples if s.sim_time_minutes >= cutoff]
    return {
        "department": department_id,
        "points": [
            {"sim_time_minutes": s.sim_time_minutes, "occupied": s.occupied, "total": s.total}
            for s in filtered
        ],
    }


@router.post("/control")
def control(action: ControlAction):
    if action.action == "start":
        runner.start()
    elif action.action == "pause":
        runner.pause()
    elif action.action == "reset":
        runner.reset()
    elif action.action == "set_speed":
        if action.speed_factor is None:
            raise HTTPException(status_code=400, detail="speed_factor is required for set_speed")
        runner.set_speed(action.speed_factor)
    return {"ok": True, "running": runner.is_running, "speed_factor": runner.speed_factor}


@router.get("/ai/forecast/{department_id}")
def forecast(department_id: str, hours: int = 12):
    if department_id not in runner.hospital.departments:
        raise HTTPException(status_code=404, detail=f"Unknown department '{department_id}'")
    if not ai_manager.ready:
        raise HTTPException(status_code=503, detail="AI models still warming up")

    steps = ai_manager.forecast(department_id, state, runner.env.now, hours)
    dept = runner.hospital.departments[department_id]
    return {
        "department": department_id,
        "generated_at_sim_minutes": round(runner.env.now, 1),
        "model": "RandomForestRegressor (scikit-learn)",
        "points": [
            {
                "horizon_minutes": s.horizon_hours * 60,
                "timestamp_label": f"+{s.horizon_hours}h",
                "predicted_occupied_beds": round(s.mean, 1),
                "predicted_utilization_pct": round(100 * s.mean / dept.beds_total, 1) if dept.beds_total else 0,
                "lower_bound": round(s.lower, 1),
                "upper_bound": round(s.upper, 1),
            }
            for s in steps
        ],
    }


@router.get("/ai/anomalies")
def anomalies():
    if not ai_manager.ready:
        raise HTTPException(status_code=503, detail="AI models still warming up")
    result = ai_manager.all_anomalies(runner.hospital, state, runner.env.now)
    return {
        dept_id: {"department": dept_id, **flag}
        for dept_id, flag in result.items()
    }


@router.get("/ai/recommendations")
def recommendations():
    snapshot = state.get_snapshot()
    if snapshot is None or not ai_manager.ready:
        raise HTTPException(status_code=503, detail="Simulation/AI not ready yet")

    forecasts = ai_manager.all_forecasts(runner.hospital, state, runner.env.now)
    anomalies_result = ai_manager.all_anomalies(runner.hospital, state, runner.env.now)
    recs, staff_plan = ai_manager.recommendations(snapshot["departments"], forecasts, anomalies_result)
    return {
        "generated_at_sim_minutes": round(runner.env.now, 1),
        "recommendations": recs,
        "staff_reallocation": staff_plan,
    }
