// Hero: late sun moves across the plaster once, then follows the cursor (or the scroll on a phone).
{
const hero=document.querySelector('.hero');
if(hero&&!matchMedia('(prefers-reduced-motion:reduce)').matches){
  const cv=hero.querySelector('canvas'),cx=cv.getContext('2d');
  const tall=matchMedia('(max-aspect-ratio:4/5)').matches,N=tall?12:18,name=tall?'sun-tall':'sun',fx=tall?.5:.72;
  const START=tall?2:3,REST=tall?8:13;
  let pos=START,to=START,raf=0,t0=0,busy=true,W,H;
  const load=i=>new Promise((ok,no)=>{const m=new Image();m.onload=()=>ok(m);m.onerror=no;m.src=`assets/${name}-${String(i).padStart(2,'0')}.webp`});
  addEventListener('load',()=>Promise.all(Array.from({length:N},(_,i)=>load(i))).then(f=>{
    const put=(m,a)=>{const s=Math.max(W/m.width,H/m.height);cx.globalAlpha=a;cx.drawImage(m,(W-m.width*s)*fx,H-m.height*s,m.width*s,m.height*s)};
    const draw=()=>{const p=Math.max(0,Math.min(N-1,pos)),i=Math.floor(p),k=p-i;put(f[i],1);if(k>.004)put(f[i+1],k)};
    const size=()=>{const d=Math.min(devicePixelRatio||1,1.5);W=cv.width=hero.clientWidth*d;H=cv.height=hero.clientHeight*d;draw()};
    const step=t=>{
      raf=0;
      if(busy){t0||=t;const k=Math.min(1,(t-t0)/5200),e=k<.5?2*k*k:1-(2-2*k)**2/2;pos=START+(REST-START)*e;to=pos;if(k===1)busy=false}
      else pos+=(to-pos)*.045;
      draw();if(busy||Math.abs(to-pos)>.01)raf=requestAnimationFrame(step);
    };
    const go=v=>{to=v;if(!busy&&!raf)raf=requestAnimationFrame(step)};
    size();cv.classList.add('on');new ResizeObserver(size).observe(hero);raf=requestAnimationFrame(step);
    hero.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')go(2+(N-3)*e.clientX/innerWidth)});
    if(matchMedia('(hover:none)').matches)addEventListener('scroll',()=>go(REST-scrollY/innerHeight*REST),{passive:true});
  }).catch(()=>{}));
}
// Room: swap which painting hangs on the wall
const hung=document.querySelector('.hung');
for(const b of document.querySelectorAll('.pick button'))b.onclick=()=>{
  document.querySelector('.pick [aria-pressed=true]').ariaPressed='false';b.ariaPressed='true';
  hung.style.setProperty('--w',b.dataset.w);hung.width=b.dataset.pw;hung.height=b.dataset.ph;hung.src=b.dataset.src;hung.alt=b.dataset.alt;
  document.querySelector('.now').textContent=b.dataset.now;
};
// Painting page: click to see the texture up close
for(const b of document.querySelectorAll('.zoom')){
  const i=b.querySelector('img'),at=e=>{const r=b.getBoundingClientRect();if(e.clientX||e.clientY)i.style.transformOrigin=`${(e.clientX-r.left)/r.width*100}% ${(e.clientY-r.top)/r.height*100}%`};
  b.onclick=e=>{if(!b.classList.contains('in'))at(e);b.classList.toggle('in')};
  b.onpointermove=e=>{if(e.pointerType==='mouse'&&b.classList.contains('in'))at(e)};
}
}
