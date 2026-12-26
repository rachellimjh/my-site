import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import gsap from 'gsap';

// keep camera moves on real time even when frames are slow (weak GPUs)
gsap.ticker.lagSmoothing(0);

// Opening view: diagonally into the desk corner, the same framing as the reference
// site (45 deg vertical FOV, ~15 deg downward tilt), in this room's metres.
const HOME = {
  position: new THREE.Vector3(-0.81, 1.22, -0.42),
  target: new THREE.Vector3(-3.69, 0.19, -3.08),
};

export function createCamera(canvas) {
  const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.05, 50);
  camera.position.copy(HOME.position);

  const controls = new OrbitControls(camera, canvas);
  controls.target.copy(HOME.target);
  Object.assign(controls, {
    enableDamping: true,
    dampingFactor: 0.025,
    rotateSpeed: 0.1,
    zoomSpeed: 0.65,
    enablePan: false,
    minPolarAngle: 1.25,
    maxPolarAngle: 1.42,
    minAzimuthAngle: 0.55,
    maxAzimuthAngle: 1.05,
    minDistance: 2.0,
    maxDistance: 4.1,
  });
  controls.update();

  function fitFov() {
    camera.aspect = innerWidth / innerHeight;
    // narrow (phone) screens: widen the view so the desk still fits
    camera.fov = camera.aspect < 1.2 ? Math.min(75, 45 + (1.2 - camera.aspect) * 38) : 45;
    camera.updateProjectionMatrix();
  }
  fitFov();

  let saved = null;

  /** Fly to look straight at a flat object (a plane mesh) so it fills most of the view. */
  function focusOn(mesh, { fill = 0.72, offset = 0 } = {}) {
    mesh.geometry.computeBoundingBox();
    const size = new THREE.Vector3();
    mesh.geometry.boundingBox.getSize(size);
    const center = new THREE.Vector3();
    mesh.geometry.boundingBox.getCenter(center);
    mesh.localToWorld(center);
    const scale = new THREE.Vector3();
    mesh.getWorldScale(scale);
    // planes may be modelled facing any axis: the flat one is the way they face
    const faces = ['x', 'y', 'z'].reduce((a, b) => (size[b] < size[a] ? b : a));
    const across = faces === 'x' ? 'z' : 'x';
    const up = faces === 'y' ? 'z' : 'y';
    const w = size[across] * scale[across];
    const h = size[up] * scale[up];
    const q = new THREE.Quaternion();
    mesh.getWorldQuaternion(q);
    const normal = new THREE.Vector3();
    normal[faces] = 1;
    normal.applyQuaternion(q);
    if (normal.dot(new THREE.Vector3().subVectors(camera.position, center)) < 0) normal.negate();

    const vfov = THREE.MathUtils.degToRad(camera.fov);
    const hfov = 2 * Math.atan(Math.tan(vfov / 2) * camera.aspect);
    const dist = Math.max(h / 2 / Math.tan(vfov / 2), w / 2 / Math.tan(hfov / 2)) / fill;
    const to = center.clone().addScaledVector(normal, dist);
    to.y += offset;
    return fly(to, center);
  }

  /** Fly to an arbitrary viewpoint. */
  function fly(position, target, duration = 1.4) {
    if (!saved) saved = { position: camera.position.clone(), target: controls.target.clone() };
    controls.enabled = false;
    return new Promise((resolve) => {
      const tl = gsap.timeline({ onComplete: resolve });
      tl.to(camera.position, { ...xyz(position), duration, ease: 'power3.inOut' }, 0);
      tl.to(controls.target, { ...xyz(target), duration, ease: 'power3.inOut',
        onUpdate: () => camera.lookAt(controls.target) }, 0);
    });
  }

  function goHome() {
    const back = saved ?? HOME;
    return new Promise((resolve) => {
      const tl = gsap.timeline({
        onComplete: () => {
          saved = null;
          controls.enabled = true;
          resolve();
        },
      });
      tl.to(camera.position, { ...xyz(back.position), duration: 1.2, ease: 'power3.inOut' }, 0);
      tl.to(controls.target, { ...xyz(back.target), duration: 1.2, ease: 'power3.inOut',
        onUpdate: () => camera.lookAt(controls.target) }, 0);
    });
  }

  /** Little dolly-in after the loading screen. */
  function intro() {
    const start = HOME.position.clone().sub(HOME.target).multiplyScalar(1.25).add(HOME.target);
    start.y += 0.35;
    controls.enabled = false; // (the orbit limits would clamp the start point)
    camera.position.copy(start);
    camera.lookAt(controls.target);
    return new Promise((resolve) => {
      gsap.to(camera.position, {
        ...xyz(HOME.position), duration: 2.4, ease: 'power2.out',
        onUpdate: () => camera.lookAt(controls.target),
        onComplete: () => {
          controls.enabled = true;
          resolve();
        },
      });
    });
  }

  return { camera, controls, fitFov, focusOn, fly, goHome, intro };
}

const xyz = (v) => ({ x: v.x, y: v.y, z: v.z });
