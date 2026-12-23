// The laws as a city of glass: one row per law, one block per version, height = how many paragraphs changed.
// Versions valid on the chosen day are lit from inside; a sheet of light stands at that day.
import * as THREE from "three";
import { RoundedBoxGeometry } from "./vendor/RoundedBoxGeometry.js";
import { EffectComposer } from "./vendor/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/postprocessing/OutputPass.js";

const LOOK = {
  dark: { back: ["#070b16", "#12307a", "#3a1d86"], ground: 0x060a15, mirror: .5, low: 0x050a18, high: 0x1c3266, ink: 0x7fa6ff, inkPower: .42, text: 0xeaf2ff, a: 0x6a1fff, b: 0x1b4dff, c: 0x2f9bff, power: .68, shell: .5, laser: 0x63b4ff, laserPower: .9, add: true, grid: 0x4d7dff, gridAlpha: .2, dust: .7, bloom: .3, limit: .62, shadow: 0 },
  light: { back: ["#f3f6fc", "#c4d6ff", "#d9ceff"], ground: 0xeaf0fb, mirror: .3, low: 0x8fa5cf, high: 0xd7e2f8, ink: 0x23407e, inkPower: .5, text: 0xffffff, a: 0x4a1fe0, b: 0x0a5cff, c: 0x1fb6f5, power: .95, shell: .22, laser: 0x0a5cff, laserPower: .8, add: false, grid: 0x3d62b5, gridAlpha: .2, dust: 0, bloom: .1, limit: 1, shadow: .2 },
};
const WIDTH = 15, ROW = 1.3, DEEP = .84;

// What a photo studio would put around glass: dark walls with a few long lamps.
function studio(renderer) {
  const room = new THREE.Scene(), lamp = (color, power, w, h, x, y, z) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  };
  room.background = new THREE.Color(0x05070d);
  lamp(0xffffff, 9, 9, 1.1, 0, 8, -3); lamp(0xbfd4ff, 5, 1, 9, -9, 3, 3); lamp(0x7a4dff, 7, 5, 3, 9, 2, -5); lamp(0x2fc8ff, 5, 7, .7, 2, 2, 10); lamp(0xffffff, 3, .5, 8, 7, 4, 7);
  // These three show up in the front, top and left faces as seen from the camera.
  lamp(0xcfe0ff, 5, .9, 7, 3.4, -3.6, 8.2); lamp(0x8a7bff, 3, .35, 7, 5.6, -3.4, 7.2); lamp(0xffffff, 4, 7, .5, 4, 4.6, -8); lamp(0x9fc4ff, 3, .8, 7, -4.4, -3.6, -8);
  return new THREE.PMREMGenerator(renderer).fromScene(room, .015).texture;
}

function canvas2d(w, h, paint) {
  const c = Object.assign(document.createElement("canvas"), { width: w, height: h });
  paint(c.getContext("2d"), w, h);
  return new THREE.CanvasTexture(c);
}

// Engraved lines of law. Decoration only, too small to read.
const engraving = () => canvas2d(1024, 1024, (pen, w, h) => {
  const words = "Verordnung Artikel Absatz gemäß Mitgliedstaaten Richtlinie Behörde Union Inverkehrbringen personenbezogener Daten Anforderungen Hersteller Frist nach Maßgabe zuständigen Kommission und der die des bis zum ab dem oder".split(" ");
  pen.fillStyle = "#000"; pen.fillRect(0, 0, w, h); pen.fillStyle = "#fff"; pen.textBaseline = "middle";
  for (let row = 0; row < 26; row++) {
    const head = row % 7 === 0; let x = 24 + (head ? 0 : 20);
    pen.font = `${head ? 800 : 500} ${head ? 27 : 21}px Archivo, sans-serif`;
    const end = w - 24 - (row % 7 === 6 ? 420 : Math.random() * 90);
    let word = head ? `Artikel ${1 + row * 5}` : `(${1 + row % 7})`;
    for (;;) { const long = pen.measureText(word + " ").width; if (x + long > end || (head && x > 30)) break; pen.fillText(word, x, (row + .5) * h / 26); x += long; word = words[Math.floor(Math.random() * words.length)]; }
  }
});

const VERTEX = `
  attribute vec2 page; varying vec2 vPage; varying vec3 vNormal2; varying vec3 vWorld; varying float vRise;
  void main() { vPage = page; vRise = position.y + .5; vNormal2 = normalize(mat3(modelMatrix) * normal); vec4 w = modelMatrix * vec4(position, 1.); vWorld = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const CORE = `
  uniform sampler2D map; uniform float glossy, lit, hover, fade, cut, power, inkPower, time, tall; uniform vec3 low, high, ink, text, a, b, c, laser, ground;
  varying vec2 vPage; varying vec3 vNormal2; varying vec3 vWorld; varying float vRise;
  void main() {
    float rise = clamp(vRise / tall, 0., 1.), words = texture2D(map, vPage).r;
    vec3 n = normalize(vNormal2), eye = normalize(cameraPosition - vWorld);
    float side = .62 + .38 * max(n.z, 0.) + .3 * abs(n.y), rim = pow(1. - abs(dot(n, eye)), 3.);
    vec3 idle = mix(mix(low, high, rise * .85) * side, ink, words * inkPower * (.35 + .65 * rise)) + high * rim * 1.2 + ink * hover * .35;
    vec3 heat = rise < .5 ? mix(a, b, rise * 2.) : mix(b, c, rise * 2. - 1.);
    float wave = .5 + .5 * sin(vWorld.x * 1.1 - time * 1.4);
    vec3 live = heat * power * (.55 + .5 * side + .22 * wave * rise) + text * words * (.6 + .5 * rise) * power + c * rim * .7;
    vec3 color = mix(idle, live, lit);
    color += laser * exp(-abs(vWorld.x - cut) * 5.) * (.25 + .55 * lit);
    color = mix(ground, color, mix(.35, 1., fade));
    gl_FragColor = vec4(color, vWorld.y < 0. ? glossy * exp(vWorld.y * 2.2) : 1.);
  }`;
const SHEET = `
  uniform vec3 laser; uniform float power, time, solid; varying vec2 vUv;
  void main() {
    float edge = min(min(vUv.x, 1. - vUv.x) * 7., 1.), frame = smoothstep(.012, .0, min(vUv.x, 1. - vUv.x)) + smoothstep(.02, .0, min(vUv.y, 1. - vUv.y));
    float scan = .75 + .25 * sin(vUv.y * 150. - time * 3.), sweep = exp(-pow((fract(time * .12) * 1.4 - .2 - vUv.y) * 9., 2.));
    float light = (.07 + .3 * pow(1. - vUv.y, 3.)) * scan * (.6 + .4 * edge) + frame * .75 + sweep * .16;
    gl_FragColor = solid > .5 ? vec4(laser, min(light * power, .9)) : vec4(laser * light * power, 1.);
  }`;

export function createScene({ canvas, tags, tip, laws, first, last, still, describe, onPick }) {
  const renderer = new THREE.WebGLRenderer({ canvas, powerPreference: "high-performance" });
  let ratio = Math.min(devicePixelRatio, 1.5);
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(26, 1, .1, 200);
  scene.environment = studio(renderer);
  const sun = new THREE.DirectionalLight(0xffffff, 0);
  sun.position.set(-6, 10, -4);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 6; sun.shadow.bias = -.0004;
  Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 8, bottom: -8, far: 30 });
  scene.add(sun);

  const time = d => Date.parse(d), at = d => ((time(d) - first) / (last - first) - .5) * WIDTH;
  const names = Object.keys(laws).reverse(), deep = names.length * ROW + .5, rowAt = row => (row - (names.length - 1) / 2) * ROW;
  const map = engraving();
  map.wrapS = map.wrapT = THREE.RepeatWrapping; map.anisotropy = 8;
  const shared = Object.fromEntries("low high ink text a b c laser ground".split(" ").map(k => [k, { value: new THREE.Color() }]));
  Object.assign(shared, { map: { value: map }, cut: { value: 0 }, power: { value: 1 }, inkPower: { value: 1 }, glossy: { value: 0 }, time: { value: 0 } });
  const shell = new THREE.MeshPhysicalMaterial({ color: 0, roughness: .06, metalness: 0, clearcoat: 1, clearcoatRoughness: .02, ior: 1.7, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });

  // The floor is a mirror: the same blocks upside down, fading with depth.
  const mirror = new THREE.Group(); mirror.scale.y = -1; scene.add(mirror);
  const blocks = [];
  names.forEach((act, row) => laws[act].forEach(([from, changed], i) => {
    const to = laws[act][i + 1]?.[0], left = at(from), right = to ? at(to) : WIDTH / 2;
    const width = Math.max(right - left - .07, .05), height = .2 + Math.log2(1 + changed) * .19, thin = Math.min(.05, width / 5);
    const outer = new RoundedBoxGeometry(width, height, DEEP, 3, Math.min(.06, width / 2.2)), inner = new THREE.BoxGeometry(width - thin, height - thin, DEEP - .06);
    outer.translate(0, height / 2 - .5, 0); inner.translate(0, height / 2 - .5, 0);
    // Text keeps its size on every block, whatever the block's width.
    const p = inner.attributes.position, n = inner.attributes.normal, page = new Float32Array(p.count * 2), shift = (row * .37 + i * .21) % 1;
    for (let v = 0; v < p.count; v++) page.set([(Math.abs(n.getX(v)) > .5 ? -p.getZ(v) * n.getX(v) : p.getX(v)) / 2.1 + shift, (Math.abs(n.getY(v)) > .5 ? -p.getZ(v) : p.getY(v)) / 2.1 + shift], v * 2);
    inner.setAttribute("page", new THREE.BufferAttribute(page, 2));
    const uniforms = { ...shared, lit: { value: 0 }, hover: { value: 0 }, fade: { value: 1 }, tall: { value: height } };
    const material = new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: CORE, uniforms });
    const mesh = new THREE.Mesh(inner, material), skin = new THREE.Mesh(outer, shell), twin = new THREE.Mesh(inner, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: CORE, uniforms, transparent: true }));
    for (const m of [mesh, skin, twin]) { m.position.set((left + right) / 2, .5, rowAt(row)); m.scale.y = .001; }
    mesh.castShadow = true; skin.renderOrder = 3;
    scene.add(mesh, skin); mirror.add(twin);
    blocks.push({ mesh, skin, twin, uniforms, act, from, to: to || "9999", changed, now: 0, speed: 0, wait: still ? 0 : 200 + (left + WIDTH / 2) * 60 + row * 70 });
  }));

  const round = canvas2d(256, 256, (pen, w) => { const g = pen.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2); g.addColorStop(0, "#fff"); g.addColorStop(.55, "#fff"); g.addColorStop(1, "#000"); pen.fillStyle = g; pen.fillRect(0, 0, w, w); });
  const shade = new THREE.Mesh(new THREE.PlaneGeometry(40, 30), new THREE.ShadowMaterial({ depthWrite: false }));
  shade.receiveShadow = true; shade.renderOrder = 2;
  shade.rotation.x = -Math.PI / 2; scene.add(shade);
  const marks = [];
  for (let y = 2007; y <= 2028; y++) { const x = at(`${y}-01-01`); marks.push(x, .004, -deep / 2 - .3, x, .004, deep / 2 + .3); }
  const grid = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(marks, 3)), new THREE.LineBasicMaterial({ transparent: true, depthWrite: false }));
  grid.renderOrder = 2; scene.add(grid);

  const sheet = new THREE.Mesh(new THREE.PlaneGeometry(deep + .6, 3.1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, fragmentShader: SHEET,
    uniforms: { laser: shared.laser, time: shared.time, power: { value: 1 }, solid: { value: 0 } }, vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }" }));
  sheet.rotation.y = Math.PI / 2; sheet.position.y = 1.55; sheet.renderOrder = 4; scene.add(sheet);

  const specks = new Float32Array(260 * 3).map((_, i) => (Math.random() - .5) * [20, 0, 11][i % 3] + (i % 3 === 1 ? Math.random() * 5 : 0));
  const dust = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(specks, 3)), new THREE.PointsMaterial({ size: .045, map: round, color: 0x9cc4ff, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  dust.renderOrder = 5; scene.add(dust);

  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 }));
  const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), .3, .45, .6);
  composer.addPass(new RenderPass(scene, camera)); composer.addPass(bloom); composer.addPass(new OutputPass());

  // Labels stand left of the blocks. Rows that start late use the second earliest start, so none hides behind a block.
  const begins = names.map(n => at(laws[n][0][0])), second = [...begins].sort((a, b) => a - b)[1];
  const labels = names.map(act => { const s = document.createElement("span"); s.dataset.act = act; tags.append(s); return s; });
  let day = "2000-01-01", act = null, target = 0, paneX = -WIDTH / 2, tilt = [0, 0], aim = [0, 0], taken = [];
  let began = 0, last_ = 0, drawn = 0, frame = 0, visible = true, hover = null, size = [1, 1], slow = 0;
  const point = new THREE.Vector3();

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    size = [w, h];
    renderer.setPixelRatio(ratio); renderer.setSize(w, h, false);
    composer.setPixelRatio(ratio); composer.setSize(w, h);
    camera.aspect = w / h;
    clear(); wake();
  }
  // Where the search bar and the examples are, so no label ends up under them.
  function clear() {
    const box = canvas.getBoundingClientRect();
    taken = [...document.querySelectorAll("h1 > span, #form, #examples button")].map(e => e.getBoundingClientRect()).map(r => [r.left - box.left - 12, r.top - box.top - 12, r.right - box.left + 12, r.bottom - box.top + 12]);
  }

  function place(t) {
    const narrow = camera.aspect < 1, sway = still ? 0 : Math.sin(t * .22) * .025;
    const far = narrow ? 32 / camera.aspect : Math.max(30, 63 / camera.aspect), [w, h] = size;
    camera.position.set((-.4 + tilt[0] * .1 + sway) * far, (.4 - tilt[1] * .06) * far, .82 * far);
    camera.lookAt(0, .55, 0);
    // Beside the headline on wide screens, below it on narrow ones.
    camera.setViewOffset(w, h, narrow ? w * .02 : -w * .178, narrow ? -h * .19 : h * .01, w, h);
  }

  function draw(now) {
    frame = 0;
    began ||= now;
    const gap = now - (last_ || now), dt = Math.min(gap / 1000, .04) || .016;
    let moving = false;
    const ease = 1 - Math.exp(-dt * 9), glide = (a, b) => still || Math.abs(a - b) < .0015 ? b : (moving = true, a + (b - a) * ease);
    paneX = glide(paneX, target);
    tilt = tilt.map((v, i) => glide(v, aim[i]));
    for (const b of blocks) {
      const lit = b.from <= day && day < b.to && (!act || b.act === act), goal = (act && b.act !== act ? .12 : 1) + (lit ? .1 : 0) + (b === hover ? .06 : 0), u = b.uniforms;
      if (now - began < b.wait) { moving = true; continue; }
      if (still) b.now = goal;
      else {
        b.speed += ((goal - b.now) * 150 - b.speed * 15) * dt;
        b.now += b.speed * dt;
        if (Math.abs(b.speed) > .002 || Math.abs(goal - b.now) > .002) moving = true; else b.now = goal;
      }
      for (const m of [b.mesh, b.skin, b.twin]) { m.scale.y = Math.max(b.now, .001); m.position.y = m.scale.y / 2; }
      u.lit.value = glide(u.lit.value, lit ? 1 : 0);
      u.hover.value = glide(u.hover.value, b === hover ? 1 : 0);
      u.fade.value = glide(u.fade.value, act && b.act !== act ? 0 : 1);
    }
    last_ = now;
    // At rest only the light keeps drifting, at half speed to spare the computer.
    if (!moving && now - drawn < 30) return wake();
    if (moving && gap > 0) { slow = slow * .93 + gap * .07; if (slow > 40 && ratio > .8) { ratio *= .8; slow = 0; resize(); } }
    drawn = now;
    const t = still ? 2 : (now - began) / 1000;
    shared.time.value = t; shared.cut.value = sheet.position.x = paneX;
    dust.position.y = still ? 0 : Math.sin(t * .15) * .3; dust.rotation.y = t * .008;
    place(t);
    composer.render();
    labels.forEach((s, row) => {
      point.set(Math.min(begins[row], second) - .2, .1, rowAt(row)).project(camera);
      const x = (point.x + 1) / 2 * size[0], y = (1 - point.y) / 2 * size[1], hidden = taken.some(r => x > r[0] && x - s.offsetWidth < r[2] && y > r[1] && y - 16 < r[3]);
      s.style.transform = `translate(${x}px, ${y}px) translate(-100%, -60%)`;
      s.style.opacity = camera.aspect < 1 || hidden ? 0 : act && act !== s.dataset.act ? .3 : 1;
    });
    if (moving || !still) wake(); else last_ = 0;
  }
  // Stops as soon as the scene leaves the screen, so the processor is free for the models.
  function wake() { if (!frame && visible) frame = requestAnimationFrame(draw); }

  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  function under(e) {
    const box = canvas.getBoundingClientRect();
    mouse.set((e.clientX - box.left) / box.width * 2 - 1, 1 - (e.clientY - box.top) / box.height * 2);
    ray.setFromCamera(mouse, camera);
    const mesh = ray.intersectObjects(blocks.map(b => b.mesh))[0]?.object;
    return blocks.find(b => b.mesh === mesh) || null;
  }
  canvas.addEventListener("pointermove", e => {
    if (e.pointerType === "touch") return;
    hover = under(e);
    aim = [mouse.x, mouse.y];
    canvas.style.cursor = hover ? "pointer" : "";
    tip.style.opacity = hover ? 1 : 0;
    if (hover) {
      tip.replaceChildren(...describe(hover));
      tip.style.transform = `translate(${Math.min(e.clientX + 16, innerWidth - 290)}px, ${e.clientY + scrollY - 76}px)`;
    }
    wake();
  });
  canvas.addEventListener("pointerleave", () => { hover = null; aim = [0, 0]; tip.style.opacity = 0; wake(); });
  canvas.addEventListener("click", e => { const b = under(e); if (b) onPick(b); });
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; last_ = 0; wake(); }, { threshold: .12 }).observe(canvas);

  const api = {
    day(d) { day = d; target = at(d); clear(); wake(); },
    act(a) { act = a; wake(); },
    theme(name) {
      const look = LOOK[name];
      for (const k of "low high ink text a b c laser".split(" ")) shared[k].value.setHex(look[k]);
      shared.ground.value.setHex(look.ground);
      shared.glossy.value = look.mirror;
      shared.power.value = look.power; shared.inkPower.value = look.inkPower;
      scene.environmentIntensity = look.shell;
      scene.background?.dispose();
      scene.background = canvas2d(512, 512, (pen, w, h) => {
        pen.fillStyle = look.back[0]; pen.fillRect(0, 0, w, h);
        for (const [color, x, y, r] of [[look.back[1], .78, .3, .5], [look.back[2], .5, .85, .42], [look.back[2], .98, .7, .35]]) { const g = pen.createRadialGradient(x * w, y * h, 0, x * w, y * h, r * w); g.addColorStop(0, color); g.addColorStop(1, color + "00"); pen.fillStyle = g; pen.globalAlpha = .75; pen.fillRect(0, 0, w, h); }
      });
      scene.background.colorSpace = THREE.SRGBColorSpace;
      shade.material.opacity = look.shadow; sun.intensity = look.shadow ? 1 : 0;
      sheet.material.blending = look.add ? THREE.AdditiveBlending : THREE.NormalBlending;
      sheet.material.uniforms.power.value = look.laserPower; sheet.material.uniforms.solid.value = look.add ? 0 : 1;
      grid.material.color.setHex(look.grid); grid.material.opacity = look.gridAlpha;
      dust.material.opacity = look.dust; dust.visible = look.dust > 0;
      bloom.strength = look.bloom; bloom.threshold = look.limit;
      wake();
    },
    names(name) { labels.forEach(s => s.textContent = name(s.dataset.act)); wake(); },
  };
  resize();
  return api;
}
