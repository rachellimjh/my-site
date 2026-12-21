import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { createWindowMaterial } from './windowView.js';

// Object names come from blender/build_room.py: keep them in sync.
export const HOTSPOTS = {
  Laptop: { label: 'projects', dot: true },
  BlogNotebook: { label: 'blog', dot: true },
  Kobo: { label: 'reading list', dot: true },
  Speaker: { label: 'music', dot: true },
  DeskFan: { label: 'fan', dot: false },
  EggChopeTissue: { label: '?', dot: false },
};

const SEE_THROUGH = {
  KopiCup: { color: 0xf4f7f8, opacity: 0.22 },
  IceCubes: { color: 0xeef6f9, opacity: 0.55 },
};

const PICTURE_BRIGHTNESS = { DogPhotoPrint: 0.92, KoboScreen: 0.8 };

function hotspotOf(obj) {
  for (let o = obj; o; o = o.parent) if (HOTSPOTS[o.name]) return o.name;
  return null;
}

/** Baked lighting is already in the textures, so everything is drawn unlit. */
function unlit(mesh) {
  const src = mesh.material;
  if (SEE_THROUGH[mesh.name]) {
    const { color, opacity } = SEE_THROUGH[mesh.name];
    return new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false });
  }
  const m = new THREE.MeshBasicMaterial({ map: src.map ?? null });
  if (!src.map) m.color.copy(src.color);
  const k = PICTURE_BRIGHTNESS[mesh.name];
  if (k) m.color.setScalar(k);
  return m;
}

function laptopIdleTexture() {
  const c = document.createElement('canvas');
  c.width = 640;
  c.height = 400;
  const g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 640, 400);
  grad.addColorStop(0, '#f6c9d3');
  grad.addColorStop(0.55, '#b9d4f1');
  grad.addColorStop(1, '#bfe0c5');
  g.fillStyle = grad;
  g.fillRect(0, 0, 640, 400);
  g.fillStyle = 'rgba(255,255,255,0.75)';
  g.beginPath();
  g.roundRect(170, 150, 300, 100, 24);
  g.fill();
  g.fillStyle = '#4a3f3a';
  g.font = '600 38px Nunito, sans-serif';
  g.textAlign = 'center';
  g.fillText('my projects', 320, 212);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.flipY = false; // glTF UV convention
  return t;
}

export async function loadRoom(onProgress) {
  const draco = new DRACOLoader().setDecoderPath('/draco/');
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const gltf = await loader.loadAsync('/models/room.glb', (e) => {
    if (e.total) onProgress(e.loaded / e.total);
  });
  const root = gltf.scene;
  const pickables = [];
  const nodes = {};
  const windowMat = createWindowMaterial();

  root.traverse((o) => {
    nodes[o.name] = o;
    if (!o.isMesh) return;
    if (o.name === 'WindowView') {
      o.material = windowMat.material;
    } else if (o.name === 'LaptopScreen') {
      o.material = new THREE.MeshBasicMaterial({ map: laptopIdleTexture() });
    } else {
      o.material = unlit(o);
    }
    const hs = hotspotOf(o);
    if (hs) {
      o.userData.hotspot = hs;
      pickables.push(o);
    }
  });

  return { root, nodes, pickables, windowView: windowMat };
}

/** Brighten a hotspot's meshes while hovered. */
export function setHighlight(pickables, name, on) {
  for (const m of pickables) {
    if (m.userData.hotspot !== name || m.material.transparent) continue;
    m.userData.baseColor ??= m.material.color.clone();
    m.material.color.copy(m.userData.baseColor).multiplyScalar(on ? 1.18 : 1);
  }
}
