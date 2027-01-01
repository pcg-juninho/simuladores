/* Página da Fórmula 2 (01/01/2027). Lê dados.json e desenha: #inicio  #simulador/palpites|titulo  #calendario  #classificacao  #resultados/<ano>/<etapa>/<q|s|fs|c|fc|c2|fc2>  #pilotos  #piloto/<id>  #equipes
   Resultado real de uma prova (em etapas[i].res): { s: { o: [pilotos na ordem], v: volta mais rápida }, c: { o: [...], p: pole, v: ... } }.
   Palpite em localStorage "f2-sim" = { "<etapa>:s" | "<etapa>:c": { o, p, v } }. */
(async function () {
  const tela = document.getElementById('tela'); let D;
  try { const r = await fetch('dados.json', { cache: 'no-cache' }); if (!r.ok) throw 0; D = await r.json(); }
  catch (e) { tela.innerHTML = '<p class="vazio">Não consegui carregar os dados agora. Atualize a página em alguns minutos.</p>'; return; }
  let FI = {}; try { const r = await fetch('pilotos.json', { cache: 'no-cache' }); if (r.ok) FI = await r.json(); } catch (e) {}   // ficha e histórico (scripts/dados_pilotos_f2.py)
  let QL = {}; try { const r = await fetch('quali.json', { cache: 'no-cache' }); if (r.ok) QL = await r.json(); } catch (e) {}      // classificação de cada etapa (scripts/atualiza_f2_voltas.py)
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
    const tg = e ? 'div' : 'a';
    return `<${tg}${e ? '' : ` href="#piloto/${x.id}"`} class="lin${e ? ' e' : ''} eq eq-${e ? x.id : x.eq} ${cls || ''}"><span class="p">${pos}</span>${e ? sgq(E[x.id]) : nr(p)}<span class="nm"><b>${e ? esc(E[x.id].nome) : `${esc(p.nome)} ${esc(p.sob)}`}</b><span>${sub ?? (e ? GRID.filter((q) => q.eq === x.id).map((q) => esc(q.sob)).join(' · ') : esc(E[x.eq].nome))}</span>${w == null ? '' : `<i style="--w:${w}%"></i>`}</span><span class="pt">${n(x.pts)}<span>${dir}</span></span></${tg}>`;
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

  const etapa = (e) => {
    const g = (k) => { const r = (e.res || {})[k]; return r ? ` · <a href="#resultados/${D.ano}/${e.r}/${k}"><u>${esc((P[r.o[0]] || { sob: '' }).sob)} venceu</u></a>${r.prov ? ' (provisório)' : ''}` : ''; };
    return `<article class="etp${e === PROX ? ' prx' : ''}"><span class="et">${e === PROX ? 'Próxima etapa' : `Etapa ${e.r}`}</span><h3>${ban(e.pais)}${esc(e.nome)}</h3><p>${esc(e.cidade)}</p><p>Sprint ${dia(e.s)}${g('s')}<br>Principal ${dia(e.c)}${g('c')}</p><div class="pista" style="--t:url(../f1/circuitos/${e.tracado}.svg)" role="img" aria-label="Traçado de ${esc(e.cidade)}"></div></article>`; };
  TELAS.calendario = () => `<h1>Calendário ${D.ano}</h1><p class="mut">14 etapas, sempre com a Sprint no sábado e a corrida principal no domingo. Os horários ainda não foram divulgados.</p><div class="cal">${ET.map(etapa).join('')}</div>
    <p class="mut">A etapa da Turquia depende da homologação do circuito pela FIA.</p>`;

  const LOGO26 = (x) => { const e = D.equipes.find((q) => (x.eq || x.nome).startsWith(q.curto) || (x.eq || '').endsWith(' ' + q.curto)); return e ? sgq(e) : '<span class="simb livre aix">AIX</span>'; };
  let ANO = feitas.length ? D.ano : D.anterior.ano;
  TELAS.classificacao = () => {
    const a = D.anterior, eq = SIM.tipo === 'eq';
    if (ANO === D.ano) { const L = ordena(hoje()[SIM.tipo]), m = L[0].pts; return `<h1>Classificação ${D.ano}</h1>${tipos}${m ? '' : `<p class="mut">A temporada começa em ${dia(ET[0].s)}/${D.ano}.</p>`}<div>${L.map((x, k) => linha(x, m ? k + 1 : '–', null, 'pts', '', m ? x.pts / m * 100 : 0)).join('')}</div>`; }
    const L = eq ? a.equipes : a.pilotos;
    return `<h1>Classificação final ${a.ano}</h1>${tipos}<div>${L.map((x, k) => `<${eq ? 'div' : 'a'} class="lin g26"${eq ? '' : ` href="#piloto/${x.id}"`}><span class="p">${k + 1}</span>${LOGO26(x)}<span class="nm"><b>${esc(x.nome)}</b><span>${eq ? '' : esc(x.eq)}</span></span><span class="pt">${n(x.pts)}<span>pts</span></span></${eq ? 'div' : 'a'}>`).join('')}</div>`;
  };
  TELAS.equipes = () => `<h1>Equipes e pilotos ${D.ano}</h1><div class="eqs">${D.equipes.map((e) => `<article class="ce eq eq-${e.id}"><div class="cab"><div><b>${esc(e.nome)}</b>${ban(e.pais)}</div><img class="lgf" src="simbolos/${e.id}-logo.png" alt="Logo ${esc(e.nome)}"></div><ul>${GRID.filter((p) => p.eq === e.id).map((p) => `<li>${nr(p)}<a href="#piloto/${p.id}">${esc(p.nome)} ${esc(p.sob)}</a><span>${ban(p.pais)}</span></li>`).join('')}</ul></article>`).join('')}</div>`;

  // ---------- pilotos: cartões e perfil, como na página da F1
  const A = D.anterior, V = Object.fromEntries(A.pilotos.map((p) => [p.id, { ...p, nome: p.n1, eq: p.time }])), NEQ = (id) => (E[id] ? E[id].nome : 'AIX Racing');
  const nomePais = (() => { let f; try { f = new Intl.DisplayNames(['pt-BR'], { type: 'region' }); } catch (e) {} return (c) => (!c ? '' : f ? f.of(c.toUpperCase()) : c.toUpperCase()); })();
  let ANOP = D.ano;
  const simbB = (eq) => (E[eq] ? `<span class="simb livre"><img src="simbolos/${eq}.png" alt="" data-s=""></span>` : '');
  const gig = (p) => `<span class="gig" aria-label="Número ${esc(p.num)}">${esc(p.num)}</span>`;
  const cartao = (p, meio, topo, lug) => `<a class="cp eq eq-${p.eq}" href="#piloto/${p.id}">${topo ? `<p class="tit">${topo}</p>` : ''}${lug ? `<div class="alto"><span class="lug">${lug}º</span>${simbB(p.eq)}</div>` : ''}<div class="alto"><div><div class="n1">${esc(p.nome)}</div><div class="n2${p.sob.length > 12 ? ' lng' : ''}">${esc(p.sob)}</div><div class="eqn">${esc(E[p.eq] ? E[p.eq].curto : 'AIX')}</div></div>${lug || topo ? '' : simbB(p.eq)}</div>${p.pais && !lug && !topo ? ban(p.pais) : ''}${gig(p)}<div class="pp">${meio}</div></a>`;
  TELAS.pilotos = () => {
    if (ANOP === A.ano) return `<h1>Pilotos ${A.ano}</h1><p class="mut">Na ordem do campeonato.</p><div class="grade">${A.pilotos.map((p, k) => cartao(V[p.id], `<b>${k + 1}º</b><br>${n(p.pts)} pts`)).join('')}</div>`;
    const L = ordena(hoje().pil), m = L[0].pts, ult = (id) => { const h = ((FI[id] || {}).hist || []).filter((x) => x.ano === A.ano).sort((x, y) => y.larg - x.larg)[0]; return h ? `<span class="ult">${h.cat} ${h.ano}</span><br><b>${h.pos}º</b>` : '&nbsp;'; };
    return `<h1>Pilotos ${D.ano}</h1>${m ? '' : `<p class="mut">A temporada começa em ${dia(ET[0].s)}/${D.ano}. Cada cartão mostra a posição final de ${A.ano} no campeonato em que o piloto mais correu, F2 ou F3.</p>`}<div class="grade">${(m ? L.map((x, k) => [P[x.id], k, x]) : GRID.map((p) => [p])).map(([p, k, x]) => cartao(p, m ? `<b>${k + 1}º</b><br>${n(x.pts)} pts` : ult(p.id))).join('')}</div>`;
  };
  // provas de um piloto num ano: [{ nome, pais, s, c, pts }]; s e c = { p: posição ou sigla, v: pontos }
  const posc = (x) => { if (!x) return '<td class="mut">–</td>'; const k = x.p === 1 ? 'o' : x.p === 2 || x.p === 3 ? 'pod' : typeof x.p !== 'number' ? 'ab' : x.v > 0 ? 'pts' : ''; return `<td><i class="${k}"${x.t ? ` title="${esc(x.t)}"` : ''}>${x.p}</i></td>`; };
  const le1 = (t, tab) => { if (!t) return null; const [a, b = ''] = t.split('^'), q = parseInt(a, 10), num = !isNaN(q), P1 = b.includes('P'), F = b.includes('F'); return { p: num ? q : { Ret: 'AB', DSQ: 'DSQ', DNS: 'NL', WD: 'NL', NC: 'NC' }[a.replace(/[^A-Za-z]/g, '')] || a, P: P1, F, v: (num ? tab[q - 1] || 0 : 0) + (P1 ? POLE : 0) + (F && num && q <= 10 ? VMR : 0) }; };
  function provas26(id) {
    const c = (FI[id] || {}).r26; if (!c || c.length !== 29) return [];
    const R = []; A.etapas.forEach((e, r) => { const k = r < 12 ? 2 * r : 2 * r + 1; R.push({ ...e, r: r + 1, s: le1(c[k], PTS.s), c: le1(c[k + 1], r === 13 ? RED : PTS.c) }); if (r === 11) R.push({ ...e, r: 12, k: 'c2', nome: e.nome + ' (2ª principal)', s: null, c: le1(c[24], PTS.c) }); });
    return R.filter((x) => x.s || x.c);
  }
  const um27 = (id, e, k) => { const r = (e.res || {})[k]; if (!r) return null; const i = r.o.indexOf(id), X = { P: k === 'c' && r.p === id, F: r.v === id && i >= 0 && i < 10 }; if (i < 0 && !X.P && P[id].reserva) return null; return { ...X, p: i >= 0 ? i + 1 : 'AB', v: (i >= 0 ? (r.red ? RED : PTS[k])[i] || 0 : 0) + (X.P ? POLE : 0) + (X.F ? VMR : 0) }; };
  function provas27(id) {
    return ET.map((e) => ({ nome: e.nome, pais: e.pais, r: e.r, s: um27(id, e, 's'), c: um27(id, e, 'c') })).filter((x) => x.s || x.c);
  }
  function temporada(ano, R, pos, pts) {
    const q = (f, k) => R.filter((x) => (k ? x[k] && f(x[k]) : (x.s && f(x.s)) || (x.c && f(x.c)))).length, tot = (f) => q(f, 's') + q(f, 'c');
    return `<section class="sec">${cab(`Temporada ${ano}`)}<dl class="fatos est">${[['Posição', pos ? `${pos}º` : '–'], ['Pontos', n(pts)], ['Vitórias', q((x) => x.p === 1, 'c')], ['Vitórias em Sprint', q((x) => x.p === 1, 's')], ['Pódios', tot((x) => x.p <= 3)], ['Poles', q((x) => x.P, 'c')], ['Voltas rápidas', tot((x) => x.F)], ['Abandonos', tot((x) => x.p === 'AB')]].map((x) => `<div><dt>${x[0]}</dt><dd class="g">${x[1]}</dd></div>`).join('')}</dl></section>
      <section class="sec">${cab(`Prova a prova ${ano}`)}<div class="rol mat" style="--x:0"><table><thead><tr><th>Etapa</th><th>Sprint</th><th>Principal</th><th>Pts</th></tr></thead><tbody>${R.map((x) => `<tr><td><a class="pil" href="${lnk(ano, x.r, x.k || (x.c ? 'c' : 's'))}">${ban(x.pais)}<b>${esc(x.nome)}</b></a></td>${posc(x.s)}${posc(x.c)}<td>${n((x.s ? x.s.v : 0) + (x.c ? x.c.v : 0))}</td></tr>`).join('')}</tbody></table></div><p class="mut">AB: abandono. DSQ: desclassificado. NL: não largou. Os pontos incluem pole e volta mais rápida.</p></section>`;
  }
  TELAS.piloto = (id) => {
    const p = P[id] || V[id]; if (!p) return '<p class="vazio">Piloto não encontrado. <a href="#pilotos"><u>Ver todos</u></a></p>';
    const i = FI[id] || {}, nas = i.nasc ? i.nasc.split('-').map(Number) : null, hj = new Date();
    const idade = nas ? hj.getFullYear() - nas[0] - ((hj.getMonth() + 1) * 100 + hj.getDate() < nas[1] * 100 + nas[2] ? 1 : 0) : null;
    let h = `<section class="perfil eq eq-${p.eq}">${gig(p)}<h1><span>${esc(p.nome)}</span>${esc(p.sob)}</h1><a class="inf" href="#equipes">${simbB(p.eq)}${esc(NEQ(p.eq))}${P[id] ? '' : ` (${A.ano})`}</a>${p.pais ? `<p class="inf">${ban(p.pais)}${esc(nomePais(p.pais))}</p>` : ''}</section>`;
    if (!P[id]) h += `<p class="mut">Não está no grid de ${D.ano}.</p>`;
    const r27 = P[id] ? provas27(id) : [], r26 = V[id] ? provas26(id) : [];
    if (r27.length) { const L = ordena(hoje().pil), k = L.findIndex((x) => x.id === id); h += temporada(D.ano, r27, k + 1, k < 0 ? 0 : L[k].pts); }
    h += `<section class="sec">${cab('Ficha')}<dl class="fatos est">${[['Nome completo', i.completo || `${p.nome} ${p.sob}`], ['Nascimento', nas ? `${String(nas[2]).padStart(2, '0')}/${String(nas[1]).padStart(2, '0')}/${nas[0]}` : '–'], ['Idade', idade ? `${idade} anos` : '–'], ['Cidade natal', i.cidade || '–']].map((x) => `<div><dt>${x[0]}</dt><dd>${esc(x[1])}</dd></div>`).join('')}</dl></section>`;
    if ((i.hist || []).length) h += `<section class="sec">${cab('Histórico na F2 e na F3')}<div class="rol mat" style="--x:0"><table><thead><tr><th>Ano</th><th>Pos.</th><th>Pts</th><th>Vitórias</th><th>Pódios</th></tr></thead><tbody>${i.hist.map((x) => `<tr><td><b>${x.cat}</b> ${x.ano}</td><td><i class="${x.pos === 1 ? 'o' : x.pos <= 3 ? 'pod' : ''}">${x.pos}º</i></td><td>${n(x.pts)}</td><td>${x.v}</td><td>${x.pod}</td></tr>`).join('')}</tbody></table></div><p class="mut">Campeonatos de 2022 a 2026. Vitórias e pódios somam Sprint e corrida principal.</p></section>`;
    else h += `<section class="sec">${cab('Histórico na F2 e na F3')}<p class="mut">Não correu na F2 nem na F3 de 2022 a 2026.</p></section>`;
    if (r26.length) h += temporada(A.ano, r26, A.pilotos.findIndex((x) => x.id === id) + 1, V[id].pts);
    return h;
  };

  // ---------- resultados de cada prova: #resultados/<ano>/<etapa>/<q|s|fs|c|fc|c2|fc2>
  const NS = { s: 'Sprint', c: 'Corrida principal', c2: '2ª corrida principal', q: 'Classificação', fs: 'Fluxo da Sprint', fc: 'Fluxo da corrida', fc2: 'Fluxo da 2ª corrida' }, lnk = (a, r, k) => `#resultados/${a}/${r}/${k}`;
  // quem trocou de equipe em 2026: [até a etapa, equipe, número]
  const TROCA26 = { bilinski: [12, 'dams', 8], montoya: [12, 'prema', 11] };
  const col26 = (r, k) => (k === 'c2' ? (r === 12 ? 24 : -1) : 2 * (r - 1) + (r > 12 ? 1 : 0) + (k === 's' ? 0 : 1));
  // [{ p: piloto, x: { p: posição ou sigla, P: pole, F: volta rápida, v: pontos } }] na ordem de chegada
  function prova(a, r, k) {
    let L;
    if (a === A.ano) {
      const c = col26(r, k); if (c < 0) return [];
      L = A.pilotos.map((q) => { const t = TROCA26[q.id], p = t && r <= t[0] ? { ...V[q.id], eq: t[1], num: t[2] } : V[q.id]; return { p, x: le1(((FI[q.id] || {}).r26 || [])[c], k === 's' ? PTS.s : r === 14 ? RED : PTS.c) }; });
    } else { const e = ET.find((x) => x.r === r); L = e && (e.res || {})[k] ? D.pilotos.map((p) => ({ p, x: um27(p.id, e, k) })) : []; }
    return L.filter((q) => q.x).sort((m, o) => (typeof m.x.p === 'number' ? m.x.p : 99) - (typeof o.x.p === 'number' ? o.x.p : 99));
  }
  const etapasDe = (a) => (a === A.ano ? A.etapas.map((e, i) => ({ ...e, r: i + 1 })) : ET);
  // classificação: uma ou mais sessões (grupos em Mônaco), com tempo e diferença
  function classif(a, e, ql) {
    const quem = (id) => { const t = TROCA26[id]; if (a !== A.ano) return P[id]; return t && e.r <= t[0] ? { ...V[id], eq: t[1], num: t[2] } : V[id]; };
    return ql.map(([t, L]) => `<section class="sec">${ql.length > 1 ? cab(t) : ''}<div>${L.filter((x) => quem(x[0])).map(([id, tp, df, vt], i) => { const p = quem(id); return `<a href="#piloto/${id}" class="lin eq eq-${p.eq}"><span class="p">${i + 1}</span>${nr(p)}<span class="nm"><b>${esc(p.nome)} ${esc(p.sob)}</b><span>${esc(NEQ(p.eq))}${vt ? ` · ${vt} voltas` : ''}</span></span><span class="pt tp${i ? '' : ' mel'}">${esc(tp || 'Sem tempo')}<span>${esc(df || '')}</span></span></a>`; }).join('')}</div></section>`).join('')
      + '<p class="mut">Ordem da sessão pelo melhor tempo, com a diferença para o primeiro. O grid pode mudar por punições, e na Sprint os dez primeiros largam em ordem invertida. Dados: cronometragem da FIA.</p>';
  }
  TELAS.resultados = (a0, r0, k0) => {
    const a = +a0 === A.ano || +a0 === D.ano ? +a0 : feitas.length ? D.ano : A.ano, es = etapasDe(a), tem = (e) => ['s', 'c', 'c2'].filter((k) => prova(a, e.r, k).length);
    const e = es.find((x) => x.r === +r0) || [...es].reverse().find((x) => tem(x).length) || es[0], ks = tem(e), ql = (QL[a] || {})[e.r], ab = [...(ql ? ['q'] : []), ...ks.flatMap((x) => [x, 'f' + x])], k = ab.includes(k0) ? k0 : ks[ks.length - 1] || ab[0];
    let h = `<h1>${esc(e.nome)} ${a}</h1><div class="ctl"><select id="etapa" aria-label="Etapa">${es.map((x) => `<option value="${x.r}"${x === e ? ' selected' : ''}>${x.r}. ${esc(x.nome)}</option>`).join('')}</select>${ab.length ? `<div class="chips">${ab.map((x) => `<a href="${lnk(a, e.r, x)}"${x === k ? ' aria-current="true"' : ''}>${NS[x]}</a>`).join('')}</div>` : ''}</div>`;
    if (!k) return h + `<p class="vazio">Os resultados entram aqui depois de cada prova${e.s ? `. Sprint em ${dia(e.s)} e corrida principal em ${dia(e.c)}/${a}` : ''}.</p>`;
    if (k === 'q') return h + classif(a, e, ql);
    if (k[0] === 'f') return h + `<div id="fluxo" data-ano="${a}" data-et="${e.r}" data-k="${k.slice(1)}"><p class="vazio">Carregando as voltas…</p></div>`;
    const L = prova(a, e.r, k), nm = (q) => (q ? `${esc(q.p.nome)} ${esc(q.p.sob)}` : '–'), prov = a === D.ano && e.res[k].prov, red = a === A.ano ? k === 'c' && e.r === 14 : e.res[k].red;
    h += `<dl class="fatos">${[['Vencedor', L[0]], ...(k === 's' ? [] : [['Pole', L.find((q) => q.x.P)]]), ['Volta mais rápida', L.find((q) => q.x.F)]].map(([t, q]) => `<div><dt>${t}</dt><dd>${nm(q)}${q ? `<br><small>${esc(NEQ(q.p.eq))}</small>` : ''}</dd></div>`).join('')}</dl>`;
    if (prov) h += '<p class="mut">Resultado provisório, aguardando a conferência nas duas fontes.</p>';
    h += `<div>${L.map(({ p, x }) => `<a href="#piloto/${p.id}" class="lin eq eq-${p.eq}${typeof x.p === 'number' ? '' : ' fora'}"><span class="p${typeof x.p === 'number' ? '' : ' sgl'}">${x.p}</span>${nr(p)}<span class="nm"><b>${esc(p.nome)} ${esc(p.sob)}</b><span>${esc(NEQ(p.eq))}${x.P ? ' · pole' : ''}${x.F ? ' · volta rápida' : ''}</span></span><span class="pt">${x.v ? `${n(x.v)}<span>${x.v === 1 ? 'pt' : 'pts'}</span>` : '<span>–</span>'}</span></a>`).join('')}</div>`;
    return h + `<p class="mut">${a === D.ano ? 'AB: fora da classificação da prova (abandono, desclassificação ou não largou).' : 'AB: abandono. DSQ: desclassificado. NL: não largou.'} Os pontos incluem pole e volta mais rápida.${red ? ' Corrida encurtada, com pontuação reduzida (19 para o vencedor).' : ''}</p>`;
  };

  const sigla = (p) => p.sig || (P[p.id] && P[p.id].sig) || p.sob.replace(/[^A-Za-zÀ-ú]/g, '').slice(0, 3).toUpperCase();
  // ---------- fluxo da corrida: posição de cada piloto volta a volta (voltas/<ano>-<etapa>-<s|c|c2>.json, igual ao da F1, 01/01/2027)
  const FLX = {};                                        // arquivos já lidos e pilotos escolhidos, por etapa
  let paraFluxo = () => {};
  async function fluxo() {
    paraFluxo();
    const cx = document.getElementById('fluxo'); if (!cx) return;
    const a = +cx.dataset.ano, k = cx.dataset.k, r = +cx.dataset.et, spr = k === 's', ch = `${a}-${r}-${k}`, rever = spr ? 'Rever Sprint' : 'Rever corrida';
    if (!FLX[ch]) {
      try { const r = await fetch(`voltas/${ch}.json`, { cache: 'no-cache' }); if (!r.ok) throw r.status; FLX[ch] = { d: await r.json() }; }
      catch (e) { if (cx.isConnected) cx.innerHTML = `<p class="vazio">${e === 404 ? `As posições volta a volta ${spr ? 'desta Sprint' : 'desta corrida'} ${a === A.ano ? 'não foram publicadas pela FIA' : 'ainda não foram publicadas. Elas costumam sair algumas horas depois da bandeirada'}.` : 'Não consegui carregar as voltas agora. Atualize a página em alguns minutos.'}</p>`; return; }
      if (!cx.isConnected) return;
    }
    const F = FLX[ch], d = F.d, N = d.voltas;
    // a FIA não publica o grid junto com as voltas: o gráfico começa no fim da volta 1 (o índice 0 repete a 1)
    const L = prova(a, r, k).filter((q) => d.pos[q.p.id]).map((q) => {
      const v = [d.pos[q.p.id].find(Boolean)];
      d.pos[q.p.id].forEach((p) => v.push(p || v[v.length - 1]));
      return { id: q.p.id, eq: q.p.eq, p: q.p, res: q.x.p, fim: typeof q.x.p === 'number' || q.x.p === 'DSQ' || v.length > N, v, pit: new Map(d.pit[q.p.id] || []) };
    });
    // retardatário que recebeu a bandeirada: a linha segue até o fim, na ordem de chegada na pista
    const cheg = L.filter((p) => p.fim).sort((x, y) => y.v.length - x.v.length || x.v[x.v.length - 1] - y.v[y.v.length - 1]);
    cheg.forEach((p, i) => { while (p.v.length <= N) p.v.push(i + 1); });
    const foraL = prova(a, r, k).filter((q) => !d.pos[q.p.id] && q.x.p !== 'NL').map((q) => q.p.sob);
    const visto = new Set();
    L.forEach((p) => { p.seg = visto.has(p.eq); visto.add(p.eq); });   // segundo carro da equipe: linha tracejada
    const podio = L.slice(0, 3).map((p) => p.id);
    F.sel = F.sel || new Set(podio);
    const nP = L.reduce((m, p) => Math.max(m, ...p.v), 1);
    const eqs = [...new Set(L.map((p) => p.eq))].sort((x, y) => NEQ(x).localeCompare(NEQ(y)));
    cx.innerHTML = `<div class="flx"><div class="fc"><select id="flq" aria-label="Pilotos em destaque"><option value="podio">${spr ? 'Três primeiros' : 'Pódio'}</option><option value="todos">Todos os pilotos</option>${eqs.map((e) => `<option value="${esc(e)}">${esc(NEQ(e))}</option>`).join('')}<option value="meu" hidden>Minha escolha</option></select>
      <button type="button" id="flr"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg><span>${rever}</span></button></div>
      <p class="fl" id="fll"></p>
      <div class="fg" id="flg" role="slider" tabindex="0" aria-label="Volta" aria-valuemin="1" aria-valuemax="${N}" aria-valuenow="${N}"></div>
      <div class="fp" role="group" aria-label="Escolha os pilotos">${L.map((p) => `<button type="button" class="eq eq-${esc(p.eq)}" data-p="${esc(p.id)}" title="${esc(p.p.nome)} ${esc(p.p.sob)}">${nr(p.p)}${esc(sigla(p.p))}</button>`).join('')}</div></div>
      <p class="leg"><span><i class="bol"></i>Parada nos boxes</span><span><b class="xis">×</b> Abandono</span><span><i class="trc"></i>Segundo carro da equipe</span></p>
      <p class="mut">Toque nos pilotos para destacar e arraste no gráfico para ver cada volta. É a posição na pista ao fim da volta, então uma punição pode deixar o resultado oficial diferente da chegada. ${foraL.length ? ` ${foraL.length === 1 ? 'Não completou' : 'Não completaram'} a volta 1: ${foraL.map(esc).join(', ').replace(/\.$/, '')}.` : ''} Dados: cronometragem da FIA.</p>`;
    const G = document.getElementById('flg'), leg = document.getElementById('fll'), flq = document.getElementById('flq'), bot = document.getElementById('flr');
    let W, H, X, Y, t = N, raf = 0;
    const passo = () => (N > 60 ? 10 : 5) * (W < 520 && N > 30 ? 2 : 1);
    const em = (p, x) => { const i = Math.min(Math.floor(x), p.v.length - 1), k = Math.min(i + 1, p.v.length - 1), f = Math.min(x, p.v.length - 1) - i; return p.v[i] + (p.v[k] - p.v[i]) * (f * f * (3 - 2 * f)); };
    const curva = (p) => { let s = `M${X(1)} ${Y(p.v[1])}`; for (let i = 2; i < p.v.length; i++) { const m = (X(i - 1) + X(i)) / 2; s += p.v[i] === p.v[i - 1] ? `H${X(i)}` : `C${m} ${Y(p.v[i - 1])} ${m} ${Y(p.v[i])} ${X(i)} ${Y(p.v[i])}`; } return s; };
    function monta() {
      W = G.clientWidth; if (!W) return;
      const e = 26, dir = 40, cima = 14, lin = W < 520 ? 22 : 25;
      H = cima + lin * (nP - 1) + 38;
      const rd = (v) => Math.round(v * 10) / 10;
      X = (v) => rd(e + 8 + (Math.max(v, 1) - 1) * (W - e - 8 - dir) / (N - 1)); Y = (p) => rd(cima + (p - 1) * lin);
      const ord = [...L].sort((x, y) => F.sel.has(x.id) - F.sel.has(y.id) || L.indexOf(y) - L.indexOf(x));
      let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><defs><clipPath id="flc"><rect x="0" y="0" height="${H}" width="${W}"/></clipPath></defs>`;
      for (let p = 1; p <= nP; p++) s += `<line class="gr" x1="${X(0)}" x2="${X(N)}" y1="${Y(p)}" y2="${Y(p)}"/><text class="ey" x="${e - 8}" y="${Y(p) + 4}">${p}</text>`;
      const q = passo(); let vs = [1]; for (let v = q; v < N - q * .45; v += q) vs.push(v); vs.push(N);
      s += vs.map((v) => `<text class="ex" x="${X(v)}" y="${H - 8}">${v}</text>`).join('') + '<g clip-path="url(#flc)">';
      for (const p of ord) {
        const on = F.sel.has(p.id);
        s += `<g class="eq eq-${esc(p.eq)} ${on ? 'on' : 'off'}"><path class="ln${p.seg ? ' sg' : ''}" d="${curva(p)}"/>`;
        if (on) {
          for (const [v] of p.pit) if (v < p.v.length) s += `<circle cx="${X(v)}" cy="${Y(p.v[v])}" r="${W < 520 ? 4 : 5}"/>`;
          if (!p.fim) s += `<text class="fx" x="${X(p.v.length - 1)}" y="${Y(p.v[p.v.length - 1]) + 6}">×</text>`;
        }
        s += '</g>';
      }
      s += '</g><line class="cur" id="flv" y1="4" y2="' + (H - 26) + '"/>';
      for (const p of ord) if (F.sel.has(p.id)) s += `<g class="eq eq-${esc(p.eq)} cab" data-c="${esc(p.id)}"><rect x="0" y="-10" width="30" height="20" rx="5"/><text x="15" y="0">${esc(p.p.num)}</text></g>`;
      G.innerHTML = s + '</svg>';
      G.parentElement.querySelectorAll('[data-p]').forEach((b) => b.setAttribute('aria-pressed', F.sel.has(b.dataset.p)));
      const S = [...F.sel].sort().join(), ig = (l) => [...l].sort().join() === S;
      flq.value = ig(podio) ? 'podio' : F.sel.size === L.length ? 'todos' : eqs.find((x) => ig(L.filter((p) => p.eq === x).map((p) => p.id))) || 'meu';
      poe(t);
    }
    function poe(x, correndo) {
      t = Math.max(1, Math.min(N, x));
      const v = Math.round(correndo ? Math.floor(t) : t), fim = t === N;
      G.querySelector('#flc rect').setAttribute('width', correndo ? X(t) : W);
      const cur = G.querySelector('#flv'); cur.setAttribute('x1', X(t)); cur.setAttribute('x2', X(t)); cur.style.display = fim ? 'none' : '';
      G.querySelectorAll('[data-c]').forEach((g) => {
        const p = L.find((y) => y.id === g.dataset.c), fora = !p.fim && t > p.v.length - 1;
        g.style.display = fora ? 'none' : '';
        g.setAttribute('transform', `translate(${Math.min(X(t) + 7, W - 31)} ${Y(em(p, t))})`);
      });
      const on = L.filter((p) => F.sel.has(p.id)).map((p) => ({ p, q: v < p.v.length ? p.v[v] : 99 })).sort((x, y) => x.q - y.q).slice(0, 4);
      const txt = on.map(({ p, q }) => { const s = p.pit.get(v); return `<span><b>${q === 99 ? 'Fora' : q + 'º'}</b> ${esc(sigla(p.p))}${p.pit.has(v) ? ` <small>parou${s && s < 120 ? ` (${n(s)} s nos boxes)` : ''}</small>` : ''}${v === N && p.res !== q && q !== 99 ? ` <small>(${typeof p.res === 'number' ? p.res + 'º' : esc(p.res)} no resultado)</small>` : ''}</span>`; }).join('');
      leg.innerHTML = `<strong>${v === N ? 'Chegada' : `Volta ${v}`}</strong>${txt || '<span class="mut">Nenhum piloto escolhido</span>'}`;
      G.setAttribute('aria-valuenow', v);
      G.setAttribute('aria-valuetext', `Volta ${v}: ${on.map(({ p, q }) => `${p.p.sob} ${q === 99 ? 'fora' : q + 'º'}`).join(', ')}`);
    }
    const para = () => { cancelAnimationFrame(raf); raf = 0; bot.querySelector('span').textContent = rever; bot.querySelector('path').setAttribute('d', 'M8 5v14l11-7z'); if (G.isConnected && X) poe(Math.round(t)); };
    bot.addEventListener('click', () => {
      if (raf) { para(); return; }
      bot.querySelector('span').textContent = 'Pausar'; bot.querySelector('path').setAttribute('d', 'M7 5h4v14H7zM13 5h4v14h-4z');
      let ant = 0, x = t >= N ? 1 : t;
      const anda = (ms) => { if (!G.isConnected) return; if (ant) x += Math.min(ms - ant, 100) / 1000 * N / (spr ? 8 : 12); ant = ms; if (x >= N) { t = N; para(); return; } poe(x, true); raf = requestAnimationFrame(anda); };   // a corrida inteira em 12 s, a Sprint em 8 s
      raf = requestAnimationFrame(anda);
    });
    flq.addEventListener('change', () => { const v = flq.value; F.sel = new Set(v === 'podio' ? podio : L.filter((p) => v === 'todos' || p.eq === v).map((p) => p.id)); monta(); });
    cx.querySelector('.fp').addEventListener('click', (e) => { const b = e.target.closest('[data-p]'); if (!b) return; F.sel.has(b.dataset.p) ? F.sel.delete(b.dataset.p) : F.sel.add(b.dataset.p); monta(); });
    const aqui = (e) => { if (raf) para(); poe(Math.round(1 + (e.clientX - G.getBoundingClientRect().left - X(1)) / (X(N) - X(1)) * (N - 1))); };
    let dedo = false;
    G.addEventListener('pointerdown', (e) => { dedo = true; if (e.pointerType !== 'mouse') try { G.setPointerCapture(e.pointerId); } catch (x) {} aqui(e); });
    G.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' ? !raf : dedo) aqui(e); });
    G.addEventListener('pointerup', () => { dedo = false; });
    G.addEventListener('pointercancel', () => { dedo = false; });
    G.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && !raf) poe(N); });
    G.addEventListener('keydown', (e) => { const k = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -10, PageUp: 10, Home: -N, End: N }[e.key]; if (!k) return; e.preventDefault(); if (raf) para(); poe(Math.round(t) + k); });
    const ro = new ResizeObserver(() => { if (G.clientWidth && G.clientWidth !== W) monta(); });
    ro.observe(G);
    paraFluxo = () => { cancelAnimationFrame(raf); raf = 0; ro.disconnect(); };
    monta();
  }

  // ---------- início: próxima etapa, campeões, última corrida, líderes e o que vem depois, como na F1
  TELAS.inicio = () => {
    let h = ''; const sem = (s) => new Date(s + 'T12:00:00Z').toLocaleDateString('pt-BR', { weekday: 'short', timeZone: 'UTC' }).replace('.', ''), L27 = ordena(hoje().pil), tem = feitas.length > 0, a = tem ? D.ano : A.ano;
    const cab2 = (t, l, r) => `<header><h2>${t}</h2><a href="${l}">${r} →</a></header>`;
    if (PROX) {
      const hj = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' }), dd = Math.round((new Date(PROX.s) - new Date(hj)) / 864e5);
      h += `<section class="prox"><div><p class="dt">${dd > 0 ? 'Próxima etapa' : 'Etapa em andamento'} · ${PROX.r} de ${ET.length} · ${D.ano}</p><h1>${ban(PROX.pais)}${esc(PROX.nome)}</h1><p>${esc(PROX.cidade)}<br><span class="mut">${dia(PROX.s)} e ${dia(PROX.c)}/${D.ano}</span></p>${dd > 0 ? `<div class="conta"><div><b>${dd}</b><span>${dd === 1 ? 'dia' : 'dias'}</span></div></div>` : ''}</div>
        <div class="pista" style="--t:url(../f1/circuitos/${PROX.tracado}.svg)" role="img" aria-label="Traçado de ${esc(PROX.cidade)}"></div>
        <ul class="sess">${[['Sprint', PROX.s], ['Corrida principal', PROX.c]].map((x) => `<li><span>${x[0]}</span><span>${sem(x[1])} ${dia(x[1])}</span><b>a definir</b></li>`).join('')}</ul></section>`;
    }
    if (!tem) {
      const c = V[A.pilotos[0].id], e = A.equipes[0], q = D.equipes.find((x) => x.curto === e.nome), vit = provas26(c.id).reduce((s, x) => s + (x.s && x.s.p === 1) + (x.c && x.c.p === 1), 0);
      h += `<section class="sec">${cab(`Campeões de ${A.ano}`)}<div class="camp2">${cartao(c, `<b>${n(c.pts)}</b> pts · ${vit} vitórias`, 'Campeão de pilotos')}
        <a class="cp eq eq-${q.id}" href="#equipes"><p class="tit">Campeã de equipes</p><div class="n2">${esc(q.nome)}</div><img class="lge" src="simbolos/${q.id}-logo.png" alt="Logo ${esc(q.nome)}"><div class="pp"><b>${n(e.pts)}</b> pts</div></a></div></section>`;
    }
    const ult = tem ? feitas[feitas.length - 1] : null, pod = tem ? real(ult).o.slice(0, 3).map((i) => P[i]) : [1, 2, 3].map((k) => V[A.pilotos.find((p) => parseInt(((FI[p.id] || {}).r26 || [])[28], 10) === k)?.id]);
    if (pod.every(Boolean)) h += `<section class="sec">${cab2(`Última corrida: ${tem ? `${ult.k === 's' ? 'Sprint, ' : ''}${esc(ult.e.nome)}${real(ult).prov ? ' (provisório)' : ''}` : `${A.etapas[13].nome} ${A.ano}`}`, tem ? lnk(D.ano, ult.e.r, ult.k) : lnk(A.ano, 14, 'c'), 'Resultado')}<ol class="podio">${pod.map((p, k) => `<li>${cartao(p, k ? '&nbsp;' : 'Vencedor', '', k + 1)}</li>`).join('')}</ol></section>`;
    const lin = (k, hr, cls, ic, t, sub, pts, max) => `<${hr ? `a href="${hr}"` : 'div'} class="lin eq ${cls}"><span class="p">${k + 1}</span>${ic}<span class="nm"><b>${esc(t)}</b><span>${esc(sub)}</span><i style="--w:${pts / max * 100}%"></i></span><span class="pt">${n(pts)}<span>pts</span></span></${hr ? 'a' : 'div'}>`;
    const Lp = tem ? L27.slice(0, 6).map((x) => ({ ...P[x.id], pts: x.pts })) : A.pilotos.slice(0, 6).map((p) => V[p.id]);
    const Le = (tem ? ordena(hoje().eq).map((x) => [E[x.id], x.pts]) : A.equipes.map((x) => [D.equipes.find((q) => q.curto === x.nome), x.pts])).slice(0, 6);
    const dup = (id) => (tem ? GRID.filter((p) => p.eq === id).map((p) => p.sob) : A.pilotos.filter((p) => p.time === id).map((p) => p.sob)).slice(0, 2).join(' · ');
    h += `<div class="duas"><section class="sec">${cab2(`Pilotos ${a}`, '#classificacao/pilotos', 'Tabela completa')}<div>${Lp.map((p, k) => lin(k, `#piloto/${p.id}`, `eq-${p.eq}`, nr(p), `${p.nome} ${p.sob}`, NEQ(p.eq), p.pts, Lp[0].pts || 1)).join('')}</div></section>
      <section class="sec">${cab2(`Equipes ${a}`, '#classificacao/equipes', 'Tabela completa')}<div>${Le.map(([e, pts], k) => lin(k, '', `e eq-${e.id}`, sgq(e), e.nome, dup(e.id), pts, Le[0][1] || 1)).join('')}</div></section></div>`;
    const dep = PROX ? ET.filter((e) => e.r > PROX.r).slice(0, 4) : [];
    if (dep.length) h += `<section class="sec">${cab2('Depois dela', '#calendario', 'Calendário')}<div class="cal">${dep.map(etapa).join('')}</div></section>`;
    return h;
  };

  // ---------- navegação e cliques
  const MENU = [['inicio', 'Início'], ['calendario', 'Calendário'], ['resultados', 'Resultados'], ['classificacao', 'Classificação'], ['pilotos', 'Pilotos'], ['equipes', 'Equipes'], ['simulador', 'Simulador']], LOGIN = document.getElementById('entrar');
  tela.addEventListener('error', (e) => { const i = e.target; if (i.dataset && i.dataset.s) i.replaceWith(i.dataset.s); else if (i.classList && i.classList.contains('lgf')) i.remove(); }, true);   // logo que não abriu vira a sigla
  const marca = () => tela.querySelectorAll('[data-tipo]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.tipo === SIM.tipo));
  function simula() {
    const cx = document.getElementById('sim'); LOGIN.hidden = true; if (LOGIN.parentNode !== document.body) document.body.appendChild(LOGIN);
    if (cx) { cx.innerHTML = cx.dataset.m === 'titulo' ? titulo() : palpites(); const v = document.getElementById('vaga-login'); if (v && window.LOGIN) { v.appendChild(LOGIN); LOGIN.hidden = false; } }
    marca();
  }
  let primeira = true;
  function desenha() {
    const [v0, arg, ...mais] = location.hash.slice(1).split('/'), v = TELAS[v0] ? v0 : 'inicio';
    const at = v === 'piloto' ? 'pilotos' : v; tela.innerHTML = TELAS[v](arg, ...mais); const anoR = +arg || (feitas.length ? D.ano : A.ano);
    const mn = document.getElementById('menu'); mn.innerHTML = MENU.map((m) => `<a href="#${m[0]}"${m[0] === at ? ' aria-current="page"' : ''}>${m[1]}</a>`).join('');
    const c = mn.querySelector('[aria-current]'); mn.scrollLeft = c.offsetLeft - (mn.clientWidth - c.offsetWidth) / 2;
    document.getElementById('anos').innerHTML = ['classificacao', 'pilotos', 'resultados'].includes(v) ? [D.anterior.ano, D.ano].map((a) => `<button type="button" data-ano="${a}" aria-pressed="${a === (v === 'pilotos' ? ANOP : v === 'resultados' ? anoR : ANO)}">${a}</button>`).join('') : '';
    document.title = `${v === 'piloto' && (P[arg] || V[arg]) ? (P[arg] || V[arg]).sob : MENU.find((m) => m[0] === at)[1]} · Fórmula 2 · Tabelas e simuladores`;
    if (!primeira) { window.scrollTo(0, 0); tela.focus({ preventScroll: true }); } primeira = false; simula(); fluxo();
    const ch = tela.querySelector('.ctl .chips [aria-current]'); if (ch) { const q = ch.parentElement; q.scrollLeft = ch.offsetLeft - q.offsetLeft - (q.clientWidth - ch.offsetWidth) / 2; }
  }
  document.getElementById('anos').addEventListener('click', (e) => { const b = e.target.closest('[data-ano]'); if (b) { if (location.hash.startsWith('#resultados')) { location.hash = `#resultados/${b.dataset.ano}`; return; } if (location.hash.startsWith('#pilotos')) ANOP = +b.dataset.ano; else ANO = +b.dataset.ano; desenha(); } });
  tela.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b || b.closest('#entrar,#fluxo')) return; const d = b.dataset;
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
    if (e.target.id === 'etapa') { const a = document.querySelector('#anos [aria-pressed=true]').dataset.ano, k = location.hash.split('/')[3]; location.hash = `#resultados/${a}/${e.target.value}${k ? '/' + k : ''}`; return; }
    if (e.target.id === 'prova') { SIM.prova = e.target.value; simula(); }
    const k = e.target.dataset.x; if (k) { const pal = le(), p = abertas.find((q) => q.id === SIM.prova), x = de(pal, p); x[k] = e.target.value || null; pal[p.id] = x; SIM.sorteado = false; grava(pal); simula(); }
  });
  const tipoDoLink = () => { const m = location.hash.match(/^#classificacao\/(pilotos|equipes)/); if (m) SIM.tipo = m[1] === 'equipes' ? 'eq' : 'pil'; };
  window.addEventListener('hashchange', () => { tipoDoLink(); desenha(); }); tipoDoLink();
  document.getElementById('rod').textContent = `Dados de ${D.gerado}. Classificação de ${D.anterior.ano}: final. Equipes, pilotos e calendário: temporada ${D.ano}.${feitas.length ? ' Resultados: FIA e Wikipedia.' : ''}`;
  if (window.LOGIN) { window.PALPITES = { simulador: 'f2', chaves: [LS], ancora: '#entrar > i' }; const s = document.createElement('script'); s.src = '../comum/palpites.js'; document.body.appendChild(s); }
  else window.palpiteSemSalvar = () => Object.keys(le()).length > 0;
  desenha();
})();
