import * as THREE from 'three';

/**
 * The Singapore view outside the window, stacked from four renders
 * (blender/build_sg_view.py --layers): sky, drifting clouds, the HDB estate,
 * and an MRT train that glides along the viaduct every so often.
 */
const LAYERS = ['sky', 'clouds', 'city', 'train'];

const vertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D sky, clouds, city, train;
  uniform float cloudOffset, trainOffset;
  varying vec2 vUv;

  vec3 over(vec3 base, vec4 layer) { return mix(base, layer.rgb, layer.a); }

  void main() {
    vec3 c = texture2D(sky, vUv).rgb;
    c = over(c, texture2D(clouds, vec2(fract(vUv.x + cloudOffset), vUv.y)));
    c = over(c, texture2D(city, vUv));
    vec2 tu = vec2(vUv.x - trainOffset, vUv.y);
    if (tu.x > 0.0 && tu.x < 1.0) c = over(c, texture2D(train, tu));
    gl_FragColor = vec4(c, 1.0);
    #include <colorspace_fragment>
  }
`;

export function createWindowMaterial() {
  const loader = new THREE.TextureLoader();
  const uniforms = { cloudOffset: { value: 0 }, trainOffset: { value: -2 } };
  for (const name of LAYERS) {
    const t = loader.load(`/textures/sg/${name}.webp`);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false; // glTF UV convention
    t.wrapS = name === 'clouds' ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
    uniforms[name] = { value: t };
  }
  const material = new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader });

  // train schedule: wait, then cross the window from one side to the other
  const PASS_SECONDS = 9;
  let wait = 4 + Math.random() * 6;
  let pass = -1;

  function update(dt) {
    uniforms.cloudOffset.value = (uniforms.cloudOffset.value + dt * 0.004) % 1;
    if (pass < 0) {
      wait -= dt;
      if (wait <= 0) pass = 0;
      uniforms.trainOffset.value = -2;
      return;
    }
    pass += dt / PASS_SECONDS;
    uniforms.trainOffset.value = -1.05 + Math.min(pass, 1) * 2.1; // steady cruise past
    if (pass >= 1) {
      pass = -1;
      wait = 14 + Math.random() * 16;
    }
  }

  return { material, update };
}
