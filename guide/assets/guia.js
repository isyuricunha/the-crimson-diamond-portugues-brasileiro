'use strict';
(() => {
  function openCommandLink() {
    const target = document.getElementById(location.hash.slice(1));
    const chapter = target?.closest('.cmd-group');
    if (!chapter) return;
    if (input.value && (chapter.hidden || target.hidden)) {
      input.value = '';
      refresh();
    }
    chapter.open = true;
    target.scrollIntoView({block:'nearest'});
  }
  const box = document.querySelector('.searchbox');
  if (!box) return;
  const input = box.querySelector('input'), clear = box.querySelector('#limpar');
  const live = box.querySelector('#total'), hits = box.querySelector('#achados');
  const groups = [...document.querySelectorAll('.cmd-group')];
  const before = new Map();
  let index = null, error = false, generation = 0, pending;
  const norm = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('pt-BR');
  const fits = (value, terms) => terms.every(w => norm(value).includes(w));
  if (groups.length) document.addEventListener('click', event => {
    const details = event.target instanceof Element ? event.target.closest('summary')?.parentElement : null;
    if (details?.matches('.cmd-group') && before.has(details)) before.set(details, !details.open);
  });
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
          const text = g.querySelector('summary').textContent + ' ' + a.textContent;
          a.hidden = !fits(text, terms);
          if (!a.hidden) found++;
        });
        g.hidden = !found; g.open = Boolean(found); count += found;
      });
      live.textContent = count ? count + (count === 1 ? ' comando encontrado.' : ' comandos encontrados.') : 'Não encontrei esse comando. Tente o nome do lugar ou do objeto.';
      return;
    }
    if (!index && !error) {
      try {
        pending ??= fetch('dados/busca.json').then(r => { if (!r.ok) throw Error(); return r.json(); });
        index = await pending;
      } catch {error = true;}
    }
    if (seq !== generation) return;
    if (error) { live.textContent='A busca não abriu. Você ainda pode escolher um capítulo.';return; }
    const matched = index.filter(item=>fits(item.title+' '+item.scene+' '+item.keywords+' capítulo '+item.chapter,terms));
    matched.forEach(item => {
      const li=document.createElement('li'),a=document.createElement('a'),small=document.createElement('small');
      a.href=item.path; a.textContent=item.title; small.textContent='Capítulo '+item.chapter+' · '+item.scene;
      a.append(small); li.append(a); hits.append(li);
    });
    hits.hidden=!matched.length;
    live.textContent=matched.length ? matched.length+(matched.length===1?' pista encontrada.':' pistas encontradas.') : 'Não encontrei essa pista. Tente o nome de um lugar ou objeto.';
  }
  function reset(){input.value=''; refresh(); input.focus();}
  input.addEventListener('input',refresh); clear.addEventListener('click',reset);
  input.addEventListener('keydown',e=>{if(e.key==='Escape'&&input.value){e.preventDefault();reset();}});
  box.hidden=false;
  openCommandLink();
  window.addEventListener('hashchange', openCommandLink);
})();
