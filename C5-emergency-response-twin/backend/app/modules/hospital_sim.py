"""Module C — Hospital operational twin.

ICU occupancy, cath-lab readiness, cardiologist paging, OR hold,
and diversion to the next PCI-capable facility when capacity is gone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import atan2, cos, radians, sin, sqrt

from ..schemas import Allocation, HospitalState


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = radians(lat1), radians(lat2)
    dp = radians(lat2 - lat1)
    dl = radians(lon2 - lon1)
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * r * atan2(sqrt(a), sqrt(1 - a))


STAFF = {
    "st-marys": "Dr. Chen, interventional cardiology",
    "riverside": "Dr. Okonkwo, interventional cardiology",
    "county": "Dr. Patel, general cardiology (no PCI nights)",
}


@dataclass
class Facility:
    id: str
    name: str
    lat: float
    lon: float
    pci_capable: bool
    icu_total: int
    icu_occupied: int
    icu_reserved: int = 0
    cath_labs: int = 1
    cath_busy: int = 0
    cardiologists: int = 1
    or_held: bool = False
    cardiologist_name: str = ""

    @property
    def icu_free(self) -> int:
        return self.icu_total - self.icu_occupied - self.icu_reserved

    @property
    def cath_free(self) -> int:
        return max(0, self.cath_labs - self.cath_busy)

    def can_accept_stemi(self) -> tuple[bool, str | None]:
        if not self.pci_capable:
            return False, "not PCI-capable"
        if self.cath_free <= 0:
            return False, "cath lab occupied — no standby suite"
        if self.icu_free <= 0:
            return False, "no ICU bed for post-PCI recovery"
        if self.cardiologists <= 0:
            return False, "no interventional cardiologist on duty"
        return True, None


@dataclass
class HospitalNetwork:
    origin_lat: float = 40.7282
    origin_lon: float = -73.9942
    diverted: bool = False
    diversion_from: str | None = None
    diversion_reason: str | None = None
    destination_id: str = "st-marys"
    allocation: Allocation | None = None
    events: list[str] = field(default_factory=list)
    _paged: bool = False
    _reserved: bool = False

    def __post_init__(self) -> None:
        self.facilities: list[Facility] = [
            Facility(
                id="st-marys",
                name="St. Mary's PCI Center",
                lat=40.7410,
                lon=-73.9890,
                pci_capable=True,
                icu_total=8,
                icu_occupied=7,  # tight — likely diversion after reserve
                cath_labs=1,
                cath_busy=1,  # currently in a case → initial diversion
                cardiologists=1,
                cardiologist_name=STAFF["st-marys"],
            ),
            Facility(
                id="riverside",
                name="Riverside Heart Institute",
                lat=40.7580,
                lon=-73.9710,
                pci_capable=True,
                icu_total=12,
                icu_occupied=6,
                cath_labs=2,
                cath_busy=0,
                cardiologists=2,
                cardiologist_name=STAFF["riverside"],
            ),
            Facility(
                id="county",
                name="County General",
                lat=40.7190,
                lon=-73.9820,
                pci_capable=False,
                icu_total=16,
                icu_occupied=11,
                cath_labs=0,
                cath_busy=0,
                cardiologists=1,
                cardiologist_name=STAFF["county"],
            ),
        ]
        # Nearest PCI is St. Mary's but it is full — the loop's point
        self.destination_id = "st-marys"

    def reset(self) -> None:
        self.__post_init__()
        self.diverted = False
        self.diversion_from = None
        self.diversion_reason = None
        self.allocation = None
        self.events = []
        self._paged = False
        self._reserved = False

    def facility(self, fid: str) -> Facility:
        return next(f for f in self.facilities if f.id == fid)

    def drive_min(self, lat: float, lon: float, f: Facility) -> float:
        km = _haversine_km(lat, lon, f.lat, f.lon)
        return km / 35.0 * 60.0  # urban 35 km/h effective

    def snapshot(self, amb_lat: float, amb_lon: float) -> list[HospitalState]:
        out = []
        for f in self.facilities:
            ok, reason = f.can_accept_stemi()
            km = _haversine_km(amb_lat, amb_lon, f.lat, f.lon)
            out.append(
                HospitalState(
                    id=f.id,
                    name=f.name,
                    lat=f.lat,
                    lon=f.lon,
                    distance_km=round(km, 2),
                    drive_min=round(self.drive_min(amb_lat, amb_lon, f), 1),
                    pci_capable=f.pci_capable,
                    icu_total=f.icu_total,
                    icu_occupied=f.icu_occupied,
                    icu_reserved=f.icu_reserved,
                    cath_labs=f.cath_labs,
                    cath_busy=f.cath_busy,
                    cardiologists=f.cardiologists,
                    or_held=f.or_held,
                    accepting=ok,
                    diversion_reason=None if ok else reason,
                )
            )
        return out

    def react(self, risk_label: str, risk_score: float, amb_lat: float, amb_lon: float) -> Allocation:
        """Bidirectional loop: twin prediction → resource action → destination."""
        needs_pci = risk_label in ("STEMI", "arrhythmic_emergency")
        needs_bed = needs_pci or risk_score >= 0.5
        ranked = sorted(
            self.facilities,
            key=lambda f: (not f.pci_capable, self.drive_min(amb_lat, amb_lon, f)),
        )

        chosen: Facility | None = None
        reason = None
        diverted = False
        origin = ranked[0]

        if needs_pci:
            for i, f in enumerate(ranked):
                ok, why = f.can_accept_stemi()
                if ok:
                    chosen = f
                    if i > 0 or f.id != origin.id:
                        # only divert if nearest cannot take the case
                        nearest_ok, nearest_why = origin.can_accept_stemi()
                        if not nearest_ok:
                            diverted = True
                            reason = nearest_why
                    break
                reason = why
            if chosen is None:
                chosen = next((f for f in ranked if f.pci_capable), ranked[0])
                diverted = True
                reason = reason or "all PCI centers at capacity"
        elif needs_bed:
            bed_ranked = sorted(self.facilities, key=lambda f: self.drive_min(amb_lat, amb_lon, f))
            chosen = next((f for f in bed_ranked if f.icu_free > 0), origin)
        else:
            chosen = origin

        assert chosen is not None
        if diverted and not self.diverted:
            self.events.append(
                f"DIVERT {origin.name} → {chosen.name} ({reason})"
            )
            self.diversion_from = origin.id
            self.diversion_reason = reason
            self.diverted = True

        self.destination_id = chosen.id

        if needs_pci and not self._paged:
            self.events.append(f"PAGE {chosen.cardiologist_name} @ {chosen.name}")
            self._paged = True

        if needs_pci and not self._reserved and chosen.can_accept_stemi()[0]:
            chosen.icu_reserved += 1
            chosen.or_held = True
            if chosen.cath_busy < chosen.cath_labs:
                chosen.cath_busy += 1
            self._reserved = True
            self.events.append(
                f"RESERVE ICU bed {chosen.icu_occupied + chosen.icu_reserved}/{chosen.icu_total} "
                f"+ cath lab + OR hold @ {chosen.name}"
            )
        elif needs_bed and not needs_pci and not self._reserved and chosen.icu_free > 0:
            chosen.icu_reserved += 1
            self._reserved = True
            self.events.append(
                f"RESERVE ICU bed {chosen.icu_occupied + chosen.icu_reserved}/{chosen.icu_total} @ {chosen.name}"
            )

        bed = None
        lab = None
        if self._reserved:
            bed = f"ICU-{chosen.icu_occupied + chosen.icu_reserved:02d}"
            lab = "CATH-1" if chosen.or_held else None
        status = "pre-allocated" if self._reserved else "pending capacity"
        if diverted:
            status = "diverted — " + status

        self.allocation = Allocation(
            hospital_id=chosen.id,
            hospital_name=chosen.name,
            bed_id=bed,
            cath_lab_id=lab,
            cardiologist=chosen.cardiologist_name if self._paged else None,
            or_held=chosen.or_held,
            diverted=self.diverted,
            diversion_from=self.diversion_from,
            diversion_reason=self.diversion_reason,
            status=status,
        )
        return self.allocation

    def on_arrival(self) -> None:
        f = self.facility(self.destination_id)
        if self._reserved and f.icu_reserved > 0:
            f.icu_reserved -= 1
            f.icu_occupied += 1
            self.events.append(f"ARRIVAL — {f.name} bed occupied, PCI team in lab")

    def door_to_balloon(self, standard: bool) -> float:
        """Minutes from hospital arrival to balloon inflation."""
        if standard:
            # triage 8, ECG 7, team assemble 18, table 12, access+wire 22, wait for ICU 10
            extra = 12.0 if self.diverted else 0.0
            return 8 + 7 + 18 + 12 + 22 + 10 + extra
        # twin: ECG already read, team waiting, table ready, bed held
        return 8 + 6 + 14 + 4  # 32 min typical
