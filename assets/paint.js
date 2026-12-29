// The living paint behind the page. No libraries.
//   pass 1  "smear": remembers where every bit of paint has been dragged from
//   pass 2  "coat":  lays the colours and the raised texture through that smear
//   pass 3  "light": lights the wet surface, with the light at the cursor
// A look is {stops: six colours top to bottom, accent, relief 0..1, dim 0..1}. Looks are blended while scrolling.
window.Paint = (canvas, first) => {
  const gl = canvas.getContext('webgl2', {alpha: false, antialias: false, powerPreference: 'high-performance'});
  if (!gl || !(gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float'))) return null;
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const V = `#version 300 es
in vec2 a;out vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0.,1.);}`;
  const NOISE = `
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*vn(p);p=p*2.03+17.1;a*=.5;}return s;}`;
  const SMEAR = `#version 300 es
precision highp float;in vec2 v;out vec4 o;uniform sampler2D t;uniform vec2 p0,p1;uniform float asp,rad,force,heal;
${NOISE}
void main(){
  vec2 q=vec2(v.x*asp,v.y),A=vec2(p0.x*asp,p0.y),B=vec2(p1.x*asp,p1.y),d=B-A;
  float L=max(dot(d,d),1e-7),k=clamp(dot(q-A,d)/L,0.,1.);vec2 c=A+d*k;float r=length(q-c)/rad;
  vec2 n=normalize(vec2(-d.y,d.x)+1e-6);float across=dot(q-c,n)/rad;
  float bristle=.55+.45*vn(vec2(across*26.,7.));
  float w=smoothstep(1.,.35,r)*force*bristle;
  vec2 back=v-vec2(d.x/asp,d.y)*w;
  vec4 s=texture(t,back);
  s.xy=mix(s.xy,vec2(0.),heal);                        // paint slowly settles again
  s.xy+=(back-v);                                      // offset to where the colour came from
  float ridge=smoothstep(.55,.82,r)*smoothstep(1.,.86,r)*force*step(1e-5,L);
  s.z=mix(s.z*(1.-heal*1.6),1.,ridge*.35);
  s.z+=(bristle-.72)*w*.10;
  o=vec4(clamp(s.xy,-1.5,1.5),clamp(s.z,-1.,1.5),1.);
}`;
  const COAT = `#version 300 es
precision highp float;in vec2 v;out vec4 o;uniform sampler2D t;uniform vec3 s[6],acc;uniform float asp,relief,time,stars;uniform vec2 eye;
${NOISE}
vec3 bands(float y){y=clamp(y,0.,.9999)*5.;int i=int(y);float f=fract(y);f=f*f*(3.-2.*f);return mix(s[i],s[i+1],f);}
void main(){
  vec4 m=texture(t,v);vec2 u=v+m.xy;vec2 q=vec2(u.x*asp,1.-u.y);
  float slow=time*.018;
  // blended: long horizontal pulls that melt into each other
  float drift=(fbm(vec2(q.x*.8+slow,q.y*2.4-slow))-.47)*.20+(vn(vec2(q.x*1.5-slow*2.,q.y*30.))-.5)*.030+(vn(vec2(q.x*4.,q.y*130.))-.5)*.013;
  vec3 c=bands(q.y+drift);
  c*=.93+.14*vn(vec2(q.x*2.6,q.y*210.));
  float h=(vn(vec2(q.x*5.,q.y*230.))-.5)*.05+(vn(vec2(q.x*2.,q.y*70.))-.5)*.05;
  vec2 sg=floor(q*46.),sf=fract(q*46.)-.5;float sr=hash(sg);
  float st=step(.965,sr)*smoothstep(.10+.05*hash(sg+3.),.0,length(sf+vec2(hash(sg+5.)-.5,hash(sg+8.)-.5)*.6))*smoothstep(.40,.04,q.y)*stars;
  c+=st*vec3(.85,.9,1.)*(.6+.4*sin(time*1.4+sr*400.));
  // built: palette-knife crests curling around a still centre, edged in the accent colour
  if(relief>.003){
    vec2 e=vec2(eye.x*asp,eye.y),d=q-e;float r=length(d)+.0001,a=atan(d.y,d.x);
    float disc=smoothstep(.235,.27,r+.03*(fbm(d*7.)-.5));
    float swirl=.5+.5*sin(r*150.+fbm(d*9.)*9.);
    const float ARMS=10.,K=ARMS/6.283185,G=8.6;                 // spiral arms, pitch
    float lr=log(r)*G+a*K,rows=floor(lr);
    float best=0.,gold=0.;
    for(int j=-1;j<=1;j++){
      float row=rows+float(j),arm=mod(row,ARMS),turn=floor(row/ARMS);
      float along=(a-6.283185*turn)*5.1+hash(vec2(arm,3.))*9.;
      for(int i=-1;i<=1;i++){
        float id=floor(along)+float(i);vec2 jit=vec2(hash(vec2(id,arm*7.+1.)),hash(vec2(arm+4.,id+9.)));
        vec2 l=vec2(along-id-.5-(jit.x-.5)*.55,lr-row-.5-(jit.y-.5)*.6);
        float tilt=(jit.y-.5)*.5;l=vec2(l.x+l.y*tilt,l.y-l.x*tilt);
        l.x*=.92+jit.y*.45;l.y+=l.x*l.x*1.05-.13;
        l.y+=(vn(vec2(l.x*7.+id*3.,arm))-.5)*.10;
        float on=step(.10,jit.x);
        float body=smoothstep(.56,.08,length(l*vec2(1.,1.25)+vec2(0.,.12)));
        float edge=l.y-.24,taper=smoothstep(.60,.14,abs(l.x));
        float hh=(body*.55+smoothstep(-.45,0.,edge)*smoothstep(.07,0.,edge)*taper*.85)*on;
        hh*=.78+.36*vn(vec2(l.x*24.,l.y*5.)+jit*40.);
        float broken=smoothstep(.18,.42,vn(vec2(l.x*8.+id,arm*3.)));
        float g=smoothstep(.070+.04*jit.y,.012,abs(edge+.018))*taper*on*broken;
        g=max(g,smoothstep(.05,.0,abs(length(l*vec2(.98,1.6)+vec2(0.,.05))-.47))*step(l.y,.05)*step(.62,jit.y)*on*broken*.8);
        best=max(best,hh);gold=max(gold,g);
      }
    }
    float open=smoothstep(.02,.34,(a>-1.75&&a<.25)?min(abs(a+1.75),abs(a-.25))*-1.+.30:1.);
    best*=disc*open;gold*=disc*open;
    float hr=best*.95+swirl*(1.-disc)*.05+(fbm(q*60.)-.5)*.10;
    vec3 cr=c*(.80+.55*best)*mix(1.,.90+.35*(1.-r*1.2),1.-disc);
    cr=mix(cr,acc,clamp(gold*1.05,0.,1.));
    c=mix(c,cr,relief);h=mix(h,hr,relief);
    m.w=gold*relief;
  } else m.w=0.;
  h+=m.z*mix(.22,.30,relief);
  o=vec4(c,h);
}`;
  const LIGHT = `#version 300 es
precision highp float;in vec2 v;out vec4 o;uniform sampler2D t;uniform vec2 px,lamp;uniform vec3 acc;uniform float asp,relief,dim,bump;
void main(){
  float hx=texture(t,v+vec2(px.x,0.)).a-texture(t,v-vec2(px.x,0.)).a,hy=texture(t,v+vec2(0.,px.y)).a-texture(t,v-vec2(0.,px.y)).a;
  vec4 c=texture(t,v);
  vec3 n=normalize(vec3(-hx*bump,-hy*bump,1.));
  vec3 P=vec3(v.x*asp,v.y,0.),L=vec3(lamp.x*asp,lamp.y,mix(.75,.38,relief))-P;float D=length(L);L/=D;
  float flat_=L.z,dif=max(dot(n,L),0.);
  float fall=mix(1.,1.5/(1.+D*D*1.9),.25+.5*relief);
  vec3 Hh=normalize(L+vec3(0.,0.,1.));float sp=pow(max(dot(n,Hh),0.),mix(60.,26.,relief));
  float isAcc=smoothstep(.35,.0,distance(c.rgb,acc))*relief;
  vec3 k=c.rgb*(mix(.70,.50,relief)+mix(.62,1.25,relief)*dif/max(flat_,.25)*.75)*fall;
  k+=sp*fall*mix(vec3(.07),mix(vec3(.13),acc*1.1,isAcc),relief);
  k*=dim;
  vec2 g=v-.5;k*=1.-dot(g,g)*.55;
  k+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.98,78.23)))*43758.5)-.5)/255.*1.5;
  o=vec4(k,1.);
}`;
  const make = f => {
    const p = gl.createProgram();
    for (const [k, s] of [[gl.VERTEX_SHADER, V], [gl.FRAGMENT_SHADER, f]]) {
      const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x);
      if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(x)); return null; }
      gl.attachShader(p, x);
    }
    gl.bindAttribLocation(p, 0, 'a'); gl.linkProgram(p);
    return {p, u: new Proxy({}, {get: (o, k) => o[k] ??= gl.getUniformLocation(p, k)})};
  };
  const smear = make(SMEAR), coat = make(COAT), light = make(LIGHT);
  if (!smear || !coat || !light) return null;
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const target = (w, h) => {
    const t = gl.createTexture(), f = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
    for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
    for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    return {t, f, w, h};
  };
  let A, B, C, W = 0, H = 0, asp = 1, quality = innerWidth < 800 ? .8 : 1;
  const size = () => {
    const d = Math.min(devicePixelRatio || 1, 1.5) * quality, w = Math.round(canvas.clientWidth * d), h = Math.round(canvas.clientHeight * d);
    if (!w || (w === W && Math.abs(h - H) < 90)) return;           // ignore the phone address bar
    W = canvas.width = w; H = canvas.height = h; asp = W / H;
    const drop = x => { if (x) { gl.deleteTexture(x.t); gl.deleteFramebuffer(x.f); } };
    drop(C); C = target(W, H);
    const sh = 420, sw = Math.round(sh * asp);
    if (!A || Math.abs(A.w - sw) > 8) { drop(A); drop(B); A = target(sw, sh); B = target(sw, sh); }   // keep the smears when only quality changes
  };
  size(); addEventListener('resize', size);
  const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255);
  const parse = k => ({stops: k.stops.flatMap(hex), accent: hex(k.accent), relief: k.relief, dim: k.dim ?? 1, stars: k.stars ?? 0, eye: k.eye ?? [.62, .46]});
  const lerp = (a, b, t) => a + (b - a) * t, mixA = (a, b, t) => a.map((x, i) => lerp(x, b[i], t));
  const mixL = (a, b, t) => ({stops: mixA(a.stops, b.stops, t), accent: mixA(a.accent, b.accent, t), relief: lerp(a.relief, b.relief, t), dim: lerp(a.dim, b.dim, t), stars: lerp(a.stars, b.stars, t), eye: mixA(a.eye, b.eye, t)});
  let now = parse(first), goal = now, lamp = [.3, .8], lampTo = [.3, .8], strokes = [], last = null, clock = 0, prev = 0, slowFrames = 0;
  const pass = (prog, to, tex) => {
    gl.useProgram(prog.p); gl.bindFramebuffer(gl.FRAMEBUFFER, to ? to.f : null); gl.viewport(0, 0, to ? to.w : W, to ? to.h : H);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.t); gl.uniform1i(prog.u.t, 0); gl.uniform1f(prog.u.asp, asp);
  };
  const dab = (p0, p1, rad, force, heal) => {
    pass(smear, B, A);
    gl.uniform2f(smear.u.p0, ...p0); gl.uniform2f(smear.u.p1, ...p1);
    gl.uniform1f(smear.u.rad, rad); gl.uniform1f(smear.u.force, force); gl.uniform1f(smear.u.heal, heal);
    gl.drawArrays(gl.TRIANGLES, 0, 3); [A, B] = [B, A];
  };
  const draw = () => {
    pass(coat, C, A);
    gl.uniform3fv(coat.u['s[0]'], now.stops); gl.uniform3f(coat.u.acc, ...now.accent); gl.uniform2f(coat.u.eye, ...now.eye);
    gl.uniform1f(coat.u.relief, now.relief); gl.uniform1f(coat.u.time, clock); gl.uniform1f(coat.u.stars, now.stars);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    pass(light, null, C);
    gl.uniform2f(light.u.px, 1 / W, 1 / H); gl.uniform2f(light.u.lamp, ...lamp); gl.uniform3f(light.u.acc, ...now.accent);
    gl.uniform1f(light.u.relief, now.relief); gl.uniform1f(light.u.dim, now.dim); gl.uniform1f(light.u.bump, lerp(4.5, 8.5, now.relief) * H / 900);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const tick = t => {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(.05, (t - prev) / 1000 || .016); prev = t; clock += dt;
    if (dt > .034) { if (++slowFrames > 45 && quality > .45) { quality *= .75; slowFrames = 0; W = 0; size(); } } else if (slowFrames) slowFrames--;
    const k = 1 - Math.exp(-dt * 4.2);
    now = mixL(now, goal, k); lamp = mixA(lamp, lampTo, 1 - Math.exp(-dt * 5));
    let any = false;
    for (const s of strokes) { s.k += dt / s.dur; const e = Math.min(1, s.k), z = e * e * (3 - 2 * e), p = s.at(z); if (s.p) { dab(s.p, p, s.rad, .96, .0006); any = true; } s.p = p; }
    strokes = strokes.filter(s => s.k < 1);
    while (queue.length) { const q = queue.shift(); dab(q[0], q[1], q[2], .97, .0008); any = true; }
    if (!any) dab([0, 0], [0, 0], .001, 0, .0016);
    draw();
  };
  let raf = 0; const queue = [];
  const move = e => {
    const p = [e.clientX / innerWidth, 1 - e.clientY / innerHeight]; lampTo = p;
    if (last) { const d = Math.hypot((p[0] - last[0]) * asp, p[1] - last[1]); if (d > .002) { if (queue.length < 6) queue.push([last, p, Math.min(.13, .055 + d * .5)]); last = p; } } else last = p;
  };
  if (calm) { draw(); }
  else {
    addEventListener('pointermove', move, {passive: true}); addEventListener('pointerdown', e => { last = null; move(e); }, {passive: true});
    document.addEventListener('visibilitychange', () => { cancelAnimationFrame(raf); if (!document.hidden) raf = requestAnimationFrame(tick); });
    raf = requestAnimationFrame(tick);
  }
  return {
    look(a, b, t) { goal = b ? mixL(parse(a), parse(b), t) : parse(a); if (calm) { now = goal; draw(); } },
    stroke(at, dur = 1.6, rad = .12) { if (!calm) strokes.push({at, dur, rad, k: 0, p: null}); },
    light(x, y) { lampTo = [x, y]; }
  };
};
