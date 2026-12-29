/* Runs in the page: lists buttons and text that are covered, cut off or spilling. Looks inside shadow roots.
   A real pop-up (dialog / aria-modal) over the page is not reported. */
(async () => {
 const roots=[document];(function f(r){r.querySelectorAll('*').forEach(e=>{if(e.shadowRoot){roots.push(e.shadowRoot);f(e.shadowRoot)}})})(document);
 const styles=roots.map(r=>{const s=document.createElement('style');s.textContent='*{pointer-events:auto!important}';(r.head||r).appendChild(s);return s});
 const up=e=>e.parentElement||(e.getRootNode().host??null);
 const has=(a,b)=>{for(;b;b=up(b))if(a===b)return true;return false};
 const hit=(x,y)=>{let e=document.elementFromPoint(x,y);while(e&&e.shadowRoot){const i=e.shadowRoot.elementFromPoint(x,y);if(!i||i===e)break;e=i}return e};
 const name=e=>(e.id?'#'+e.id:e.tagName.toLowerCase()+(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\s+/).slice(0,2).join('.'):''));
 const label=e=>name(e)+' "'+(e.textContent.trim()||e.getAttribute('aria-label')||'').replace(/\s+/g,' ').slice(0,24)+'"';
 const own=e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
 const paints=e=>{const s=getComputedStyle(e);const m=s.backgroundColor.match(/[\d.]+/g)||[];const a=m.length>3?+m[3]:m.length?1:0;return a>.3||s.backgroundImage!=='none'||s.borderImageSource!=='none'||/^(IMG|INPUT|BUTTON|SVG)$/i.test(e.tagName)||own(e)};
 const out=[],seen=new Set();
 for(const r of roots)for(const e of r.querySelectorAll('*')){
  if(!(/^(BUTTON|INPUT|SELECT|TEXTAREA|A|IMG)$/.test(e.tagName)||own(e))||/^(STYLE|SCRIPT|OPTION|TITLE)$/.test(e.tagName))continue;
  if(!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
  const b=e.getBoundingClientRect();if(b.width<8||b.height<8)continue;
  if(b.right<=0||b.bottom<=0||b.left>=innerWidth||b.top>=innerHeight)continue;
  // clipped by the screen or by a box with hidden/scrolling overflow
  let v={l:Math.max(b.left,0),t:Math.max(b.top,0),r:Math.min(b.right,innerWidth),b:Math.min(b.bottom,innerHeight)},by='screen',scroll=false;
  for(let p=up(e);p&&p!==document.body&&p!==document.documentElement;p=up(p)){const s=getComputedStyle(p);if(!/(hidden|clip|auto|scroll)/.test(s.overflowX+s.overflowY))continue;
   const q=p.getBoundingClientRect(),n={l:Math.max(v.l,q.left),t:Math.max(v.t,q.top),r:Math.min(v.r,q.right),b:Math.min(v.b,q.bottom)};
   if(n.l>v.l+1||n.t>v.t+1||n.r<v.r-1||n.b<v.b-1){by=name(p);scroll=/(auto|scroll)/.test(s.overflowY)&&p.scrollHeight>p.clientHeight+2}v=n}
  const w=Math.max(0,v.r-v.l),h=Math.max(0,v.b-v.t),frac=w*h/(b.width*b.height);
  if(frac<.02)continue;
  const add=(kind,detail,f)=>{const k=kind+label(e);if(!seen.has(k)){seen.add(k);out.push(`${kind} ${Math.round(f*100)}% ${label(e)} <- ${detail}`)}};
  // content below the fold of a box you can scroll is reachable, so it is not a fault
  let rolls=false;for(let p=up(e);p;p=up(p))if(/(auto|scroll)/.test(getComputedStyle(p).overflowY)&&p.scrollHeight>p.clientHeight+2)rolls=true;
  if(frac<.93&&!(rolls&&b.left>=-1&&b.right<=innerWidth+1))add('CLIPPED',by,1-frac);
  const st=getComputedStyle(e),clamp=st.webkitLineClamp;
  if(e.tagName!=='IMG'&&own(e)&&st.display!=='inline'&&st.textOverflow!=='ellipsis'&&(!clamp||clamp==='none')){
   const wide=e.scrollWidth>e.clientWidth+4,tall=e.scrollHeight>e.clientHeight+4&&/(hidden|clip)/.test(st.overflowY);
   if(wide||tall)add('TEXTSPILL','own box',Math.max(wide?1-e.clientWidth/e.scrollWidth:0,tall?1-e.clientHeight/e.scrollHeight:0))}
  let n=0,c=0,who=null;for(const fx of [.12,.31,.5,.69,.88])for(const fy of [.25,.375,.5,.625,.75]){const x=v.l+w*fx,y=v.t+h*fy,t=hit(x,y);if(!t)continue;n++;
   if(has(e,t)||has(t,e))continue;let d=t;while(d&&!d.matches('dialog,[role=dialog],[role=alertdialog],[aria-modal=true]'))d=up(d);if(d&&!has(d,e))continue;const tb=t.getBoundingClientRect();if(tb.width*tb.height>innerWidth*innerHeight*.5||!paints(t))continue;c++;who=t}
  if(c&&c/n>.1)add('COVERED',label(who),c/n);
 }
 // proportions: what a cut-off check cannot see
 const flag=(k,e,d)=>{const key=k+label(e);if(!seen.has(key)){seen.add(key);out.push(`${k} ${label(e)} <- ${d}`)}};
 const ratios=new Map(),ratio=u=>{if(!ratios.has(u))ratios.set(u,new Promise(res=>{const i=new Image();i.onload=()=>res(i.naturalWidth/i.naturalHeight);i.onerror=()=>res(0);i.src=u}));return ratios.get(u)};
 for(const r of roots)for(const e of r.querySelectorAll('*')){
  if(!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
  const b=e.getBoundingClientRect();if(b.width<8||b.height<8||b.right<=0||b.left>=innerWidth||b.top>=innerHeight||b.bottom<=0)continue;
  const st=getComputedStyle(e),press=e.matches('button,a,[role=button],[role=tab]');
  if(press&&b.top<innerHeight&&b.bottom>innerHeight+2){let inner=false;for(let p=up(e);p&&p!==document.body&&p!==document.documentElement;p=up(p))if(/(auto|scroll)/.test(getComputedStyle(p).overflowY)&&p.scrollHeight>p.clientHeight+2&&p.clientHeight<innerHeight*.9)inner=true; // a whole-page scroller still counts: a menu button cut at the fold is a fault
   if(!inner)flag('BELOWFOLD',e,Math.round(b.bottom-innerHeight)+'px under the bottom of the window')}
  if(e.tagName==='IMG'&&e.naturalWidth&&e.naturalHeight&&st.objectFit==='fill'){const k=(b.width/b.height)/(e.naturalWidth/e.naturalHeight);if(k>1.12||k<.89)flag('SQUASHED',e,'image drawn at '+k.toFixed(2)+'x its shape')}
  const bg=st.backgroundImage.match(/^url\("(.+?)"\)$/);
  if(bg&&st.backgroundSize==='100% 100%'){const n=await ratio(bg[1]);if(n){const k=(b.width/b.height)/n;if(k>1.6||k<.62)flag('STRETCHED',e,'art drawn at '+k.toFixed(2)+'x its shape')}}
  if(own(e)){
   const size=parseFloat(st.fontSize);if(size<12)flag('TINYTEXT',e,size+'px');
   const host=e.closest('button,[role=button],[role=tab]');
   if(host){const h=host.getBoundingClientRect(),g=document.createRange();let gap=1e9;
    for(const n of e.childNodes)if(n.nodeType===3&&n.textContent.trim()){g.selectNodeContents(n);for(const t of g.getClientRects())gap=Math.min(gap,t.left-h.left,h.right-t.right)}
    if(gap<6)flag('CRAMPED',host,'text '+Math.round(gap)+'px from the side edge')}}
  if(/^(IMG|svg)$/.test(e.tagName)&&e.closest('button,[role=button],[role=tab]')&&Math.max(b.width,b.height)<16)flag('TINYICON',e,Math.round(b.width)+'x'+Math.round(b.height)+'px')
 }
 styles.forEach(s=>s.remove());return out;
})()
