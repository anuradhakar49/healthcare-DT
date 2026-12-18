export type Rhythm = "NSR" | "STEMI" | "VT" | "VF" | "AFIB" | "BRADY";

export type Phase =
  | "collapse"
  | "dispatch"
  | "on_scene"
  | "ecg_streaming"
  | "twin_initialized"
  | "predicting"
  | "hospital_reacting"
  | "en_route"
  | "diverted"
  | "arrival"
  | "pci"
  | "complete";

export interface Tick {
  type: "tick";
  sim_time_s: number;
  phase: Phase;
  speed: number;
  running: boolean;
  scenario_id: string;
  scenario_title: string;
  narrative: string;
  patient: {
    rhythm: Rhythm;
    heart_rate: number;
    spo2: number;
    bp_sys: number;
    bp_dia: number;
    st_elevation_mm: number;
    qrs_ms: number;
    risk_score: number;
    consciousness: string;
    classification: {
      rhythm: Rhythm;
      confidence: number;
      probs: Record<string, number>;
      source: string;
    };
    deterioration: {
      p_stemi: number;
      p_arrhythmia: number;
      p_vf_15min: number;
      p_worsening: number;
      risk_score: number;
      label: string;
      trajectory: number[];
      minutes_ahead: number[];
    };
  };
  ecg: number[];
  ecg_fs: number;
  ambulance: {
    lat: number;
    lon: number;
    heading_deg: number;
    speed_kmh: number;
    eta_min: number;
    destination_id: string;
    destination_name: string;
    diverted: boolean;
  };
  hospitals: {
    id: string;
    name: string;
    lat: number;
    lon: number;
    distance_km: number;
    drive_min: number;
    pci_capable: boolean;
    icu_total: number;
    icu_occupied: number;
    icu_reserved: number;
    cath_labs: number;
    cath_busy: number;
    cardiologists: number;
    or_held: boolean;
    accepting: boolean;
    diversion_reason: string | null;
  }[];
  allocation: {
    hospital_id: string;
    hospital_name: string;
    bed_id: string | null;
    cath_lab_id: string | null;
    cardiologist: string | null;
    or_held: boolean;
    diverted: boolean;
    diversion_reason: string | null;
    status: string;
  };
  metrics: {
    door_to_balloon_standard_min: number;
    door_to_balloon_twin_min: number;
    fmc_to_balloon_standard_min: number;
    fmc_to_balloon_twin_min: number;
    minutes_saved: number;
    reduction_pct: number;
    diversion_count: number;
    staff_task_load_index: number;
  };
  events: string[];
  extras: {
    progress: number;
    cnn_ready: boolean;
    beats: { t: number; phase: string; text: string }[];
    true_rhythm: string;
  };
}

export const PHASES = [
  "collapse",
  "dispatch",
  "on_scene",
  "ecg_streaming",
  "twin_initialized",
  "predicting",
  "hospital_reacting",
  "en_route",
  "arrival",
  "pci",
] as const;
