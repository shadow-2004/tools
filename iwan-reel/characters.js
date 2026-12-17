/* IWAN reel — on-screen cast.
   Four original flat-illustration characters who appear when it is their turn
   to speak and lip-sync to their line (data: out/cast.js from cast.py).
   Everything is a pure function of output time T, so frames can render in any order. */
'use strict';
(function () {
  const D = window.CASTDATA;
  if (!D) return;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const prog = (t, a, b) => clamp((t - a) / (b - a));
  const E = {
    outBack: x => { const c1 = 1.45, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); },
    inCubic: x => x * x * x,
    outCubic: x => 1 - Math.pow(1 - x, 3),
    inOut: x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2,
  };
  function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  /* ------------------------------------------------------------------ people */
  const PEOPLE = {
    omar:  { name: 'عمر',  role: 'طالب هندسة',        skin: '#C98E66', skinD: '#AD724E', skinDD: '#8E5838', hair: '#1D1517', hairL: '#3A2B2C', lip: '#8E4E40', iris: '#3B2516', style: 'curly', top: '#E3A23B', topD: '#C1832A', seed: 11 },
    sara:  { name: 'سارة', role: 'خرّيجة إدارة أعمال', skin: '#EDBE9C', skinD: '#D9A27F', skinDD: '#B97E5C', hair: '#2B1B17', lip: '#B9535C', iris: '#4A2E1C', style: 'hijab', scarf: '#C9655D', scarfD: '#A44C46', scarfL: '#E2897D', top: '#EFE4D2', topD: '#D5C6AE', fem: 1, seed: 23 },
    karim: { name: 'كريم', role: 'مبرمج',             skin: '#AD7550', skinD: '#92603F', skinDD: '#744528', hair: '#211613', hairL: '#3B2A25', lip: '#6E3B2E', iris: '#2B1A10', style: 'short', top: '#34426E', topD: '#27325A', tee: '#F1ECE3', seed: 37 },
    lina:  { name: 'لينا', role: 'مسوّقة رقمية',       skin: '#E2AC88', skinD: '#C9906C', skinDD: '#A9714F', hair: '#3A2320', hairL: '#6A4436', lip: '#BE5A60', iris: '#3E2618', style: 'long', top: '#2C8A86', topD: '#1F6E6B', fem: 1, seed: 53 },
  };
  const ORDER = ['sara', 'omar', 'lina', 'karim'];            // left -> right in group shots

  /* ---------------------------------------------------------------- geometry */
  const FACE = 'M0,-132 C62,-132 104,-88 106,-20 C108,40 92,88 58,118 C40,134 20,142 0,142 C-20,142 -40,134 -58,118 C-92,88 -108,40 -106,-20 C-104,-88 -62,-132 0,-132Z';
  const TORSO = 'M-46,182 C-84,210 -178,216 -238,256 C-292,294 -308,378 -314,470 L-322,960 L322,960 L314,470 C308,378 292,294 238,256 C178,216 84,210 46,182Z';
  const NECK = 'M-40,92 L-42,214 Q0,238 42,214 L40,92Z';
  const NECKSH = 'M-41,96 Q0,172 41,96 L41,146 Q0,200 -41,146Z';
  const ARMS = (c) => `<path d="M-314,470 C-308,378 -292,294 -238,256 C-252,330 -262,430 -268,960 L-322,960Z" fill="${c}" opacity=".55"/><path d="M314,470 C308,378 292,294 238,256 C252,330 262,430 268,960 L322,960Z" fill="${c}" opacity=".55"/>`;
  const eyeWhite = m => `M${-21 * m},1 Q${-2 * m},-16 ${21 * m},-1 Q${2 * m},13 ${-21 * m},1Z`;
  const eyeLid = m => `M${-23 * m},2 Q${-2 * m},-18 ${23 * m},-1`;

  function eye(P, id, side) {           // side: -1 = viewer's left, +1 = right
    const m = side < 0 ? 1 : -1;        // outer corner on the outside
    const lash = P.fem ? `<path d="M${-21 * m},1 L${-29 * m},-6" stroke="#20120D" stroke-width="3.6" stroke-linecap="round"/>` : '';
    return `<g transform="translate(${42 * side},-4)"><g class="lid${side < 0 ? 'L' : 'R'}">
      <clipPath id="ec-${id}-${side}"><path d="${eyeWhite(m)}"/></clipPath>
      <path d="${eyeWhite(m)}" fill="#FBF7F2"/>
      <g clip-path="url(#ec-${id}-${side})"><g class="iris${side < 0 ? 'L' : 'R'}"><circle r="10.8" fill="${P.iris}"/><circle r="5.4" fill="#120B08"/><circle cx="3.8" cy="-3.8" r="3" fill="#fff"/><circle cx="-3.5" cy="4" r="1.4" fill="#fff" opacity=".6"/></g></g>
      <path d="${eyeLid(m)}" fill="none" stroke="#22130E" stroke-width="4.8" stroke-linecap="round"/>${lash}
    </g></g>`;
  }
  function face(P, id) {
    const bw = P.fem ? 7 : 9.5;
    return `
      <path d="${FACE}" fill="${P.skin}"/>
      <path d="${FACE}" fill="url(#cShade)"/>
      <ellipse cx="-62" cy="44" rx="20" ry="10" fill="#E66B58" opacity="${P.fem ? .22 : .12}"/>
      <ellipse cx="62" cy="44" rx="20" ry="10" fill="#E66B58" opacity="${P.fem ? .22 : .12}"/>
      ${eye(P, id, -1)}${eye(P, id, 1)}
      <path class="browL" d="M-64,-40 Q-46,-53 -20,-45" fill="none" stroke="${P.hair}" stroke-width="${bw}" stroke-linecap="round"/>
      <path class="browR" d="M64,-40 Q46,-53 20,-45" fill="none" stroke="${P.hair}" stroke-width="${bw}" stroke-linecap="round"/>
      <path d="M4,10 Q-7,34 -3,45 Q4,51 13,46" fill="none" stroke="${P.skinDD}" stroke-width="4" stroke-linecap="round" opacity=".75"/>`;
  }
  function mouth(P, id) {
    return `<g transform="translate(0,86)">
      <clipPath id="mc-${id}"><path class="mclip"/></clipPath>
      <path class="mo" fill="#4A1420"/>
      <g clip-path="url(#mc-${id})"><rect class="teeth" x="-45" width="90" fill="#FFFBF4"/><ellipse class="tongue" fill="#C9505F"/></g>
      <path class="mline" fill="none" stroke="${P.lip}" stroke-width="${P.fem ? 4.2 : 3.2}" stroke-linejoin="round"/>
      <path class="mclosed" fill="none" stroke="${P.lip}" stroke-width="${P.fem ? 6 : 5}" stroke-linecap="round"/>
    </g>`;
  }
  const ears = P => `<ellipse cx="-103" cy="8" rx="17" ry="26" fill="${P.skinD}"/><ellipse cx="103" cy="8" rx="17" ry="26" fill="${P.skinD}"/>
    <path d="M-106,-4 Q-113,8 -105,20" fill="none" stroke="${P.skinDD}" stroke-width="3" opacity=".6"/><path d="M106,-4 Q113,8 105,20" fill="none" stroke="${P.skinDD}" stroke-width="3" opacity=".6"/>`;

  /* each style returns: back (body layer, behind neck), body (clothes), headBack, headMid (after face, before mouth), headTop (after mouth) */
  const STYLE = {
    curly(P) {
      const curls = [[-98, -66, 25], [-86, -108, 29], [-58, -138, 31], [-20, -154, 32], [20, -154, 32], [58, -136, 30], [88, -106, 28], [100, -66, 24],
        [-36, -118, 27], [4, -124, 28], [42, -114, 26], [-70, -90, 22], [76, -84, 22], [-62, -84, 17], [-32, -92, 18], [0, -96, 18], [32, -92, 18], [62, -84, 17]];
      const hl = curls.filter((_, i) => i % 2 === 0).map(([x, y, r]) => `<path d="M${x - r * .5},${y - r * .35} Q${x},${y - r * .75} ${x + r * .5},${y - r * .35}" fill="none" stroke="${P.hairL}" stroke-width="4" stroke-linecap="round"/>`).join('');
      return {
        back: `<path d="M-130,214 C-132,158 -70,126 0,130 C70,126 132,158 130,214 C112,252 60,264 0,264 C-60,264 -112,252 -130,214Z" fill="${P.topD}"/>`,
        body: `<path d="${TORSO}" fill="${P.top}"/>${ARMS(P.topD)}
          <path d="M-124,210 C-92,272 92,272 124,210 L106,202 C80,246 -80,246 -106,202Z" fill="${P.topD}"/>
          <path d="M-30,252 L-36,380" stroke="#F6F0E4" stroke-width="7" stroke-linecap="round"/><path d="M30,252 L36,380" stroke="#F6F0E4" stroke-width="7" stroke-linecap="round"/>
          <rect x="-41" y="376" width="10" height="20" rx="3" fill="#D8D0C2"/><rect x="31" y="376" width="10" height="20" rx="3" fill="#D8D0C2"/>
          <path d="M-190,640 Q0,668 190,640" stroke="${P.topD}" stroke-width="6" fill="none" opacity=".7"/>`,
        headBack: '',
        headMid: `<path d="M-104,-40 L-101,22 L-93,22 L-95,-40Z" fill="${P.hair}"/><path d="M104,-40 L101,22 L93,22 L95,-40Z" fill="${P.hair}"/>
          <path d="M-101,22 C-98,86 -62,132 0,142 C62,132 98,86 101,22 C94,64 72,96 44,106 Q0,120 -44,106 C-72,96 -94,64 -101,22Z" fill="${P.hair}" opacity=".17"/>
          <path d="M-32,74 Q0,60 32,74 Q0,80 -32,74Z" fill="${P.hair}" opacity=".24"/>`,
        headTop: `<path d="M-110,-24 C-118,-120 -66,-168 0,-168 C66,-168 118,-120 110,-24 C104,-60 86,-82 60,-92 C30,-84 -30,-84 -60,-92 C-86,-82 -104,-60 -110,-24Z" fill="${P.hair}"/>
          ${curls.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${P.hair}"/>`).join('')}${hl}`,
      };
    },
    short(P) {
      return {
        back: '',
        body: `<path d="${TORSO}" fill="${P.top}"/>${ARMS(P.topD)}
          <path d="M-64,194 C-40,236 40,236 64,194 L56,960 L-56,960Z" fill="${P.tee}"/>
          <path d="M-64,194 C-40,236 40,236 64,194" stroke="#D9D1C3" stroke-width="7" fill="none"/>
          <path d="M-66,190 L-132,238 L-100,296 L-124,320 L-54,580 L-58,330 Z" fill="${P.topD}"/>
          <path d="M66,190 L132,238 L100,296 L124,320 L54,580 L58,330 Z" fill="${P.topD}"/>
          <path d="M-66,190 L-58,330 L-54,580" stroke="#1E2748" stroke-width="3" fill="none"/><path d="M66,190 L58,330 L54,580" stroke="#1E2748" stroke-width="3" fill="none"/>`,
        headBack: '',
        headMid: `<path d="M-105,-34 L-104,14 L-96,14 L-98,-44Z" fill="${P.hair}" opacity=".7"/><path d="M105,-34 L104,14 L96,14 L98,-44Z" fill="${P.hair}" opacity=".7"/>
          <path d="M-104,4 C-104,86 -62,140 0,148 C62,140 104,86 104,4 L94,8 C90,60 70,96 40,104 Q0,96 -40,104 C-70,96 -90,60 -94,8Z" fill="${P.hair}"/>
          <path d="M-104,4 C-104,86 -62,140 0,148 C62,140 104,86 104,4 L94,8 C90,60 70,96 40,104 Q0,96 -40,104 C-70,96 -90,60 -94,8Z" fill="url(#cShade)"/>`,
        headTop: `<path d="M-37,75 C-22,58 -6,64 0,68 C6,64 22,58 37,75 C20,72 8,77 0,77 C-8,77 -20,72 -37,75Z" fill="${P.hair}"/>
          <path d="M-108,-30 C-114,-122 -62,-162 6,-160 C72,-160 114,-120 108,-30 C104,-70 92,-92 70,-100 C40,-110 -10,-106 -40,-102 C-70,-98 -100,-76 -108,-30Z" fill="${P.hair}"/>
          <path d="M-70,-146 C-24,-182 52,-180 88,-136 C62,-150 14,-156 -70,-146Z" fill="${P.hair}"/>
          <path d="M-40,-150 C0,-166 40,-164 70,-146" fill="none" stroke="${P.hairL}" stroke-width="5" stroke-linecap="round"/>
          <g fill="rgba(255,255,255,.08)" stroke="#16161E" stroke-width="5.5"><rect x="-75" y="-29" width="64" height="48" rx="16"/><rect x="11" y="-29" width="64" height="48" rx="16"/></g>
          <path d="M-11,-9 Q0,-16 11,-9" fill="none" stroke="#16161E" stroke-width="5"/>
          <path d="M-75,-15 L-104,-20" stroke="#16161E" stroke-width="5" stroke-linecap="round"/><path d="M75,-15 L104,-20" stroke="#16161E" stroke-width="5" stroke-linecap="round"/>
          <path d="M-66,-22 L-52,-8" stroke="#fff" stroke-width="3" opacity=".35" stroke-linecap="round"/><path d="M20,-22 L34,-8" stroke="#fff" stroke-width="3" opacity=".35" stroke-linecap="round"/>`,
      };
    },
    long(P) {
      return {
        back: `<path d="M-126,-40 C-136,-150 -60,-184 0,-184 C60,-184 136,-150 126,-40 C134,60 146,180 162,300 C130,330 80,322 60,292 L-60,292 C-80,322 -130,330 -162,300 C-146,180 -134,60 -126,-40Z" fill="${P.hair}"/>`,
        body: `<path d="${TORSO}" fill="${P.top}"/>${ARMS(P.topD)}
          <path d="M-58,194 C-40,234 40,234 58,194" stroke="${P.topD}" stroke-width="17" fill="none" stroke-linecap="round"/>
          <path d="M-250,560 L-250,960 M250,560 L250,960" stroke="${P.topD}" stroke-width="4" opacity=".6"/>`,
        headBack: '',
        headMid: '',
        headTop: `<path d="M-118,-20 C-126,80 -134,170 -156,292 C-134,304 -106,294 -92,272 C-96,182 -98,92 -92,12Z" fill="${P.hair}"/>
          <path d="M118,-20 C126,80 134,170 156,292 C134,304 106,294 92,272 C96,182 98,92 92,12Z" fill="${P.hair}"/>
          <path d="M0,-162 C-72,-162 -118,-118 -118,-30 C-116,30 -110,80 -102,132 C-94,72 -90,12 -80,-38 C-64,-94 -34,-118 -3,-128Z" fill="${P.hair}"/>
          <path d="M0,-162 C72,-162 118,-118 118,-30 C116,30 110,80 102,132 C94,72 90,12 80,-38 C64,-94 34,-118 3,-128Z" fill="${P.hair}"/>
          <path d="M-20,-150 C-62,-140 -94,-104 -102,-40" fill="none" stroke="${P.hairL}" stroke-width="5" stroke-linecap="round" opacity=".8"/>
          <path d="M30,-148 C70,-136 96,-100 104,-50" fill="none" stroke="${P.hairL}" stroke-width="4" stroke-linecap="round" opacity=".6"/>
          <path d="M-128,120 C-132,180 -138,230 -146,280" fill="none" stroke="${P.hairL}" stroke-width="4" stroke-linecap="round" opacity=".5"/>`,
      };
    },
    hijab(P) {
      return {
        back: '',
        body: `<path d="${TORSO}" fill="${P.top}"/>${ARMS(P.topD)}`,
        headBack: `<path d="M0,-180 C88,-180 140,-114 142,-22 C144,58 134,122 154,184 C198,224 252,250 266,302 C204,336 122,356 0,358 C-122,356 -204,336 -266,302 C-252,250 -198,224 -154,184 C-134,122 -144,58 -142,-22 C-140,-114 -88,-180 0,-180Z" fill="${P.scarf}"/>
          <path d="M-182,236 C-124,284 -60,304 -6,310" fill="none" stroke="${P.scarfD}" stroke-width="5" stroke-linecap="round" opacity=".7"/>
          <path d="M196,244 C150,282 96,300 50,306" fill="none" stroke="${P.scarfD}" stroke-width="5" stroke-linecap="round" opacity=".6"/>`,
        headMid: '',
        headTop: `<path fill-rule="evenodd" fill="${P.scarf}" d="M0,-180 C88,-180 140,-114 142,-22 C144,58 122,132 62,168 Q0,194 -62,168 C-122,132 -144,58 -142,-22 C-140,-114 -88,-180 0,-180Z M0,-114 C58,-114 96,-72 98,-12 C100,48 82,98 46,124 Q0,148 -46,124 C-82,98 -100,48 -98,-12 C-96,-72 -58,-114 0,-114Z"/>
          <path d="M-92,-60 C-72,-112 72,-112 92,-60" fill="none" stroke="#F1E2CF" stroke-width="10" stroke-linecap="round"/>
          <path d="M-60,-168 C-20,-182 40,-180 80,-160" fill="none" stroke="${P.scarfL}" stroke-width="6" stroke-linecap="round" opacity=".7"/>
          <path d="M-124,30 C-118,100 -92,144 -50,172" fill="none" stroke="${P.scarfD}" stroke-width="5" stroke-linecap="round" opacity=".75"/>
          <path d="M124,30 C118,100 92,144 50,172" fill="none" stroke="${P.scarfD}" stroke-width="5" stroke-linecap="round" opacity=".6"/>
          <circle cx="104" cy="118" r="7" fill="#F7B733"/><circle cx="102" cy="116" r="2.5" fill="#FFE7A3"/>`,
      };
    },
  };

  function charSVG(id) {
    const P = PEOPLE[id], St = STYLE[P.style](P);
    return `<g class="char" id="ch-${id}" opacity="0">
      <g class="cbody">${St.back}<path d="${NECK}" fill="${P.skin}"/><path d="${NECKSH}" fill="${P.skinD}" opacity=".9"/>${St.body}</g>
      <g class="chead">${St.headBack}${P.style !== 'hijab' ? ears(P) : ''}${face(P, id)}${St.headMid}${mouth(P, id)}${St.headTop}</g>
    </g>`;
  }

  /* --------------------------------------------------------------- the plan */
  const PLAN = D.plan;                          // [[t, mode]] mode: person id | 'group' | 'hide'
  const SOLO = { x: 540, y: 1238, s: 1 };
  const GX = [192, 420, 656, 884], GY = 1408, GS = .5;
  const GROUPISH = m => m === 'group' || m === 'finale';
  function placement(mode, id) {
    if (mode === id) return SOLO;
    if (GROUPISH(mode)) { const k = ORDER.indexOf(id); return { x: GX[k], y: GY, s: GS }; }
    return null;
  }
  function planAt(T) { let i = 0; while (i < PLAN.length - 1 && T >= PLAN[i + 1][0]) i++; return i; }
  // graphics scale + vertical offset per mode (origin at the top centre of the frame):
  // solo: content centre (y 865) lands at ~610, above the big arch; group: at ~745, above the row of arches
  const ZOOM = { group: [.78, 70], finale: [.78, 70], hide: [1, 0] };
  const zoomOf = m => ZOOM[m] ?? [.70, 6];
  function blendPlan(T, f, dur) {               // eased blend of f(mode) across the last change
    const i = planAt(T), cur = f(PLAN[i][1]);
    if (i === 0) return cur;
    return lerp(f(PLAN[i - 1][1]), cur, E.inOut(prog(T - PLAN[i][0], 0, dur)));
  }
  const speaking = {};
  for (const id of Object.keys(PEOPLE)) speaking[id] = D.segs.filter(s => s.who === id);
  function talkSeg(id, T) { for (const s of speaking[id]) if (T >= s.t0 - .04 && T <= s.t1 + .04) return s; return null; }
  function talkWeight(id, T) {                  // 0..1, eased around this person's lines
    let w = 0; for (const s of speaking[id]) w = Math.max(w, prog(T, s.t0 - .25, s.t0) * (1 - prog(T, s.t1, s.t1 + .3))); return E.inOut(w);
  }
  const blinks = {};
  for (const id of Object.keys(PEOPLE)) { const R = rng(PEOPLE[id].seed); const b = []; let t = .6 + R() * 1.5; while (t < D.dur + 5) { b.push(t); if (R() < .18) b.push(t + .32); t += 2.1 + R() * 2.8; } blinks[id] = b; }
  function blinkAmt(id, T) { let k = 0; for (const b of blinks[id]) { const d = (T - b) / .16; if (d >= 0 && d <= 1) k = Math.max(k, 1 - Math.abs(d * 2 - 1)); } return k; }
  const firstSolo = {};
  PLAN.forEach(([t, m]) => { if (PEOPLE[m] && firstSolo[m] == null) firstSolo[m] = t; });

  /* ------------------------------------------------------------------ build */
  let root, parts = {}, tag, archSolo, archGroup, R3 = null;
  const ARCHO = 'M30 900L30 420C30 260 150 140 300 40C450 140 570 260 570 420L570 900Z';
  const ARCHL = 'M30 900L30 420C30 260 150 140 300 40C450 140 570 260 570 420L570 900';
  const ARCHI = 'M72 900L72 430C72 292 175 192 300 108C425 192 528 292 528 430L528 900';
  const archG = (cls) => `<g class="${cls}"><path d="${ARCHO}" fill="url(#cArchFill)"/><path d="${ARCHO}" fill="url(#cArchGlow)"/>
     <path d="${ARCHL}" fill="none" stroke="url(#cGold)" stroke-width="5" stroke-linecap="round"/><path d="${ARCHI}" fill="none" stroke="url(#cGold)" stroke-width="2.2" opacity=".55" stroke-linecap="round"/></g>`;

  function build(stage, before) {
    const wrap = document.createElement('div');
    wrap.id = 'cast';
    wrap.style.cssText = 'position:absolute;inset:0;pointer-events:none';
    wrap.innerHTML = `<svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;left:0;top:0;overflow:visible">
      <defs>
        <linearGradient id="cShade" x1="0" y1="0" x2="1" y2="0"><stop offset=".52" stop-color="#4A1A08" stop-opacity="0"/><stop offset="1" stop-color="#4A1A08" stop-opacity=".2"/></linearGradient>
        <linearGradient id="cGold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE7A3"/><stop offset=".45" stop-color="#F7B733"/><stop offset="1" stop-color="#E8901A" stop-opacity="0"/></linearGradient>
        <linearGradient id="cArchFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0A0E28" stop-opacity=".55"/><stop offset=".45" stop-color="#090C22" stop-opacity=".92"/><stop offset="1" stop-color="#05071A" stop-opacity="1"/></linearGradient>
        <radialGradient id="cArchGlow" cx="300" cy="330" r="360" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#F7B733" stop-opacity=".42"/><stop offset=".5" stop-color="#F7B733" stop-opacity=".12"/><stop offset="1" stop-color="#F7B733" stop-opacity="0"/></radialGradient>
        <filter id="cDrop" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="18" stdDeviation="16" flood-color="#000" flood-opacity=".45"/></filter>
      </defs>
      <g id="cArchSolo" opacity="0"><g transform="translate(${540 - 300 * 1.1},${972 - 40 * 1.1}) scale(1.1)">${archG('a')}</g></g>
      <g id="cArchGroup" opacity="0">${GX.map(x => `<g transform="translate(${x - 300 * .4},${1232 - 40 * .4}) scale(.4)">${archG('ga')}</g>`).join('')}</g>
      <g id="cChars" filter="url(#cDrop)">${ORDER.map(charSVG).join('')}</g>
    </svg>
    <div id="ctag" style="position:absolute;left:0;right:0;top:1424px;display:flex;justify-content:center;opacity:0">
      <div style="display:flex;align-items:center;gap:18px;padding:12px 34px 16px;border-radius:999px;background:rgba(8,11,30,.78);border:2px solid rgba(247,183,51,.55);box-shadow:0 14px 40px rgba(0,0,0,.45);direction:rtl;font-family:Alex,sans-serif">
        <b id="ctagN" style="font-size:40px;font-weight:800;color:#F7B733"></b><i style="width:9px;height:9px;border-radius:50%;background:rgba(245,239,228,.5)"></i><span id="ctagR" style="font-size:34px;font-weight:500;color:#F5EFE4"></span>
      </div></div>`;
    stage.insertBefore(wrap, before);
    root = wrap;
    if (window.Cast3D) {                         // 3D characters replace the flat SVG ones
      const holder = document.createElement('div'); holder.style.cssText = 'position:absolute;inset:0';
      wrap.insertBefore(holder, wrap.querySelector('#ctag'));
      window.Cast3D.init(holder, PEOPLE);
      wrap.querySelector('#cChars').style.display = 'none';
      R3 = window.Cast3D;
    }
    archSolo = wrap.querySelector('#cArchSolo');
    archGroup = wrap.querySelector('#cArchGroup');
    tag = { box: wrap.querySelector('#ctag'), n: wrap.querySelector('#ctagN'), r: wrap.querySelector('#ctagR'), who: null };
    for (const id of ORDER) {
      const g = wrap.querySelector('#ch-' + id), q = s => g.querySelector(s);
      parts[id] = { g, body: q('.cbody'), head: q('.chead'), lidL: q('.lidL'), lidR: q('.lidR'), irisL: q('.irisL'), irisR: q('.irisR'),
        browL: q('.browL'), browR: q('.browR'), mo: q('.mo'), mclip: q('.mclip'), teeth: q('.teeth'), tongue: q('.tongue'), mline: q('.mline'), mclosed: q('.mclosed'), _m: '' };
    }
    return api;
  }

  function setMouth(p, w, h, top = .34) {
    const key = w + '|' + h + '|' + top; if (key === p._m) return; p._m = key;
    if (h < 2.5) {
      p.mo.style.display = p.mline.style.display = 'none'; p.mclosed.style.display = '';
      p.teeth.style.display = p.tongue.style.display = 'none';
      p.mclosed.setAttribute('d', `M${-w / 2},0 Q0,6 ${w / 2},0`);
      return;
    }
    const d = `M${-w / 2},0 C${-w * .25},${-h * top} ${w * .25},${-h * top} ${w / 2},0 C${w * .36},${h * 1.08} ${-w * .36},${h * 1.08} ${-w / 2},0Z`;
    p.mo.style.display = p.mline.style.display = ''; p.mclosed.style.display = 'none';
    p.mo.setAttribute('d', d); p.mclip.setAttribute('d', d); p.mline.setAttribute('d', d);
    p.teeth.style.display = ''; p.teeth.setAttribute('y', (-h * .4).toFixed(1)); p.teeth.setAttribute('height', (h * .4 + Math.min(7, h * .2)).toFixed(1));
    if (h > 13) { p.tongue.style.display = ''; p.tongue.setAttribute('cx', 0); p.tongue.setAttribute('cy', (h * .8).toFixed(1)); p.tongue.setAttribute('rx', (w * .3).toFixed(1)); p.tongue.setAttribute('ry', (h * .3).toFixed(1)); }
    else p.tongue.style.display = 'none';
  }

  function update(T) {
    if (!root) return;
    const i = planAt(T), mode = PLAN[i][1], prevMode = i > 0 ? PLAN[i - 1][1] : null, ti = PLAN[i][0], dt = T - ti;
    const f = clamp(Math.round(T * D.fps), 0, D.mh.length - 1);
    // stage arches
    const aS = blendPlan(T, m => PEOPLE[m] ? 1 : 0, .4), aG = blendPlan(T, m => GROUPISH(m) ? 1 : 0, .4);
    archSolo.setAttribute('opacity', aS.toFixed(3));
    archSolo.style.transform = `translateY(${((1 - aS) * 120).toFixed(1)}px)`;
    archGroup.setAttribute('opacity', aG.toFixed(3));
    archGroup.style.transform = `translateY(${((1 - aG) * 160).toFixed(1)}px)`;
    const finale = mode === 'finale';
    const states = {};
    // in group shots the listeners turn toward whoever is talking
    let sx = 0, sw = 0; for (const id of ORDER) { const w = talkWeight(id, T); const pl = placement(mode, id); if (pl && w > 0) { sx += pl.x * w; sw += w; } }
    const speakerX = sw > 0 ? sx / sw : null;
    const swap = prevMode && PEOPLE[prevMode] && PEOPLE[mode];               // solo -> solo: out, then in
    for (const id of ORDER) {
      const p = parts[id], P = PEOPLE[id];
      const cur = placement(mode, id), prev = prevMode ? placement(prevMode, id) : null;
      let x, y, s, show = true;
      if (cur && prev) { const q = E.inOut(prog(dt, 0, .55)); x = lerp(prev.x, cur.x, q); y = lerp(prev.y, cur.y, q); s = lerp(prev.s, cur.s, q); }
      else if (cur) {
        if (ti === 0) { ({ x, y, s } = cur); }
        else { const del = swap ? .1 : GROUPISH(mode) ? .07 * ORDER.indexOf(id) : 0, q = prog(dt, del, del + .5); x = cur.x; s = cur.s; y = cur.y + (1 - E.outBack(q)) * 760 * s; if (q <= 0) show = false; }
      } else if (prev) { const q = prog(dt, 0, .28); x = prev.x; s = prev.s; y = prev.y + E.inCubic(q) * 820 * s; if (q >= 1) show = false; }
      else show = false;
      if (!show) { states[id] = { vis: 0 }; if (p._vis !== 0) { p.g.setAttribute('opacity', '0'); p._vis = 0; } continue; }
      p._vis = 1; p.g.setAttribute('opacity', '1');
      const tw = talkWeight(id, T), seg = talkSeg(id, T), talking = !!seg;
      const env = talking ? D.env[f] || 0 : 0;
      // in group shots the speaker steps forward
      const inGroup = (GROUPISH(mode) || GROUPISH(prevMode)) && s < .8;
      const boost = inGroup ? 1 + .14 * tw : 1;
      const dim = inGroup && !finale ? lerp(.62, 1, tw) : 1;
      // end card: a little staggered hop, everyone smiling
      const k = ORDER.indexOf(id), h0 = finale ? ti + .62 + .09 * k : -9;
      const hop = finale ? 26 * Math.sin(Math.PI * prog(T, h0, h0 + .34)) + 12 * Math.sin(Math.PI * prog(T, h0 + .34, h0 + .56)) : 0;
      p.g.setAttribute('transform', `translate(${x.toFixed(1)},${(y - (inGroup ? 30 * tw : 0) - hop).toFixed(1)}) scale(${(s * boost).toFixed(4)})`);
      p.g.style.filter = dim < .999 ? `brightness(${dim.toFixed(3)}) saturate(${lerp(.7, 1, tw).toFixed(3)})` : '';
      // head motion
      const ph = P.seed;
      const rot = 1.1 * Math.sin(T * .9 + ph) + (talking ? 2.6 * env * Math.sin(T * 3.3 + ph) : .6 * Math.sin(T * 1.7 + ph));
      const dy = talking ? -6 * env : 1.5 * Math.sin(T * 2.1 + ph);
      p.head.setAttribute('transform', `translate(0,${dy.toFixed(2)}) rotate(${rot.toFixed(2)},0,130)`);
      p.body.setAttribute('transform', `translate(0,${(-2 * Math.sin(T * 1.6 + ph)).toFixed(2)})`);
      // eyes: blink + gaze (listeners glance up at the words)
      const bk = blinkAmt(id, T), ly = (1 - .92 * bk).toFixed(3);
      p.lidL.setAttribute('transform', `scale(1,${ly})`); p.lidR.setAttribute('transform', `scale(1,${ly})`);
      const look = talking ? 0 : 1 - tw;
      const gx = (talking ? 1.5 * Math.sin(T * .7 + ph) : (540 - x) / 540 * 4) * 1, gy = lerp(0, -4.5, look);
      const ir = `translate(${gx.toFixed(2)},${gy.toFixed(2)})`; p.irisL.setAttribute('transform', ir); p.irisR.setAttribute('transform', ir);
      // brows: lift on stressed syllables and at the end of a question
      let br = talking ? .35 * env : 0;
      if (seg && seg.q) br = Math.max(br, prog(T, lerp(seg.t0, seg.t1, .55), seg.t1) * (1 - prog(T, seg.t1 + .2, seg.t1 + .6)));
      const bt = `translate(0,${(-9 * br).toFixed(2)})`;
      p.browL.setAttribute('transform', `${bt} rotate(${(-4 * br).toFixed(2)},-42,-46)`); p.browR.setAttribute('transform', `${bt} rotate(${(4 * br).toFixed(2)},42,-46)`);
      // mouth
      let mw = 44, mh = 0, mtop = .34;
      if (talking) { mw = D.mw[f]; mh = D.mh[f]; }
      else if (finale) { const g = E.outCubic(prog(T, ti + .3, ti + .7)); mw = Math.round(44 + 12 * g); mh = Math.round(17 * g); mtop = .06; }
      if (R3) {
        let yaw, pitch;
        if (talking) { yaw = .1 * Math.sin(T * .6 + ph) + .07 * env * Math.sin(T * 2.3 + ph); pitch = -.05 * env + .03 * Math.sin(T * 1.1 + ph); }
        else if (inGroup && speakerX != null) { yaw = clamp((speakerX - x) / 420, -1, 1) * .38; pitch = .02 * Math.sin(T * 1.3 + ph); }
        else if (finale) { yaw = .06 * Math.sin(T * 1.4 + ph); pitch = -.04; }
        else { yaw = .05 * Math.sin(T * .5 + ph); pitch = -.15 * look; }
        const k3 = ORDER.indexOf(id);
        states[id] = { vis: 1, x, y: y - (inGroup ? 30 * tw : 0) - hop, z: inGroup ? [0, 170, 0, 170][k3] + 260 * tw : 0, s: s * boost, dim,
          rot, dy, bodyDy: -2 * Math.sin(T * 1.6 + ph), blink: bk, gx, gy, br, mw, mh, mtop, yaw, pitch };
      } else setMouth(p, mw, mh, mtop);
    }
    if (R3) R3.render(states);
    // name tag on each person's first solo appearance
    let tagO = 0, who = null;
    for (const id of ORDER) { const t0 = firstSolo[id]; if (t0 == null) continue; const a = t0 + (t0 === 0 ? .9 : .45); const o = prog(T, a, a + .3) * (1 - prog(T, a + 2.3, a + 2.6)); if (o > tagO && mode === id) { tagO = o; who = id; } }
    if (who && who !== tag.who) { tag.n.textContent = PEOPLE[who].name; tag.r.textContent = PEOPLE[who].role; tag.who = who; }
    tag.box.style.opacity = tagO.toFixed(3);
    tag.box.style.transform = `translateY(${((1 - E.outCubic(tagO)) * 24).toFixed(1)}px)`;
  }

  // sound cues (output time): a swish when someone steps in, a pop per person in group entrances
  function cues() {
    const out = [];
    PLAN.forEach(([t, m], i) => {
      if (i === 0) return;
      const pm = PLAN[i - 1][1];
      if (PEOPLE[m]) out.push([t + (PEOPLE[pm] ? .1 : 0) + .05, 'swish']);
      else if (GROUPISH(m) && !GROUPISH(pm)) ORDER.forEach((id, k) => { if (!placement(pm, id)) out.push([t + .07 * k + .12, 'pop']); });
      if (m === 'finale') ORDER.forEach((_, k) => out.push([t + .62 + .09 * k + .02, 'pop']));
    });
    return out;
  }
  const api = { build, update, cues, zoom: T => [blendPlan(T, m => zoomOf(m)[0], .55), blendPlan(T, m => zoomOf(m)[1], .55)], people: PEOPLE };
  window.CastLayer = api;
})();
