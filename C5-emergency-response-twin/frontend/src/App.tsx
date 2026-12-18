import { useEffect, useMemo, useState } from "react";
import { AmbulanceScene } from "./scenes/AmbulanceScene";
import { HospitalScene } from "./scenes/HospitalScene";
import { EcgStrip } from "./EcgStrip";
import { useTwin } from "./useTwin";
import { PHASES, type Phase, type Tick } from "./types";

function fmtClock(s: number) {
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

function vitalTone(name: string, v: number, rhythm: string) {
  if (rhythm === "VF") return "alert";
  if (name === "hr" && (v < 45 || v > 130)) return "alert";
  if (name === "spo2" && v < 92) return "alert";
  if (name === "bp" && v < 90) return "alert";
  if (name === "st" && v >= 1.5) return "warn";
  return "";
}

function phaseIndex(phase: Phase) {
  if (phase === "diverted") return PHASES.indexOf("en_route");
  if (phase === "complete") return PHASES.length - 1;
  const i = PHASES.indexOf(phase as (typeof PHASES)[number]);
  return i < 0 ? 0 : i;
}

function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const w = 160;
  const h = 36;
  const min = Math.min(...values, 0);
  const max = Math.max(...values, 1);
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - 4 - ((v - min) / (max - min || 1)) * (h - 8);
      return `${x},${y}`;
    })
    .join(" ");
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} aria-hidden>
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.8" />
    </svg>
  );
}

function Meter({ value, cap, tone }: { value: number; cap: number; tone?: string }) {
  const pct = cap > 0 ? Math.min(100, (value / cap) * 100) : 0;
  return (
    <div className={`meter ${tone ?? ""}`}>
      <span style={{ width: `${pct}%` }} />
    </div>
  );
}

function banner(tick: Tick | null) {
  if (!tick) return null;
  if (tick.patient.rhythm === "VF" || tick.patient.rhythm === "VT") {
    return { tone: "crit", text: `Arrhythmic emergency · ${tick.patient.rhythm} · PCI team must be standing by` };
  }
  if (tick.ambulance.diverted) {
    return {
      tone: "warn",
      text: `Diverted to ${tick.allocation.hospital_name}${tick.allocation.diversion_reason ? ` · ${tick.allocation.diversion_reason}` : ""}`,
    };
  }
  if (tick.patient.rhythm === "STEMI" || tick.patient.deterioration.label === "STEMI") {
    return { tone: "warn", text: "STEMI pathway active · cath lab pre-allocation in progress" };
  }
  return null;
}

export default function App() {
  const { tick, connected, send } = useTwin();
  const [view, setView] = useState<"split" | "ambulance" | "hospital">("split");

  const phase = tick?.phase ?? "collapse";
  const rhythm = tick?.patient.rhythm ?? "NSR";
  const pIdx = phaseIndex(phase);
  const progress = tick?.extras.progress ?? 0;
  const alert = banner(tick);
  const traj = tick?.patient.deterioration.trajectory ?? [];
  const vf15 = tick?.patient.deterioration.p_vf_15min ?? 0;
  const d2bStd = tick?.metrics.door_to_balloon_standard_min ?? 0;
  const d2bTwin = tick?.metrics.door_to_balloon_twin_min ?? 0;
  const d2bMax = Math.max(d2bStd, d2bTwin, 1);

  const sortedProbs = useMemo(() => {
    return Object.entries(tick?.patient.classification.probs ?? {}).sort((a, b) => b[1] - a[1]);
  }, [tick?.patient.classification.probs]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
      if (e.code === "Space") {
        e.preventDefault();
        send(tick?.running ? "pause" : "start");
      }
      if (e.key === "r") send("reset");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [send, tick?.running]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <strong>Emergency Response Twin</strong>
          <span>Pre-hospital cardiac twin · hospital command</span>
        </div>

        <div className="clock-block">
          <div>
            <span className="clock mono">T+ {fmtClock(tick?.sim_time_s ?? 0)}</span>
            <span className={`phase-pill ${phase}`}>{phase.replaceAll("_", " ")}</span>
          </div>
          <div className="clock-bar" title="Collapse to PCI">
            <span style={{ width: `${Math.round(progress * 100)}%` }} />
          </div>
        </div>

        <div className="controls">
          <span className="conn">
            <span className={`status-dot ${connected ? "live" : ""}`} />
            {connected ? "LIVE" : "OFFLINE"}
            <em>{tick?.extras.cnn_ready ? "CNN" : "RULES"}</em>
          </span>
          <select
            value={tick?.scenario_id ?? "stemi"}
            onChange={(e) => send("scenario", { scenario_id: e.target.value })}
          >
            <option value="stemi">Evolving STEMI</option>
            <option value="vf_arrest">VF arrest</option>
            <option value="unstable_afib">Unstable AFib</option>
          </select>
          <select
            value={String(tick?.speed ?? 12)}
            onChange={(e) => send("set_speed", { speed: Number(e.target.value) })}
          >
            <option value="1">1× realtime</option>
            <option value="6">6×</option>
            <option value="12">12× demo</option>
            <option value="24">24×</option>
            <option value="48">48×</option>
          </select>
          <button className="primary" onClick={() => send(tick?.running ? "pause" : "start")}>
            {tick?.running ? "Pause" : "Start"}
          </button>
          <button className="danger" onClick={() => send("reset")}>
            Reset
          </button>
        </div>
      </header>

      {alert && <div className={`banner ${alert.tone}`}>{alert.text}</div>}

      <div className="workspace">
        <div className="stage">
          <div className="stage-toggle">
            {(["split", "ambulance", "hospital"] as const).map((v) => (
              <button key={v} className={view === v ? "on" : ""} onClick={() => setView(v)}>
                {v === "split" ? "Split view" : v === "ambulance" ? "Ambulance" : "Hospital"}
              </button>
            ))}
          </div>

          {!tick && (
            <div className="empty">
              <span className="kicker">Waiting for twin stream</span>
              <p>Start the simulation to initialize the patient and hospital twins.</p>
            </div>
          )}
          {tick && view === "split" && (
            <div className="split-stage">
              <AmbulanceScene tick={tick} />
              <HospitalScene tick={tick} />
            </div>
          )}
          {tick && view === "ambulance" && <AmbulanceScene tick={tick} />}
          {tick && view === "hospital" && <HospitalScene tick={tick} />}

          <div className="narrative">
            <em>{tick?.scenario_title ?? "no scenario"}</em>
            {tick?.narrative ?? "Press Start to run the collapse-to-door loop."}
            <span className="hint">Space play/pause · R reset</span>
          </div>
        </div>

        <aside className="sidebar">
          <section className="panel">
            <h3>
              Lead II
              <span className={`pill ${rhythm === "NSR" ? "" : "hot"}`}>
                {rhythm} {((tick?.patient.classification.confidence ?? 0) * 100).toFixed(0)}%
              </span>
            </h3>
            <EcgStrip samples={tick?.ecg ?? []} rhythm={rhythm} />
          </section>

          <section className="panel">
            <h3>
              Twin vitals
              <span className="pill">{tick?.patient.deterioration.label ?? "—"}</span>
            </h3>
            <div className="vitals">
              <div className={`vital ${vitalTone("hr", tick?.patient.heart_rate ?? 0, rhythm)}`}>
                <label>HR</label>
                <b>{Math.round(tick?.patient.heart_rate ?? 0)}</b>
                <small>bpm</small>
              </div>
              <div className={`vital ${vitalTone("bp", tick?.patient.bp_sys ?? 0, rhythm)}`}>
                <label>BP</label>
                <b>
                  {Math.round(tick?.patient.bp_sys ?? 0)}/{Math.round(tick?.patient.bp_dia ?? 0)}
                </b>
                <small>mmHg</small>
              </div>
              <div className={`vital ${vitalTone("spo2", tick?.patient.spo2 ?? 0, rhythm)}`}>
                <label>SpO2</label>
                <b>{Math.round(tick?.patient.spo2 ?? 0)}</b>
                <small>%</small>
              </div>
              <div className={`vital ${vitalTone("st", tick?.patient.st_elevation_mm ?? 0, rhythm)}`}>
                <label>ST</label>
                <b>{(tick?.patient.st_elevation_mm ?? 0).toFixed(1)}</b>
                <small>mm</small>
              </div>
            </div>
            <div className="risk-row">
              <div>
                <label>15-min VF hazard</label>
                <b className={vf15 > 0.35 ? "alert-text" : ""}>{(vf15 * 100).toFixed(0)}%</b>
              </div>
              <Sparkline values={traj} />
            </div>
            <div className="probs">
              {sortedProbs.map(([k, v]) => (
                <div className="prob-row" key={k}>
                  <span>{k}</span>
                  <div className={`bar ${k === rhythm ? "hot" : ""}`}>
                    <span style={{ width: `${Math.round(v * 100)}%` }} />
                  </div>
                  <span className="mono">{Math.round(v * 100)}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="panel">
            <h3>Hospital operational twin</h3>
            <div className="alloc">
              <div>
                Destination <span className="dest-name">{tick?.allocation.hospital_name ?? "—"}</span>
              </div>
              <div className="alloc-meta">
                {tick?.allocation.cardiologist ?? "cardiologist not yet paged"}
                <br />
                bed {tick?.allocation.bed_id ?? "—"} · {tick?.allocation.cath_lab_id ?? "no lab"}
                {tick?.allocation.or_held ? " · OR HELD" : ""}
                <br />
                ETA {tick?.ambulance.eta_min?.toFixed(1) ?? "—"} min · {tick?.allocation.status}
              </div>
            </div>
            <div className="hospitals">
              {(tick?.hospitals ?? []).map((h) => {
                const load = h.icu_occupied + h.icu_reserved;
                return (
                  <div
                    key={h.id}
                    className={`h-card ${h.id === tick?.allocation.hospital_id ? "dest" : ""} ${h.accepting ? "" : "no"}`}
                  >
                    <div>
                      <strong>{h.name}</strong>
                      <small>
                        {h.drive_min.toFixed(1)} min · {h.pci_capable ? "PCI" : "no PCI"} · cath {h.cath_busy}/
                        {h.cath_labs}
                      </small>
                      <Meter
                        value={load}
                        cap={h.icu_total}
                        tone={load / h.icu_total > 0.85 ? "alert" : h.icu_reserved > 0 ? "warn" : ""}
                      />
                      <small>
                        ICU {h.icu_occupied}+{h.icu_reserved}/{h.icu_total}
                      </small>
                    </div>
                    <div className={`tag ${h.accepting ? "ok" : "bad"}`}>
                      {h.pci_capable ? (h.accepting ? "ACCEPT" : "DIVERT") : "NO PCI"}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="panel">
            <h3>Impact vs standard protocol</h3>
            <div className="hero">
              <label>Minutes saved (FMC → balloon)</label>
              <b>{tick?.metrics.minutes_saved ?? "—"}</b>
              <small>{tick?.metrics.reduction_pct ?? 0}% reduction</small>
            </div>
            <div className="compare">
              <div>
                <span>D2B standard</span>
                <Meter value={d2bStd} cap={d2bMax} tone="alert" />
                <b>{d2bStd || "—"} min</b>
              </div>
              <div>
                <span>D2B with twin</span>
                <Meter value={d2bTwin} cap={d2bMax} />
                <b>{d2bTwin || "—"} min</b>
              </div>
            </div>
            <div className="log">
              {(tick?.events ?? []).map((e, i) => (
                <div key={`${e}-${i}`}>{e}</div>
              ))}
            </div>
          </section>
        </aside>
      </div>

      <footer className="timeline">
        {PHASES.map((p, i) => {
          const on = i <= pIdx;
          const now = i === pIdx;
          return (
            <div className={`t-step ${now ? "current" : ""}`} key={p}>
              <div className={`t-dot ${on ? "on" : ""} ${now ? "now" : ""}`} />
              <div className="t-label">{p.replaceAll("_", " ")}</div>
              {i < PHASES.length - 1 && <div className={`t-line ${i < pIdx ? "on" : ""}`} />}
            </div>
          );
        })}
      </footer>
    </div>
  );
}
