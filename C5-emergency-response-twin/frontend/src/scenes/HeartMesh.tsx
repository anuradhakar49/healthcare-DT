import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";

export function HeartMesh({
  bpm,
  risk,
  arrested,
}: {
  bpm: number;
  risk: number;
  arrested: boolean;
}) {
  const ref = useRef<THREE.Group>(null);
  const mat = useMemo(() => {
    const c =
      arrested || risk > 0.78 ? "#ff4d6d" : risk > 0.5 ? "#e8b84a" : "#3ee0c6";
    return new THREE.MeshStandardMaterial({
      color: c,
      emissive: c,
      emissiveIntensity: 0.55,
      roughness: 0.35,
      metalness: 0.15,
      transparent: true,
      opacity: 0.92,
    });
  }, [risk, arrested]);

  useFrame(({ clock }) => {
    const g = ref.current;
    if (!g) return;
    if (arrested) {
      g.scale.setScalar(0.92);
      g.rotation.y += 0.004;
      return;
    }
    const hz = Math.max(bpm, 48) / 60;
    const t = clock.getElapsedTime();
    const pulse = Math.pow(Math.max(0, Math.sin(t * hz * Math.PI * 2)), 10);
    const s = 1 + 0.14 * pulse;
    g.scale.setScalar(s);
    g.rotation.y += 0.008;
  });

  return (
    <group ref={ref} position={[0, 1.55, 0]}>
      <mesh material={mat} position={[-0.18, 0.12, 0]} scale={[0.42, 0.42, 0.38]}>
        <sphereGeometry args={[0.5, 24, 24]} />
      </mesh>
      <mesh material={mat} position={[0.18, 0.12, 0]} scale={[0.42, 0.42, 0.38]}>
        <sphereGeometry args={[0.5, 24, 24]} />
      </mesh>
      <mesh material={mat} position={[0, -0.22, 0]} rotation={[0, 0, Math.PI]} scale={[0.55, 0.72, 0.42]}>
        <coneGeometry args={[0.5, 1, 28]} />
      </mesh>
    </group>
  );
}
