import * as THREE from 'three';
import { CSS3DRenderer, CSS3DObject } from 'three/examples/jsm/renderers/CSS3DRenderer.js';
import site from '../content/site.json';
import { createCamera } from './camera.js';
import { loadRoom, setHighlight } from './room.js';
import { blogPanel, readingPanel } from './panels.js';
import { laptopPage as createLaptopPage, pageTexture } from './laptop.js';
import { createRickroll } from './rickroll.js';
import { createBoot } from './boot.js';
import { createBlinds } from './blinds.js';

const $ = (id) => document.getElementById(id);
const canvas = $('scene');

// ---------------------------------------------------------------- renderers

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;

const cssRenderer = new CSS3DRenderer({ element: $('css3d') });
cssRenderer.setSize(innerWidth, innerHeight);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#efe3d2');
const cssScene = new THREE.Scene();

const cam = createCamera(canvas);
const { camera, controls } = cam;
const tmp = new THREE.Vector3();

// ---------------------------------------------------------------- ui helpers

let toastTimer;
function toast(msg) {
  const el = $('toast');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 3200);
}

const speaker = createRickroll($('now-playing'), toast);

// ---------------------------------------------------------------- loading

const boot = createBoot($('loader'), site.loading);
async function enterRoom() {
  await cam.intro();
  ready = true;
  placeHello();
  $('hello').classList.add('on');
  if (matchMedia('(pointer: coarse)').matches) speaker.prepare(); // touch screens
}

// The greeting starts out on the bare wall between the yoga mat and the chair, for whatever
// size the window is, and keeps that place on the screen while the room turns behind it.
const HELLO_SPOT = new THREE.Vector3(-2.99, 0.64, -1.17);
const openingView = camera.clone();
$('hello-name').textContent = site.name;
$('hello-tagline').textContent = site.tagline;

function placeHello() {
  const el = $('hello');
  if (camera.aspect < 1) {
    // on phones the wall is mostly hidden, but there is empty floor at the bottom
    el.style.transform = `translate(24px, ${innerHeight - el.offsetHeight - 40}px)`;
    return;
  }
  openingView.fov = camera.fov;
  openingView.aspect = camera.aspect;
  openingView.updateProjectionMatrix();
  openingView.updateMatrixWorld();
  tmp.copy(HELLO_SPOT).project(openingView);
  const x = Math.min((tmp.x * 0.5 + 0.5) * innerWidth, innerWidth - el.offsetWidth - 16);
  const y = (-tmp.y * 0.5 + 0.5) * innerHeight;
  el.style.transform = `translate(${Math.max(16, x)}px, ${y}px)`;
}
placeHello();
document.fonts.ready.then(placeHello);

let room;
let blinds;
let ready = false;
loadRoom(boot.progress)
  .then((r) => {
    room = r;
    scene.add(r.root);
    blinds = createBlinds(r.nodes, r.lighting.setBlind);
    r.lighting.loadStates(renderer).catch((err) => console.error('blind lighting failed to load', err));
    setupLaptopPage();
    boot.finish(enterRoom);
  })
  .catch((err) => {
    console.error(err);
    boot.fail('the room failed to load, try refreshing');
  });

// ---------------------------------------------------------------- laptop page (CSS3D)

let laptopPage;
let laptopPicture;
function setupLaptopPage() {
  const screen = room.nodes.LaptopScreen;
  if (!screen) return;
  const PX_W = 1280;
  laptopPage = new CSS3DObject(createLaptopPage(close));
  screen.geometry.computeBoundingBox();
  const size = screen.geometry.boundingBox.getSize(new THREE.Vector3());
  const center = screen.geometry.boundingBox.getCenter(new THREE.Vector3());
  screen.localToWorld(center);
  const ws = screen.getWorldScale(new THREE.Vector3());
  laptopPage.element.style.width = `${PX_W}px`;
  laptopPage.element.style.height = `${Math.round((PX_W * size.y * ws.y) / (size.x * ws.x))}px`;
  laptopPage.position.copy(center);
  screen.getWorldQuaternion(laptopPage.quaternion);
  const facing = new THREE.Vector3(0, 0, 1).applyQuaternion(laptopPage.quaternion);
  if (facing.dot(tmp.subVectors(camera.position, center)) < 0) laptopPage.rotateY(Math.PI);
  laptopPage.scale.setScalar((size.x * ws.x) / PX_W);
  laptopPage.visible = false;
  cssScene.add(laptopPage);

  laptopPicture = pageTexture(laptopPage.element, PX_W, parseInt(laptopPage.element.style.height, 10));
  laptopPicture.refresh().then(() => {
    screen.material = new THREE.MeshBasicMaterial({ map: laptopPicture.texture });
  });
}

// ---------------------------------------------------------------- focus + panels

let openView = null;
// on phones the laptop's page is unreadable at the size of its screen, so it fills the phone instead
const isPhone = () => Math.min(innerWidth, innerHeight) < 600;
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

async function open(name) {
  if (openView) return;
  openView = name;
  hideHover();
  $('hello').classList.remove('on');
  const n = room.nodes;
  if (name === 'Laptop') {
    await cam.focusOn(n.LaptopScreen, { fill: 0.86 });
    if (isPhone()) {
      laptopPage.element.classList.add('full');
      $('phone').append(laptopPage.element);
      $('phone').classList.add('live');
    } else {
      laptopPage.visible = true;
      $('css3d').classList.add('live');
    }
  } else if (name === 'BlogNotebook') {
    await peek(n.BlogNotebook, 0.55, 0.42);
    showPanel(blogPanel());
  } else if (name === 'Kobo') {
    // stop where the Kobo is about the size of the reading panel that opens over it
    await cam.focusOn(n.KoboScreen, { fill: 0.53 });
    showPanel(readingPanel());
  }
  $('back').hidden = false;
}

async function close() {
  if (!openView) return;
  $('back').hidden = true;
  if (openView === 'Laptop') {
    if ($('phone').classList.contains('live')) {
      document.activeElement?.blur(); // puts the keyboard away
      $('phone').classList.remove('live');
      await wait(250);
      laptopPage.element.classList.remove('full');
    }
    await laptopPicture.refresh(); // leave it on the page you left it on
  }
  $('panel-root').replaceChildren();
  $('panel-root').classList.remove('open');
  $('css3d').classList.remove('live');
  setTimeout(() => laptopPage && (laptopPage.visible = false), 350);
  await cam.goHome();
  openView = null;
  $('hello').classList.add('on');
}

function showPanel(el) {
  $('panel-root').replaceChildren(el);
  requestAnimationFrame(() => $('panel-root').classList.add('open'));
}

/** Look down at an object from the front, a little above. */
function peek(obj, back, up) {
  const c = new THREE.Box3().setFromObject(obj).getCenter(new THREE.Vector3());
  const dir = tmp.subVectors(camera.position, c).setY(0).normalize();
  return cam.fly(c.clone().addScaledVector(dir, back).setY(c.y + up), c);
}

$('back').addEventListener('click', close);
addEventListener('keydown', (e) => e.key === 'Escape' && close());
$('panel-root').addEventListener('click', (e) => e.target === $('panel-root') && close());

// ---------------------------------------------------------------- picking

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let hovered = null;
let downAt = null;

function pick(e) {
  pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  // anything in front (e.g. the chair) should block what is behind it
  const hit = raycaster.intersectObject(room.root, true)[0];
  return hit?.object.userData.hotspot ?? null;
}

function hideHover() {
  if (hovered) setHighlight(room.pickables, hovered, false);
  hovered = null;
  canvas.style.cursor = '';
}

canvas.addEventListener('pointermove', (e) => {
  if (!ready || openView) return;
  const name = pick(e);
  if (name !== hovered) {
    if (hovered) setHighlight(room.pickables, hovered, false);
    hovered = name;
    if (name) setHighlight(room.pickables, name, true);
  }
  canvas.style.cursor = name ? 'pointer' : '';
});
canvas.addEventListener('pointerleave', hideHover);
canvas.addEventListener('pointerdown', (e) => (downAt = [e.clientX, e.clientY]));
canvas.addEventListener('pointerup', (e) => {
  if (!ready || openView || !downAt) return;
  const moved = Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]);
  downAt = null;
  if (moved > 6) return; // that was a drag to look around
  const name = pick(e);
  if (!name) return;
  if (name === 'Speaker') speaker.toggle();
  else if (name === 'Blinds') blinds.toggle();
  else if (name === 'DeskFan') fanOn = !fanOn;
  else if (name === 'EggChopeTissue') toast('chope! this seat is taken');
  else open(name);
});

// ---------------------------------------------------------------- animation

let fanOn = true;
let fanSpeed = 0;
const clock = new THREE.Clock();

function animate() {
  const dt = Math.min(clock.getDelta(), 0.1);
  const t = clock.elapsedTime;
  if (room) {
    room.windowView.update(dt);
    room.lighting.update(dt);
    const { FanHead, FanBlades } = room.nodes;
    fanSpeed += ((fanOn ? 1 : 0) - fanSpeed) * Math.min(1, dt * 0.9);
    if (FanHead) FanHead.rotation.y = Math.sin(t * 0.45) * 0.6 * fanSpeed;
    if (FanBlades) FanBlades.rotation.z -= dt * 22 * fanSpeed;
  }
  if (controls.enabled) controls.update();
  renderer.render(scene, camera);
  if (laptopPage?.visible) cssRenderer.render(cssScene, camera);
  requestAnimationFrame(animate);
}
animate();

addEventListener('resize', () => {
  renderer.setSize(innerWidth, innerHeight);
  cssRenderer.setSize(innerWidth, innerHeight);
  cam.fitFov();
  placeHello();
});

if (import.meta.env.DEV) window.__room = { cam, get room() { return room; }, get blinds() { return blinds; } };
