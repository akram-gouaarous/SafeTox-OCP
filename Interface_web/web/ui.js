'use strict';
const el = id => document.getElementById(id);
const image = new Image();
image.src = '/plan.png';
image.onload = () => { fitCanvas(); draw(); };
let site, state, result, mode, revision = 0, timer, zoom;
let viewingBlocks=false;
const defaults = {people:[[60,70]], leaks:[{source:[40,63],intensity:100}], alpha:.08, weight:5, threshold:75,
  temporal:true, walkSpeeds:[1], tau:15, stopEnabled:false, stopAt:45, departure:0, block:true, diagonal:true, unknown:true, heat:true, classes:false, compare:true};
async function api(path, body) {
  const options = body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  const response = await fetch('/api/'+path, options);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
function control(parent,key,title,range) {
  const label = document.createElement('label');
  label.className = 'setting';
  const input = document.createElement('input');
  input.id = key;
  input.type = range ? 'range' : 'checkbox';
  if (range) {
    [input.min,input.max,input.step] = range;
    const output = document.createElement('output');
    output.id = key+'Value';
    label.append(title,output,input);
  } else label.append(input,' '+title);
  input.oninput = () => {
    state[key] = range ? Number(input.value) : input.checked;
    if (range) el(key+'Value').value = input.value;
    if (['heat','classes'].includes(key)) draw(); else schedule();
  };
  el(parent+'Controls').append(label);
}
let selectedLeak=0;
function renderLeaks(){
  const name='F'+(selectedLeak+1);
  el('activeLeak').textContent=name;
  el('leakLabel').textContent='Intensité de '+name;
  el('intensity').value=el('intensityValue').value=state.leaks[selectedLeak].intensity;
  el('removeLeak').hidden=state.leaks.length===1;
  el('removeLeak').textContent='Retirer '+name;
  el('leakList').replaceChildren();
  state.leaks.forEach((leak,i)=>{
    const button=document.createElement('button');
    button.textContent='F'+(i+1);
    button.title='Intensité '+leak.intensity+' · Case ['+leak.source.join(', ')+']';
    button.setAttribute('aria-pressed',String(i===selectedLeak));
    button.onclick=()=>{
      selectedLeak=i;
      renderLeaks();selectMode('source');draw();
    };
    el('leakList').append(button);
  });
}
el('intensity').oninput=()=>{
  state.leaks[selectedLeak].intensity=Number(el('intensity').value);
  renderLeaks();schedule();
};
el('removeLeak').onclick=()=>{
  if(state.leaks.length===1)return;
  state.leaks.splice(selectedLeak,1);
  selectedLeak=Math.min(selectedLeak,state.leaks.length-1);
  renderLeaks();selectMode('source');schedule();
};
control('advanced','alpha','Atténuation α',[0,.5,.01]);
control('route','weight','Poids du risque λ',[0,20,.5]);
control('route','threshold','Seuil de blocage',[0,100,1]);
for (const [key,title] of [['block','Bloquer R ≥ seuil'],['diagonal','Autoriser les diagonales'],['unknown','Zones indéterminées ×3']]) control('route',key,title);
for (const [key,title] of [['heat','Carte de risque'],['classes','Classes du plan'],['compare','Comparer les trajets']]) control('display',key,title);
el('walkSpeed').oninput=()=>{
  state.walkSpeeds[selected]=Number(el('walkSpeed').value);
  schedule();
};
control('time','tau','Constante de temps τ (s)',[1,120,1]);
control('time','departure','Départ commun (s)',[0,120,1]);
control('time','stopEnabled','Programmer un arrêt');
control('time','stopAt','Arrêt commun (s)',[1,120,1]);
let frame, lastTime, simulated=0;
function pausePlayback(){
  cancelAnimationFrame(frame); frame=null; el('play').textContent='▶  Lire';
}
function showTime(){
  el('clock').value=simulated;
  el('now').value=Math.floor(simulated)+' s';
  draw();
}
function advance(stamp){
  simulated=Math.min(Number(el('clock').max),simulated+(stamp-lastTime)*Number(el('speed').value)/1000);
  lastTime=stamp;
  showTime();
  if(simulated>=Number(el('clock').max))pausePlayback();
  else frame=requestAnimationFrame(advance);
}
el('play').onclick=()=>{
  if(frame){pausePlayback();return;}
  if(!result)return;
  if(simulated>=Number(el('clock').max))simulated=state.departure;
  lastTime=performance.now();el('play').textContent='Ⅱ  Pause';frame=requestAnimationFrame(advance);
};
el('clock').oninput=()=>{pausePlayback();simulated=Number(el('clock').value);showTime();};
el('temporal').onchange=()=>{state.temporal=el('temporal').checked;schedule();};
let selected=0;
const colors=['#2059c3','#ae4076','#007564','#964600','#6338af','#036782'];
const colorFor=i=>colors[i] || `hsl(${i*137.5%360} 70% 34%)`;
function selectMode(value) {
  el('activePin').textContent='P'+(selected+1);
  el('activePin').style.background=colorFor(selected);
  mode = value;
  document.querySelectorAll('[data-mode]').forEach(b => {
    b.classList.toggle('active', b.dataset.mode === value);
    b.setAttribute('aria-pressed', String(b.dataset.mode === value));
  });
  el('hint').textContent = {person:`Cliquez sur le plan pour déplacer le départ de P${selected+1}.`, add:'Cliquez sur le plan pour ajouter une personne à chaque clic.', source:`Cliquez sur le plan pour déplacer F${selectedLeak+1}.`,addLeak:'Chaque clic sur le plan ajoute une fuite. Réglez son intensité dans Fuites.',exits:'Cliquez sur une cellule pour ajouter ou retirer une sortie.'}[value];
}
function resize(value) {
  zoom = Math.max(1,Math.min(4,value));
  fitCanvas();
  if (zoom === 1) el('viewport').scrollTo(0, 0);
}
function fitCanvas() {
  if (!site || !zoom) return;
  const viewport = el('viewport');
  const ratio = image.naturalWidth ? image.naturalWidth / image.naturalHeight
                                   : site.grid[0].length / site.grid.length;
  const width = Math.min(viewport.clientWidth, viewport.clientHeight * ratio);
  el('map').style.width = Math.floor(width * zoom) + 'px';
}
new ResizeObserver(fitCanvas).observe(el('viewport'));
function defaultExits(){
  const exits=structuredClone(site.exits.slice(0,1));
  // Choisir la voie la plus proche du coin, même si la bordure est indéterminée.
  let nearest, distance=Infinity;
  site.grid.forEach((row,r)=>row.forEach((cell,c)=>{
    if(cell!==1 && cell!==4)return;
    const d=(site.grid.length-1-r)**2+(row.length-1-c)**2;
    if(d<distance && !exits.some(p=>same(p,[r,c]))){
      nearest=[r,c];distance=d;
    }
  }));
  if(nearest)exits.push(nearest);
  return exits;
}
function reset() {
  selected=0;
  state = {...structuredClone(defaults), exits:defaultExits()};
  for (const key of Object.keys(defaults)) {
    const input = el(key);
    if (!input) continue;
    if (input.type==='range') { input.value=state[key]; el(key+'Value').value=input.value; }
    else input.checked=state[key];
  }
  selectedLeak=0;renderLeaks();
  selectMode('person'); resize(1); schedule();
}
async function openSite() {
  site = await api('site');
  el('startupStatus').hidden=true; el('dashboard').hidden=false;
  el('scale').textContent = site.grid[0].length*site.cell+' m × '+site.grid.length*site.cell+' m · '+site.cell+' m/cellule';
  reset();
}
openSite().catch(() => {
  el('startupStatus').hidden = false;
  el('startupStatus').textContent = 'Impossible de charger le plan. Rechargez la page pour réessayer.';
});
function schedule() {
  pausePlayback();
  simulated=state.departure;
  el('stepTime').hidden=el('timeSettings').hidden=el('playback').hidden=!state.temporal;
  el('stopAt').disabled=!state.stopEnabled;
  el('diagonal').disabled=state.temporal;
  el('play').disabled=true;
  const version = ++revision;
  clearTimeout(timer); result=null; renderPeople(); draw();
  el('results').textContent='Calcul en cours…'; el('json').disabled=el('png').disabled=true;
  timer=setTimeout(async()=>{
    try {
      const data=await api('simulation',state.temporal ? {...state,diagonal:false} : state);
      if(version!==revision)return;
      if(state.temporal){
        for(const [i,route] of data.routes.entries()){
          const settings={...state,person:state.people[i],walkSpeed:state.walkSpeeds[i]};
          data.routes[i]=temporalRoute(site,settings,data.risk,route.baseline);
        }
        const longest=Math.max(...data.routes.map(r=>r.proposed.duree||0));
        el('clock').max=Math.ceil(Math.max(state.departure+1,state.departure+longest,
                                  (state.stopEnabled?state.stopAt:0)+5*state.tau));
        el('play').disabled=false;
      }
      result=data; showTime(); renderResults(); el('json').disabled=el('png').disabled=false;
    } catch {if(version===revision)el('results').textContent='Calcul indisponible. Réessayez ou rechargez la page.';}
  },75);
}
const fmt = value => Math.round(value).toLocaleString('fr-FR');
const durationFor=(route,i)=>state.temporal ? route.duree : route.longueur_m/state.walkSpeeds[i];
function renderGroupMetrics(){
  let count=0,totalTime=0,totalExposure=0,maxTime=0,maxExposure=0;
  result?.routes.forEach(({proposed},i)=>{
    if(!proposed.chemin.length)return;
    const time=durationFor(proposed,i);
    count++;
    totalTime+=time; totalExposure+=proposed.exposition;
    maxTime=Math.max(maxTime,time);
    maxExposure=Math.max(maxExposure,proposed.exposition);
  });
  const unit=state.temporal?' R·s':' R·m';
  const show=(id,value,suffix)=>{
    el(id).textContent=count ? value.toLocaleString('fr-FR',{maximumFractionDigits:1})+suffix : '—';
  };
  show('maxTime',maxTime,' s');
  show('avgTime',totalTime/count,' s');
  show('maxExposure',maxExposure,unit);
  show('avgExposure',totalExposure/count,unit);
}
function renderPeople(){
  const speed=state.walkSpeeds[selected];
  renderGroupMetrics();
  el('paceLabel').textContent='Vitesse P'+(selected+1);
  el('walkSpeed').value=speed;
  el('paceValue').value=speed.toFixed(1)+' m/s';
  el('stepTime').textContent='P'+(selected+1)+' · '+(site.cell/speed).toLocaleString('fr-FR',{maximumFractionDigits:2})+' s par case de '+site.cell+' m';
  const count=state.people.length;
  const found=result?.routes.filter(r=>r.proposed.chemin.length).length;
  el('summary').textContent=result ? `Trajets trouvés · ${found}/${count}` : `Personnes · ${count}`;
  el('people').replaceChildren();
  state.people.forEach((point,i)=>{
    const button=document.createElement('button');
    const route=result?.routes[i].proposed;
    const metric=!route ? '' : !route.chemin.length ? 'Sans trajet' :
      state.temporal ? fmt(route.duree)+' s' : fmt(route.longueur_m)+' m';
    button.textContent='P'+(i+1)+(state.temporal?' · '+state.walkSpeeds[i].toFixed(1)+' m/s':'')+(metric?' · '+metric:'');
    button.style.setProperty('--tone',colorFor(i));
    button.setAttribute('aria-pressed',String(i===selected));
    button.onclick=()=>{
      selected=i;
      selectMode('person');
      if(result)renderResults();else renderPeople();
      draw();
    };
    el('people').append(button);
  });
  el('removePerson').hidden=count===1;
  el('removePerson').textContent='Retirer P'+(selected+1);
}
el('removePerson').onclick=()=>{
  if(state.people.length===1)return;
  state.people.splice(selected,1);
  state.walkSpeeds.splice(selected,1);
  selected=Math.min(selected,state.people.length-1);
  selectMode('person');schedule();
};
function renderResults() {
  renderPeople();
  const current=result.routes[selected];
  el('results').replaceChildren();
  for(const [title,route] of [['Trajet proposé',current.proposed],['Trajet hors critère de risque',current.baseline]]) {
    if(!route)continue;
    const box=document.createElement('section');box.className='card';
    const heading=document.createElement('h4');heading.textContent='P'+(selected+1)+' · '+title;box.append(heading);
    if(route.chemin.length){
      const list=document.createElement('dl');
      for(const [label,value] of [[state.temporal?'Durée simulée':'Durée estimée',fmt(durationFor(route,selected))+' s'],['Longueur',fmt(route.longueur_m)+' m'],['Risque maximal',fmt(route.risque_max)+'/100'],['Exposition cumulée',fmt(route.exposition)+(state.temporal?' R·s':' R·m')],['Sortie atteinte','S'+(state.exits.findIndex(p=>same(p,route.sortie))+1)]]) {
        const term=document.createElement('dt'), detail=document.createElement('dd');
        term.textContent=label;detail.textContent=value;list.append(term,detail);
      }
      box.append(list);
    }else box.append(route.message || 'Aucun trajet accessible.');
    el('results').append(box);
  }
}
const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
function draw(){
  if(!site||!state)return;
  el('riskKey').hidden = !state.heat;
  el('classKey').hidden = !state.classes;
  el('referenceKey').hidden = !state.compare;
  const canvas=el('map'),rows=site.grid.length,cols=site.grid[0].length,k=14;
  canvas.width = image.naturalWidth || cols*k;
  canvas.height = image.naturalHeight || rows*k;
  const ctx=canvas.getContext('2d');
  if(image.naturalWidth)ctx.drawImage(image,0,0,canvas.width,canvas.height);
  ctx.scale(canvas.width / (cols*k), canvas.height / (rows*k));
  if(viewingBlocks){
    drawBlocks(ctx,k,line,pin);
    return;
  }
  const factor = state.temporal ? amplitude(simulated,state) : 1;
  for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){
    if(state.classes){ctx.fillStyle=['#b9994370','#607d8b70','#58385590','#73ad5070','#a643d290'][site.grid[r][c]];ctx.fillRect(c*k,r*k,k,k);}
    if(state.heat&&result){
      const v=result.risk[r][c]*factor;
      if(v<10)continue;
      ctx.fillStyle=v>=75?'#de464aac':v>=50?'#ec912d94':v>=25?'#efd25785':'#9ccc7744';
      ctx.fillRect(c*k,r*k,k,k);
    }
  }
  function line(route,color,dashes,width){
    if(!route?.chemin.length)return;
    ctx.beginPath();ctx.setLineDash(dashes);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.lineJoin='round';
    route.chemin.forEach(([r,c],i)=>ctx[i?'lineTo':'moveTo']((c+.5)*k,(r+.5)*k));ctx.stroke();ctx.setLineDash([]);
  }
  const order=state.people.map((_,i)=>i).filter(i=>i!==selected);
  order.push(selected);
  for(const i of order){
    const route=result?.routes[i].proposed;
    line(route,'white',[],i===selected?9:7);
    line(route,colorFor(i),[],i===selected?6:4);
  }
  line(result?.routes[selected].baseline,'#243643',[6,5],3);
  function pin([r,c],label,color){
    const radius=18, margin=radius+2;
    const x=Math.max(margin,Math.min(cols*k-margin,(c+.5)*k));
    const y=Math.max(margin,Math.min(rows*k-margin,(r+.5)*k));
    ctx.fillStyle=color;ctx.strokeStyle='white';ctx.lineWidth=3;
    ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);ctx.fill();ctx.stroke();ctx.fillStyle='white';
    ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 21px sans-serif';ctx.fillText(label,x,y,30);
  }
  state.exits.forEach(p=>pin(p,'S','#804bb4'));
  state.leaks.forEach((leak,i)=>{
    if(i!==selectedLeak)pin(leak.source,'F'+(i+1),'#ce4345');
  });
  pin(state.leaks[selectedLeak].source,'F'+(selectedLeak+1),'#a82030');
  const groups=new Map();
  for(const i of order){
    const step=Math.max(0,Math.floor((simulated-state.departure)*state.walkSpeeds[i]/site.cell+1e-9));
    const path=result?.routes[i].proposed.chemin;
    const pos=state.temporal && path?.length ? path[Math.min(step,path.length-1)] : state.people[i];
    const key=pos.join(',');
    if(!groups.has(key))groups.set(key,{pos,ids:[]});
    groups.get(key).ids.push(i);
  }
  for(const {pos,ids} of groups.values()){
    const i=ids.at(-1);
    pin(pos,ids.length>1 ? '×'+ids.length : 'P'+(i+1),colorFor(i));
  }
}
el('map').onclick=e=>{
  const box=e.currentTarget.getBoundingClientRect();
  if(viewingBlocks){
    pickBlock((e.clientX-box.left)/box.width*site.grid[0].length,
              (e.clientY-box.top)/box.height*site.grid.length);
    return;
  }
  const p=[Math.floor((e.clientY-box.top)/box.height*site.grid.length),Math.floor((e.clientX-box.left)/box.width*site.grid[0].length)];
  const placingLeak=mode==='source'||mode==='addLeak';
  if(!placingLeak&&site.grid[p[0]][p[1]]===2){el('hint').textContent='Obstacle : choisissez une cellule accessible.';return;}
  if(mode==='exits'){const i=state.exits.findIndex(x=>same(x,p));if(i<0)state.exits.push(p);else state.exits.splice(i,1);}
  else if(placingLeak){
    if(state.leaks.some((leak,i)=>(mode==='addLeak'||i!==selectedLeak)&&same(leak.source,p))){
      el('hint').textContent='Cette case contient déjà une fuite. Choisissez une autre case.';return;
    }
    if(mode==='addLeak'){
      selectedLeak=state.leaks.push({source:p,intensity:defaults.leaks[0].intensity})-1;
    }else state.leaks[selectedLeak].source=p;
    renderLeaks();
  }
  else {
    if(state.people.some((x,i)=>(mode==='add'||i!==selected)&&same(x,p))){
      el('hint').textContent='Départ déjà occupé. Choisissez une autre cellule.';return;
    }
    if(mode==='add'){
      selected=state.people.push(p)-1;
      state.walkSpeeds.push(defaults.walkSpeeds[0]);
    }
    else state.people[selected]=p;
  }
  selectMode(mode);schedule();
};
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>selectMode(b.dataset.mode));
el('plus').onclick=()=>resize(zoom+.5);el('minus').onclick=()=>resize(zoom-.5);el('fit').onclick=()=>resize(1);
el('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():el('mapPanel').requestFullscreen();
el('settings').onclick=()=>el('settingsDialog').showModal();
const infoDialog = el('details');
function isOutsideInfo(event) {
  const {left, right, top, bottom} = infoDialog.getBoundingClientRect();
  return event.target === infoDialog &&
    (event.clientX < left || event.clientX >= right || event.clientY < top || event.clientY >= bottom);
}
let infoPressedOutside = false;
infoDialog.onpointerdown = event => { infoPressedOutside = isOutsideInfo(event); };
infoDialog.onclick = event => {
  if (infoPressedOutside && isOutsideInfo(event)) infoDialog.close();
  infoPressedOutside = false;
};
el('info').onclick=()=>{
  infoPressedOutside = false;
  infoDialog.showModal();
  infoDialog.scrollTop = 0;
};
el('reset').onclick=reset;
function save(blob,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
el('png').onclick=()=>el('map').toBlob(blob=>save(blob,'SafeTox-carte.png'));
el('json').onclick=()=>save(new Blob([JSON.stringify({parametres:state,instant_s:state.temporal?simulated:undefined,cellule_m:site.cell,resultats:result},null,2)],{type:'application/json'}),'SafeTox-simulation.json');

