// Orion orb v3 "Plasma Core": raymarched-look plasma in a glass shell (WebGL fragment shader)
// + equatorial voice waveform ring (2D). Same API as orb.js: Orb(containerElement, () => level0to1)
function Orb(host, getLevel) {
  host.style.position = 'relative';
  const mk = () => { const c = document.createElement('canvas'); c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block'; host.appendChild(c); return c; };
  const cBack = mk(), c3 = mk(), cFront = mk();
  const gl = c3.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true });
  const xb = cBack.getContext('2d'), xf = cFront.getContext('2d');
  let waves = [], lastPeak = 0, amp = 0, slow = 0, prog = null, think = 0, mood = 0, speak = 0;
  { const O = window.__orb || {}; think = O.think ? 1 : 0; mood = O.mood === 'alert' ? 1 : 0; speak = O.speaking ? 1 : 0; }

  const VS = `attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}`;
  const FS = `precision highp float;
uniform vec2 uRes,uC;uniform float uR,uT,uAmp,uSlow,uThink,uMood,uSpeak,uBreath;
float h(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
 return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float s=0.,a=.5;for(int i=0;i<3;i++){s+=a*n3(p);p=p*2.03+vec3(1.7,9.2,3.1);a*=.5;}return s;}
mat3 rY(float a){float c=cos(a),s=sin(a);return mat3(c,0.,s,0.,1.,0.,-s,0.,c);}
void main(){
 vec2 uv=(gl_FragCoord.xy-uC)/uR; float d2=dot(uv,uv);
 if(d2>1.){gl_FragColor=vec4(0.);return;}
 float z=sqrt(1.-d2); vec3 col=vec3(0.); float yb=0.; float T=uT*(.16+.18*uAmp)+uThink*uT*.10;
 // march through the sphere volume, front to back
 for(int i=0;i<7;i++){
  float k=(float(i)+.5)/7.; float zz=mix(z,-z,k);
  vec3 p=rY(uT*(.12+.5*uThink))*vec3(uv,zz);
  p*=1.+.45*uThink*(1.-length(p)); // thinking: plasma gathers toward the core
  vec3 q=p*2.2+vec3(0.,T*.6,T*.25);
  float w=fbm(q+fbm(q*1.3-T*.4)*1.6);
  // lightning filaments: ridged noise
  float rid=1.-abs(2.*fbm(p*3.1+vec3(T*.45,-T*.25,T*.15))-1.);
  float fil=pow(rid,34.-8.*uAmp)*(.7+1.2*uAmp);
  float core=exp(-dot(p,p)*(3.2-1.2*uAmp))*(1.+5.*uThink*(.6+.4*sin(uT*3.)));
  vec3 plasma=mix(vec3(.18,.02,.6),vec3(.02,.35,1.),smoothstep(.35,.75,w));
  plasma=mix(plasma,vec3(.55,.12,1.),smoothstep(.62,.9,w)*.7);
  plasma=mix(plasma,vec3(1.,.42,.05)*(.8+.8*smoothstep(.4,.9,w)),uMood); // alert mood: amber
  float bolt=smoothstep(.975,.998,1.-abs(2.*fbm(p*2.4+vec3(-T*.6,T*.4,uT*.05))-1.));
  yb+=bolt*(1.-k)*.36; // yellow bolts, applied after tonemap while speaking
  float dens=smoothstep(.48,.78,w);col+=plasma*dens*dens*.18 + vec3(.45,.7,1.)*fil*.14 + vec3(.6,.85,1.)*core*(.06+.16*uAmp);
 }
 // glass shell: fresnel rim + specular highlight
 float fr=pow(1.-z,3.); vec3 n=vec3(uv,z);
 float spec=pow(max(dot(n,normalize(vec3(-.45,.55,.7))),0.),60.);
 col+=mix(vec3(.35,.6,1.),vec3(1.,.55,.15),uMood)*fr*(.7+.6*uAmp)+vec3(1.)*spec*.55;
 col*=.78+.35*uSlow+.22*uBreath; col=1.-exp(-col*1.3); col=mix(vec3(dot(col,vec3(.33))),col,1.5); col=max(col,0.);
 col=mix(col,vec3(1.,.78,.12),clamp(yb*uSpeak*(.4+1.*uAmp),0.,.8)); // yellow lightning when speaking
 float a=clamp(max(max(col.r,col.g),col.b),0.,1.);
 float edge=smoothstep(1.,.985,sqrt(d2));
 gl_FragColor=vec4(col*edge,a*edge);
}`;
  if (gl) {
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    try {
      prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const ap = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0); gl.useProgram(prog);
    } catch (e) { console.error('plasma shader', e); prog = null; }
  }
  const U = n => gl.getUniformLocation(prog, n);
  window.__orbMode = prog ? 'webgl-plasma' : '2d-fallback';

  // equatorial waveform ring, split into back half (behind sphere) and front half (over it)
  function ring(x, cx, cy, R, T, front) {
    const NP = 240, rx = R * 1.55, tilt = .24;
    x.save(); x.translate(cx, cy); x.rotate(-.08); x.globalCompositeOperation = 'lighter'; x.lineJoin = x.lineCap = 'round';
    const wave = (an, ph) => (.012 + amp * .16 * (.5 + .5 * Math.sin(an * 9 + T * 2.2 + ph)) * Math.sin(an * 23 - T * 3.1 + ph * 2)) * R;
    const depth = front ? 1 : .4;
    [[0, 'rgba(120,170,255,', 1], [2.1, 'rgba(170,110,255,', .7], [4.2, 'rgba(90,220,255,', .5]].forEach(([ph, c, k]) => {
      for (const [lw, al] of [[R * .05, .07], [R * .018, .25], [Math.max(1.2, R * .006), .85]]) {
        x.strokeStyle = c + (al * k * depth * (.55 + .45 * amp)) + ')'; x.lineWidth = lw; x.beginPath();
        for (let i = 0; i <= NP; i++) { const an = (front ? 0 : Math.PI) + i / NP * Math.PI, v = wave(an, ph);
          const px = Math.cos(an) * rx, py = Math.sin(an) * rx * tilt + v; i ? x.lineTo(px, py) : x.moveTo(px, py); }
        x.stroke(); }
    });
    x.restore();
  }

  let lastF = 0;
  function draw(t) {
    if (t - lastF < 32) { requestAnimationFrame(draw); return; } lastF = t;
    const w = host.clientWidth, h = host.clientHeight, dp = Math.min(devicePixelRatio || 1, 1.25);
    for (const c of [cBack, cFront]) if (c.width !== Math.round(w * dp) || c.height !== Math.round(h * dp)) { c.width = Math.round(w * dp); c.height = Math.round(h * dp); }
    const gs = .5; if (c3.width !== Math.round(w * gs) || c3.height !== Math.round(h * gs)) { c3.width = Math.round(w * gs); c3.height = Math.round(h * gs); }
    const target = Math.max(0, Math.min(1, getLevel() || 0)); amp += (target - amp) * (target > amp ? .5 : .12); slow += (target - slow) * .04;
    const O = window.__orb || {}; think += ((O.think ? 1 : 0) - think) * .04; mood += ((O.mood === 'alert' ? 1 : 0) - mood) * .03; speak += ((O.speaking ? 1 : 0) - speak) * .08;
    const breath = (1 - Math.min(1, amp * 3)) * (.5 + .5 * Math.sin(t / 1000 * 1.26)); // ~5 s idle breath
    const T = t / 1000, R = Math.min(w, h) * (+host.dataset.size || .2) * (1 + .03 * slow + .02 * amp + .025 * breath - .04 * think), cx = w / 2, cy = h / 2;
    // back layer: halo glow, particles, back half of ring
    xb.setTransform(dp, 0, 0, dp, 0, 0); xb.clearRect(0, 0, w, h); xb.globalCompositeOperation = 'lighter';
    let g = xb.createRadialGradient(cx, cy, R * .8, cx, cy, R * 2.6);
    g.addColorStop(0, `rgba(${70 + 185 * mood | 0},${90 + 50 * mood | 0},${255 - 215 * mood | 0},${.18 + .3 * amp + .1 * breath + .15 * think})`); g.addColorStop(.4, `rgba(40,120,255,${.07 + .1 * amp})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    xb.fillStyle = g; xb.beginPath(); xb.arc(cx, cy, R * 2.6, 0, 6.283); xb.fill();
    for (let i = 0; i < 140; i++) { const a = i * 2.399 + T * (.04 + (i % 7) * .006), r = R * (1.15 + ((i * 37) % 100) / 100 * 1.3 + .1 * amp);
      xb.fillStyle = `rgba(150,190,255,${.15 + .35 * ((i * 13) % 10) / 10})`; xb.beginPath(); xb.arc(cx + Math.cos(a) * r, cy + Math.sin(a) * r * .8, 1 + (i % 3) * .6, 0, 6.283); xb.fill(); }
    if (amp > .55 && T - lastPeak > .35) { waves.push(T); lastPeak = T; }
    waves = waves.filter(s0 => T - s0 < 2.2);
    for (const s0 of waves) { const f = (T - s0) / 2.2, rr = R * (1.05 + 2.6 * f);
      xb.strokeStyle = `rgba(${mood > .5 ? '255,170,70' : '120,160,255'},${.7 * (1 - f) * (1 - f)})`; xb.lineWidth = R * .035 * (1 - f) + 1;
      xb.beginPath(); xb.arc(cx, cy, rr, 0, 6.283); xb.stroke(); }
    ring(xb, cx, cy, R, T, false);
    xb.globalCompositeOperation = 'source-over'; xb.fillStyle = 'rgba(3,3,18,.92)'; xb.beginPath(); xb.arc(cx, cy, R * .995, 0, 6.283); xb.fill();
    if (prog) {
      gl.viewport(0, 0, c3.width, c3.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform2f(U('uRes'), c3.width, c3.height); gl.uniform2f(U('uC'), cx * .5, c3.height - cy * .5); gl.uniform1f(U('uR'), R * .5);
      gl.uniform1f(U('uT'), T); gl.uniform1f(U('uAmp'), amp); gl.uniform1f(U('uSlow'), slow); gl.uniform1f(U('uThink'), think); gl.uniform1f(U('uMood'), mood); gl.uniform1f(U('uSpeak'), speak); gl.uniform1f(U('uBreath'), breath); gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    xf.setTransform(dp, 0, 0, dp, 0, 0); xf.clearRect(0, 0, w, h);
    if (!prog) { xf.strokeStyle = 'rgba(140,170,255,.8)'; xf.lineWidth = 2; xf.beginPath(); xf.arc(cx, cy, R * (1 + .2 * amp), 0, 6.283); xf.stroke(); }
    ring(xf, cx, cy, R, T, true);
    // energy arcs: jagged bolts leaping out of the orb, more and longer with voice level
    const nb = speak > .3 ? Math.round(2 + amp * 7) : (Math.random() < .02 ? 1 : 0);
    xf.globalCompositeOperation = 'lighter'; xf.lineJoin = 'round';
    for (let b = 0; b < nb; b++) {
      const an = Math.random() * 6.283, len = R * (.6 + Math.random() * (1.2 + 2.2 * amp));
      let px = cx + Math.cos(an) * R * .92, py = cy + Math.sin(an) * R * .92; const pts = [[px, py]], segs = 9;
      for (let k = 1; k <= segs; k++) { const d = R * .92 + len * k / segs, j = (Math.random() - .5) * R * .28;
        pts.push([cx + Math.cos(an) * d - Math.sin(an) * j, cy + Math.sin(an) * d + Math.cos(an) * j]); }
      const warm = mood > .5 || Math.random() < .45;
      for (const [lw, al] of [[R * .05, .10], [R * .016, .35], [Math.max(1.2, R * .005), .95]]) {
        xf.strokeStyle = (warm ? 'rgba(255,215,110,' : 'rgba(150,190,255,') + al * (.5 + .5 * amp) + ')'; xf.lineWidth = lw;
        xf.beginPath(); pts.forEach(([a, c], i) => i ? xf.lineTo(a, c) : xf.moveTo(a, c)); xf.stroke(); }
    }
    xf.globalCompositeOperation = 'source-over';
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}
