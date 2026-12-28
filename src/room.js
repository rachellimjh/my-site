import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { createWindowMaterial } from './windowView.js';
import { createLighting } from './bakedMaterial.js';
import site from '../content/site.json';

// Object names come from blender/build_room.py: keep them in sync.
const HOTSPOTS = new Set([
  'Laptop', 'BlogNotebook', 'Kobo', 'Speaker', 'DeskFan', 'Blinds', 'EggChopeTissue',
]);
if (!site.blog) HOTSPOTS.delete('BlogNotebook'); // the notebook is just a notebook until there are posts

const SEE_THROUGH = {
  KopiCup: { color: 0xf4f7f8, opacity: 0.22 },
  IceCubes: { color: 0xeef6f9, opacity: 0.55 },
};

const PICTURE_BRIGHTNESS = { DogPhotoPrint: 0.92, KoboScreen: 0.8 };

// Plants near the window, moved by the breeze. Heights are in each plant's own coordinates;
// pots stay still because the sway only starts above the rim (or below the shelf, for vines).
const SILL_PLANT_SWAY = `
  float bend = max(0.0, position.y - 0.05);
  float phase = modelMatrix[3].z * 9.0;
  transformed.z += bend * 0.16 * windForce * (sin(windTime * 1.1 + phase) + 0.4 * sin(windTime * 2.7 + phase));
  transformed.x += bend * 0.08 * windForce * sin(windTime * 0.8 + phase);
`;
const VINE_SWAY = `
  float drop = max(0.0, 1.325 - position.y);
  float tuft = max(0.0, position.y - 1.405);
  float gust = 0.7 + 0.3 * sin(windTime * 0.31);
  float swing = sin(windTime * 0.9 - drop * 7.0 + position.z * 14.0) + 0.35 * sin(windTime * 2.1 - drop * 12.0);
  transformed.z += (drop * 0.10 + tuft * 0.12) * gust * windForce * swing;
  transformed.x += drop * 0.07 * gust * windForce * (1.0 + sin(windTime * 0.7 - drop * 5.0));
`;
function swayOf(name) {
  if (name === 'ShelfTrailingPlant') return VINE_SWAY;
  return name.startsWith('SillPlant_') ? SILL_PLANT_SWAY : '';
}

function hotspotOf(obj) {
  for (let o = obj; o; o = o.parent) if (HOTSPOTS.has(o.name)) return o.name;
  return null;
}

/** Baked lighting is already in the textures, so everything is drawn unlit. */
function unlit(mesh, lighting) {
  const src = mesh.material;
  if (SEE_THROUGH[mesh.name]) {
    const { color, opacity } = SEE_THROUGH[mesh.name];
    return new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false });
  }
  if (src.name.startsWith('baked_')) return lighting.baked(src, swayOf(mesh.name));
  const m = new THREE.MeshBasicMaterial({ map: src.map ?? null });
  if (!src.map) m.color.copy(src.color);
  const k = PICTURE_BRIGHTNESS[mesh.name];
  if (k) m.color.setScalar(k);
  lighting.addPicture(m);
  return m;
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
  const lighting = createLighting();

  root.traverse((o) => {
    nodes[o.name] = o;
    if (!o.isMesh) return;
    if (o.name === 'WindowView') {
      o.material = windowMat.material;
      o.userData.hotspot = 'Blinds'; // pulled up, the blind itself is a thin target
    } else if (o.name === 'LaptopScreen') {
      o.material = new THREE.MeshBasicMaterial({ color: '#a9c9e8' });
    } else {
      o.material = unlit(o, lighting);
    }
    const hs = hotspotOf(o);
    if (hs) {
      o.userData.hotspot = hs;
      pickables.push(o);
    }
  });

  // the drink stands in front of the speaker: let clicks through
  nodes.KopiPeng?.traverse((o) => (o.raycast = () => {}));

  return { root, nodes, pickables, windowView: windowMat, lighting };
}

/** Brighten a hotspot's meshes while hovered. */
export function setHighlight(pickables, name, on) {
  for (const m of pickables) {
    if (m.userData.hotspot !== name || m.material.transparent) continue;
    m.userData.baseColor ??= m.material.color.clone();
    m.material.color.copy(m.userData.baseColor).multiplyScalar(on ? 1.18 : 1);
  }
}
