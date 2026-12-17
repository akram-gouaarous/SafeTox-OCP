'use strict';

let study, activeBlock = -1, pendingStudy;
const exitLabels = ['Haute', 'Basse centrale'];

el('blockMode').onchange = async () => {
  viewingBlocks = el('blockMode').checked;
  pausePlayback();
  el('dashboard').classList.toggle('blocks', viewingBlocks);
  for (const id of ['blockTools','blockReport','blockTitle','blockLegend']) el(id).hidden = !viewingBlocks;
  el('scenarioControls').hidden = viewingBlocks;
  if (!viewingBlocks) {
    selectMode(mode);
    draw();
    return;
  }
  if (!study) {
    el('hint').textContent = 'Calcul des plans fixes…';
    draw();
    try {
      pendingStudy ??= api('blocks');
      study = await pendingStudy;
    } catch {
      pendingStudy = null;
      if (viewingBlocks) el('hint').textContent = 'Plans indisponibles. Relancez le serveur puis rechargez la page.';
      return;
    }
    el('blockList').replaceChildren();
    study.blocks.forEach((block, i) => {
      const button = document.createElement('button');
      button.textContent = (i+1)+' · '+block.name;
      button.onclick = () => showBlock(i);
      el('blockList').append(button);
    });
  }
  if (viewingBlocks) showBlock(activeBlock);
};

el('backToScenario').onclick = () => el('blockMode').click();
el('blockPng').onclick = () => {
  const map = el('map'), output = document.createElement('canvas');
  const number = activeBlock+1;
  output.width = map.width;
  output.height = map.height+96;
  const ctx = output.getContext('2d');
  ctx.fillStyle = '#103548';
  ctx.fillRect(0,0,output.width,output.height);
  ctx.drawImage(map,0,54);
  ctx.fillStyle = 'white';
  ctx.font = 'bold 24px sans-serif';
  ctx.fillText('SafeTox-OCP   •   Bloc '+number+'   •   '+study.blocks[activeBlock].name,18,36);
  ctx.font = '18px sans-serif';
  ctx.fillText('Simulation comparative sur '+study.sources.length+' scénarios de fuite unique. Ne pas utiliser comme consigne d’évacuation.',18,output.height-14);
  output.toBlob(blob => save(blob,'SafeTox-bloc-'+number+'.png'));
};

function showBlock(index) {
  activeBlock = index;
  const block = study.blocks[index];
  Array.from(el('blockList').children).forEach((button,i) =>
    button.setAttribute('aria-pressed', String(i === index)));
  el('hint').textContent = 'Cliquez sur un bloc numéroté pour afficher ses trajets fixes.';
  el('blockTitle').textContent = block ? (index+1)+' · '+block.name : 'Plans fixes';
  el('blockPng').disabled = !block || block.best === null;
  draw();
  const panel = el('blockStats');
  panel.replaceChildren();
  if (!block) {
    panel.textContent = 'Sélectionnez un bloc sur la carte ou dans la liste.';
    return;
  }
  if (block.best === null) {
    panel.textContent = 'Aucune sortie commune accessible depuis tous les départs.';
    return;
  }
  const n = study.sources.length;
  const best = block.options[block.best];
  const title = document.createElement('strong');
  title.textContent = 'Sortie retenue : '+exitLabels[block.best].toLowerCase();
  const summary = document.createElement('p');
  summary.textContent = block.starts.length+' départs × '+n+' fuites distinctes, soit '+n*block.starts.length+' combinaisons.';
  panel.append(title,summary);
  block.options.forEach((opt,i) => {
    const card = document.createElement('section');
    card.className = i === block.best ? 'card chosen' : 'card';
    const heading = document.createElement('h4');
    heading.textContent = exitLabels[i];
    card.append(heading);
    if (opt) {
      const list = document.createElement('dl');
      for (const [label,value] of [['Distance',fmt(opt.distance)+' m'],['Exposition',fmt(opt.exposure)+' R·m'],
        ['Coût moyen',fmt(opt.cost)],['Seuil atteint',opt.blocked+' / '+n]]) {
        const term = document.createElement('dt'), detail = document.createElement('dd');
        term.textContent = label;
        detail.textContent = value;
        list.append(term,detail);
      }
      card.append(list);
    } else card.append('Trajet incomplet');
    panel.append(card);
  });
  const note = document.createElement('p');
  note.className = 'blockNote';
  note.textContent = 'Pour la sortie retenue, au moins un trajet atteint le seuil de '+study.threshold+
    '/100 dans '+best.blocked+' cas sur '+n+'.';
  panel.append(note);
}

// Les polygones sont des rectangles ou des unions de rectangles à bords horizontaux et verticaux.
function pickBlock(x,y) {
  if (!study) return;
  const index = study.blocks.findIndex(({polygon}) => {
    let inside = false;
    polygon.forEach(([ax,ay],i) => {
      const [,by] = polygon[(i+1)%polygon.length];
      if ((ay>y)!==(by>y) && x<ax) inside = !inside;
    });
    return inside;
  });
  if (index >= 0) showBlock(index);
  else el('hint').textContent = 'Sélectionnez l’intérieur d’un bloc, en dehors des voies.';
}

function drawBlocks(ctx,k,line,pin) {
  if (!study) return;
  const block = study.blocks[activeBlock];
  ctx.save();
  study.blocks.forEach(({polygon},i) => {
    const selected = i === activeBlock;
    ctx.beginPath();
    polygon.forEach(([x,y],j) => ctx[j?'lineTo':'moveTo'](x*k,y*k));
    ctx.closePath();
    ctx.fillStyle = selected ? '#00a99d40' : '#ffffff42';
    ctx.fill();
    ctx.strokeStyle = selected ? '#00756a' : '#183b5366';
    ctx.lineWidth = selected ? 4 : 1.5;
    ctx.stroke();
    const [x,y] = polygon[0], right = polygon[1][0], bottom = polygon[2][1];
    pin([(y+bottom)/2-.5,(x+right)/2-.5],String(i+1),selected?'#00665c':'#233e54');
  });
  const option = block?.options[block.best];
  if (option) {
    for (const color of ['white','#075acd']) {
      for (const chemin of option.routes) line({chemin},color,[],color==='white'?12:8);
    }
    ctx.fillStyle = '#075acd';
    for (const path of option.routes) {
      for (let j=4;j<path.length-2;j+=9) {
        const [r,c]=path[j], [nr,nc]=path[j+1];
        ctx.save();
        ctx.translate((c+.5)*k,(r+.5)*k);
        ctx.rotate(Math.atan2(nr-r,nc-c));
        ctx.beginPath();ctx.moveTo(12,0);ctx.lineTo(-8,-10);ctx.lineTo(-8,10);ctx.closePath();
        ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke();ctx.fill();ctx.restore();
      }
    }
    block.starts.forEach(([r,c]) => {
      ctx.beginPath();ctx.arc((c+.5)*k,(r+.5)*k,11,0,Math.PI*2);
      ctx.fillStyle='#ffcc42';ctx.fill();ctx.strokeStyle='#142f44';ctx.lineWidth=3;ctx.stroke();
    });
  }
  study.exits.forEach((pos,i) => pin(pos,'',i===block?.best?'#00815d':'#536577'));
  ctx.restore();
}
