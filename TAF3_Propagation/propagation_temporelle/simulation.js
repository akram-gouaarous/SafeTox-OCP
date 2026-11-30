'use strict';
const cols = 24, rows = 16, horizon = 80;
const id = name => document.getElementById(name);
const cell = (x,y) => y*cols+x;
const xOf = p => p%cols, yOf = p => Math.floor(p/cols);
const walls = new Set();
for (const x of [4,10,16]) for (const y of [2,10]) {
  for(let j=y;j<y+4;j++) for(let i=x;i<x+3;i++) walls.add(cell(i,j));
}
const config = {source:cell(12,7), start:cell(1,7), exit:cell(22,7),
  alpha:0.08, tau:5, duration:18, enableStop:false, departure:0};
function intensity(t, c) {
  if (t <= 0) return 0;
  if (!c.enableStop) return -100 * Math.expm1(-t / c.tau);
  const rise = -Math.expm1(-Math.min(t, c.duration) / c.tau);
  const decay = Math.exp(-Math.max(0, t - c.duration) / c.tau);
  return 100 * rise * decay;
}
function risk(p, t, c) {
  const distance = Math.hypot(xOf(p)-xOf(c.source), yOf(p)-yOf(c.source));
  return intensity(t, c) * Math.exp(-c.alpha * distance);
}
function neighbors(p) {
  const moves=[p], x=xOf(p), y=yOf(p);
  if(x>0)moves.push(p-1);
  if(x+1<cols)moves.push(p+1);
  if(y>0)moves.push(p-cols);
  if(y+1<rows)moves.push(p+cols);
  return moves.filter(q=>!walls.has(q));
}
const adjacent=Array.from({length:rows*cols},(_,p)=>neighbors(p));
// Chaque couche représente un instant. Deux passages dans la même case
// à des instants distincts restent deux états distincts.
function plan(c,frozen=false) {
  let current=new Map([[c.start,0]]), best=Infinity, finish=0;
  const parents=[];
  for(let step=1;step<=horizon && current.size && step<best;step++){
    const next=new Map(), prev=new Map();
    const t=c.departure+(frozen?0:step);
    for(const [p,cost] of current){
      const initialRisk = risk(p, frozen ? t : t-1, c);
      for(const q of adjacent[p]){
        const r=risk(q,t,c);
        const total=cost+1+(initialRisk+r)/40;
        if(r>=65 || total>=(next.get(q)??Infinity))continue;
        next.set(q,total);prev.set(q,p);
      }
    }
    parents[step]=prev;
    if((next.get(c.exit)??Infinity)<best){best=next.get(c.exit);finish=step;}
    current=next;
  }
  if(!finish)return [];
  let p=c.exit;
  const path=[p];
  for(let step=finish;step>0;step--){p=parents[step].get(p);path.push(p);}
  return path.reverse();
}
let temporal=[], reference=[], timer;
function stop(){clearInterval(timer);timer=null;id('play').textContent='Lire le trajet';}
function draw(){
  const t=Number(id('clock').value);
  id('clockValue').value=t;
  id('intensity').textContent='　Intensité simulée : '+Math.round(intensity(t,config))+'/100';
  const shapes=[];
  for(let p=0;p<rows*cols;p++){
    const r=risk(p,t,config);
    const color=walls.has(p)?'#485d66':r<1?'#edf4ef':r<25?'#ecdda0':r<50?'#f3b471':r<65?'#ea805d':'#d15459';
    shapes.push('<rect data-p="'+p+'" x="'+xOf(p)+'" y="'+yOf(p)+'" width="1" height="1" fill="'+color+'" stroke="white" stroke-width=".04"/>');
  }
  function line(path,color,dash){
    const points=path.map(p=>[xOf(p)+.5,yOf(p)+.5].join(',')).join(' ');
    shapes.push('<polyline points="'+points+'" fill="none" stroke="'+color+'" stroke-width=".16" stroke-dasharray="'+dash+'"/>');
  }
  line(temporal,'#1261a0','none');line(reference,'#243744','.16 .2');
  for(const [p,label] of [[config.exit,'S'],[config.source,'F']]){
    shapes.push('<text x="'+(xOf(p)+.5)+'" y="'+(yOf(p)+.77)+'" text-anchor="middle" font-size=".8" font-weight="bold">'+label+'</text>');
  }
  const i=Math.min(Math.max(0,t-config.departure),temporal.length-1);
  const person=temporal[i]??config.start;
  shapes.push('<circle cx="'+(xOf(person)+.5)+'" cy="'+(yOf(person)+.5)+'" r=".28" fill="#135961" stroke="white" stroke-width=".08"/>');
  id('map').innerHTML=shapes.join('');
}
function compute(){
  stop();
  for(const key of ['alpha','tau','duration','departure']){
    config[key]=Number(id(key).value);id(key+'Value').value=config[key];
  }
  config.enableStop = id('enableStop').checked;
  id('duration').disabled = !config.enableStop;
  temporal=plan(config);reference=plan(config,true);
  id('clock').max=Math.max(config.departure+1,(config.enableStop ? config.duration : 0)+5*config.tau,config.departure+temporal.length-1,config.departure+reference.length-1);
  id('clock').value=config.departure;
  id('results').replaceChildren();
  for(const [name,path] of [['Temporel',temporal],['Figé au départ',reference]]){
    const waits=path.filter((p,i)=>i>0&&p===path[i-1]).length;
    const blocked=path.slice(1).some((p,i)=>risk(p,config.departure+i+1,config)>=65);
    const row=document.createElement('p');
    row.textContent=name+' · '+(path.length?(path.length-1)+' pas, dont '+waits+' en attente.'+(blocked?' Traverse une case bloquée à l’heure de passage.':''):'Aucun trajet sur cet horizon.');
    id('results').append(row);
  }
  draw();
}
if(typeof document!=='undefined'){
  for (const key of ['alpha','tau','duration','departure']) id(key).oninput = compute;
  id('clock').oninput=()=>{stop();draw();};
  id('map').onclick=e=>{
    const svg=id('map'), pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    if(pt.x<0||pt.y<0||pt.x>=cols||pt.y>=rows)return;
    const p=cell(Math.floor(pt.x),Math.floor(pt.y)), key=id('mode').value;
    if(walls.has(p)||(key==='start'&&p===config.exit)||(key==='exit'&&p===config.start))return;
    config[key]=p;compute();
  };
  id('enableStop').onchange = compute;
  function startTimer(){
    clearInterval(timer);
    timer=setInterval(()=>{
      id('clock').stepUp();
      draw();
      if(+id('clock').value>=+id('clock').max)stop();
    },1000/Number(id('speed').value));
  }
  id('speed').onchange=()=>{if(timer)startTimer();};
  id('play').onclick=()=>{
    if(timer){stop();return;}
    if(+id('clock').value>=+id('clock').max)id('clock').value=config.departure;
    id('play').textContent='Pause';
    startTimer();
  };
  compute();
}
