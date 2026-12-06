'use strict';
(() => {
  function openEvidence() {
    const target = document.getElementById(location.hash.slice(1));
    if (target?.matches('details.evidence-case')) target.open = true;
  }
  openEvidence();
  window.addEventListener('hashchange', openEvidence);
  const box = document.querySelector('.searchbox');
  if (!box) return;
  const input = box.querySelector('input'), clear = box.querySelector('#limpar');
  const live = box.querySelector('#total'), hits = box.querySelector('#achados');
  const groups = [...document.querySelectorAll('.cmd-group')];
  const before = new Map();
  let index = null, error = false, generation = 0, pending;
  const norm = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('pt-BR');
  const fits = (value, terms) => terms.every(w => norm(value).includes(w));
  async function refresh() {
    const seq = ++generation, terms = norm(input.value.trim()).split(/\s+/).filter(Boolean);
    clear.hidden = !terms.length;
    hits.replaceChildren(); hits.hidden = true;
    if (!terms.length) {
      live.textContent = '';
      groups.forEach(g => {
        g.hidden = false;
        if (before.has(g)) g.open = before.get(g);
        g.querySelectorAll('article').forEach(a => a.hidden = false);
      });
      before.clear(); return;
    }
    if (box.dataset.mode === 'commands') {
      let count = 0;
      groups.forEach(g => {
        if (!before.has(g)) before.set(g,g.open);
        let found = 0;
        g.querySelectorAll('article').forEach(a => {
          const hay = [g.querySelector('summary').textContent, a.querySelector('h3').textContent,
              ...Array.from(a.querySelectorAll('code'), c => c.textContent)].join(' ');
          a.hidden = !fits(hay,terms);
          if (!a.hidden) found++;
        });
        g.hidden = !found; g.open = Boolean(found); count += found;
      });
      live.textContent = count ? count + (count === 1 ? ' comando encontrado.' : ' comandos encontrados.') : 'Nenhum comando. Tente só o verbo ou só o objeto.';
      return;
    }
    if (!index && !error) {
      try {
        pending ??= fetch('dados/busca.json').then(r => { if (!r.ok) throw Error(); return r.json(); });
        index = await pending;
      } catch {error = true;}
    }
    if (seq !== generation) return;
    if (error) { live.textContent='A busca não carregou. Use o índice de capítulos ao lado ou abaixo.';return; }
    const matched = index.filter(item=>fits(item.title+' '+item.scene+' '+item.keywords+' capítulo '+item.chapter,terms));
    matched.forEach(item => {
      const li=document.createElement('li'),a=document.createElement('a'),small=document.createElement('small');
      a.href=item.path; a.textContent=item.title; small.textContent='Capítulo '+item.chapter+' · '+item.scene;
      a.append(small); li.append(a); hits.append(li);
    });
    hits.hidden=!matched.length;
    live.textContent=matched.length ? matched.length+(matched.length===1?' objetivo encontrado.':' objetivos encontrados.') : 'Nenhum objetivo. Tente o nome do cômodo ou procure em Comandos.';
  }
  function reset(){input.value=''; refresh(); input.focus();}
  input.addEventListener('input',refresh); clear.addEventListener('click',reset);
  input.addEventListener('keydown',e=>{if(e.key==='Escape'&&input.value){e.preventDefault();reset();}});
  box.hidden=false;
})();
