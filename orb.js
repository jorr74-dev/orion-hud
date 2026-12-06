// Orion orb: 3D particle sphere (WebGL) + voice ring (2D). Usage: Orb(containerElement, () => level0to1)
function Orb(host, getLevel) {
  host.style.position = 'relative';
  const mk = () => { const c = document.createElement('canvas'); c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block'; host.appendChild(c); return c; };
  const c3 = mk(), c2 = mk();
  const gl = c3.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: false });
  const x = c2.getContext('2d');
  let amp = 0, slow = 0, prog = null, N = 0;

  const NOISE = `
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}
vec4 permute(vec4 x){return mod289(((x*34.)+1.)*x);}vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-0.85373472095314*r;}
float snoise(vec3 v){const vec2 C=vec2(1./6.,1./3.);const vec4 D=vec4(0.,.5,1.,2.);
vec3 i=floor(v+dot(v,C.yyy));vec3 x0=v-i+dot(i,C.xxx);vec3 g=step(x0.yzx,x0.xyz);vec3 l=1.-g;vec3 i1=min(g.xyz,l.zxy);vec3 i2=max(g.xyz,l.zxy);
vec3 x1=x0-i1+C.xxx;vec3 x2=x0-i2+C.yyy;vec3 x3=x0-D.yyy;i=mod289(i);
vec4 p=permute(permute(permute(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
float n_=.142857142857;vec3 ns=n_*D.wyz-D.xzx;vec4 j=p-49.*floor(p*ns.z*ns.z);vec4 x_=floor(j*ns.z);vec4 y_=floor(j-7.*x_);
vec4 xx=x_*ns.x+ns.yyyy;vec4 yy=y_*ns.x+ns.yyyy;vec4 h=1.-abs(xx)-abs(yy);vec4 b0=vec4(xx.xy,yy.xy);vec4 b1=vec4(xx.zw,yy.zw);
vec4 s0=floor(b0)*2.+1.;vec4 s1=floor(b1)*2.+1.;vec4 sh=-step(h,vec4(0.));vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
vec3 p0=vec3(a0.xy,h.x);vec3 p1=vec3(a0.zw,h.y);vec3 p2=vec3(a1.xy,h.z);vec3 p3=vec3(a1.zw,h.w);
vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));p0*=norm.x;p1*=norm.y;p2*=norm.z;p3*=norm.w;
vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m=m*m;
return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));}`;
  const VS = `precision highp float;attribute vec3 aPos;attribute float aRnd;
uniform float uT,uAmp,uSlow,uAspect,uScale,uPx,uMode;varying vec4 vCol;` + NOISE + `
mat3 rotY(float a){float c=cos(a),s=sin(a);return mat3(c,0.,s,0.,1.,0.,-s,0.,c);}mat3 rotX(float a){float c=cos(a),s=sin(a);return mat3(1.,0.,0.,0.,c,-s,0.,s,c);}
void main(){vec3 p=aPos;float n=0.,size,a;vec3 col;
if(uMode<.5){ // surface: noise-displaced shell that swells with the voice
  n=snoise(p*1.5+vec3(0.,uT*.22,uT*.1));float n2=snoise(p*4.2-vec3(uT*.5,0.,uT*.3));
  float d=1.+(.07+.30*uAmp)*n+(.015+.10*uAmp)*n2+.05*uSlow;
  p=rotX(.32)*rotY(uT*.16)*(p*d);
  col=mix(vec3(.05,.45,1.),vec3(.35,.95,1.),smoothstep(-.6,.7,n));col=mix(col,vec3(.75,1.,.9),clamp(n*uAmp*1.6,0.,1.));
  size=1.7+1.5*aRnd+2.2*uAmp*max(n,0.);a=.8+.2*uAmp;
}else if(uMode<1.5){ // inner core: tight bright cluster
  p=rotY(-uT*.5)*rotX(uT*.3)*(p*(.36+.10*aRnd+.16*uAmp));col=vec3(.8,1.,1.);size=1.6+2.6*uAmp;a=.5+.5*uAmp;
}else{ // dust halo drifting the other way
  float r=1.45+1.3*aRnd*aRnd+.25*uAmp;p=rotX(-.25)*rotY(-uT*.05-aRnd*6.283)*(p*r);p.y*=.55;
  col=vec3(.45,.85,1.);size=1.+1.6*fract(aRnd*7.3);a=.22+.25*fract(aRnd*3.7);
}
float z=3.4-p.z;vec2 q=p.xy*uScale*3.4/z;gl_Position=vec4(q.x/uAspect,q.y,0.,1.);
float depth=clamp(1.25-.45*(z-2.4),.25,1.3);gl_PointSize=size*uPx*3.4/z;vCol=vec4(col*depth,a*depth);}`;
  const FS = `precision mediump float;varying vec4 vCol;void main(){vec2 d=gl_PointCoord-.5;float r=dot(d,d)*4.;if(r>1.)discard;float f=(1.-r);gl_FragColor=vec4(vCol.rgb,vCol.a*f*f);}`;

  if (gl) {
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    try {
      prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
      N = 26000; const buf = new Float32Array(N * 4), ga = Math.PI * (3 - Math.sqrt(5));
      for (let i = 0; i < N; i++) { const y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y), t = i * ga; buf.set([Math.cos(t) * r, y, Math.sin(t) * r, Math.random()], i * 4); }
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, buf, gl.STATIC_DRAW);
      const aP = gl.getAttribLocation(prog, 'aPos'), aR = gl.getAttribLocation(prog, 'aRnd');
      gl.enableVertexAttribArray(aP); gl.vertexAttribPointer(aP, 3, gl.FLOAT, false, 16, 0);
      gl.enableVertexAttribArray(aR); gl.vertexAttribPointer(aR, 1, gl.FLOAT, false, 16, 12);
      gl.useProgram(prog); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.disable(gl.DEPTH_TEST);
    } catch (e) { console.error('orb shader', e); prog = null; }
  }
  const U = n => gl.getUniformLocation(prog, n);
  window.__orbMode = prog ? 'webgl' : '2d-fallback';

  function draw(t) {
    const w = host.clientWidth, h = host.clientHeight, dp = Math.min(devicePixelRatio || 1, 1.5);
    for (const c of [c3, c2]) if (c.width !== Math.round(w * dp) || c.height !== Math.round(h * dp)) { c.width = Math.round(w * dp); c.height = Math.round(h * dp); }
    const target = Math.max(0, Math.min(1, getLevel() || 0)); amp += (target - amp) * (target > amp ? .5 : .12); slow += (target - slow) * .04;
    const T = t / 1000, R = Math.min(w, h) * (+host.dataset.size || .2), cx = w / 2, cy = h / 2, scale = 2 * R / h;
    if (prog) {
      gl.viewport(0, 0, c3.width, c3.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform1f(U('uT'), T); gl.uniform1f(U('uAmp'), amp); gl.uniform1f(U('uSlow'), slow); gl.uniform1f(U('uAspect'), w / h);
      gl.uniform1f(U('uScale'), scale); gl.uniform1f(U('uPx'), dp * Math.max(.7, R / 190));
      gl.uniform1f(U('uMode'), 2); gl.drawArrays(gl.POINTS, 0, 2600);
      gl.uniform1f(U('uMode'), 0); gl.drawArrays(gl.POINTS, 0, N);
      gl.uniform1f(U('uMode'), 1); gl.drawArrays(gl.POINTS, 0, 1800);
    }
    x.setTransform(dp, 0, 0, dp, 0, 0); x.clearRect(0, 0, w, h); x.globalCompositeOperation = 'lighter';
    const r0 = R * (1 + .05 * slow);
    let g = x.createRadialGradient(cx, cy, r0 * .1, cx, cy, r0 * 2.4); g.addColorStop(0, `rgba(47,208,255,${.20 + .35 * amp})`); g.addColorStop(.45, `rgba(30,140,255,${.07 + .1 * amp})`); g.addColorStop(1, 'rgba(47,208,255,0)');
    x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r0 * 2.4, 0, 6.283); x.fill();
    g = x.createRadialGradient(cx, cy, 0, cx, cy, r0 * .55); g.addColorStop(0, `rgba(235,255,255,${.35 + .5 * amp})`); g.addColorStop(1, 'rgba(60,200,255,0)');
    x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r0 * .55, 0, 6.283); x.fill();
    if (!prog) { x.strokeStyle = 'rgba(127,233,255,.8)'; x.lineWidth = 2; x.beginPath(); x.arc(cx, cy, r0 * (1 + .2 * amp), 0, 6.283); x.stroke(); }
    // voice ring
    const NB = 120, ri = r0 * 1.52; x.lineWidth = Math.max(2, R * .022); x.lineCap = 'round';
    for (let k = 0; k < NB; k++) { const an = k / NB * 6.283 - 1.5708, m = k < NB / 2 ? k : NB - k,
      v = (.035 + amp * (.3 + .7 * Math.abs(Math.sin(m * .45 + T * 6) * Math.cos(m * .17 - T * 3.1)))) * R * .7;
      x.strokeStyle = `rgba(127,233,255,${.3 + .65 * amp})`; x.beginPath(); x.moveTo(cx + Math.cos(an) * ri, cy + Math.sin(an) * ri); x.lineTo(cx + Math.cos(an) * (ri + v), cy + Math.sin(an) * (ri + v)); x.stroke(); }
    // tilted orbit rings (ellipses) for depth
    x.lineCap = 'butt';
    [[1.36, .5, 2.2, 1.2, .0, 1], [1.42, -.8, 1.1, 3, .0, 1], [2.35, .25, .9, 1.5, .35, .42], [2.6, -.3, 2.4, 1, -.3, .5]].forEach(([m, sp, len, lw, rot, sq], n) => {
      x.strokeStyle = `rgba(127,233,255,${n < 2 ? .55 : .32})`; x.lineWidth = lw; const st = T * sp + n * 2;
      x.beginPath(); x.ellipse(cx, cy, R * m, R * m * sq, rot, st, st + len); x.stroke();
      x.beginPath(); x.ellipse(cx, cy, R * m, R * m * sq, rot, st + 3.14, st + 3.14 + len * .6); x.stroke(); });
    x.globalCompositeOperation = 'source-over';
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}
