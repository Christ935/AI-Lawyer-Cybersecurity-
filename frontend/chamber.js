'use strict';
/* LexLeb "The Chamber": entrance, dust in the moonbeam, gavel sound/strike. No libraries, no media files. */
(function(){
const byId=id=>document.getElementById(id);
const reduced=()=>!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);
const ENTRANCE_KEY='lexleb-entrance-seen-v1';

/* ── Gavel sound, synthesised with Web Audio (wood knock + low thump + short room echo) ── */
let audioCtx=null;
function ctx(){
  if(!audioCtx){const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return null;try{audioCtx=new AC()}catch(e){return null}}
  if(audioCtx.state==='suspended')audioCtx.resume().catch(()=>{});
  return audioCtx;
}
function gavelSound(volume=.8){
  const ac=ctx();if(!ac||ac.state==='closed')return;
  const t=ac.currentTime+.01,out=ac.createGain();out.gain.value=volume;out.connect(ac.destination);
  const thump=ac.createOscillator(),tg=ac.createGain();thump.type='sine';
  thump.frequency.setValueAtTime(150,t);thump.frequency.exponentialRampToValueAtTime(52,t+.2);
  tg.gain.setValueAtTime(.0001,t);tg.gain.exponentialRampToValueAtTime(1,t+.004);tg.gain.exponentialRampToValueAtTime(.0001,t+.38);
  thump.connect(tg).connect(out);thump.start(t);thump.stop(t+.42);
  const len=Math.floor(ac.sampleRate*.12),buf=ac.createBuffer(1,len,ac.sampleRate),d=buf.getChannelData(0);
  for(let i=0;i<len;i++)d[i]=(Math.random()*2-1)*Math.pow(1-i/len,4);
  const noise=ac.createBufferSource(),bp=ac.createBiquadFilter(),ng=ac.createGain();
  noise.buffer=buf;bp.type='bandpass';bp.frequency.value=1100;bp.Q.value=1.3;ng.gain.value=.9;
  noise.connect(bp).connect(ng).connect(out);noise.start(t);
  const body=ac.createOscillator(),bg=ac.createGain();body.type='triangle';body.frequency.setValueAtTime(410,t);
  bg.gain.setValueAtTime(.0001,t);bg.gain.exponentialRampToValueAtTime(.3,t+.003);bg.gain.exponentialRampToValueAtTime(.0001,t+.13);
  body.connect(bg).connect(out);body.start(t);body.stop(t+.16);
  const echo=ac.createDelay(),fb=ac.createGain(),lp=ac.createBiquadFilter();
  echo.delayTime.value=.13;fb.gain.value=.22;lp.type='lowpass';lp.frequency.value=1600;
  out.connect(echo);echo.connect(lp).connect(fb).connect(echo);fb.connect(ac.destination);
  setTimeout(()=>{try{out.disconnect();fb.disconnect()}catch(e){}},1600);
}

/* ── Entrance: doors open → gavel → ALL RISE → chamber. Plays once; "Replay entrance" brings it back. ── */
let timers=[];
const later=(fn,ms)=>timers.push(setTimeout(fn,ms));
const clearTimers=()=>{timers.forEach(clearTimeout);timers=[]};
function seen(){try{return !!localStorage.getItem(ENTRANCE_KEY)}catch(e){return false}}
function markSeen(){try{localStorage.setItem(ENTRANCE_KEY,'1')}catch(e){}}
const pending=()=>document.documentElement.classList.contains('entrance-pending');
function showEntrance(){
  const el=byId('entrance');if(!el)return;
  clearTimers();el.className='entrance';
  document.documentElement.classList.add('entrance-pending');
  setTimeout(()=>byId('enter-chamber')?.focus(),60);
}
function enter(){
  const el=byId('entrance');if(!el||el.classList.contains('opening'))return;
  markSeen();ctx(); // created inside the click, so the browser allows sound
  el.classList.add('opening');
  later(()=>el.classList.add('striking'),1000);
  later(()=>gavelSound(),1000+385); // the strike lands ~55% into the 0.7s swing
  later(()=>el.classList.add('rising'),1500);
  later(()=>el.classList.add('revealing'),2650);
  later(finish,3300);
}
function finish(){
  clearTimers();
  document.documentElement.classList.remove('entrance-pending');
  const el=byId('entrance');if(el)el.className='entrance';
  markSeen();
  byId('message-input')?.focus({preventScroll:true});
}
function skip(){
  if(!pending())return;
  markSeen();clearTimers();
  byId('entrance').classList.add('revealing');
  later(finish,620);
}

/* ── Dust motes drifting through the moonbeam (one small canvas, ~30fps, paused when hidden) ── */
function dust(){
  const c=byId('dust');if(!c||reduced()||!c.getContext)return;
  const g=c.getContext('2d');let w=0,h=0,raf=0,last=0;const parts=[];
  const count=innerWidth<820?22:42;
  function size(){
    const dpr=Math.min(window.devicePixelRatio||1,1.5);
    w=c.offsetWidth;h=c.offsetHeight;c.width=Math.round(w*dpr);c.height=Math.round(h*dpr);g.setTransform(dpr,0,0,dpr,0,0);
  }
  function spawn(p,anywhere){
    p.x=w*(.5+(Math.random()-.5)*Math.random()*.9);p.y=anywhere?Math.random()*h*.75:-10;
    p.r=.5+Math.random()*1.4;p.vx=(Math.random()-.5)*.012;p.vy=.004+Math.random()*.014;
    p.a=.18+Math.random()*.5;p.s=.4+Math.random()*1.2;p.ph=Math.random()*6.28;return p;
  }
  size();for(let i=0;i<count;i++)parts.push(spawn({},true));
  function frame(t){
    raf=requestAnimationFrame(frame);
    const dt=t-last;if(dt<32)return;last=t;const step=Math.min(dt,64);
    g.clearRect(0,0,w,h);
    for(const p of parts){
      p.x+=p.vx*step+Math.sin(t/2600+p.ph)*.05;p.y+=p.vy*step;
      if(p.y>h*.8||p.x<-5||p.x>w+5)spawn(p,false);
      const centre=1-Math.min(1,Math.abs(p.x/w-.5)*1.7),fade=1-Math.max(0,(p.y/h-.45)/.35);
      const alpha=p.a*centre*fade*(.55+.45*Math.sin(t/1000*p.s+p.ph));
      if(alpha<.02)continue;
      g.fillStyle=`rgba(236,230,210,${alpha.toFixed(3)})`;g.beginPath();g.arc(p.x,p.y,p.r,0,6.283);g.fill();
    }
  }
  const start=()=>{if(!raf)raf=requestAnimationFrame(frame)},stop=()=>{cancelAnimationFrame(raf);raf=0};
  document.addEventListener('visibilitychange',()=>document.hidden?stop():start());
  let rt=null;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(size,200)});
  start();
}

/* ── Send button gavel strike ── */
function strike(){
  const b=byId('send');if(!b||reduced())return;
  b.classList.remove('strike');void b.offsetWidth;b.classList.add('strike');
}

function init(){
  byId('enter-chamber')?.addEventListener('click',enter);
  byId('skip-entrance')?.addEventListener('click',skip);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&pending())skip()});
  byId('send')?.addEventListener('animationend',e=>{if(e.target.classList?.contains('gavel-g'))byId('send').classList.remove('strike')});
  byId('replay-entrance')?.addEventListener('click',()=>{
    if(reduced()){if(typeof window.notice==='function')window.notice('The entrance is off because reduced motion is turned on for this device.');return}
    showEntrance();
  });
  byId('bench-toggle')?.addEventListener('click',()=>{
    const pane=document.querySelector('.counsel-pane'),open=pane.classList.toggle('show-settings');
    byId('bench-toggle').setAttribute('aria-expanded',String(open));
  });
  if(pending()){if(seen()||reduced())finish();else setTimeout(()=>byId('enter-chamber')?.focus(),60)}
  dust();
}
window.Chamber={strike,gavelSound,reduced};
init();
})();
