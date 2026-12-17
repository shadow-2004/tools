/* IWAN reel — 3D cast (Three.js). Bundled to vendor/cast3d.js with `npm run build:3d`.
   Stylised "clay toy" characters built from code (no external models):
   lathe-turned heads, real eyeballs with lids, hair shells / instanced curls, a hijab with a
   face opening, and a lower-face decal that carries the lip-synced mouth.
   characters.js decides who is on stage and passes per-frame state to Cast3D.render(). */
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const W = 1080, H = 1920, FOV = 20, CAMZ = (H / 2) / Math.tan(THREE.MathUtils.degToRad(FOV / 2));
const U = 106;                                  // one head unit in screen px at scale 1 (matches the 2D layout)
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

/* ---------------------------------------------------------------- head shape */
const PROFILE = [[0, 1.12], [.44, 1.05], [.74, .9], [.93, .62], [1, .3], [1, 0], [.97, -.3], [.88, -.56], [.7, -.8], [.46, -.97], [.22, -1.07], [0, -1.1]];
const profPts = (() => {
  const c = new THREE.CatmullRomCurve3(PROFILE.map(([r, y]) => new THREE.Vector3(r, y, 0)), false, 'centripetal');
  return c.getPoints(90).map(p => new THREE.Vector2(Math.max(0, p.x), p.y));
})();
profPts[0].x = 0; profPts[profPts.length - 1].x = 0;
function headR(y) {                               // head radius at height y (head units)
  if (y >= profPts[0].y || y <= profPts[profPts.length - 1].y) return 0;
  for (let i = 1; i < profPts.length; i++) { const a = profPts[i - 1], b = profPts[i]; if (y <= a.y && y >= b.y) return lerp(a.x, b.x, (a.y - y) / (a.y - b.y || 1)); }
  return 0;
}
const surfZ = (x, y, k = 1) => { const r = headR(y / k) * k; return Math.sqrt(Math.max(0, r * r - x * x)); };
function headGeo(k = 1, seg = 96) {
  // LatheGeometry faces outward when the profile runs bottom -> top
  return new THREE.LatheGeometry(profPts.map(p => new THREE.Vector2(p.x * k, p.y * k)).reverse(), seg, Math.PI, Math.PI * 2);
}
/* keep only the triangles whose centroid passes keep(x,y,z) */
function filterGeo(geo, keep) {
  const g = geo.index ? geo.toNonIndexed() : geo;
  const P = g.attributes.position, N = g.attributes.normal, T = g.attributes.uv;
  const pos = [], nor = [], uv = [];
  for (let i = 0; i < P.count; i += 3) {
    const cx = (P.getX(i) + P.getX(i + 1) + P.getX(i + 2)) / 3, cy = (P.getY(i) + P.getY(i + 1) + P.getY(i + 2)) / 3, cz = (P.getZ(i) + P.getZ(i + 1) + P.getZ(i + 2)) / 3;
    if (!keep(cx, cy, cz)) continue;
    for (let j = 0; j < 3; j++) { pos.push(P.getX(i + j), P.getY(i + j), P.getZ(i + j)); if (N) nor.push(N.getX(i + j), N.getY(i + j), N.getZ(i + j)); if (T) uv.push(T.getX(i + j), T.getY(i + j)); }
  }
  const o = new THREE.BufferGeometry();
  o.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  if (nor.length) o.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); else o.computeVertexNormals();
  if (uv.length) o.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  return o;
}
/* a head shell whose visible region comes from an alpha mask evaluated per texel (smooth edges) */
function maskTexture(k, keep, res = 1024, pts0 = null, zf = null) {
  const pts = pts0 || profPts.map(p => new THREE.Vector2(p.x * k, p.y * k)).reverse();
  const w = res, h = res / 2, c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d'), im = x.createImageData(w, h);
  for (let j = 0; j < h; j++) {
    const v = 1 - (j + .5) / h, fj = v * (pts.length - 1), j0 = Math.min(pts.length - 2, Math.floor(fj)), t = fj - j0;
    const r = lerp(pts[j0].x, pts[j0 + 1].x, t), yy = lerp(pts[j0].y, pts[j0 + 1].y, t);
    for (let i = 0; i < w; i++) {
      const phi = Math.PI + (i + .5) / w * Math.PI * 2, val = keep(Math.sin(phi) * r, yy, Math.cos(phi) * r * (zf ? zf(yy) : 1)) ? 255 : 0, o = (j * w + i) * 4;
      im.data[o] = im.data[o + 1] = im.data[o + 2] = val; im.data[o + 3] = 255;
    }
  }
  x.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; return t;
}

/* a grid laid onto the head surface (for decals) */
function surfacePatch(x0, x1, y0, y1, nx = 48, ny = 36, off = .004) {
  const pos = [], uv = [], idx = [];
  for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
    const x = lerp(x0, x1, i / nx), y = lerp(y0, y1, j / ny);
    const z = surfZ(x, y);
    const r = Math.hypot(x, z) || 1, s = z > 0 ? (r + off) / r : 1;
    pos.push(x * s, y, Math.max(z * s, -1)); uv.push(i / nx, j / ny);
  }
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1; idx.push(a, b, d, a, d, c); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals();
  return g;
}
/* body: lathe with the chest flattened front-to-back */
function latheFlat(profile, zTop, zBot, yTop, yBot, seg = 72) {
  const c = new THREE.CatmullRomCurve3(profile.map(([r, y]) => new THREE.Vector3(r, y, 0)));
  const pts = c.getPoints(60).map(p => new THREE.Vector2(Math.max(.001, p.x), p.y)).reverse();
  const g = new THREE.LatheGeometry(pts, seg, Math.PI, Math.PI * 2);
  const zf = y => lerp(zTop, zBot, sstep(yTop, yBot, y));
  const P = g.attributes.position;
  for (let i = 0; i < P.count; i++) P.setZ(i, P.getZ(i) * zf(P.getY(i)));
  g.computeVertexNormals();
  g.userData = { pts, zf };
  return g;
}
const TORSO = [[.47, -1.72], [.62, -1.86], [1.1, -1.99], [1.78, -2.14], [2.18, -2.36], [2.36, -2.75], [2.42, -3.3], [2.46, -4.4], [2.52, -12]];
const torsoGeo = (k = 1, seg = 72) => latheFlat(TORSO.map(([r, y]) => [r * k, y]), .95, .56, -1.7, -2.5, seg);
function torsoFrontZ(x, y, k = 1) {               // approximate front surface of the torso
  let r = 0; for (let i = 1; i < TORSO.length; i++) { const [r0, y0] = TORSO[i - 1], [r1, y1] = TORSO[i]; if (y <= y0 && y >= y1) { r = lerp(r0, r1, (y0 - y) / (y0 - y1)); break; } }
  r *= k; const zs = lerp(.95, .56, sstep(-1.7, -2.5, y));
  return Math.sqrt(Math.max(0, r * r - x * x)) * zs;
}

/* ------------------------------------------------------------------ materials */
function M(color, o = {}) { return new THREE.MeshStandardMaterial(Object.assign({ color, roughness: .8, metalness: 0 }, o)); }
function skinMat(color) { return new THREE.MeshPhysicalMaterial({ color, roughness: .52, sheen: .6, sheenColor: new THREE.Color('#FF9C7A'), sheenRoughness: .55, clearcoat: .06, clearcoatRoughness: .5 }); }
function hairMat(color) { return new THREE.MeshPhysicalMaterial({ color, roughness: .5, sheen: .8, sheenColor: new THREE.Color(color).offsetHSL(0, 0, .25), sheenRoughness: .35 }); }
function clothMat(color) { return new THREE.MeshPhysicalMaterial({ color, roughness: .9, sheen: .7, sheenColor: new THREE.Color(color).offsetHSL(0, -.1, .2), sheenRoughness: .8 }); }
function eyeTexture(iris) {
  const c = document.createElement('canvas'); c.width = 512; c.height = 256; const x = c.getContext('2d');
  x.fillStyle = '#F8F3EC'; x.fillRect(0, 0, 512, 256);
  const cx = 128, cy = 128;
  let g = x.createRadialGradient(cx, cy, 6, cx, cy, 50); g.addColorStop(0, new THREE.Color(iris).offsetHSL(0, 0, .12).getStyle()); g.addColorStop(.75, iris); g.addColorStop(1, '#140C08');
  x.fillStyle = g; x.beginPath(); x.ellipse(cx, cy, 48, 48, 0, 0, 7); x.fill();
  x.fillStyle = '#0B0705'; x.beginPath(); x.ellipse(cx, cy, 21, 21, 0, 0, 7); x.fill();
  x.strokeStyle = 'rgba(255,230,190,.18)'; x.lineWidth = 2; for (let a = 0; a < 6.28; a += .35) { x.beginPath(); x.moveTo(cx + Math.cos(a) * 24, cy + Math.sin(a) * 24); x.lineTo(cx + Math.cos(a) * 44, cy + Math.sin(a) * 44); x.stroke(); }
  g = x.createRadialGradient(cx, cy, 70, cx, cy, 200); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(120,70,60,.25)'); x.fillStyle = g; x.fillRect(0, 0, 512, 256);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

/* ------------------------------------------------------------------ character */
function buildChar(id, P) {
  const root = new THREE.Group(), body = new THREE.Group(), head = new THREE.Group();
  root.add(body); root.add(head);
  const mats = [];
  const use = m => { mats.push({ m, base: m.color.clone() }); return m; };
  const add = (parent, geo, mat, f) => { const o = new THREE.Mesh(geo, mat); if (f) f(o); parent.add(o); return o; };
  const skin = use(skinMat(P.skin)), skinD = use(skinMat(P.skinD)), hair = use(hairMat(P.hair));
  const R = rng(P.seed);
  const bodyIn = new THREE.Group(); bodyIn.position.y = .2; body.add(bodyIn);     // shoulders sit a touch higher
  const shell = (k, keep, mat) => { const m = mat.clone(); m.alphaMap = maskTexture(k, keep); m.alphaTest = .5; m.alphaToCoverage = true; use(m); return add(head, headGeo(k, 128), m); };
  const torsoShell = (k, keep, mat) => { const g = torsoGeo(k, 128), m = mat.clone(); m.alphaMap = maskTexture(1, keep, 1024, g.userData.pts, g.userData.zf); m.alphaTest = .5; m.alphaToCoverage = true; use(m); return add(bodyIn, g, m); };

  /* body */
  add(bodyIn, new THREE.CylinderGeometry(.4, .46, 1.3, 40), skinD, o => { o.position.set(0, -1.32, -.05); });
  const top = use(clothMat(P.top)), topD = use(clothMat(P.topD));
  add(bodyIn, torsoGeo(), top);
  for (const sx of [-1, 1]) add(bodyIn, new THREE.CapsuleGeometry(.5, 2.7, 12, 32), top, o => { o.position.set(1.98 * sx, -4.22, -.08); o.rotation.z = .06 * sx; o.scale.set(1, 1, .82); });
  if (P.style === 'curly') {                                  // hoodie: hood + drawstrings
    add(bodyIn, new THREE.TorusGeometry(.95, .3, 24, 64), topD, o => { o.rotation.x = Math.PI / 2 - .28; o.position.set(0, -1.82, -.12); o.scale.set(1.12, 1, .9); });
    const str = use(M('#F4EEE2', { roughness: .7 }));
    for (const sx of [-1, 1]) {
      const z0 = torsoFrontZ(.3, -2.15) + .04, z1 = torsoFrontZ(.34, -3.2) + .04;
      const path = new THREE.CatmullRomCurve3([new THREE.Vector3(.28 * sx, -1.98, z0 - .05), new THREE.Vector3(.31 * sx, -2.5, (z0 + z1) / 2 + .03), new THREE.Vector3(.34 * sx, -3.2, z1)]);
      add(bodyIn, new THREE.TubeGeometry(path, 24, .045, 10), str);
      add(bodyIn, new THREE.CylinderGeometry(.06, .06, .2, 14), use(M('#CFC6B6', { roughness: .4, metalness: .4 })), o => o.position.set(.34 * sx, -3.3, z1));
    }
  } else if (P.style === 'short') {                           // blazer over a tee
    const tee = use(clothMat(P.tee));
    const edge = y => .5 + .03 * (y + 2);
    torsoShell(1.006, (x, y, z) => z > 0 && Math.abs(x) < edge(y), tee);
    torsoShell(1.016, (x, y, z) => { const ax = Math.abs(x); return z > 0 && ax > edge(y) && ax < edge(y) + .5 - .32 * sstep(-2.1, -3.5, y) && y < -1.9 && y > -3.6; }, topD);
    torsoShell(1.022, (x, y, z) => z > 0 && Math.abs(Math.abs(x) - edge(y)) < .028 && y < -1.85, M('#151C38'));
  } else if (P.style === 'long') {                            // sweater collar
    add(bodyIn, new THREE.TorusGeometry(.6, .07, 16, 64), topD, o => { o.rotation.x = Math.PI / 2; o.position.set(0, -1.83, -.02); o.scale.set(1, .9, 1); });
  }

  /* head */
  if (P.style !== 'hijab') for (const sx of [-1, 1]) add(head, new THREE.SphereGeometry(1, 28, 20), skinD, o => { o.scale.set(.17, .28, .12); o.position.set(.97 * sx, -.06, -.05); });
  add(head, headGeo(), skin);
  add(head, new THREE.SphereGeometry(1, 28, 20), skin, o => { o.scale.set(.13, .16, .15); o.position.set(0, -.25, surfZ(0, -.25) - .07); });
  for (const sx of [-1, 1]) add(head, new THREE.SphereGeometry(1, 20, 14), skinD, o => { o.scale.set(.055, .04, .04); o.position.set(.07 * sx, -.34, surfZ(.07, -.34) - .005); });

  // eyes
  const eyeTex = eyeTexture(P.iris), eyeMat = new THREE.MeshPhysicalMaterial({ map: eyeTex, roughness: .15, clearcoat: 1, clearcoatRoughness: .05 });
  const eyes = [];
  for (const sx of [-1, 1]) {
    const ex = .36 * sx, ey = .02, ez = surfZ(ex, ey) - .1;
    const g = new THREE.Group(); g.position.set(ex, ey, ez); head.add(g);
    const ball = add(g, new THREE.SphereGeometry(.2, 40, 28), eyeMat);
    const lid = new THREE.Group(); g.add(lid);
    add(lid, new THREE.SphereGeometry(.214, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2), skin);
    add(lid, new THREE.TorusGeometry(.214, P.fem ? .026 : .017, 10, 40, Math.PI), use(M('#1C110C', { roughness: .6 })), o => { o.rotation.x = Math.PI / 2; });
    if (P.fem) add(lid, new THREE.ConeGeometry(.025, .09, 10), use(M('#1C110C')), o => { o.position.set(.205 * sx, 0, .03); o.rotation.z = -sx * 1.1; });
    eyes.push({ ball, lid });
  }
  // brows
  const brows = [];
  for (const sx of [-1, 1]) {
    const bx = .36 * sx, by = .38;
    const b = add(head, new THREE.CapsuleGeometry(P.fem ? .04 : .055, .3, 8, 16), hair, o => { o.rotation.set(0, .38 * sx, Math.PI / 2 + .12 * sx); o.position.set(bx, by, surfZ(bx, by) + .005); });
    b.userData.base = b.position.clone(); b.userData.rz = b.rotation.z; brows.push(b);
  }

  // lower-face decal: blush, stubble and the lip-synced mouth
  const FX0 = -.95, FX1 = .95, FY0 = -1.12, FY1 = .05;
  const fc = document.createElement('canvas'); fc.width = 512; fc.height = 316; const fx = fc.getContext('2d');
  const ftex = new THREE.CanvasTexture(fc); ftex.colorSpace = THREE.SRGBColorSpace; ftex.anisotropy = 4;
  const fmat = new THREE.MeshStandardMaterial({ map: ftex, transparent: true, roughness: .55, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
  add(head, surfacePatch(FX0, FX1, FY0, FY1, 64, 44, .003), fmat);
  const toC = (x, y) => [(x - FX0) / (FX1 - FX0) * 512, (FY1 - y) / (FY1 - FY0) * 316];
  const PX = 512 / (FX1 - FX0) / U * .9;           // 2D mouth units -> canvas px
  const [MCX, MCY] = toC(0, -.6);
  let lastMouth = '';
  function drawFace(w, h, topK) {
    const key = w + '|' + h + '|' + topK; if (key === lastMouth) return; lastMouth = key;
    fx.clearRect(0, 0, 512, 316);
    fx.save(); fx.filter = 'blur(14px)'; fx.fillStyle = P.fem ? 'rgba(235,100,85,.28)' : 'rgba(225,105,85,.14)';
    for (const sx of [-1, 1]) { const [x, y] = toC(.55 * sx, -.36); fx.beginPath(); fx.ellipse(x, y, 44, 26, 0, 0, 7); fx.fill(); }
    fx.restore();
    if (P.style === 'curly') {                                   // stubble
      fx.save(); fx.filter = 'blur(7px)'; fx.fillStyle = 'rgba(40,24,22,.28)'; fx.beginPath();
      const pts = [[-.92, -.25], [-.86, -.6], [-.62, -.9], [-.3, -1.06], [0, -1.1], [.3, -1.06], [.62, -.9], [.86, -.6], [.92, -.25], [.7, -.5], [.42, -.74], [0, -.8], [-.42, -.74], [-.7, -.5]];
      pts.forEach(([x, y], i) => { const [cx, cy] = toC(x, y); i ? fx.lineTo(cx, cy) : fx.moveTo(cx, cy); }); fx.closePath(); fx.fill();
      fx.fillStyle = 'rgba(40,24,22,.3)'; const [ux, uy] = toC(0, -.5); fx.beginPath(); fx.ellipse(ux, uy, 70, 11, 0, 0, 7); fx.fill();
      fx.restore();
    }
    // mouth
    fx.save(); fx.translate(MCX, MCY); fx.scale(PX, PX);
    if (h < 2.5) {
      fx.strokeStyle = P.lip; fx.lineWidth = P.fem ? 6 : 5; fx.lineCap = 'round';
      fx.beginPath(); fx.moveTo(-w / 2, 0); fx.quadraticCurveTo(0, 7, w / 2, 0); fx.stroke();
      if (P.fem) { fx.fillStyle = P.lip; fx.globalAlpha = .45; fx.beginPath(); fx.moveTo(-w * .32, 4); fx.quadraticCurveTo(0, 15, w * .32, 4); fx.quadraticCurveTo(0, 8, -w * .32, 4); fx.fill(); }
    } else {
      const path = new Path2D(`M${-w / 2},0 C${-w * .25},${-h * topK} ${w * .25},${-h * topK} ${w / 2},0 C${w * .36},${h * 1.08} ${-w * .36},${h * 1.08} ${-w / 2},0Z`);
      fx.fillStyle = '#3E0F1A'; fx.fill(path);
      fx.save(); fx.clip(path);
      fx.fillStyle = '#FFFBF4'; fx.fillRect(-w / 2, -h * .45, w, h * .45 + Math.min(7, h * .2));
      if (h > 13) { fx.fillStyle = '#C24C5C'; fx.beginPath(); fx.ellipse(0, h * .82, w * .3, h * .32, 0, 0, 7); fx.fill(); }
      const sh = fx.createLinearGradient(0, -h * .3, 0, h); sh.addColorStop(0, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(0,0,0,.35)'); fx.fillStyle = sh; fx.fillRect(-w, -h, w * 2, h * 2.2);
      fx.restore();
      fx.strokeStyle = P.lip; fx.lineWidth = P.fem ? 5 : 3.6; fx.lineJoin = 'round'; fx.stroke(path);
    }
    fx.restore();
    ftex.needsUpdate = true;
  }
  drawFace(44, 0, .34);

  // hair / headwear
  const hairline = (x, y, z, front, side, back) => { const a = Math.abs(Math.atan2(x, z)); return y > lerp(lerp(front, side, sstep(.5, 1.5, a)), back, sstep(1.6, 2.8, a)); };
  if (P.style === 'curly') {
    shell(1.05, (x, y, z) => hairline(x, y, z, .48, .2, -.5), hair);
    const sph = new THREE.SphereGeometry(1, 16, 12), N = 190, inst = new THREE.InstancedMesh(sph, hair, N);
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(), col = new THREE.Color();
    let k = 0, tries = 0;
    while (k < N && tries < 5000) {
      tries++;
      const y = lerp(-.55, 1.12, R()), a = R() * Math.PI * 2, x = Math.sin(a), z = Math.cos(a);
      if (!hairline(x, y, z, .55, .24, -.45)) continue;
      const r = headR(y / 1.08) * 1.08; if (r <= 0) continue;
      const lift = .05 + .07 * R() + .08 * sstep(.3, 1.1, y);
      v.set(x * (r + lift), y + lift * .6, z * (r + lift));
      const s = .13 + .09 * R(); sc.set(s, s * (.85 + .2 * R()), s);
      q.setFromEuler(new THREE.Euler(R() * 6, R() * 6, R() * 6));
      m4.compose(v, q, sc); inst.setMatrixAt(k, m4);
      inst.setColorAt(k, col.set(P.hair).offsetHSL(0, 0, (R() - .4) * .08)); k++;
    }
    inst.count = k; head.add(inst);
  } else if (P.style === 'short') {
    shell(1.06, (x, y, z) => hairline(x, y, z, .5 + .05 * Math.cos(x * 4.5), .12, -.55), hair);
    shell(1.1, (x, y, z) => hairline(x, y, z, .66 + .05 * Math.cos(x * 4.5), .62, .3), hair);
    // beard + moustache: a shell around the jaw with a hole for the mouth
    shell(1.045, (x, y, z) => {
      if (z < -.15) return false;
      const line = -.3 - .2 * Math.cos(Math.min(1.5, Math.abs(x) * 1.65));
      if (y > line) return false;
      return (x / .37) ** 2 + ((y + .74) / .2) ** 2 > 1;
    }, hair);
    // glasses
    const frame = use(M('#15151C', { roughness: .32, metalness: .35 })), lens = new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: .02, transparent: true, opacity: .14, clearcoat: 1 });
    for (const sx of [-1, 1]) {
      const sh = new THREE.Shape(), hl = new THREE.Path(), rr = (s, w2, h2, r) => { s.moveTo(-w2 + r, -h2); s.lineTo(w2 - r, -h2); s.quadraticCurveTo(w2, -h2, w2, -h2 + r); s.lineTo(w2, h2 - r); s.quadraticCurveTo(w2, h2, w2 - r, h2); s.lineTo(-w2 + r, h2); s.quadraticCurveTo(-w2, h2, -w2, h2 - r); s.lineTo(-w2, -h2 + r); s.quadraticCurveTo(-w2, -h2, -w2 + r, -h2); };
      rr(sh, .3, .22, .09); rr(hl, .25, .17, .07); sh.holes.push(hl);
      const gx = .37 * sx, gz = surfZ(gx, 0) + .14;
      add(head, new THREE.ExtrudeGeometry(sh, { depth: .04, bevelEnabled: true, bevelThickness: .012, bevelSize: .012, bevelSegments: 2, curveSegments: 10 }), frame, o => { o.position.set(gx, .01, gz); o.rotation.y = .2 * sx; });
      add(head, new THREE.ShapeGeometry((() => { const s = new THREE.Shape(); rr(s, .25, .17, .07); return s; })()), lens, o => { o.position.set(gx, .01, gz + .02); o.rotation.y = .2 * sx; });
      add(head, new THREE.BoxGeometry(.035, .035, .62), frame, o => { o.position.set(.66 * sx, .1, gz - .3); o.rotation.y = .32 * sx; });
    }
    add(head, new THREE.TorusGeometry(.08, .022, 8, 16, Math.PI), frame, o => o.position.set(0, .06, surfZ(0, .06) + .16));
  } else if (P.style === 'long') {
    add(head, new THREE.SphereGeometry(1, 48, 36), hair, o => { o.scale.set(1.14, 1.75, .78); o.position.set(0, -.62, -.34); });
    shell(1.07, (x, y, z) => hairline(x, y, z, .5 + .1 * Math.min(1, Math.abs(x) * 4), .0, -1.2) && !(Math.abs(x) < .022 && z > 0 && y > .5), hair);
    for (const sx of [-1, 1]) {
      const path = new THREE.CatmullRomCurve3([new THREE.Vector3(.84 * sx, .5, .35), new THREE.Vector3(.98 * sx, -.2, .32), new THREE.Vector3(1.02 * sx, -1.0, .2), new THREE.Vector3(1.08 * sx, -1.9, .3), new THREE.Vector3(1.2 * sx, -2.6, .55)]);
      add(head, new THREE.TubeGeometry(path, 40, .2, 16), hair, o => o.scale.set(1, 1, .8));
    }
    add(head, new THREE.SphereGeometry(.05, 12, 10), use(M('#F7B733', { metalness: .9, roughness: .25 })), o => o.position.set(-1.0, -.32, .1));
  } else if (P.style === 'hijab') {
    const scarf = use(clothMat(P.scarf)), scarfD = use(clothMat(P.scarfD));
    const K = 1.14, open = (x, y) => (x / .64) ** 2 + ((y + .1) / .99) ** 2 < 1;
    add(head, filterGeo(headGeo(K, 128), (x, y, z) => !(z > 0 && open(x, y))), scarf);
    const rim = [];
    for (let i = 0; i <= 96; i++) { const a = i / 96 * Math.PI * 2, x = .64 * Math.cos(a), y = -.1 + .99 * Math.sin(a); rim.push(new THREE.Vector3(x, y, surfZ(x, y, K) - .02)); }
    add(head, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(rim, true), 160, .07, 12, true), scarfD);
    const band = []; for (let i = 0; i <= 40; i++) { const a = lerp(.35, Math.PI - .35, i / 40), x = .6 * Math.cos(a), y = -.1 + .93 * Math.sin(a); band.push(new THREE.Vector3(x, y, surfZ(x, y) + .035)); }
    add(head, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(band), 60, .05, 10), use(clothMat('#F1E2CF')));
    add(bodyIn, latheFlat([[.86, -.7], [.98, -1.1], [1.06, -1.45], [1.45, -1.8], [2.15, -2.12], [2.6, -2.45], [2.78, -2.85], [2.82, -3.05]], 1, .6, -1.1, -2.4, 96), scarf);
    add(bodyIn, new THREE.TorusGeometry(2.2, .05, 8, 64, Math.PI * .6), scarfD, o => { o.rotation.set(Math.PI / 2 - .25, 0, Math.PI * .2); o.position.set(0, -2.28, 0); o.scale.set(1, .58, 1); });
    add(head, new THREE.SphereGeometry(.06, 16, 12), use(M('#F7B733', { metalness: .9, roughness: .25 })), o => o.position.set(.66, -.9, surfZ(.6, -.9, K) + .02));
  }

  root.userData = { body, head, eyes, brows, drawFace, mats, dim: 1 };
  return root;
}

/* -------------------------------------------------------------------- scene */
let renderer, scene, camera, chars = {};
function init(container, people) {
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  canvas.style.cssText = 'position:absolute;left:0;top:0;width:1080px;height:1920px';
  container.appendChild(canvas);
  renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .38;
  camera = new THREE.PerspectiveCamera(FOV, W / H, 1000, 12000); camera.position.set(0, 0, CAMZ); camera.lookAt(0, 0, 0);
  scene.add(new THREE.HemisphereLight('#9AA4FF', '#3A2414', .55));
  const key = new THREE.DirectionalLight('#FFE6C4', 2.3); key.position.set(1300, 1500, 3000); scene.add(key);
  const fill = new THREE.DirectionalLight('#7D86FF', .75); fill.position.set(-2200, 300, 1500); scene.add(fill);
  const rim = new THREE.DirectionalLight('#FFB547', 3.2); rim.position.set(-600, 1400, -2600); scene.add(rim);
  const rim2 = new THREE.DirectionalLight('#FFC870', 2.2); rim2.position.set(1500, 400, -2000); scene.add(rim2);
  for (const [id, P] of Object.entries(people)) { const c = buildChar(id, P); c.visible = false; scene.add(c); chars[id] = c; }
}

/* st: { vis, x, y, z, s, dim, rot, dy, bodyDy, blink, gx, gy, br, mw, mh, mtop, yaw, pitch } (screen px / 2D units) */
function render(states) {
  for (const [id, c] of Object.entries(chars)) {
    const st = states[id];
    if (!st || !st.vis) { c.visible = false; continue; }
    c.visible = true;
    const u = c.userData;
    c.position.set(st.x - W / 2, H / 2 - st.y, st.z || 0);
    c.scale.setScalar(st.s * U);
    u.head.position.y = -st.dy / U;
    u.head.rotation.set(st.pitch || 0, st.yaw || 0, -THREE.MathUtils.degToRad(st.rot));
    u.body.position.y = -st.bodyDy / U;
    u.body.rotation.y = (st.yaw || 0) * .35;
    for (const e of u.eyes) {
      e.ball.rotation.set(st.gy / 4.5 * .26, st.gx / 4.5 * .32, 0);
      e.lid.rotation.x = lerp(-.36, 1.5, st.blink);
    }
    u.brows.forEach((b, i) => { b.position.y = b.userData.base.y + .07 * st.br; b.rotation.z = b.userData.rz + (i ? -1 : 1) * .1 * st.br; });
    u.drawFace(st.mw, st.mh, st.mtop);
    if (Math.abs(u.dim - st.dim) > .003) { u.dim = st.dim; for (const { m, base } of u.mats) m.color.copy(base).multiplyScalar(st.dim); }
  }
  renderer.render(scene, camera);
}

window.Cast3D = { init, render };
