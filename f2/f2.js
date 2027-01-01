/* Página da Fórmula 2 (01/01/2027). Lê dados.json e desenha: #simulador/palpites|titulo  #calendario  #classificacao  #equipes
   Resultado real de uma prova (em etapas[i].res): { s: { o: [pilotos na ordem], v: volta mais rápida }, c: { o: [...], p: pole, v: ... } }.
   Palpite em localStorage "f2-sim" = { "<etapa>:s" | "<etapa>:c": { o, p, v } }. */
(async function () {
  const tela = document.getElementById('tela'); let D;
  try { const r = await fetch('dados.json', { cache: 'no-cache' }); if (!r.ok) throw 0; D = await r.json(); }
  catch (e) { tela.innerHTML = '<p class="vazio">Não consegui carregar os dados agora. Atualize a página em alguns minutos.</p>'; return; }
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const n = (v) => Number(v || 0).toLocaleString('pt-BR');
  const P = Object.fromEntries(D.pilotos.map((p) => [p.id, p])), E = Object.fromEntries(D.equipes.map((e) => [e.id, e])), ET = D.etapas, GRID = D.pilotos.filter((p) => !p.reserva);
  const PTS = { s: [10, 8, 6, 5, 4, 3, 2, 1], c: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] }, RED = [19, 14, 12, 10, 8, 6, 4, 3, 2, 1], POLE = 2, VMR = 1;   // RED: principal encurtada
  const MAX = { pil: { s: 11, c: 28 }, eq: { s: 19, c: 46 } };   // vitória + volta mais rápida (+ pole); equipe: dobradinha
  const NP = { s: 'Sprint', c: 'Corrida principal' };
  const dia = (s) => `${s.slice(8)}/${s.slice(5, 7)}`;
  const PROVAS = ET.flatMap((e) => ['s', 'c'].map((k) => ({ id: `${e.r}:${k}`, e, k })));
  const real = (p) => (p.e.res || {})[p.k] || null;
  // prova sem resultado 10 dias depois da data: cancelada, não conta mais
  const abertas = PROVAS.filter((p) => !real(p) && +new Date(p.e[p.k] + 'T12:00:00Z') + 10 * 864e5 > Date.now());
  const feitas = PROVAS.filter(real);
  const PROX = ET.find((e) => abertas.some((p) => p.e === e));

  // ---------- contas
  const zero = () => ({ pil: Object.fromEntries(D.pilotos.map((p) => [p.id, { id: p.id, eq: p.eq, pts: 0, c: [] }])), eq: Object.fromEntries(D.equipes.map((e) => [e.id, { id: e.id, pts: 0, c: [] }])) });
  function soma(X, k, r) {
    const da = (id, v) => { if (P[id]) { X.pil[id].pts += v; X.eq[P[id].eq].pts += v; } };
    r.o.forEach((id, i) => { if (!P[id]) return; da(id, (r.red ? RED : PTS[k])[i] || 0); for (const x of [X.pil[id], X.eq[P[id].eq]]) x.c[i] = (x.c[i] || 0) + 1; });
    if (k === 'c' && r.p) da(r.p, POLE);
    if (r.v && r.o.slice(0, 10).includes(r.v)) da(r.v, VMR);
    return X;
  }
  const hoje = () => feitas.reduce((X, p) => soma(X, p.k, real(p)), zero());
  const conta = (a, b) => { for (let i = 0; i < 22; i++) { const d = (b[i] || 0) - (a[i] || 0); if (d) return d; } return 0; };
  const ordena = (o) => Object.values(o).filter((x) => !P[x.id] || !P[x.id].reserva || x.c.length).sort((a, b) => b.pts - a.pts || conta(a.c, b.c));
  const resto = (ps, t) => ps.reduce((s, p) => s + MAX[t][p.k], 0);
  function vivos(L, ps, t) {
    const R = resto(ps, t), g = ps.length;
    return new Set(L.filter((x) => { const c = [...x.c]; c[0] = (c[0] || 0) + g; if (t === 'eq') c[1] = (c[1] || 0) + g; return L.every((y) => y === x || x.pts + R > y.pts || (x.pts + R === y.pts && conta(c, y.c) <= 0)); }).map((x) => x.id));
  }

  // ---------- palpites
  const LS = 'f2-sim', SIM = { prova: null, tipo: 'pil', com: false, sorteado: false };
  try { if (!window.LOGIN || !localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) localStorage.removeItem(LS); } catch (e) {}
  const le = () => { try { return JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) { return {}; } };
  const vazio = (x) => !x || (!x.o.some(Boolean) && !x.p && !x.v);
  function grava(o) { for (const k of Object.keys(o)) if (vazio(o[k])) delete o[k]; try { if (Object.keys(o).length) localStorage.setItem(LS, JSON.stringify(o)); else localStorage.removeItem(LS); } catch (e) {} }
  const de = (pal, p) => { const x = pal[p.id] || {}, o = Array.isArray(x.o) ? x.o : []; return { o: PTS[p.k].map((_, i) => (P[o[i]] ? o[i] : null)), p: p.k === 'c' && P[x.p] ? x.p : null, v: P[x.v] ? x.v : null }; };
  const cheia = (x) => x.o.every(Boolean);
  const embaralha = (v) => { v = [...v]; for (let i = v.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; } return v; };
  const sorteia = (p) => { const o = embaralha(GRID.map((q) => q.id)).slice(0, PTS[p.k].length); return { o, p: p.k === 'c' ? embaralha(GRID.map((q) => q.id))[0] : null, v: embaralha(o)[0] }; };

  // ---------- pedaços de tela
  const ban = (c) => `<img class="ban" src="bandeiras/${esc(c)}.svg" alt="" width="24" height="18" loading="lazy">`;
  const nr = (p) => `<span class="nr eq eq-${p.eq}"><b>${p.num}</b></span>`;
  const sgq = (e) => `<span class="simb livre"><img src="simbolos/${e.id}.png" alt="" data-s="${esc(e.sig)}"></span>`;
  const cab = (t) => `<header><h2>${t}</h2></header>`;
  const tipos = `<div class="chips" role="group" aria-label="Campeonato">${[['pil', 'Pilotos'], ['eq', 'Equipes']].map((x) => `<button type="button" data-tipo="${x[0]}">${x[1]}</button>`).join('')}</div>`;
  function linha(x, pos, sub, dir, cls, w) {
    const e = SIM.tipo === 'eq', p = e ? null : P[x.id];
    return `<div class="lin${e ? ' e' : ''} eq eq-${e ? x.id : x.eq} ${cls || ''}"><span class="p">${pos}</span>${e ? sgq(E[x.id]) : nr(p)}<span class="nm"><b>${e ? esc(E[x.id].nome) : `${esc(p.nome)} ${esc(p.sob)}`}</b><span>${sub ?? (e ? GRID.filter((q) => q.eq === x.id).map((q) => esc(q.sob)).join(' · ') : esc(E[x.eq].nome))}</span>${w == null ? '' : `<i style="--w:${w}%"></i>`}</span><span class="pt">${n(x.pts)}<span>${dir}</span></span></div>`;
  }
  const TELAS = {};

  TELAS.simulador = (m) => `<h1>${m === 'titulo' ? 'Quem pode ser campeão' : 'Simulador'} ${D.ano}</h1><div class="chips">${[['palpites', 'Meus palpites'], ['titulo', 'Quem pode ser campeão']].map((x) => `<a href="#simulador/${x[0]}"${x[0] === (m === 'titulo' ? m : 'palpites') ? ' aria-current="true"' : ''}>${x[1]}</a>`).join('')}</div><div id="sim" data-m="${m === 'titulo' ? m : 'palpites'}"></div>`;

  function palpites() {
    if (!abertas.length) return `<p class="vazio">A temporada ${D.ano} acabou. O simulador volta quando sair o calendário da próxima.</p>`;
    const pal = le(), p = abertas.find((x) => x.id === SIM.prova) || abertas.find((x) => !cheia(de(pal, x))) || abertas[0]; SIM.prova = p.id;
    const i = abertas.indexOf(p), x = de(pal, p), A = hoje(), B = hoje(); let ok = 0;
    for (const q of abertas) { const y = de(pal, q); if (cheia(y)) ok++; soma(B, q.k, y); }
    const L = ordena(B[SIM.tipo]), max = L[0].pts, pts = PTS[p.k], cheio = cheia(x);
    const op = (v, lista) => `<option value="">Ninguém</option>${lista.map((id) => `<option value="${id}"${id === v ? ' selected' : ''}>${P[id].num} ${esc(P[id].sob)}</option>`).join('')}`;
    const noPts = x.o.filter(Boolean);
    return `<section class="sec ferr"><div class="acoes"><button type="button" class="btn pri" data-faz="sorteia">Sortear resultados</button>${Object.keys(pal).length ? '<button type="button" class="btn" data-faz="tudo">Limpar tudo</button>' : ''}</div>
      <p class="mut">O sorteio preenche todas as provas que faltam, com a mesma chance para todos os pilotos.${window.LOGIN ? '' : ' O que você preenche some ao recarregar a página.'}</p><div id="vaga-login"></div></section>
      <section class="sec"><div class="sp"><button type="button" data-ir="-1" aria-label="Prova anterior"${i ? '' : ' disabled'}>‹</button>
        <select id="prova" aria-label="Prova">${abertas.map((q) => `<option value="${q.id}"${q === p ? ' selected' : ''}>${cheia(de(pal, q)) ? '✓ ' : ''}${q.e.r}. ${q.k === 's' ? 'Sprint: ' : ''}${esc(q.e.nome)}</option>`).join('')}</select>
        <button type="button" data-ir="1" aria-label="Próxima prova"${i < abertas.length - 1 ? '' : ' disabled'}>›</button></div>
      <p class="mut">${NP[p.k]} em ${dia(p.e[p.k])}/${D.ano}, ${esc(p.e.cidade)}. Toque nos pilotos na ordem de chegada. Toque de novo para tirar.</p>
      <ol class="vagas" style="--l:${pts.length / 2}">${x.o.map((id, k) => `<li>${id ? `<button type="button" class="eq eq-${P[id].eq}" data-pil="${id}" aria-label="Tirar ${esc(P[id].sob)} do ${k + 1}º lugar"><em>${k + 1}</em>${nr(P[id])}<b>${P[id].sig}</b><small>${pts[k]}</small></button>` : `<span class="va"><em>${k + 1}</em><small>${pts[k]} pts</small></span>`}</li>`).join('')}</ol>
      <div class="fp" role="group" aria-label="Pilotos">${GRID.map((q) => `<button type="button" class="eq eq-${q.eq}" data-pil="${q.id}" aria-pressed="${x.o.includes(q.id)}"${cheio && !x.o.includes(q.id) ? ' disabled' : ''} title="${esc(q.nome)} ${esc(q.sob)}">${nr(q)}${q.sig}</button>`).join('')}</div>
      <div class="extra${p.k === 's' ? ' um' : ''}">${p.k === 'c' ? `<label>Pole (+${POLE})<select data-x="p">${op(x.p, GRID.map((q) => q.id))}</select></label>` : ''}<label>Volta mais rápida (+${VMR})<select data-x="v"${noPts.length ? '' : ' disabled'}>${op(x.v, noPts)}</select></label></div>
      <div class="acoes">${cheio && i < abertas.length - 1 ? '<button type="button" class="btn pri" data-ir="1">Próxima prova</button>' : ''}${vazio(x) ? '' : '<button type="button" class="btn" data-faz="limpa">Limpar esta prova</button>'}</div></section>
      <section class="sec">${cab('Classificação com os seus palpites')}<p class="mut">${ok} de ${abertas.length} provas com palpite completo.${feitas.length ? ' Em verde, os pontos que vêm dos palpites.' : ''}</p>${tipos}
      <div>${L.map((y, k) => { const g = y.pts - A[SIM.tipo][y.id].pts; return linha(y, max ? k + 1 : '–', null, g && feitas.length ? `<b class="sobe">+${n(g)}</b>` : 'pts', '', max ? y.pts / max * 100 : 0); }).join('')}</div></section>
      <p class="mut">Pontuação de ${D.ano}: Sprint 10-8-6-5-4-3-2-1 e corrida principal 25-18-15-12-10-8-6-4-2-1. A pole da principal vale 2 pontos. A volta mais rápida vale 1, só para quem chega entre os 10 primeiros; na Sprint, aqui dá para escolher entre os 8 que pontuam. Empate: aqui vale quem tem mais vitórias, depois mais segundos lugares, e assim por diante.</p>`;
  }

  function titulo() {
    const t = SIM.tipo, pal = le(), comp = abertas.filter((p) => cheia(de(pal, p))), com = SIM.com && comp.length > 0;
    const X = hoje(); if (com) for (const p of comp) soma(X, p.k, de(pal, p));
    const falta = com ? abertas.filter((p) => !comp.includes(p)) : abertas, R = resto(falta, t), L = ordena(X[t]), V = vivos(L, falta, t), lid = L[0], camp = V.size === 1 ? lid : null, quem = t === 'eq' ? 'equipe' : 'piloto';
    const nome = (x) => (t === 'eq' ? E[x.id].nome : `${P[x.id].nome} ${P[x.id].sob}`);
    const frase = camp ? `<b>${esc(nome(lid))}</b> já é ${t === 'eq' ? 'campeã' : 'campeão'}${com ? ' nos seus palpites' : ''}: ninguém mais alcança.` : !lid.pts ? 'Ninguém pontuou ainda, então todos têm chance.' : `<b>${esc(nome(lid))}</b> lidera com ${n(lid.pts - L[1].pts)} pontos de vantagem.`;
    return `${tipos}${comp.length ? `<div class="chips" role="group" aria-label="Base da conta"><button type="button" data-com="0" aria-pressed="${!com}">Situação de hoje</button><button type="button" data-com="1" aria-pressed="${com}">Com meus palpites</button></div>` : ''}
      <dl class="fatos est"><div><dt>Pontos em jogo por ${quem}</dt><dd class="g">${n(R)}</dd></div><div><dt>${t === 'eq' ? 'Equipes' : 'Pilotos'} com chance</dt><dd class="g">${V.size}</dd></div><div><dt>Corridas principais que faltam</dt><dd class="g">${falta.filter((p) => p.k === 'c').length}</dd></div><div><dt>Sprints que faltam</dt><dd class="g">${falta.filter((p) => p.k === 's').length}</dd></div></dl>
      <p>${frase}</p><section class="sec">${cab('Chance matemática')}<div>${L.map((x, k) => { const v = V.has(x.id), d = lid.pts - x.pts; return linha(x, lid.pts ? k + 1 : '–', camp === x ? (t === 'eq' ? 'Campeã' : 'Campeão') : !v ? 'Sem chance de título' : d ? `${n(d)} atrás · pode chegar a ${n(x.pts + R)}` : `Pode chegar a ${n(x.pts + R)} pontos`, 'pts', camp === x ? 'top1' : v ? '' : 'fora'); }).join('')}</div></section>
      <p class="mut">É só matemática, sem previsão: ${quem === 'piloto' ? 'um piloto tem chance se, ganhando todos os pontos possíveis' : 'uma equipe tem chance se, fazendo dobradinha em tudo'} e com os rivais zerados, terminar na frente.</p>`;
  }

  TELAS.calendario = () => `<h1>Calendário ${D.ano}</h1><p class="mut">14 etapas, sempre com a Sprint no sábado e a corrida principal no domingo. Os horários ainda não foram divulgados.</p><div class="cal">${ET.map((e) => {
    const g = (k) => { const r = (e.res || {})[k]; return r ? ` · ${esc((P[r.o[0]] || { sob: '' }).sob)} venceu${r.prov ? ' (provisório)' : ''}` : ''; };
    return `<article class="etp${e === PROX ? ' prx' : ''}"><span class="et">${e === PROX ? 'Próxima etapa' : `Etapa ${e.r}`}</span><h3>${ban(e.pais)}${esc(e.nome)}</h3><p>${esc(e.cidade)}</p><p>Sprint ${dia(e.s)}${g('s')}<br>Principal ${dia(e.c)}${g('c')}</p><div class="pista" style="--t:url(../f1/circuitos/${e.tracado}.svg)" role="img" aria-label="Traçado de ${esc(e.cidade)}"></div></article>`; }).join('')}</div>
    <p class="mut">A etapa da Turquia depende da homologação do circuito pela FIA.</p>`;

  const LOGO26 = (x) => { const e = D.equipes.find((q) => (x.eq || x.nome).startsWith(q.curto) || (x.eq || '').endsWith(' ' + q.curto)); return e ? sgq(e) : '<span class="simb livre aix">AIX</span>'; };
  let ANO = feitas.length ? D.ano : D.anterior.ano;
  TELAS.classificacao = () => {
    const a = D.anterior, eq = SIM.tipo === 'eq';
    if (ANO === D.ano) { const L = ordena(hoje()[SIM.tipo]), m = L[0].pts; return `<h1>Classificação ${D.ano}</h1>${tipos}${m ? '' : `<p class="mut">A temporada começa em ${dia(ET[0].s)}/${D.ano}.</p>`}<div>${L.map((x, k) => linha(x, m ? k + 1 : '–', null, 'pts', '', m ? x.pts / m * 100 : 0)).join('')}</div>`; }
    const L = eq ? a.equipes : a.pilotos;
    return `<h1>Classificação final ${a.ano}</h1>${tipos}<div>${L.map((x, k) => `<div class="lin g26"><span class="p">${k + 1}</span>${LOGO26(x)}<span class="nm"><b>${esc(x.nome)}</b><span>${eq ? '' : esc(x.eq)}</span></span><span class="pt">${n(x.pts)}<span>pts</span></span></div>`).join('')}</div>`;
  };
  TELAS.equipes = () => `<h1>Equipes e pilotos ${D.ano}</h1><div class="eqs">${D.equipes.map((e) => `<article class="ce eq eq-${e.id}"><div class="cab"><div><b>${esc(e.nome)}</b>${ban(e.pais)}</div><img class="lgf" src="simbolos/${e.id}-logo.png" alt="Logo ${esc(e.nome)}"></div><ul>${GRID.filter((p) => p.eq === e.id).map((p) => `<li>${nr(p)}${esc(p.nome)} ${esc(p.sob)}<span>${ban(p.pais)}</span></li>`).join('')}</ul></article>`).join('')}</div>`;

  // ---------- navegação e cliques
  const MENU = [['calendario', 'Calendário'], ['classificacao', 'Classificação'], ['equipes', 'Equipes'], ['simulador', 'Simulador']], LOGIN = document.getElementById('entrar');
  tela.addEventListener('error', (e) => { const i = e.target; if (i.dataset && i.dataset.s) i.replaceWith(i.dataset.s); else if (i.classList && i.classList.contains('lgf')) i.remove(); }, true);   // logo que não abriu vira a sigla
  const marca = () => tela.querySelectorAll('[data-tipo]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.tipo === SIM.tipo));
  function simula() {
    const cx = document.getElementById('sim'); LOGIN.hidden = true; if (LOGIN.parentNode !== document.body) document.body.appendChild(LOGIN);
    if (cx) { cx.innerHTML = cx.dataset.m === 'titulo' ? titulo() : palpites(); const v = document.getElementById('vaga-login'); if (v && window.LOGIN) { v.appendChild(LOGIN); LOGIN.hidden = false; } }
    marca();
  }
  let primeira = true;
  function desenha() {
    const [v0, arg] = location.hash.slice(1).split('/'), v = TELAS[v0] ? v0 : 'calendario';
    tela.innerHTML = TELAS[v](arg);
    const mn = document.getElementById('menu'); mn.innerHTML = MENU.map((m) => `<a href="#${m[0]}"${m[0] === v ? ' aria-current="page"' : ''}>${m[1]}</a>`).join('');
    const c = mn.querySelector('[aria-current]'); mn.scrollLeft = c.offsetLeft - (mn.clientWidth - c.offsetWidth) / 2;
    document.getElementById('anos').innerHTML = v === 'classificacao' ? [D.anterior.ano, D.ano].map((a) => `<button type="button" data-ano="${a}" aria-pressed="${a === ANO}">${a}</button>`).join('') : '';
    document.title = `${MENU.find((m) => m[0] === v)[1]} · Fórmula 2 · Tabelas e simuladores`;
    if (!primeira) { window.scrollTo(0, 0); tela.focus({ preventScroll: true }); } primeira = false; simula();
  }
  document.getElementById('anos').addEventListener('click', (e) => { const b = e.target.closest('[data-ano]'); if (b) { ANO = +b.dataset.ano; desenha(); } });
  tela.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b || b.closest('#entrar')) return; const d = b.dataset;
    if (d.tipo) { SIM.tipo = d.tipo; if (document.getElementById('sim')) simula(); else desenha(); const f = tela.querySelector(`[data-tipo="${d.tipo}"]`); if (f) f.focus({ preventScroll: true }); return; }
    const i = abertas.findIndex((p) => p.id === SIM.prova), p = abertas[i];
    if (d.com) SIM.com = d.com === '1';
    else if (d.ir) SIM.prova = (abertas[i + +d.ir] || p).id;
    else {
      const pal = le(), x = de(pal, p);
      if (d.pil) { const k = x.o.indexOf(d.pil), v = x.o.indexOf(null); if (k >= 0) { x.o[k] = null; if (x.v === d.pil) x.v = null; } else if (v >= 0) x.o[v] = d.pil; pal[p.id] = x; }
      else if (d.faz === 'limpa') delete pal[p.id];
      else if (d.faz === 'tudo') { if (!confirm(`Apagar todos os seus palpites de ${D.ano}?`)) return; for (const k of Object.keys(pal)) delete pal[k]; }
      else if (d.faz === 'sorteia') { if (!SIM.sorteado && Object.keys(pal).length && !confirm('O sorteio troca os palpites que você já fez. Continuar?')) return; for (const q of abertas) pal[q.id] = sorteia(q); }
      else return;
      SIM.sorteado = d.faz === 'sorteia'; grava(pal);
    }
    simula();
    const f = tela.querySelector(d.pil ? `.fp [data-pil="${d.pil}"]` : d.com ? `[data-com="${d.com}"]` : d.ir ? `.sp [data-ir="${d.ir}"]` : d.faz === 'sorteia' ? '[data-faz="sorteia"]' : '#prova'); if (f) f.focus({ preventScroll: true });
    if (d.ir && !b.closest('.sp')) window.scrollTo(0, 0);
  });
  tela.addEventListener('change', (e) => {
    if (e.target.id === 'prova') { SIM.prova = e.target.value; simula(); }
    const k = e.target.dataset.x; if (k) { const pal = le(), p = abertas.find((q) => q.id === SIM.prova), x = de(pal, p); x[k] = e.target.value || null; pal[p.id] = x; SIM.sorteado = false; grava(pal); simula(); }
  });
  window.addEventListener('hashchange', desenha);
  document.getElementById('rod').textContent = `Dados de ${D.gerado}. Classificação de ${D.anterior.ano}: final. Equipes, pilotos e calendário: temporada ${D.ano}.${feitas.length ? ' Resultados: FIA e Wikipedia.' : ''}`;
  if (window.LOGIN) { window.PALPITES = { simulador: 'f2', chaves: [LS], ancora: '#entrar > i' }; const s = document.createElement('script'); s.src = '../comum/palpites.js'; document.body.appendChild(s); }
  else window.palpiteSemSalvar = () => Object.keys(le()).length > 0;
  desenha();
})();
