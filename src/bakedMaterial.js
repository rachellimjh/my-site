import * as THREE from 'three';

/**
 * Unlit materials for the baked room.
 *
 * The lighting is baked at four blind positions (STATES in blender/bake_export.py). The model
 * carries the "up" bake; the others load afterwards and are mixed in as the blind moves.
 *
 * The blind has its own atlas, always baked with every slat hanging free, once in a bright and
 * once in a dim room. (Baked in place, gathered slats hide each other and come out black.)
 */
const STATES = { mapUp: 0, mapHalf: 0.375, mapDown: 0.75, mapShut: 1 };
const FILES = {
  baked_shell: { mapHalf: 'shell_half', mapDown: 'shell_down', mapShut: 'shell_shut' },
  baked_props: { mapHalf: 'props_half', mapDown: 'props_down', mapShut: 'props_shut' },
  baked_blinds: { mapShut: 'blinds_shut' },
};

// how much bounced daylight pictures without their own bake lose when the blind is shut
const PICTURE_DIM = 0.45;

export function createLighting() {
  const roomWeights = { value: new THREE.Vector4(1, 0, 0, 0) };
  const blindWeights = { value: new THREE.Vector4(1, 0, 0, 0) };
  const time = { value: 0 };
  const wind = { value: 1 };
  const atlases = {}; // baked material name -> its texture uniforms
  const pictures = [];

  /** Until the extra bakes arrive every state shows the "up" one. */
  function atlasFor(material) {
    return (atlases[material.name] ??= Object.fromEntries(
      Object.keys(STATES).map((k) => [k, { value: material.map }]),
    ));
  }

  /** sway: GLSL that offsets `transformed`, given `windTime` and `windForce`. */
  function baked(src, sway = '') {
    const m = new THREE.MeshBasicMaterial({ map: src.map });
    const atlas = atlasFor(src);
    const lightWeights = src.name === 'baked_blinds' ? blindWeights : roomWeights;
    m.userData.shade = { value: 1 };
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, atlas, {
        lightWeights, shade: m.userData.shade, windTime: time, windForce: wind,
      });
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
          uniform sampler2D mapUp, mapHalf, mapDown, mapShut;
          uniform vec4 lightWeights;
          uniform float shade;`)
        .replace('#include <map_fragment>', `
          diffuseColor.rgb *= shade * (texture2D(mapUp, vMapUv).rgb * lightWeights.x
            + texture2D(mapHalf, vMapUv).rgb * lightWeights.y
            + texture2D(mapDown, vMapUv).rgb * lightWeights.z
            + texture2D(mapShut, vMapUv).rgb * lightWeights.w);`);
      if (sway) {
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nuniform float windTime, windForce;')
          .replace('#include <begin_vertex>', `#include <begin_vertex>\n${sway}`);
      }
    };
    m.customProgramCacheKey = () => `baked:${sway}`;
    return m;
  }

  async function loadStates(renderer) {
    const loader = new THREE.TextureLoader();
    const jobs = Object.entries(atlases).flatMap(([name, atlas]) =>
      Object.entries(FILES[name]).map(async ([uniform, file]) => {
        const t = await loader.loadAsync(`/textures/light/${file}.webp`);
        t.colorSpace = THREE.SRGBColorSpace;
        t.flipY = false; // glTF UV convention
        renderer.initTexture(t); // upload now, not in the middle of the blind's first move
        return [atlas[uniform], t];
      }),
    );
    // swap everything in together so the walls and furniture always agree
    for (const [uniform, t] of await Promise.all(jobs)) uniform.value = t;
  }

  return {
    baked,
    loadStates,
    addPicture(material) {
      pictures.push({ material, color: material.color.clone() });
    },
    /** t: blind position, 0 up .. 1 shut. blocked: share of the daylight it keeps out. */
    setBlind(t, blocked) {
      // blend the two bakes either side of t
      const at = Object.values(STATES);
      const i = Math.max(1, at.findIndex((v) => t <= v));
      const k = (t - at[i - 1]) / (at[i] - at[i - 1]);
      roomWeights.value.set(0, 0, 0, 0).setComponent(i - 1, 1 - k).setComponent(i, k);
      blindWeights.value.set(1 - blocked, 0, 0, blocked);
      wind.value = 1 - 0.75 * blocked; // less of a breeze gets past a shut blind
      for (const p of pictures) p.material.color.copy(p.color).multiplyScalar(1 - PICTURE_DIM * blocked);
    },
    update(dt) {
      time.value += dt;
    },
  };
}
