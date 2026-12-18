"""
AI-assisted decision support: turns raw model outputs (forecasts +
anomaly flags) into plain-language recommendations, plus a small
operations-research staff-reallocation suggestion.

The staff reallocation solves a mini transportation problem with
`scipy.optimize.linprog`: move "floating" nurses from under-loaded
departments to over-loaded ones, minimizing a distance-weighted cost
(moving staff between floors/departments that are already close together
is cheaper than a cross-building reassignment) while respecting how many
nurses each department can safely lend.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

UNDERLOAD_THRESHOLD = 55.0   # utilization % below which a department can lend staff
OVERLOAD_THRESHOLD = 80.0    # utilization % above which a department needs staff
LEND_RATIO = 0.20            # max share of a department's nurses that can be reassigned
MAX_BORROW_PER_DEPT = 6


@dataclass
class DeptSnapshot:
    id: str
    name: str
    floor: int
    utilization_pct: float
    nurses: int
    beds_total: int
    beds_occupied: int


def build_recommendations(
    departments: list[dict],
    forecasts: dict[str, list],
    anomalies: dict[str, dict],
) -> tuple[list[dict], dict]:
    recommendations: list[dict] = []
    rec_id = 0

    for dept in departments:
        util = dept["utilization_pct"]
        dept_forecast = forecasts.get(dept["id"], [])
        peak_forecast = max((s.mean for s in dept_forecast), default=util / 100 * dept["beds_total"])
        peak_forecast_pct = (peak_forecast / dept["beds_total"] * 100) if dept["beds_total"] else 0

        if util >= 90:
            rec_id += 1
            recommendations.append(
                {
                    "id": f"REC-{rec_id:03d}",
                    "severity": "critical",
                    "department": dept["id"],
                    "title": f"{dept['name']} at critical capacity ({util:.0f}%)",
                    "detail": f"Only {dept['beds_available']} bed(s) available out of {dept['beds_total']}.",
                    "suggested_action": "Activate overflow protocol, expedite discharges, and reassign floating nurses from lower-load departments.",
                }
            )
        elif util >= 75:
            rec_id += 1
            recommendations.append(
                {
                    "id": f"REC-{rec_id:03d}",
                    "severity": "warning",
                    "department": dept["id"],
                    "title": f"{dept['name']} approaching capacity ({util:.0f}%)",
                    "detail": f"{dept['beds_available']} bed(s) remaining; monitor admission rate closely.",
                    "suggested_action": "Pre-alert on-call staff and review discharge-ready patients.",
                }
            )

        if peak_forecast_pct >= 90 and util < 90:
            rec_id += 1
            hrs = next((s.horizon_hours for s in dept_forecast if s.mean >= 0.9 * dept["beds_total"]), None)
            eta = f" in ~{hrs}h" if hrs else ""
            recommendations.append(
                {
                    "id": f"REC-{rec_id:03d}",
                    "severity": "warning",
                    "department": dept["id"],
                    "title": f"Forecast predicts saturation for {dept['name']}{eta}",
                    "detail": f"AI forecast: occupancy trending toward {peak_forecast_pct:.0f}% over the next {len(dept_forecast)}h.",
                    "suggested_action": "Proactively free up beds and pre-position staff before the predicted peak.",
                }
            )

        anomaly = anomalies.get(dept["id"])
        if anomaly and anomaly.get("is_anomaly"):
            rec_id += 1
            recommendations.append(
                {
                    "id": f"REC-{rec_id:03d}",
                    "severity": "warning",
                    "department": dept["id"],
                    "title": f"Unusual admission pattern detected in {dept['name']}",
                    "detail": (
                        f"Observed rate {anomaly['observed_admission_rate']} pts/h vs "
                        f"expected {anomaly['expected_admission_rate']} pts/h for this time of day."
                    ),
                    "suggested_action": "Investigate root cause (mass-casualty event, seasonal illness spike, data issue).",
                }
            )

    if not recommendations:
        recommendations.append(
            {
                "id": "REC-000",
                "severity": "info",
                "department": "ALL",
                "title": "All departments operating within normal capacity",
                "detail": "No critical thresholds breached and no anomalies detected.",
                "suggested_action": "Continue routine monitoring.",
            }
        )

    staff_plan = _optimize_staff_allocation(departments)
    return recommendations, staff_plan


def _optimize_staff_allocation(departments: list[dict]) -> dict:
    """Small transportation-problem LP: reassign floating nurses from
    under-loaded to over-loaded departments at minimum "distance" cost."""
    lenders = [d for d in departments if d["utilization_pct"] < UNDERLOAD_THRESHOLD and d["staff_nurses"] > 0]
    borrowers = [d for d in departments if d["utilization_pct"] > OVERLOAD_THRESHOLD]

    if not lenders or not borrowers:
        return {"transfers": [], "note": "No reallocation needed — no department is both under- and over-loaded."}

    supply = {d["id"]: max(0, int(d["staff_nurses"] * LEND_RATIO)) for d in lenders}
    demand = {
        d["id"]: min(MAX_BORROW_PER_DEPT, max(1, round((d["utilization_pct"] - OVERLOAD_THRESHOLD) / 10) + 1))
        for d in borrowers
    }

    total_supply = sum(supply.values())
    total_demand = sum(demand.values())
    if total_supply == 0 or total_demand == 0:
        return {"transfers": [], "note": "No spare staff capacity available to reallocate right now."}

    # Scale demand down if it exceeds what lenders can actually provide,
    # so the LP always stays feasible.
    if total_demand > total_supply:
        scale = total_supply / total_demand
        demand = {k: v * scale for k, v in demand.items()}

    lender_ids = list(supply.keys())
    borrower_ids = list(demand.keys())
    dept_floor = {d["id"]: d["floor"] for d in departments}

    n, m = len(lender_ids), len(borrower_ids)
    # Cost matrix: 1 + floor distance (keeps costs strictly positive)
    cost = np.array(
        [[1 + abs(dept_floor[i] - dept_floor[j]) for j in borrower_ids] for i in lender_ids]
    ).flatten()

    # Variables x_ij (n*m of them). Constraints:
    #   sum_j x_ij <= supply_i   for each lender i   (n rows)
    #   sum_i x_ij >= demand_j   for each borrower j (m rows) -> as -sum <= -demand
    A_ub = []
    b_ub = []
    for i in range(n):
        row = [0.0] * (n * m)
        for j in range(m):
            row[i * m + j] = 1.0
        A_ub.append(row)
        b_ub.append(supply[lender_ids[i]])
    for j in range(m):
        row = [0.0] * (n * m)
        for i in range(n):
            row[i * m + j] = -1.0
        A_ub.append(row)
        b_ub.append(-demand[borrower_ids[j]])

    result = linprog(cost, A_ub=np.array(A_ub), b_ub=np.array(b_ub), bounds=(0, None), method="highs")

    transfers = []
    if result.success:
        x = result.x.reshape(n, m)
        for i, lender_id in enumerate(lender_ids):
            for j, borrower_id in enumerate(borrower_ids):
                amount = x[i, j]
                if amount >= 0.5:
                    transfers.append(
                        {
                            "from": lender_id,
                            "to": borrower_id,
                            "nurses": round(amount),
                        }
                    )

    note = (
        f"LP-optimized reallocation across {len(transfers)} route(s)."
        if transfers
        else "Optimizer found no beneficial transfer above the rounding threshold."
    )
    return {"transfers": transfers, "note": note}
