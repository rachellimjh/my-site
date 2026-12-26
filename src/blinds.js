import * as THREE from 'three';
import gsap from 'gsap';

// Same rules and numbers as blender/blinds.py: keep them in sync.
const TOP = 1.56;
const STACK = 0.003;
const RAIL_GAP = 0.008;
const OPEN_TILT = 18 / 65; // slat angle while lowering, as a fraction of the shut angle
const DOWN = 0.75; // position where the blind is fully lowered and starts to tilt shut

const STACKED_SHADE = 0.86; // gathered slats shadow each other a little

const { clamp, lerp } = THREE.MathUtils;

/**
 * The venetian blind. The model is exported with it shut, so each slat's exported height and
 * tilt are its "shut" pose. `position` runs from 0 (pulled up) through DOWN (lowered, slats
 * open) to 1 (slats tilted shut).
 */
export function createBlinds(nodes, onMove) {
  const rail = nodes.BlindRail;
  const tapes = nodes.BlindTapes;
  const bottom = rail.position.y;
  const slats = [];
  for (let i = 0; nodes[`BlindSlat_${i}`]; i++) {
    const node = nodes[`BlindSlat_${i}`];
    slats.push({ node, hang: node.position.y, tilt: node.quaternion.clone() });
  }
  const spacing = slats[0].hang - slats[1].hang;
  const raised = TOP - slats.length * STACK - RAIL_GAP;
  const flat = new THREE.Quaternion();
  const state = { position: 0 };
  let down = false;

  function pose() {
    const lowered = Math.min(1, state.position / DOWN);
    const shut = Math.max(0, (state.position - DOWN) / (1 - DOWN));
    const y = lerp(raised, bottom, lowered);
    rail.position.y = y;
    tapes.scale.y = (TOP - y) / (TOP - bottom);
    slats.forEach(({ node, hang, tilt }, i) => {
      // a slat hangs in place until the rising rail (and the slats on it) picks it up
      const stacked = y + RAIL_GAP + (slats.length - 1 - i) * STACK;
      node.position.y = Math.max(hang, stacked);
      const free = clamp((hang - stacked) / (0.3 * spacing), 0, 1);
      node.quaternion.slerpQuaternions(flat, tilt, free * lerp(OPEN_TILT, 1, shut));
      node.material.userData.shade.value = lerp(STACKED_SHADE, 1, free);
    });
    onMove(state.position, 0.55 * lowered + 0.45 * shut);
  }
  pose();

  return {
    get position() { return state.position; },
    /** Jump straight to a position. */
    set position(t) {
      state.position = t;
      pose();
    },
    toggle() {
      down = !down;
      gsap.to(state, {
        position: down ? 1 : 0, duration: 3.4, ease: 'sine.inOut', overwrite: true, onUpdate: pose,
      });
    },
  };
}
