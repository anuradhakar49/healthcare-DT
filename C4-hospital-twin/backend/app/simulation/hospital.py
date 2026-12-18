"""
Static + dynamic hospital model: departments, bed resources and staff.

The "digital twin" idea is implemented literally here: `Hospital` is built
from the same `hospital_layout.json` file that the 3D frontend uses to draw
the building, so the simulated bed counts and the rendered floor plan can
never drift apart.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import simpy


@dataclass
class Department:
    id: str
    name: str
    color: str
    beds_total: int
    doctors: int
    nurses: int
    position: dict
    size: dict
    floor: int
    bed_resource: simpy.Resource = field(init=False, repr=False)
    occupants: dict = field(default_factory=dict)  # patient_id -> Patient

    def attach_env(self, env: simpy.Environment) -> None:
        self.bed_resource = simpy.Resource(env, capacity=self.beds_total)

    @property
    def beds_occupied(self) -> int:
        return len(self.occupants)

    @property
    def beds_available(self) -> int:
        return max(0, self.beds_total - self.beds_occupied)

    @property
    def utilization_pct(self) -> float:
        if self.beds_total == 0:
            return 0.0
        return round(100.0 * self.beds_occupied / self.beds_total, 1)

    @property
    def critical_patients(self) -> int:
        return sum(1 for p in self.occupants.values() if p.severity >= 4)


class Hospital:
    """Loads the layout JSON and exposes departments keyed by id."""

    def __init__(self, layout_path: Path):
        self.layout_path = layout_path
        with open(layout_path, "r", encoding="utf-8") as f:
            self.layout = json.load(f)

        self.name: str = self.layout["hospital_name"]
        self.departments: dict[str, Department] = {}
        for floor in self.layout["floors"]:
            for dept in floor["departments"]:
                d = Department(
                    id=dept["id"],
                    name=dept["name"],
                    color=dept["color"],
                    beds_total=dept["beds"],
                    doctors=dept["staff"]["doctors"],
                    nurses=dept["staff"]["nurses"],
                    position=dept["position"],
                    size=dept["size"],
                    floor=floor["floor_id"],
                )
                self.departments[d.id] = d

        self.defaults = self.layout.get("simulation_defaults", {})

    def attach_env(self, env: simpy.Environment) -> None:
        for dept in self.departments.values():
            dept.attach_env(env)

    @property
    def total_beds(self) -> int:
        return sum(d.beds_total for d in self.departments.values())

    @property
    def total_occupied(self) -> int:
        return sum(d.beds_occupied for d in self.departments.values())

    def reset_occupants(self) -> None:
        for dept in self.departments.values():
            dept.occupants = {}
