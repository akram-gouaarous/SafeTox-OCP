'use strict';
// Un pas parcourt une cellule à la vitesse de marche choisie.
function amplitude(t, s) {
  const end = s.stopEnabled ? s.stopAt : Infinity;
  return -Math.expm1(-Math.min(t, end) / s.tau) * Math.exp(-Math.max(0,t-end) / s.tau);
}

function temporalRoute(site, s, risk, baseline) {
  const grid=site.grid, cols=grid[0].length, size=cols*grid.length;
  const index=([r,c])=>r*cols+c;
  const point=i=>[Math.floor(i/cols),i%cols];
  const start=index(s.person), targets=new Set(s.exits.map(index));
  const factors=grid.flat().map(v=>[s.unknown?3:0,1,0,1.5,1][v]);
  const field=risk.flat(), limit=200, dt=site.cell/s.walkSpeed;
  const edges=Array.from({length:size},(_,p)=>{
    const [r,c]=point(p);
    if(!factors[p])return [];
    const moves=[];
    for(const [dr,dc] of [[-1,0],[1,0],[0,-1],[0,1]]){
      const nr=r+dr,nc=c+dc;
      if(nr>=0&&nr<grid.length&&nc>=0&&nc<cols&&factors[nr*cols+nc])moves.push(nr*cols+nc);
    }
    if(s.stopEnabled)moves.push(p);
    return moves;
  });
  let current=new Map([[start,0]]), best=Infinity, finish=-1, goal=-1;
  const parents=[];
  if(factors[start] && targets.has(start)){finish=0;goal=start;best=0;}
  for(let k=1;k<=limit && targets.size && current.size && k*dt<best;k++){
    const next=new Map(), parent=new Int32Array(size);
    const a=amplitude(s.departure+(k-1)*dt,s), b=amplitude(s.departure+k*dt,s);
    for(const [p,cost] of current){
      for(const q of edges[p]){
        const arrival=field[q]*b;
        if(s.block && arrival>=s.threshold)continue;
        const mean=(field[p]*a+arrival)/2;
        const total=cost+dt*(factors[q]+s.weight*mean/100);
        if(total>=(next.get(q)??Infinity) || total>=best)continue;
        next.set(q,total);parent[q]=p;
        if(targets.has(q)){best=total;finish=k;goal=q;}
      }
    }
    parents[k]=parent;current=next;
  }
  function metrics(path){
    if(!path.length)return {chemin:[],message:'Aucun trajet trouvé sur les 200 pas simulés.'};
    let max=0, exposure=0, distance=0, previous=0;
    path.forEach((p,k)=>{
      const value=field[index(p)]*amplitude(s.departure+k*dt,s);
      max=Math.max(max,value);
      if(k){exposure+=dt*(value+previous)/2;if(index(p)!==index(path[k-1]))distance+=site.cell;}
      previous=value;
    });
    return {chemin:path,sortie:path.at(-1),longueur_m:distance,risque_max:max,exposition:exposure,duree:(path.length-1)*dt};
  }
  const path=[];
  for(let k=finish;k>=0;k--){path.push(point(goal));if(k)goal=parents[k][goal];}
  return {proposed:metrics(path.reverse()),baseline:baseline?.chemin.length?metrics(baseline.chemin):baseline};
}
