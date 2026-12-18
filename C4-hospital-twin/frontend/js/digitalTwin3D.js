/**
 * 3D "digital twin" view of the hospital, built with Three.js.
 *
 * Each department from hospital_layout.json becomes a colored floor zone
 * with a grid of small "bed" boxes on it. Bed colors update live as the
 * WebSocket feed reports occupancy: grey = free, orange = occupied,
 * red = occupied by a critical-severity patient. Floors are stacked
 * vertically so the whole building reads as a small "metaverse" you can
 * orbit around.
 *
 * Exposes `window.DigitalTwin3D` with `init(layout)` and
 * `update(departmentsState)` so plain <script> files (main.js) can drive it
 * without needing to be ES modules themselves.
 */
import * as THREE from "../vendor/three/three.module.js";
import { OrbitControls } from "../vendor/three/OrbitControls.js";

const FLOOR_HEIGHT = 7;
const BED_SIZE = { w: 0.55, h: 0.35, d: 0.55 };
const BED_GAP = 0.35;

function makeTextSprite(text, color = "#e7ecf5") {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  const fontSize = 46;
  canvas.width = 512;
  canvas.height = 128;
  ctx.font = `700 ${fontSize}px Inter, sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  // background pill
  ctx.fillStyle = "rgba(10,15,26,0.75)";
  const textWidth = ctx.measureText(text).width;
  const pad = 24;
  ctx.beginPath();
  ctx.roundRect((canvas.width - textWidth) / 2 - pad, canvas.height / 2 - fontSize / 2 - 12, textWidth + pad * 2, fontSize + 24, 16);
  ctx.fill();
  ctx.fillStyle = color;
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);

  const texture = new THREE.CanvasTexture(canvas);
  const material = new THREE.SpriteMaterial({ map: texture, depthTest: false, transparent: true });
  const sprite = new THREE.Sprite(material);
  sprite.scale.set(6, 1.5, 1);
  return sprite;
}

class DigitalTwin3DImpl {
  constructor() {
    this.deptMeta = {}; // id -> { beds: [THREE.Mesh, ...], zoneMesh, totalBeds }
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.hoverTarget = null;
  }

  init(layout) {
    const wrap = document.getElementById("twin-canvas-wrap");
    const canvas = document.getElementById("twin-canvas");
    const tooltip = document.getElementById("twin-tooltip");

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x060a13);
    this.scene.fog = new THREE.Fog(0x060a13, 35, 75);

    const aspect = wrap.clientWidth / wrap.clientHeight;
    this.camera = new THREE.PerspectiveCamera(45, aspect, 0.1, 200);
    this.camera.position.set(28, 26, 30);

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(wrap.clientWidth, wrap.clientHeight);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, FLOOR_HEIGHT, 0);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxDistance = 80;
    this.controls.minDistance = 10;
    this.controls.maxPolarAngle = Math.PI / 2.1;

    this._setupLights();
    this._buildBuilding(layout);

    canvas.addEventListener("pointermove", (e) => this._onPointerMove(e, tooltip));
    window.addEventListener("resize", () => this._onResize());

    this._animate();
  }

  _setupLights() {
    const ambient = new THREE.AmbientLight(0x8899cc, 0.7);
    this.scene.add(ambient);

    const dir = new THREE.DirectionalLight(0xffffff, 1.1);
    dir.position.set(20, 40, 15);
    this.scene.add(dir);

    const rim = new THREE.PointLight(0x38bdf8, 0.5, 100);
    rim.position.set(-20, 15, -20);
    this.scene.add(rim);
  }

  _buildBuilding(layout) {
    layout.floors.forEach((floor) => {
      const y = floor.floor_id * FLOOR_HEIGHT;

      // Floor slab
      const slabGeo = new THREE.BoxGeometry(34, 0.4, 24);
      const slabMat = new THREE.MeshStandardMaterial({ color: 0x111a2e, roughness: 0.9 });
      const slab = new THREE.Mesh(slabGeo, slabMat);
      slab.position.set(0, y - 0.2, 0);
      this.scene.add(slab);

      const floorLabel = makeTextSprite(floor.name, "#818cf8");
      floorLabel.position.set(-14, y + 0.6, -13);
      this.scene.add(floorLabel);

      floor.departments.forEach((dept) => this._buildDepartment(dept, y));
    });
  }

  _buildDepartment(dept, floorY) {
    const { x, z } = dept.position;
    const { width, depth } = dept.size;
    const color = new THREE.Color(dept.color);

    // Zone floor plate
    const zoneGeo = new THREE.BoxGeometry(width, 0.15, depth);
    const zoneMat = new THREE.MeshStandardMaterial({
      color,
      transparent: true,
      opacity: 0.18,
      emissive: color,
      emissiveIntensity: 0.15,
    });
    const zone = new THREE.Mesh(zoneGeo, zoneMat);
    zone.position.set(x, floorY, z);
    zone.userData = { departmentId: dept.id, departmentName: dept.name };
    this.scene.add(zone);

    // Wireframe border
    const edges = new THREE.EdgesGeometry(zoneGeo);
    const border = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.6 }));
    border.position.copy(zone.position);
    this.scene.add(border);

    // Label
    const label = makeTextSprite(dept.name, "#e7ecf5");
    label.position.set(x, floorY + 2.6, z - depth / 2 - 0.3);
    this.scene.add(label);

    // Bed grid — sized to fill ~78% of the zone footprint regardless of
    // how many beds the department has, so small departments (e.g. an
    // 8-bed Surgery ward) look proportionate next to large ones (e.g. a
    // 30-bed General Ward) instead of clustering in a corner.
    const beds = [];
    const cols = Math.max(1, Math.ceil(Math.sqrt((dept.beds * width) / depth)));
    const rows = Math.ceil(dept.beds / cols);
    const stepX = (width * 0.78) / cols;
    const stepZ = (depth * 0.78) / rows;
    const bedSize = Math.min(stepX, stepZ) * 0.72;
    const gridW = cols * stepX;
    const gridD = rows * stepZ;
    const startX = x - gridW / 2 + stepX / 2;
    const startZ = z - gridD / 2 + stepZ / 2;

    const bedGeo = new THREE.BoxGeometry(bedSize, BED_SIZE.h, bedSize);
    for (let i = 0; i < dept.beds; i++) {
      const row = Math.floor(i / cols);
      const col = i % cols;
      const bedMat = new THREE.MeshStandardMaterial({ color: 0x2c3a58, roughness: 0.6 });
      const bed = new THREE.Mesh(bedGeo, bedMat);
      bed.position.set(startX + col * stepX, floorY + BED_SIZE.h / 2 + 0.1, startZ + row * stepZ);
      bed.userData = { departmentId: dept.id, departmentName: dept.name, bedIndex: i };
      this.scene.add(bed);
      beds.push(bed);
    }

    this.deptMeta[dept.id] = { beds, zoneMesh: zone, totalBeds: dept.beds, name: dept.name };
  }

  update(departmentsState) {
    departmentsState.forEach((dept) => {
      const meta = this.deptMeta[dept.id];
      if (!meta) return;

      const occupied = dept.beds_occupied;
      const critical = Math.min(dept.critical_patients, occupied);

      meta.beds.forEach((bed, i) => {
        let color;
        if (i < critical) color = 0xef4444; // critical
        else if (i < occupied) color = 0xf59e0b; // occupied
        else color = 0x2c3a58; // free
        bed.material.color.setHex(color);
        bed.material.emissive = new THREE.Color(color);
        bed.material.emissiveIntensity = i < occupied ? 0.35 : 0.05;
      });

      // Pulse the zone plate opacity based on utilization for a quick
      // "heat" read of pressure per department.
      const util = dept.utilization_pct / 100;
      meta.zoneMesh.material.opacity = 0.15 + util * 0.35;
    });
  }

  _onPointerMove(event, tooltip) {
    const rect = event.target.getBoundingClientRect();
    this.pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    this.raycaster.setFromCamera(this.pointer, this.camera);
    const intersects = this.raycaster.intersectObjects(this.scene.children, false).filter((i) => i.object.userData?.departmentId);

    if (intersects.length > 0) {
      const { departmentId, departmentName, bedIndex } = intersects[0].object.userData;
      tooltip.classList.remove("hidden");
      tooltip.style.left = `${event.clientX - rect.left}px`;
      tooltip.style.top = `${event.clientY - rect.top}px`;
      const bedLabel = bedIndex !== undefined ? `Bed #${bedIndex + 1}` : "Zone";
      tooltip.innerHTML = `<b>${departmentName}</b><br/>${bedLabel} · ${departmentId}`;
    } else {
      tooltip.classList.add("hidden");
    }
  }

  _onResize() {
    const wrap = document.getElementById("twin-canvas-wrap");
    this.camera.aspect = wrap.clientWidth / wrap.clientHeight;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  }

  _animate() {
    requestAnimationFrame(() => this._animate());
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}

window.DigitalTwin3D = new DigitalTwin3DImpl();
