import { Canvas } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import type { Tick } from "../types";

function Bed({
  x,
  z,
  state,
}: {
  x: number;
  z: number;
  state: "empty" | "occ" | "reserved" | "patient";
}) {
  const color =
    state === "patient" ? "#3ee0c6" : state === "reserved" ? "#e8b84a" : state === "occ" ? "#ff4d6d" : "#2a3648";
  return (
    <group position={[x, 0, z]}>
      <mesh position={[0, 0.18, 0]}>
        <boxGeometry args={[0.7, 0.16, 1.15]} />
        <meshStandardMaterial color={color} emissive={state === "empty" ? "#000" : color} emissiveIntensity={0.32} />
      </mesh>
      <mesh position={[0, 0.05, 0]}>
        <boxGeometry args={[0.78, 0.08, 1.22]} />
        <meshStandardMaterial color="#161e28" />
      </mesh>
    </group>
  );
}

function HospitalInterior({ tick }: { tick: Tick }) {
  const dest = tick.allocation.hospital_id;
  const destH = tick.hospitals.find((h) => h.id === dest);
  const beds: { x: number; z: number; state: "empty" | "occ" | "reserved" | "patient" }[] = [];
  const total = destH?.icu_total ?? 8;
  const occ = destH?.icu_occupied ?? 0;
  const reserved = destH?.icu_reserved ?? 0;
  for (let i = 0; i < total; i++) {
    const col = i % 4;
    const row = Math.floor(i / 4);
    let state: "empty" | "occ" | "reserved" | "patient" = "empty";
    if (i < occ) state = "occ";
    else if (i < occ + reserved) state = i === occ + reserved - 1 && tick.allocation.bed_id ? "patient" : "reserved";
    beds.push({ x: col * 1.15 - 1.7, z: row * 1.6 - 1.2, state });
  }
  const uTravel = Math.min(1, Math.max(0, (tick.sim_time_s - 780) / 900));
  const ambX = -4.2 + uTravel * 4.2;

  return (
    <>
      <color attach="background" args={["#070b11"]} />
      <fog attach="fog" args={["#070b11", 10, 22]} />
      <ambientLight intensity={0.38} />
      <directionalLight position={[6, 10, 4]} intensity={1.55} />
      <pointLight position={[0, 3.2, 0]} intensity={7} color="#3ee0c6" />

      <mesh position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[16, 12]} />
        <meshStandardMaterial color="#0c131b" />
      </mesh>
      <mesh position={[0, 1.1, 0]}>
        <boxGeometry args={[5.6, 2.2, 4.6]} />
        <meshStandardMaterial color="#3ee0c6" transparent opacity={0.06} />
      </mesh>
      {beds.map((b, i) => (
        <Bed key={i} x={b.x} z={b.z} state={b.state} />
      ))}
      <mesh position={[4.2, 0.7, 0.4]}>
        <boxGeometry args={[2.2, 1.4, 2.4]} />
        <meshStandardMaterial color={tick.allocation.or_held ? "#e8b84a" : "#223044"} transparent opacity={0.4} />
      </mesh>
      <mesh position={[-4.6, 0.05, 3.2]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[5.2, 2.4]} />
        <meshStandardMaterial color="#101820" />
      </mesh>
      <mesh position={[ambX - 4.6 + 2.6, 0.2, 3.2]}>
        <boxGeometry args={[0.42, 0.2, 0.2]} />
        <meshStandardMaterial color="#ff4d6d" emissive="#ff4d6d" emissiveIntensity={0.7} />
      </mesh>
      <Grid args={[20, 16]} cellSize={0.5} cellColor="#172430" sectionColor="#1a4a44" fadeDistance={18} />
      <OrbitControls enablePan={false} maxPolarAngle={1.28} minDistance={4.2} maxDistance={15} />
    </>
  );
}

export function HospitalScene({ tick }: { tick: Tick }) {
  const destH = tick.hospitals.find((h) => h.id === tick.allocation.hospital_id);
  return (
    <div className={`scene ${tick.ambulance.diverted ? "warn" : ""}`}>
      <div className="scene-hud">
        <div>
          <span className="kicker">Hospital command</span>
          <strong>{destH?.name ?? "Unassigned"}</strong>
        </div>
        <div className="scene-chips">
          <span>ETA {tick.ambulance.eta_min.toFixed(1)} min</span>
          {tick.ambulance.diverted && <span className="hot">Diverted</span>}
          {tick.allocation.or_held && <span>Cath held</span>}
        </div>
      </div>
      <div className="legend">
        <i className="occ" /> occupied
        <i className="res" /> reserved
        <i className="pat" /> this patient
      </div>
      <Canvas camera={{ position: [5.8, 6.8, 7.6], fov: 40 }}>
        <HospitalInterior tick={tick} />
      </Canvas>
    </div>
  );
}
