import { Canvas } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { HeartMesh } from "./HeartMesh";
import type { Tick } from "../types";

function AmbulanceInterior({ tick }: { tick: Tick }) {
  const arrested = tick.patient.rhythm === "VF" || tick.patient.heart_rate < 20;
  return (
    <>
      <color attach="background" args={["#070b11"]} />
      <fog attach="fog" args={["#070b11", 6, 14]} />
      <ambientLight intensity={0.28} />
      <spotLight
        position={[2.2, 4.4, 2.4]}
        intensity={arrested ? 10 : 22}
        color={arrested ? "#ff5a73" : "#d7e6ff"}
        angle={0.55}
        penumbra={0.5}
      />
      <pointLight position={[-1.5, 1.7, 0.5]} intensity={5} color="#ff3344" />
      <pointLight position={[1.2, 1.8, -1.4]} intensity={3} color="#3ee0c6" />

      <mesh position={[0, 1.15, -0.1]}>
        <boxGeometry args={[3.4, 2.2, 6.4]} />
        <meshStandardMaterial color="#121922" transparent opacity={0.28} metalness={0.45} roughness={0.4} side={2} />
      </mesh>
      <mesh position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[3.2, 6]} />
        <meshStandardMaterial color="#140c0e" />
      </mesh>
      <mesh position={[0, 0.42, 0.28]}>
        <boxGeometry args={[0.98, 0.16, 2.5]} />
        <meshStandardMaterial color="#24303c" metalness={0.2} roughness={0.55} />
      </mesh>
      <mesh position={[0, 0.7, 0.42]}>
        <capsuleGeometry args={[0.22, 1.32, 8, 16]} />
        <meshStandardMaterial color="#cbb6a6" roughness={0.85} />
      </mesh>
      <mesh position={[0, 1.24, -0.46]}>
        <sphereGeometry args={[0.155, 16, 16]} />
        <meshStandardMaterial color="#d5c4b4" />
      </mesh>
      <mesh position={[1.35, 1.05, 0.2]}>
        <boxGeometry args={[0.08, 1.1, 1.8]} />
        <meshStandardMaterial color="#1b2430" />
      </mesh>

      <HeartMesh bpm={tick.patient.heart_rate} risk={tick.patient.risk_score} arrested={arrested} />

      <Grid
        args={[8, 12]}
        cellSize={0.4}
        cellColor="#1a2734"
        sectionColor="#1e3a44"
        fadeDistance={9}
        position={[0, 0.001, 0]}
      />
      <OrbitControls enablePan={false} maxPolarAngle={1.42} minDistance={2.6} maxDistance={7.5} />
    </>
  );
}

export function AmbulanceScene({ tick }: { tick: Tick }) {
  const arrested = tick.patient.rhythm === "VF" || tick.patient.heart_rate < 20;
  return (
    <div className={`scene ${arrested ? "crit" : tick.patient.rhythm === "STEMI" ? "warn" : ""}`}>
      <div className="scene-hud">
        <div>
          <span className="kicker">Ambulance twin</span>
          <strong>
            {tick.patient.rhythm} · {Math.round(tick.patient.heart_rate)} bpm
          </strong>
        </div>
        <div className="scene-chips">
          <span>ST {tick.patient.st_elevation_mm.toFixed(1)} mm</span>
          <span>risk {tick.patient.risk_score.toFixed(2)}</span>
        </div>
      </div>
      <Canvas camera={{ position: [2.35, 2.05, 4.05], fov: 44 }}>
        <AmbulanceInterior tick={tick} />
      </Canvas>
    </div>
  );
}
