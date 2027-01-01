/* Página da Fórmula 1 (25/12/2026). Lê dados.json (scripts/atualiza_f1.py) e desenha as telas pelo endereço:
   #inicio  #calendario  #resultados/2026/21/corrida (ou /fluxo, /fluxo-sprint)  #classificacao/pilotos|equipes|corridas  #simulador/palpites|titulo  #pilotos  #piloto/<id>  #equipes  #equipe/<id> */
(async function () {
  const tela = document.getElementById('tela');
  let D;
  try { const r = await fetch('dados.json', { cache: 'no-cache' }); if (!r.ok) throw 0; D = await r.json(); }
  catch (e) { tela.innerHTML = '<p class="vazio">Não consegui carregar os dados agora. Atualize a página em alguns minutos.</p>'; return; }

  // desenho oficial do número de cada piloto (scripts/baixa_numeros_f1.py); sem desenho, fica a letra da equipe
  let NUM = {};
  try { const r = await fetch('numeros/indice.json', { cache: 'no-cache' }); if (r.ok) NUM = await r.json(); } catch (e) {}

  const TZ = 'America/Sao_Paulo';
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const n = (v) => Number(v || 0).toLocaleString('pt-BR');
  const pl = (q, s, p) => `${n(q)} ${q === 1 ? s : p}`;
  const T = D.temporadas, ANOS = Object.keys(T).map(Number).sort();
  const P = D.pilotos;
  const agora = () => Date.now();
  const temHora = (s) => s && s.includes('T');
  const dt = (s) => new Date(temHora(s) ? s : s + 'T12:00:00Z');
  const fmt = (s, o) => new Intl.DateTimeFormat('pt-BR', { timeZone: TZ, ...o }).format(dt(s));
  const dia = (s) => fmt(s, { day: '2-digit', month: '2-digit' });
  const semana = (s) => fmt(s, { weekday: 'short' }).replace('.', '');
  const hora = (s) => { if (!temHora(s)) return 'a definir'; const [h, m] = fmt(s, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).split(':'); return `${+h}h${m === '00' ? '' : m}`; };
  const nomePais = (() => { let f; try { f = new Intl.DisplayNames(['pt-BR'], { type: 'region' }); } catch (e) {} return (c) => (f ? f.of(c.toUpperCase()) : c.toUpperCase()); })();
  const SESS = { tl1: 'Treino livre 1', tl2: 'Treino livre 2', tl3: 'Treino livre 3', qsprint: 'Classificação da Sprint', sprint: 'Sprint', quali: 'Classificação', corrida: 'Corrida' };
  const DUR = { corrida: 3, sprint: 1, quali: 1.2, qsprint: 1, tl1: 1, tl2: 1, tl3: 1 };

  const feita = (c) => !!(c.res && c.res.corrida);
  const pendentes = ANOS.flatMap((a) => T[a].corridas.filter((c) => !feita(c) && +dt(c.corrida) + 4 * 36e5 > agora()).map((c) => ({ ...c, ano: a })));
  const PROX = pendentes[0] || null;
  const COMRES = [...ANOS].reverse().find((a) => T[a].feitas) || ANOS[0];
  let anoEscolhido = null;                               // vazio = cada tela usa a temporada que faz mais sentido
  const anoDe = (v) => anoEscolhido || (['calendario', 'simulador'].includes(v) && PROX ? PROX.ano : COMRES);

  const pil = (id) => P[id] || { nome: '', sobrenome: id, sigla: '', pais: 'un' };
  const eqDe = (a, id) => T[a].equipes.find((e) => e.id === id);
  const pilDe = (a, id) => T[a].pilotos.find((p) => p.id === id);
  const nomeEq = (a, id) => { const e = eqDe(a, id); return e ? e.nome : id; };
  const ban = (c) => `<img class="ban" src="bandeiras/${esc(c)}.svg" alt="${esc(nomePais(c))}" width="24" height="18" loading="lazy">`;
  const arte = (id, num) => (NUM[`${id}-${num}`] ? `numeros/${esc(id)}-${esc(num)}.webp` : '');
  const nr = (id, num, eq) => { const u = arte(id, num); return `<span class="nr eq eq-${esc(eq)}">${u ? `<i role="img" aria-label="${esc(num)}" style="--u:url(${u})"></i>` : `<b>${esc(num)}</b>`}</span>`; };
  const gig = (p) => { const u = arte(p.id, p.num); return u ? `<img class="gig art" src="${u}" alt="Número ${esc(p.num)}" style="--r:${NUM[`${p.id}-${p.num}`]}">` : `<span class="gig" aria-label="Número ${esc(p.num)}">${esc(p.num)}</span>`; };
  // nos cartões coloridos, sem caixinha: quem sumiria na cor da própria equipe usa a versão clara
  const CLARO_CARTAO = ['alpine', 'mercedes', 'williams', 'aston-martin', 'racing-bulls', 'haas', 'audi', 'mclaren'];
  const simb = (eq) => `<span class="simb livre"><img src="simbolos/${esc(eq)}${CLARO_CARTAO.includes(eq) ? '-claro' : ''}.png" alt="" onerror="this.remove()"></span>`;
  // sem caixinha, para listas e tabelas de fundo escuro (logos pretos têm versão clara)
  const CLARO = ['mercedes', 'williams', 'aston-martin', 'racing-bulls'];
  const simbL = (eq) => `<span class="simb livre"><img src="simbolos/${esc(eq)}${CLARO.includes(eq) ? '-claro' : ''}.png" alt="" onerror="this.remove()"></span>`;
  const logo = (eq, nome) => `<img src="logos/${esc(eq)}.png" alt="Logo ${esc(nome)}" onerror="this.remove()">`;
  const pista = (c) => `<div class="pista" style="--t:url(circuitos/${esc(c.tracado)}.svg)" role="img" aria-label="Traçado de ${esc(c.circ)}"></div>`;
  const cab = (t, link, rot) => `<header><h2>${t}</h2>${link ? `<a href="${link}">${rot} →</a>` : ''}</header>`;
  const sess = (c) => Object.entries({ ...c.sessoes, corrida: c.corrida }).sort((a, b) => dt(a[1]) - dt(b[1]));
  const datas = (c) => { const s = sess(c), a = dia(s[0][1]), b = dia(s[s.length - 1][1]); return a === b ? a : a.slice(3) === b.slice(3) ? `${a.slice(0, 2)} a ${b}` : `${a} a ${b}`; };
  const link = (a, c, s) => `#resultados/${a}/${c.r}/${s || 'corrida'}`;

  // cartão de piloto (número com a letra e a cor da equipe; foto se houver em fotos/)
  function cartao(a, p, meio, topo) {
    const i = pil(p.id);
    const f = i.foto ? `<img class="foto" src="fotos/${esc(i.foto)}" alt="${esc(i.completo)}">` : '';
    return `<a class="cp eq eq-${esc(p.eq)}${f ? ' cf' : ''}" href="#piloto/${esc(p.id)}">
      ${topo || ''}<div class="alto"><div><div class="n1">${esc(i.nome)}</div><div class="n2">${esc(i.sobrenome)}</div><div class="eqn">${esc(nomeEq(a, p.eq))}</div></div>${topo ? '' : simb(p.eq, '')}</div>
      ${topo ? '' : ban(i.pais)}${f}${gig(p)}<div class="pp">${meio}</div></a>`;
  }
  const linhaP = (a, p, max) => `<a class="lin eq eq-${esc(p.eq)}" href="#piloto/${esc(p.id)}"><span class="p">${p.pos || '–'}</span>${nr(p.id, p.num, p.eq)}
    <span class="nm"><b>${esc(pil(p.id).nome)} ${esc(pil(p.id).sobrenome)}</b><span>${esc(nomeEq(a, p.eq))}</span><i style="--w:${max ? Math.max(p.pts / max * 100, p.pts ? 1 : 0) : 0}%"></i></span>
    <span class="pt">${n(p.pts)}<span>${mov(p)}</span></span></a>`;
  const linhaE = (a, e, max) => `<a class="lin e eq eq-${esc(e.id)}" href="#equipe/${esc(e.id)}"><span class="p">${e.pos || '–'}</span>${simbL(e.id)}
    <span class="nm"><b>${esc(e.nome)}</b><span>${e.pilotos.map((d) => esc(pil(d).sobrenome)).join(' · ')}</span><i style="--w:${max ? Math.max(e.pts / max * 100, e.pts ? 1 : 0) : 0}%"></i></span>
    <span class="pt">${n(e.pts)}<span>${mov(e)}</span></span></a>`;
  const mov = (x) => (x.mov > 0 ? `<b class="sobe" title="Subiu na última etapa">▲ ${x.mov}</b>` : x.mov < 0 ? `<b class="desce" title="Caiu na última etapa">▼ ${-x.mov}</b>` : 'pts');
  const naoComecou = (a) => { const c = T[a].corridas[0]; return `<p class="vazio">A temporada ${a} ainda não começou. A primeira corrida é o GP: ${esc(c.nome)}, em ${dia(c.corrida)}, às ${hora(c.corrida)}. Para ver os números de ${COMRES}, troque o ano no topo.</p>`; };

  // ---------- telas
  const TELAS = {};
  TELAS.inicio = () => {
    let h = '';
    if (PROX) {
      h += `<section class="prox"><div><p class="dt">Próxima corrida · etapa ${PROX.r} de ${T[PROX.ano].corridas.length} · ${PROX.ano}</p>
        <h1>${ban(PROX.pais)}${esc(PROX.nome)}</h1><p>${esc(PROX.circ)}<br><span class="mut">${datas(PROX)}/${PROX.ano}</span> ${PROX.sprint ? '<span class="selo">Sprint</span>' : ''}</p>
        <div class="conta" id="conta" role="timer" aria-label="Contagem regressiva"></div></div>${pista(PROX)}<ul class="sess">${sessoes(PROX)}</ul></section>`;
    }
    const a = COMRES, t = T[a];
    if (t.feitas) {
      if (t.encerrada) {
        const c = t.pilotos[0], e = t.equipes[0];
        h += `<section class="sec">${cab(`Campeões de ${a}`)}<div class="camp">${cartao(a, c, `<b>${n(c.pts)}</b> pts · ${pl(c.vit, 'vitória', 'vitórias')}`, `<p class="tit">Campeão de pilotos</p>`)}
          <a class="cp eq eq-${esc(e.id)}" href="#equipe/${esc(e.id)}"><p class="tit">Campeã de construtores</p><div class="n2">${esc(e.nome)}</div><div class="lg">${logo(e.id, e.nome)}</div><div class="pp"><b>${n(e.pts)}</b> pts<br>${pl(e.vit, 'vitória', 'vitórias')}</div></a></div></section>`;
      }
      const u = [...t.corridas].reverse().find(feita);
      h += `<section class="sec">${cab(`Última corrida: ${esc(u.nome)}`, link(a, u), 'Resultado')}<ol class="podio">${u.res.corrida.slice(0, 3).map((r) =>
        `<li>${cartao(a, { id: r[1], eq: r[2], num: r[3] }, esc(r[0] === 1 ? 'Vencedor' : r[5]), `<div class="alto"><span class="lug">${r[0]}º</span>${simb(r[2], '')}</div>`)}</li>`).join('')}</ol></section>`;
      h += `<div class="duas"><section class="sec">${cab('Pilotos', '#classificacao/pilotos', 'Tabela completa')}<div>${t.pilotos.slice(0, 6).map((p) => linhaP(a, p, t.pilotos[0].pts)).join('')}</div></section>
        <section class="sec">${cab('Construtores', '#classificacao/equipes', 'Tabela completa')}<div>${t.equipes.slice(0, 6).map((e) => linhaE(a, e, t.equipes[0].pts)).join('')}</div></section></div>`;
    }
    if (pendentes.length > 1) h += `<section class="sec">${cab('Depois dela', '#calendario', 'Calendário')}<div class="cal">${pendentes.slice(1, 5).map((c) => gpc(c.ano, c)).join('')}</div></section>`;
    return h;
  };
  const sessoes = (c) => sess(c).map(([k, s]) => `<li class="${k === 'corrida' ? 'gp' : ''}${+dt(s) + DUR[k] * 36e5 < agora() ? ' ja' : ''}"><span>${SESS[k]}</span><span>${semana(s)} ${dia(s)}</span><span class="h nu">${hora(s)}</span></li>`).join('');

  function gpc(a, c) {
    const ok = feita(c), seg = PROX && PROX.ano === a && PROX.r === c.r;
    const top = ok ? `<ol class="res3">${c.res.corrida.slice(0, 3).map((r) => `<li><em>${r[0]}</em>${nr(r[1], r[3], r[2])}${esc(pil(r[1]).sigla)}</li>`).join('')}</ol>`
      : `<p class="mut">Corrida às ${hora(c.corrida)}<br>${esc(c.cidade)}</p>`;
    return `<a class="gpc${seg ? ' seg' : ''}" href="${link(a, c)}"><div class="et"><span>Etapa ${c.r}</span><span>${c.sprint ? '<span class="selo">Sprint</span>' : ''}</span></div>
      <h2>${ban(c.pais)}${esc(c.nome)}</h2><p class="dd">${datas(c)}</p>${top}${pista(c)}</a>`;
  }
  TELAS.calendario = (a) => `<h1>Calendário ${a}</h1><div class="cal">${T[a].corridas.map((c) => gpc(a, c)).join('')}</div>`;

  TELAS.resultados = (a, [ano, et, s]) => {
    if (T[ano]) a = +ano;
    const t = T[a];
    const c = t.corridas.find((x) => String(x.r) === et) || [...t.corridas].reverse().find(feita) || t.corridas[0];
    const tem = ['corrida', 'quali', 'sprint', 'qsprint', 'tl3', 'tl2', 'tl1'].filter((k) => c.res && c.res[k]);
    if (tem[0] === 'corrida') tem.splice(1, 0, 'fluxo');
    if (tem.includes('sprint')) tem.splice(tem.indexOf('sprint') + 1, 0, 'fluxo-sprint');
    if (!tem.includes(s)) s = tem[0];
    let h = `<h1>${esc(c.nome)} ${a}</h1><div class="ctl"><select id="etapa" aria-label="Etapa">${t.corridas.map((x) => `<option value="${x.r}"${x === c ? ' selected' : ''}>${x.r}. ${esc(x.nome)}</option>`).join('')}</select>
      ${tem.length ? `<div class="chips">${tem.map((k) => `<a href="${link(a, c, k)}"${k === s ? ' aria-current="true"' : ''}>${k === 'fluxo' ? 'Fluxo da corrida' : k === 'fluxo-sprint' ? 'Fluxo da Sprint' : SESS[k]}</a>`).join('')}</div>` : ''}</div>`;
    if (s && s.startsWith('fluxo')) h += `<div id="fluxo" data-tipo="${s === 'fluxo' ? 'corrida' : 'sprint'}" data-ano="${a}" data-et="${c.r}"><p class="vazio">Carregando…</p></div>`;
    else if (s) {
      if (s === 'corrida') {
        const f = [];
        const g = c.res.corrida[0], q = (id) => esc(`${pil(id).nome} ${pil(id).sobrenome}`);
        f.push(['Vencedor', q(g[1]), g[5]]);
        if (c.pole) f.push(['Largou em 1º', q(c.pole[0]), c.pole[2]]);
        if (c.vmr) f.push(['Volta mais rápida', q(c.vmr[0]), `${c.vmr[2]} na volta ${c.vmr[3]}`]);
        if (c.dia) f.push(['Piloto do dia', q(c.dia[0]), c.dia[1] ? `${n(c.dia[1])}% dos votos` : '']);
        h += `<dl class="fatos">${f.map((x) => `<div><dt>${x[0]}</dt><dd>${x[1]}<br><small>${esc(x[2])}</small></dd></div>`).join('')}</dl>`;
      }
      h += `<div class="rol">${tabela(a, c, s)}</div>`;
    } else h += '<p class="vazio">Os resultados entram aqui depois de cada sessão.</p>';
    h += `<section class="sec">${cab('A pista e os horários')}<div class="prox">
      <dl class="fatos">${[['Circuito', c.circ], ['Extensão', `${n(c.km)} km`], ['Curvas', c.curvas], ['Voltas', c.voltas], ['Distância', `${n(c.dist)} km`], ['Tipo', c.rua ? 'Circuito de rua' : 'Autódromo']].map((x) => `<div><dt>${x[0]}</dt><dd>${esc(x[1])}</dd></div>`).join('')}</dl>
      ${pista(c)}<ul class="sess">${sessoes(c)}</ul></div></section>`;
    return h;
  };

  // ---------- fluxo da corrida: posição de cada piloto volta a volta (voltas/<ano>-<etapa>.json, 25/12/2026)
  const FLX = {};                                        // arquivos já lidos e pilotos escolhidos, por etapa
  let paraFluxo = () => {};
  async function fluxo() {
    paraFluxo();
    const cx = document.getElementById('fluxo'); if (!cx) return;
    const a = +cx.dataset.ano, c = T[a].corridas.find((x) => String(x.r) === cx.dataset.et), spr = cx.dataset.tipo === 'sprint', ch = `${a}-${c.r}${spr ? '-sprint' : ''}`, rever = spr ? 'Rever Sprint' : 'Rever corrida';
    if (!FLX[ch]) {
      try { const r = await fetch(`voltas/${ch}.json`, { cache: 'no-cache' }); if (!r.ok) throw r.status; FLX[ch] = { d: await r.json() }; }
      catch (e) { if (cx.isConnected) cx.innerHTML = `<p class="vazio">${e === 404 ? `As posições volta a volta ${spr ? 'desta Sprint' : 'desta corrida'} ainda não foram publicadas. Elas costumam sair algumas horas depois da bandeirada.` : 'Não consegui carregar as voltas agora. Atualize a página em alguns minutos.'}</p>`; return; }
      if (!cx.isConnected) return;
    }
    const F = FLX[ch], d = F.d, N = d.voltas, R = c.res[cx.dataset.tipo];
    // linha de cada piloto: índice 0 é o grid; quem largou dos boxes ou sem posição vai para o fim
    const grid = R.map((r) => [r[1], typeof r[6] === 'number' && r[6] ? r[6] : 99]).sort((x, y) => x[1] - y[1]).map((x) => x[0]);
    const L = R.filter((r) => d.pos[r[1]]).map((r) => {
      const v = [grid.indexOf(r[1]) + 1];
      d.pos[r[1]].forEach((p) => v.push(p || v[v.length - 1]));
      return { id: r[1], eq: r[2], num: r[3], res: r[0], fim: typeof r[0] === 'number' || r[0] === 'DSQ', v, pit: new Map(d.pit[r[1]] || []) };
    });
    // retardatário que recebeu a bandeirada: a linha segue até o fim, na ordem de chegada na pista
    const cheg = L.filter((p) => p.fim).sort((x, y) => y.v.length - x.v.length || x.v[x.v.length - 1] - y.v[y.v.length - 1]);
    cheg.forEach((p, i) => { while (p.v.length <= N) p.v.push(i + 1); });
    const visto = new Set();
    L.forEach((p) => { p.seg = visto.has(p.eq); visto.add(p.eq); });   // segundo carro da equipe: linha tracejada
    const podio = L.slice(0, 3).map((p) => p.id);
    F.sel = F.sel || new Set(podio);
    const nP = L.reduce((m, p) => Math.max(m, ...p.v), 1);
    const eqs = [...new Set(L.map((p) => p.eq))].sort((x, y) => nomeEq(a, x).localeCompare(nomeEq(a, y)));
    cx.innerHTML = `<div class="flx"><div class="fc"><select id="flq" aria-label="Pilotos em destaque"><option value="podio">${spr ? 'Três primeiros' : 'Pódio'}</option><option value="todos">Todos os pilotos</option>${eqs.map((e) => `<option value="${esc(e)}">${esc(nomeEq(a, e))}</option>`).join('')}<option value="meu" hidden>Minha escolha</option></select>
      <button type="button" id="flr"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg><span>${rever}</span></button></div>
      <p class="fl" id="fll"></p>
      <div class="fg" id="flg" role="slider" tabindex="0" aria-label="Volta" aria-valuemin="0" aria-valuemax="${N}" aria-valuenow="${N}"></div>
      <div class="fp" role="group" aria-label="Escolha os pilotos">${L.map((p) => `<button type="button" class="eq eq-${esc(p.eq)}" data-p="${esc(p.id)}" title="${esc(pil(p.id).nome)} ${esc(pil(p.id).sobrenome)}">${nr(p.id, p.num, p.eq)}${esc(pil(p.id).sigla)}</button>`).join('')}</div></div>
      <p class="leg"><span><i class="bol"></i>Parada nos boxes</span><span><b class="xis">×</b> Abandono</span><span><i class="trc"></i>Segundo carro da equipe</span></p>
      <p class="mut">Toque nos pilotos para destacar e arraste no gráfico para ver cada volta. É a posição na pista ao fim da volta, então uma punição pode deixar o resultado oficial diferente da chegada. Dados: ${spr ? 'OpenF1' : 'Jolpica'}.</p>`;
    const G = document.getElementById('flg'), leg = document.getElementById('fll'), flq = document.getElementById('flq'), bot = document.getElementById('flr');
    let W, H, X, Y, t = N, raf = 0;
    const passo = () => (N > 60 ? 10 : 5) * (W < 520 && N > 30 ? 2 : 1);
    const em = (p, x) => { const i = Math.min(Math.floor(x), p.v.length - 1), k = Math.min(i + 1, p.v.length - 1), f = Math.min(x, p.v.length - 1) - i; return p.v[i] + (p.v[k] - p.v[i]) * (f * f * (3 - 2 * f)); };
    const curva = (p) => { let s = `M${X(0)} ${Y(p.v[0])}`; for (let i = 1; i < p.v.length; i++) { const m = (X(i - 1) + X(i)) / 2; s += p.v[i] === p.v[i - 1] ? `H${X(i)}` : `C${m} ${Y(p.v[i - 1])} ${m} ${Y(p.v[i])} ${X(i)} ${Y(p.v[i])}`; } return s; };
    function monta() {
      W = G.clientWidth; if (!W) return;
      const e = 26, dir = 40, cima = 14, lin = W < 520 ? 22 : 25;
      H = cima + lin * (nP - 1) + 38;
      const rd = (v) => Math.round(v * 10) / 10;
      X = (v) => rd(e + 8 + v * (W - e - 8 - dir) / N); Y = (p) => rd(cima + (p - 1) * lin);
      const ord = [...L].sort((x, y) => F.sel.has(x.id) - F.sel.has(y.id) || L.indexOf(y) - L.indexOf(x));
      let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><defs><clipPath id="flc"><rect x="0" y="0" height="${H}" width="${W}"/></clipPath></defs>`;
      for (let p = 1; p <= nP; p++) s += `<line class="gr" x1="${X(0)}" x2="${X(N)}" y1="${Y(p)}" y2="${Y(p)}"/><text class="ey" x="${e - 8}" y="${Y(p) + 4}">${p}</text>`;
      const q = passo(); let vs = [0]; for (let v = q; v < N - q * .45; v += q) vs.push(v); vs.push(N);
      s += vs.map((v) => `<text class="ex" x="${X(v)}" y="${H - 8}">${v || 'Grid'}</text>`).join('') + '<g clip-path="url(#flc)">';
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
      for (const p of ord) if (F.sel.has(p.id)) s += `<g class="eq eq-${esc(p.eq)} cab" data-c="${esc(p.id)}"><rect x="0" y="-10" width="30" height="20" rx="5"/>${arte(p.id, p.num) ? `<image href="${arte(p.id, p.num)}" x="4" y="-6.5" width="22" height="13"/>` : `<text x="15" y="0">${esc(p.num)}</text>`}</g>`;
      G.innerHTML = s + '</svg>';
      G.parentElement.querySelectorAll('[data-p]').forEach((b) => b.setAttribute('aria-pressed', F.sel.has(b.dataset.p)));
      const S = [...F.sel].sort().join(), ig = (l) => [...l].sort().join() === S;
      flq.value = ig(podio) ? 'podio' : F.sel.size === L.length ? 'todos' : eqs.find((x) => ig(L.filter((p) => p.eq === x).map((p) => p.id))) || 'meu';
      poe(t);
    }
    function poe(x, correndo) {
      t = Math.max(0, Math.min(N, x));
      const v = Math.round(correndo ? Math.floor(t) : t), fim = t === N;
      G.querySelector('#flc rect').setAttribute('width', correndo ? X(t) : W);
      const cur = G.querySelector('#flv'); cur.setAttribute('x1', X(t)); cur.setAttribute('x2', X(t)); cur.style.display = fim ? 'none' : '';
      G.querySelectorAll('[data-c]').forEach((g) => {
        const p = L.find((y) => y.id === g.dataset.c), fora = !p.fim && t > p.v.length - 1;
        g.style.display = fora ? 'none' : '';
        g.setAttribute('transform', `translate(${Math.min(X(t) + 7, W - 31)} ${Y(em(p, t))})`);
      });
      const on = L.filter((p) => F.sel.has(p.id)).map((p) => ({ p, q: v < p.v.length ? p.v[v] : 99 })).sort((x, y) => x.q - y.q).slice(0, 4);
      const txt = on.map(({ p, q }) => { const s = p.pit.get(v); return `<span><b>${q === 99 ? 'Fora' : q + 'º'}</b> ${esc(pil(p.id).sigla)}${p.pit.has(v) ? ` <small>parou${s && s < 120 ? ` (${n(s)} s nos boxes)` : ''}</small>` : ''}${v === N && p.res !== q && q !== 99 ? ` <small>(${typeof p.res === 'number' ? p.res + 'º' : esc(p.res)} no resultado)</small>` : ''}</span>`; }).join('');
      leg.innerHTML = `<strong>${v === 0 ? 'Grid' : v === N ? 'Chegada' : `Volta ${v}`}</strong>${txt || '<span class="mut">Nenhum piloto escolhido</span>'}`;
      G.setAttribute('aria-valuenow', v);
      G.setAttribute('aria-valuetext', `${v === 0 ? 'Grid' : `Volta ${v}`}: ${on.map(({ p, q }) => `${pil(p.id).sobrenome} ${q === 99 ? 'fora' : q + 'º'}`).join(', ')}`);
    }
    const para = () => { cancelAnimationFrame(raf); raf = 0; bot.querySelector('span').textContent = rever; bot.querySelector('path').setAttribute('d', 'M8 5v14l11-7z'); if (G.isConnected && X) poe(Math.round(t)); };
    bot.addEventListener('click', () => {
      if (raf) { para(); return; }
      bot.querySelector('span').textContent = 'Pausar'; bot.querySelector('path').setAttribute('d', 'M7 5h4v14H7zM13 5h4v14h-4z');
      let ant = 0, x = t >= N ? 0 : t;
      const anda = (ms) => { if (!G.isConnected) return; if (ant) x += Math.min(ms - ant, 100) / 1000 * N / (spr ? 8 : 12); ant = ms; if (x >= N) { t = N; para(); return; } poe(x, true); raf = requestAnimationFrame(anda); };   // a corrida inteira em 12 s, a Sprint em 8 s
      raf = requestAnimationFrame(anda);
    });
    flq.addEventListener('change', () => { const v = flq.value; F.sel = new Set(v === 'podio' ? podio : L.filter((p) => v === 'todos' || p.eq === v).map((p) => p.id)); monta(); });
    cx.querySelector('.fp').addEventListener('click', (e) => { const b = e.target.closest('[data-p]'); if (!b) return; F.sel.has(b.dataset.p) ? F.sel.delete(b.dataset.p) : F.sel.add(b.dataset.p); monta(); });
    const aqui = (e) => { if (raf) para(); poe(Math.round((e.clientX - G.getBoundingClientRect().left - X(0)) / (X(N) - X(0)) * N)); };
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

  const cel = (a, r) => `<td><a class="pil" href="#piloto/${esc(r[1])}">${nr(r[1], r[3], r[2])}${simbL(r[2])}<span class="nn"><b>${esc(pil(r[1]).nome)} ${esc(pil(r[1]).sobrenome)}</b><small>${esc(nomeEq(a, r[2]))}</small></span></a></td>`;
  function tabela(a, c, s) {
    const R = c.res[s];
    if (s === 'corrida' || s === 'sprint') {
      return `<table><thead><tr><th>Pos.</th><th>Piloto</th><th class="d">Tempo</th><th class="d">Pts</th><th class="d">Largou</th><th class="d">Voltas</th></tr></thead><tbody>${R.map((r) => {
        const num = typeof r[0] === 'number', g = num && typeof r[6] === 'number' && r[6] ? r[6] - r[0] : 0;
        return `<tr class="cl"><td class="p">${r[0]}</td>${cel(a, r)}<td class="d">${esc(num ? r[5] || '–' : r[8] || (r[0] === 'DNS' ? 'Não largou' : 'Abandonou'))}${r[9] ? ` <small class="mut" title="Punição de tempo">(+${n(r[9])}s)</small>` : ''}</td><td class="d">${r[7] ? `<b>${n(r[7])}</b>` : '<span class="mut">0</span>'}</td>
          <td class="d">${esc(r[6] === 'PL' ? 'Box' : r[6] || '–')} ${g > 0 ? `<span class="sobe">▲${g}</span>` : g < 0 ? `<span class="desce">▼${-g}</span>` : ''}</td><td class="d">${r[4]}</td></tr>`; }).join('')}</tbody></table>`;
    }
    if (s === 'quali' || s === 'qsprint') {
      const pre = s === 'quali' ? 'Q' : 'SQ';
      return `<table><thead><tr><th>Pos.</th><th>Piloto</th><th class="d">${pre}1</th><th class="d">${pre}2</th><th class="d">${pre}3</th></tr></thead><tbody>${R.map((r) => `<tr class="cl"><td class="p">${r[0]}</td>${cel(a, r)}${[4, 5, 6].map((i) => `<td class="d">${r[0] === 1 && i === 6 ? `<span class="roxo">${esc(r[i])}</span>` : esc(r[i] || '–')}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    }
    return `<table><thead><tr><th>Pos.</th><th>Piloto</th><th class="d">Tempo</th><th class="d">Diferença</th><th class="d">Voltas</th></tr></thead><tbody>${R.map((r) => `<tr class="cl"><td class="p">${r[0]}</td>${cel(a, r)}<td class="d">${esc(r[4] || '–')}</td><td class="d">${esc(r[5])}</td><td class="d">${r[6]}</td></tr>`).join('')}</tbody></table>`;
  }

  TELAS.classificacao = (a, [m]) => {
    m = ['equipes', 'corridas'].includes(m) ? m : 'pilotos';
    const t = T[a];
    let h = `<h1>Classificação ${a}</h1><div class="chips">${[['pilotos', 'Pilotos'], ['equipes', 'Construtores'], ['corridas', 'Corrida a corrida']].map((x) => `<a href="#classificacao/${x[0]}"${x[0] === m ? ' aria-current="true"' : ''}>${x[1]}</a>`).join('')}</div>`;
    if (!t.feitas) return h + naoComecou(a);
    if (m === 'corridas') return h + matriz(a);
    const eq = m === 'equipes', L = eq ? t.equipes : t.pilotos, cs = [['Vitórias', 'vit'], ['Pódios', 'pod'], ['Poles', 'pole'], ['Voltas rápidas', 'vmr'], ['Sprints', 'sprint'], ['Abandonos', 'dnf']];
    const lid = L[0].pts;
    return h + `<p class="mut">${t.encerrada ? `Classificação final, depois das ${t.feitas} etapas.` : `Depois de ${t.feitas} de ${t.corridas.length} etapas.`} Pole é quem largou em 1º na corrida de domingo.</p>
      <div class="rol"><table><thead><tr><th>Pos.</th><th>${eq ? 'Equipe' : 'Piloto'}</th><th class="d">Pontos</th><th class="d">Dif. líder</th>${cs.map((c) => `<th class="d">${c[0]}</th>`).join('')}</tr></thead><tbody>${L.map((x) =>
        `<tr class="cl"><td class="p">${x.pos || '–'}</td>${eq ? `<td><a class="pil" href="#equipe/${esc(x.id)}">${simbL(x.id)}<span class="nn"><b>${esc(x.nome)}</b><small>${esc(x.fmotor === x.nome ? x.chassi : `Motor ${x.fmotor}`)}</small></span></a></td>` : cel(a, [0, x.id, x.eq, x.num])}
        <td class="d"><b>${n(x.pts)}</b></td><td class="d mut">${lid - x.pts ? `−${n(lid - x.pts)}` : '–'}</td>${cs.map((c) => `<td class="d">${x[c[1]] || '<span class="mut">0</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  };
  function posicao(r) {
    if (!r) return '<td></td>';
    const p = r[0], k = p === 1 ? 'o' : p === 2 || p === 3 ? 'pod' : typeof p !== 'number' ? 'ab' : r[7] > 0 ? 'pts' : '';
    return `<td><i class="${k}" title="${esc(typeof p === 'number' ? `${p}º, ${n(r[7])} pts` : r[8] || p)}">${p}</i></td>`;
  }
  function matriz(a) {
    const t = T[a], cs = t.corridas;
    return `<div class="rol mat"><table><thead><tr><th>Piloto</th>${cs.map((c) => `<th><a href="${link(a, c)}" title="${esc(c.nome)}">${esc(c.sigla)}</a></th>`).join('')}<th>Pts</th></tr></thead><tbody>${t.pilotos.map((p) =>
      `<tr><td><a class="pil" href="#piloto/${esc(p.id)}">${nr(p.id, p.num, p.eq)}<b>${esc(pil(p.id).sigla)}</b></a></td>${cs.map((c) => posicao(feita(c) && c.res.corrida.find((r) => r[1] === p.id))).join('')}<td class="d"><b>${n(p.pts)}</b></td></tr>`).join('')}</tbody></table></div>
      <p class="leg"><span><i style="background:var(--ouro)"></i>Vitória</span><span><i style="background:#ffffff2b"></i>Pódio</span><span><b style="color:var(--fg)">8</b> Nos pontos</span><span>14 Fora dos pontos</span><span>DNF e NC: não terminou · DNS: não largou</span></p>
      <p class="mut">Posição na corrida de domingo. O total inclui os pontos das Sprints.</p>`;
  }

  TELAS.pilotos = (a) => {
    const t = T[a], tit = t.pilotos.filter((p) => p.titular), out = t.pilotos.filter((p) => !p.titular);
    const meio = (p) => (t.feitas ? `<b>${p.pos}º</b><br>${n(p.pts)} pts` : '&nbsp;');
    return `<h1>Pilotos ${a}</h1><div class="grade">${tit.map((p) => cartao(a, p, meio(p))).join('')}</div>${out.length ? `<section class="sec">${cab(`Também correram em ${a}`)}<div class="grade">${out.map((p) => cartao(a, p, meio(p))).join('')}</div></section>` : ''}`;
  };
  TELAS.equipes = (a) => `<h1>Equipes ${a}</h1><div class="eqs">${T[a].equipes.map((e) => `<a class="ce eq eq-${esc(e.id)}" href="#equipe/${esc(e.id)}"><div class="cab"><div><b>${esc(e.nome)}</b>${e.pos && T[a].feitas ? `${e.pos}º · ${n(e.pts)} pts` : esc(e.chassi)}</div><div class="lgo">${logo(e.id, e.nome)}</div></div>
    <ul>${e.pilotos.map((d) => { const p = pilDe(a, d); return `<li>${nr(p.id, p.num, e.id)}<span>${esc(pil(d).nome)} ${esc(pil(d).sobrenome)}</span><span>${T[a].feitas ? `${n(p.pts)} pts` : ''}</span></li>`; }).join('')}</ul></a>`).join('')}</div>`;

  const est = (x) => `<dl class="fatos est">${[['Posição', x.pos ? `${x.pos}º` : '–'], ['Pontos', n(x.pts)], ['Vitórias', x.vit || 0], ['Pódios', x.pod || 0], ['Poles', x.pole || 0], ['Voltas rápidas', x.vmr || 0], ['Vitórias em Sprint', x.sprint || 0], ['Abandonos', x.dnf || 0]].map((k) => `<div><dt>${k[0]}</dt><dd class="g">${k[1]}</dd></div>`).join('')}</dl>`;
  TELAS.piloto = (a, [id]) => {
    if (!P[id]) return '<p class="vazio">Piloto não encontrado. <a href="#pilotos"><u>Ver todos</u></a></p>';
    if (!pilDe(a, id)) a = [...ANOS].reverse().find((x) => pilDe(x, id));
    const t = T[a], p = pilDe(a, id), i = P[id];
    const hoje = new Date(), nas = i.nasc ? i.nasc.split('-').map(Number) : null;
    const idade = nas ? hoje.getFullYear() - nas[0] - ((hoje.getMonth() + 1) * 100 + hoje.getDate() < nas[1] * 100 + nas[2] ? 1 : 0) : null;
    let h = `<section class="perfil eq eq-${esc(p.eq)}">${i.foto ? `<img class="foto" src="fotos/${esc(i.foto)}" alt="${esc(i.completo)}">` : gig(p)}<h1><span>${esc(i.nome)}</span>${esc(i.sobrenome)}</h1>
      <a class="inf" href="#equipe/${esc(p.eq)}">${simb(p.eq, '')}${esc(nomeEq(a, p.eq))}</a><p class="inf">${ban(i.pais)}${esc(nomePais(i.pais))}</p></section>`;
    if (t.feitas) h += `<section class="sec">${cab(`Temporada ${a}`)}${est(p)}</section>`;
    else h += naoComecou(a);
    h += `<section class="sec">${cab('Ficha')}<dl class="fatos">${[['Nome completo', i.completo], ['Nascimento', nas ? `${String(nas[2]).padStart(2, '0')}/${String(nas[1]).padStart(2, '0')}/${nas[0]}` : '–'], ['Idade', idade ? `${idade} anos` : '–'], ['Cidade natal', i.cidade || '–']].map((x) => `<div><dt>${x[0]}</dt><dd>${esc(x[1])}</dd></div>`).join('')}</dl></section>`;
    const L = t.corridas.filter((c) => feita(c) && ['corrida', 'sprint'].some((k) => (c.res[k] || []).some((r) => r[1] === id)));
    if (L.length) {
      h += `<section class="sec">${cab('Corridas')}<div class="rol mat" style="--x:0"><table><thead><tr><th>Etapa</th><th>Grid</th><th>Chegada</th><th>Sprint</th><th>Pts</th></tr></thead><tbody>${L.map((c) => {
        const r = c.res.corrida.find((x) => x[1] === id), s = (c.res.sprint || []).find((x) => x[1] === id);
        return `<tr><td><a class="pil" href="${link(a, c)}">${ban(c.pais)}<b>${esc(c.nome)}</b></a></td><td>${r ? esc(r[6] === 'PL' ? 'Box' : r[6] || '–') : '–'}</td>${posicao(r)}${s ? posicao(s) : '<td class="mut">–</td>'}<td>${n((r ? r[7] : 0) + (s ? s[7] : 0))}</td></tr>`; }).join('')}</tbody></table></div></section>`;
    }
    return h;
  };
  TELAS.equipe = (a, [id]) => {
    if (!eqDe(a, id)) a = ANOS.find((x) => eqDe(x, id));
    if (!a) return '<p class="vazio">Equipe não encontrada. <a href="#equipes"><u>Ver todas</u></a></p>';
    const t = T[a], e = eqDe(a, id), ps = t.pilotos.filter((p) => e.pilotos.includes(p.id));
    const motor = e.motor.replace(/\bT H\b/, 'turbo híbrido');
    let h = `<section class="perfil eq eq-${esc(id)}"><h1>${esc(e.nome)}</h1><p class="inf">${ban(e.pais)}${esc(e.inscricao)}</p><div class="lgg">${logo(id, e.nome)}</div></section>`;
    h += t.feitas ? `<section class="sec">${cab(`Temporada ${a}`)}${est(e)}</section>` : naoComecou(a);
    h += `<section class="sec">${cab('Pilotos')}<div class="grade">${ps.map((p) => cartao(a, p, t.feitas ? `<b>${p.pos}º</b><br>${n(p.pts)} pts` : '&nbsp;')).join('')}</div></section>`;
    if (t.feitas && ps.length === 2) {
      const [x, y] = ps.map((p) => p.id), pl2 = (k) => { let u = 0, v = 0; for (const c of t.corridas) { const R = (c.res || {})[k]; if (!R) continue; const f = (d) => R.find((r) => r[1] === d && r[2] === id); const m = f(x), w = f(y); if (m && w && typeof m[0] === 'number' && typeof w[0] === 'number') m[0] < w[0] ? u++ : v++; } return [u, v]; };
      const L = [['Classificação', pl2('quali')], ['Corrida', pl2('corrida')], ['Pontos no ano', ps.map((p) => p.pts)]];
      h += `<section class="sec">${cab('Duelo interno')}<div class="cxa duelo eq eq-${esc(id)}"><div class="t"><b>${esc(pil(x).sobrenome)}</b><b>${esc(pil(y).sobrenome)}</b></div>${L.map(([r, [u, v]]) => `<div class="l"><div class="t nu">${n(u)}<span>${r}</span>${n(v)}</div><div class="b"><i style="flex:${u || .01}"></i><i style="flex:${v || .01}"></i></div></div>`).join('')}<p class="mut">Quantas vezes cada um ficou na frente, nas etapas em que os dois terminaram pela equipe.</p></div></section>`;
    }
    h += `<section class="sec">${cab('Carro')}<dl class="fatos">${[['Chassi', e.chassi], ['Unidade de potência', motor], ['País da licença', nomePais(e.pais)]].map((q) => `<div><dt>${q[0]}</dt><dd>${esc(q[1])}</dd></div>`).join('')}</dl></section>`;
    return h;
  };

  // ---------- simulador de palpites e quem ainda pode ser campeão (31/12/2026). As contas ficam em conta.js
  const K = window.F1Conta, LSF = 'f1-sim';              // f1-sim = { 2027: { "<gp>:c" ou "<gp>:s": [pilotos na ordem de chegada] } }
  // sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027)
  try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) localStorage.removeItem(LSF); } catch (e) {}
  const ANOSIM = PROX ? PROX.ano : ANOS[ANOS.length - 1];
  const LOGIN = document.getElementById('entrar');
  const SIM = { prova: null, tipo: 'pil', com: false, sorteado: false };   // sorteado = os palpites de agora vieram só do sorteio
  const nomeProva = (p) => `${p.k === 's' ? 'Sprint: ' : ''}${p.c.nome}`;
  const lePal = () => { try { const x = JSON.parse(localStorage.getItem(LSF)) || {}; return x[ANOSIM] || {}; } catch (e) { return {}; } };
  function gravaPal(o) {
    let x = {}; try { x = JSON.parse(localStorage.getItem(LSF)) || {}; } catch (e) {}
    for (const k of Object.keys(o)) if (!o[k].some(Boolean)) delete o[k];
    if (Object.keys(o).length) x[ANOSIM] = o; else delete x[ANOSIM];
    try { if (Object.keys(x).length) localStorage.setItem(LSF, JSON.stringify(x)); else localStorage.removeItem(LSF); } catch (e) {}
  }
  const noGrid = new Set(T[ANOSIM].pilotos.filter((p) => p.titular).map((p) => p.id));
  const ordemDe = (pal, p) => { const v = Array.isArray(pal[p.id]) ? pal[p.id] : []; return K.PTS[p.k].map((_, i) => (noGrid.has(v[i]) ? v[i] : null)); };
  // sorteio puro, sem favoritos, enquanto não existe a projeção (01/01/2027): embaralha os titulares e pega quem pontua
  const sorteiaProva = (p) => { const v = [...noGrid]; for (let i = v.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; } return v.slice(0, K.PTS[p.k].length); };
  const cheia = (o) => o.every(Boolean);
  const chipsS = (m) => `<div class="chips">${[['palpites', 'Meus palpites'], ['titulo', 'Quem pode ser campeão']].map((x) => `<a href="#simulador/${x[0]}"${x[0] === m ? ' aria-current="true"' : ''}>${x[1]}</a>`).join('')}</div>`;
  const abaTipo = `<div class="chips" role="group" aria-label="Campeonato">${[['pil', 'Pilotos'], ['eq', 'Construtores']].map((x) => `<button type="button" data-tipo="${x[0]}">${x[1]}</button>`).join('')}</div>`;

  TELAS.simulador = (a, [m]) => {
    m = m === 'titulo' ? m : 'palpites';
    const ano = m === 'titulo' ? a : ANOSIM;
    return `<h1>${m === 'titulo' ? 'Quem pode ser campeão' : 'Simulador'} ${ano}</h1>${chipsS(m)}<div id="sim" data-m="${m}" data-ano="${ano}"></div>`;
  };
  function simula() {
    const cx = document.getElementById('sim'), log = LOGIN;
    log.hidden = true; if (log.parentNode !== document.body) document.body.appendChild(log);   // o login é um só: muda de lugar, não é refeito
    if (!cx) return;
    cx.innerHTML = cx.dataset.m === 'titulo' ? titulo(+cx.dataset.ano) : palpites();
    cx.querySelectorAll('[data-tipo]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.tipo === SIM.tipo));
    const v = document.getElementById('vaga-login'); if (v) { v.appendChild(log); log.hidden = false; }
  }

  function palpites() {
    const t = T[ANOSIM], ab = K.abertas(t, agora());
    if (!ab.length) return `<p class="vazio">A temporada ${ANOSIM} acabou. O simulador volta quando sair o calendário da próxima.</p>`;
    const pal = lePal(), p = ab.find((x) => x.id === SIM.prova) || ab.find((x) => !cheia(ordemDe(pal, x))) || ab[0];
    SIM.prova = p.id;
    const i = ab.indexOf(p), ord = ordemDe(pal, p), E0 = K.hoje(t), E = K.hoje(t);
    let feitos = 0; for (const x of ab) { const o = ordemDe(pal, x); if (cheia(o)) feitos++; K.palpite(E, x, o); }
    const L = K.ordena(E[SIM.tipo]).filter((x) => SIM.tipo === 'eq' || noGrid.has(x.id) || x.pts), max = L[0].pts;
    const tem = Object.values(pal).some((v) => Array.isArray(v) && v.some(Boolean)), cheio = cheia(ord), resto = ab.length - feitos;
    const linha = (x, k) => {
      const eq = SIM.tipo === 'eq', g = x.pts - E0[SIM.tipo][x.id].pts, q = eq ? { num: '' } : pilDe(ANOSIM, x.id);
      return `<div class="lin${eq ? ' e' : ''} eq eq-${esc(eq ? x.id : x.eq)}"><span class="p">${max ? k + 1 : '–'}</span>${eq ? simbL(x.id) : nr(x.id, q.num, x.eq)}
        <span class="nm"><b>${eq ? esc(nomeEq(ANOSIM, x.id)) : `${esc(pil(x.id).nome)} ${esc(pil(x.id).sobrenome)}`}</b><span>${eq ? eqDe(ANOSIM, x.id).pilotos.map((d) => esc(pil(d).sobrenome)).join(' · ') : esc(nomeEq(ANOSIM, x.eq))}</span><i style="--w:${max ? Math.max(x.pts / max * 100, x.pts ? 1 : 0) : 0}%"></i></span>
        <span class="pt">${n(x.pts)}<span>${g && t.feitas ? `<b class="sobe">+${n(g)}</b>` : 'pts'}</span></span></div>`; };
    return `<section class="sec ferr"><div class="acoes"><button type="button" class="btn pri" data-faz="sorteia">Sortear resultados</button>${tem ? '<button type="button" class="btn" data-faz="tudo">Limpar tudo</button>' : ''}</div>
      <p class="mut">O sorteio preenche todas as provas que faltam, com a mesma chance para todos os pilotos.</p>
      <div id="vaga-login"></div></section>
      <section class="sec"><div class="sp"><button type="button" data-ir="-1" aria-label="Prova anterior"${i ? '' : ' disabled'}>‹</button>
        <select id="prova" aria-label="Prova">${ab.map((x) => `<option value="${esc(x.id)}"${x === p ? ' selected' : ''}>${cheia(ordemDe(pal, x)) ? '✓ ' : ''}${x.c.r}. ${esc(nomeProva(x))}</option>`).join('')}</select>
        <button type="button" data-ir="1" aria-label="Próxima prova"${i < ab.length - 1 ? '' : ' disabled'}>›</button></div>
      <p class="mut">${p.k === 's' ? 'Sprint' : 'Corrida'} em ${dia(p.k === 's' ? p.c.sessoes.sprint || p.c.corrida : p.c.corrida)}/${ANOSIM}. Toque nos pilotos na ordem de chegada. Toque de novo para tirar.</p>
      <ol class="vagas" style="--l:${Math.ceil(ord.length / 2)}">${ord.map((id, k) => { const q = id && pilDe(ANOSIM, id); return `<li>${q ? `<button type="button" class="eq eq-${esc(q.eq)}" data-pil="${esc(id)}" aria-label="Tirar ${esc(pil(id).sobrenome)} do ${k + 1}º lugar"><em>${k + 1}</em>${nr(id, q.num, q.eq)}<b>${esc(pil(id).sigla)}</b><small>${K.PTS[p.k][k]}</small></button>` : `<span class="va"><em>${k + 1}</em><small>${K.PTS[p.k][k]} pts</small></span>`}</li>`; }).join('')}</ol>
      <div class="fp" role="group" aria-label="Pilotos">${t.pilotos.filter((q) => q.titular).map((q) => `<button type="button" class="eq eq-${esc(q.eq)}" data-pil="${esc(q.id)}" aria-pressed="${ord.includes(q.id)}"${cheio && !ord.includes(q.id) ? ' disabled' : ''} title="${esc(pil(q.id).nome)} ${esc(pil(q.id).sobrenome)}">${nr(q.id, q.num, q.eq)}${esc(pil(q.id).sigla)}</button>`).join('')}</div>
      <div class="acoes">${cheio && i < ab.length - 1 ? '<button type="button" class="btn pri" data-ir="1">Próxima prova</button>' : ''}
        ${cheio && (p.k === 's' ? ab.some((x) => x.k === 's' && !ordemDe(pal, x).some(Boolean)) : resto) ? `<button type="button" class="btn" data-faz="repete">${p.k === 's' ? 'Repetir nas outras Sprints' : 'Repetir nas que faltam'}</button>` : ''}
        ${ord.some(Boolean) ? '<button type="button" class="btn" data-faz="limpa">Limpar esta prova</button>' : ''}</div></section>
      <section class="sec">${cab('Classificação com os seus palpites')}<p class="mut">${n(feitos)} de ${pl(ab.length, 'prova', 'provas')} com palpite completo (corridas e Sprints).${t.feitas ? ' Em verde, os pontos que vêm dos palpites.' : ''}</p>${abaTipo}<div>${L.map(linha).join('')}</div></section>
      <p class="mut">Pontuação de ${ANOSIM}: corrida 25-18-15-12-10-8-6-4-2-1 e Sprint 8-7-6-5-4-3-2-1. Empate: mais vitórias aos domingos, depois mais segundos lugares, e assim por diante. Quando a prova acontece, o resultado real entra no lugar do palpite.</p>`;
  }

  function titulo(ano) {
    const t = T[ano], tp = SIM.tipo, eq = tp === 'eq', quem = eq ? 'equipe' : 'piloto';
    const nome = (id) => (eq ? nomeEq(ano, id) : `${pil(id).nome} ${pil(id).sobrenome}`);
    const gp = (r) => t.corridas.find((c) => c.r === r);
    const lin = (x, k, sub, dir, cls) => { const q = eq ? null : pilDe(ano, x.id); return `<div class="lin${eq ? ' e' : ''} eq eq-${esc(eq ? x.id : x.eq)} ${cls || ''}"><span class="p">${k}</span>${eq ? simbL(x.id) : nr(x.id, q.num, x.eq)}<span class="nm"><b>${esc(nome(x.id))}</b><span>${sub}</span></span><span class="pt">${n(x.pts)}<span>${dir}</span></span></div>`; };
    const ab = t.encerrada ? [] : K.abertas(t, agora());
    if (!ab.length) {                                    // temporada encerrada: como foi a disputa
      if (!t.feitas) return naoComecou(ano);
      const H = K.historia(t, tp), L = K.ordena(K.hoje(t)[tp]);
      return `${abaTipo}<section class="sec">${cab(`A disputa de ${ano}`)}<p>${H.campeao ? `<b>${esc(nome(H.campeao.id))}</b> garantiu o título na etapa ${H.campeao.r} de ${t.corridas.length}, no GP: ${esc(gp(H.campeao.r).nome)} (${dia(gp(H.campeao.r).corrida)}/${ano}).` : ''} Abaixo, até quando cada ${quem} teve chance matemática.</p>
        <div>${L.map((x, k) => lin(x, k + 1, H.saiu[x.id] ? `Saiu da briga na etapa ${H.saiu[x.id]}, ${esc(gp(H.saiu[x.id]).nome)}` : 'Ficou com o título', 'pts', H.saiu[x.id] ? '' : 'top1')).join('')}</div></section>`;
    }
    const pal = ano === ANOSIM ? lePal() : {}, comp = ab.filter((x) => cheia(ordemDe(pal, x))), com = SIM.com && comp.length > 0;
    const E = K.hoje(t); if (com) for (const x of comp) K.palpite(E, x, ordemDe(pal, x));
    const falta = com ? ab.filter((x) => !comp.includes(x)) : ab, R = K.resto(falta, tp);
    const L = K.ordena(E[tp]).filter((x) => eq || noGrid.has(x.id) || x.pts), vivo = new Set(K.vivos(L, falta, tp));
    const lid = L[0], camp = vivo.size === 1 ? lid : null, gs = falta.filter((x) => x.k === 'c').length, ss = falta.length - gs;
    const r0 = falta.length ? Math.min(...falta.map((x) => x.c.r)) : 0, prox = gp(r0), depois = K.resto(falta.filter((x) => x.c.r !== r0), tp), noFim = K.resto(falta.filter((x) => x.c.r === r0), tp);
    const vice = L[1], dif = lid.pts - vice.pts;
    let frase;
    if (camp) frase = `<b>${esc(nome(lid.id))}</b> já é ${eq ? 'campeã' : 'campeão'}${com ? ' nos seus palpites' : ''}: ninguém mais alcança.`;
    else if (!falta.length) frase = `Empate total entre ${[...vivo].map((id) => esc(nome(id))).join(' e ')}.`;
    else if (!lid.pts) frase = `Ninguém pontuou ainda, então todos têm chance. ${eq ? 'As equipes' : 'Os pilotos'} começam a sair da conta mais para o fim do ano.`;
    else if (!depois) frase = `O título será decidido na última etapa, no GP: ${esc(prox.nome)}.`;
    else if (dif + noFim > depois) frase = `O título pode sair já no GP: ${esc(prox.nome)}. Basta ${esc(nome(lid.id))} terminar a etapa com mais de ${n(depois)} pontos de vantagem sobre todos os rivais (hoje são ${n(dif)} para ${esc(nome(vice.id))}).`;
    else frase = `O título ainda não pode ser decidido na próxima etapa (GP: ${esc(prox.nome)}).`;
    return `${abaTipo}${comp.length ? `<div class="chips" role="group" aria-label="Base da conta"><button type="button" data-com="0" aria-pressed="${!com}">Situação de hoje</button><button type="button" data-com="1" aria-pressed="${com}">Com meus palpites</button></div>` : ''}
      <dl class="fatos est"><div><dt>Pontos em jogo por ${quem}</dt><dd class="g">${n(R)}</dd></div><div><dt>${eq ? 'Equipes' : 'Pilotos'} com chance</dt><dd class="g">${vivo.size}</dd></div><div><dt>Corridas que faltam</dt><dd class="g">${gs}</dd></div><div><dt>Sprints que faltam</dt><dd class="g">${ss}</dd></div></dl>
      <p>${frase}</p>
      <section class="sec">${cab('Chance matemática')}<div>${L.map((x, k) => {
        const v = vivo.has(x.id), d = lid.pts - x.pts;
        const sub = camp === x ? (eq ? 'Campeã' : 'Campeão') : !v ? 'Sem chance de título' : !d ? `Pode chegar a ${n(x.pts + R)} pontos` : `${n(d)} atrás · pode chegar a ${n(x.pts + R)}${gs ? ` · tirar ${(d / gs).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} por etapa` : ''}`;
        return lin(x, lid.pts ? k + 1 : '–', sub, 'pts', v ? (camp === x ? 'top1' : '') : 'fora'); }).join('')}</div></section>
      <p class="mut">É só matemática, sem previsão. ${eq ? 'Uma equipe' : 'Um piloto'} tem chance se, ${eq ? 'fazendo dobradinha em tudo' : 'vencendo tudo'} o que falta e com os rivais zerados, terminar na frente. No empate em pontos, vale quem tem mais vitórias aos domingos.</p>`;
  }
  tela.addEventListener('click', (e) => {
    const b = e.target.closest('#sim button'); if (!b || b.closest('#entrar')) return;
    const d = b.dataset, ab = K.abertas(T[ANOSIM], agora()), i = ab.findIndex((x) => x.id === SIM.prova), p = ab[i], foco = d.pil ? `.fp [data-pil="${d.pil}"]` : d.tipo ? `[data-tipo="${d.tipo}"]` : d.com ? `[data-com="${d.com}"]` : d.ir ? `.sp [data-ir="${d.ir}"]` : d.faz === 'sorteia' ? '[data-faz="sorteia"]' : '#prova';
    if (d.tipo) SIM.tipo = d.tipo;
    else if (d.com) SIM.com = d.com === '1';
    else if (d.ir) SIM.prova = (ab[i + +d.ir] || p).id;
    else {
      const pal = lePal(), o = ordemDe(pal, p);
      if (d.pil) { const k = o.indexOf(d.pil), v = o.indexOf(null); if (k >= 0) o[k] = null; else if (v >= 0) o[v] = d.pil; pal[p.id] = o; }
      else if (d.faz === 'limpa') delete pal[p.id];
      else if (d.faz === 'tudo') { if (!confirm(`Apagar todos os seus palpites de ${ANOSIM}?`)) return; for (const k of Object.keys(pal)) delete pal[k]; }
      else if (d.faz === 'sorteia') {
        if (!SIM.sorteado && Object.values(pal).some((v) => Array.isArray(v) && v.some(Boolean)) && !confirm('O sorteio troca os palpites que você já fez. Continuar?')) return;
        for (const x of ab) pal[x.id] = sorteiaProva(x);
      }
      else if (d.faz === 'repete') for (const x of ab) { if ((p.k === 's' && x.k === 'c') || ordemDe(pal, x).some(Boolean)) continue; pal[x.id] = o.slice(0, K.PTS[x.k].length); }
      else return;
      SIM.sorteado = d.faz === 'sorteia';
      gravaPal(pal);
    }
    simula();
    const f = tela.querySelector(foco); if (f) f.focus({ preventScroll: true });
    if (d.ir && !b.closest('.sp')) window.scrollTo(0, 0);
  });
  tela.addEventListener('change', (e) => { if (e.target.id === 'prova') { SIM.prova = e.target.value; simula(); } });

  // ---------- navegação
  const MENU = [['inicio', 'Início'], ['calendario', 'Calendário'], ['resultados', 'Resultados'], ['classificacao', 'Classificação'], ['simulador', 'Simulador'], ['pilotos', 'Pilotos'], ['equipes', 'Equipes']];
  const PAI = { piloto: 'pilotos', equipe: 'equipes' };
  const centraAba = () => { const ch = document.querySelector('.chips [aria-current]'); if (!ch) return; const c = ch.parentElement, r = ch.getBoundingClientRect(), k = c.getBoundingClientRect(); c.scrollLeft += r.left - k.left - (k.width - r.width) / 2; };
  let primeira = true;
  function desenha() {
    const [v0, ...arg] = decodeURIComponent(location.hash.slice(1)).split('/');
    const v = TELAS[v0] ? v0 : 'inicio';
    let a = anoDe(v);
    if (v === 'resultados' && T[arg[0]]) a = +arg[0];
    if (v === 'piloto' && P[arg[0]] && !pilDe(a, arg[0])) a = [...ANOS].reverse().find((x) => pilDe(x, arg[0]));
    tela.innerHTML = TELAS[v](a, arg);
    const at = PAI[v] || v;
    document.getElementById('menu').innerHTML = MENU.map((m) => `<a href="#${m[0]}"${m[0] === at ? ' aria-current="page"' : ''}>${m[1]}</a>`).join('');
    const cur = document.querySelector('.menu [aria-current]'), mn = document.getElementById('menu');
    if (cur) mn.scrollLeft = cur.offsetLeft - (mn.clientWidth - cur.offsetWidth) / 2;
    const cx = document.getElementById('anos');
    cx.innerHTML = v === 'inicio' || (v === 'simulador' && arg[0] !== 'titulo') ? '' : ANOS.slice(-3).map((x) => `<button type="button" data-ano="${x}" aria-pressed="${x === a}">${x}</button>`).join('');
    document.title = `${at === 'inicio' ? '' : MENU.find((m) => m[0] === at)[1] + ' · '}Fórmula 1 · Tabelas e simuladores`;
    centraAba(); if (document.fonts) document.fonts.ready.then(centraAba);
    if (!primeira) { window.scrollTo(0, 0); tela.focus({ preventScroll: true }); }
    primeira = false; tique(); fluxo(); simula();
  }
  document.getElementById('anos').addEventListener('click', (e) => {
    const b = e.target.closest('[data-ano]'); if (!b) return;
    anoEscolhido = +b.dataset.ano;
    if (location.hash.startsWith('#resultados/')) location.hash = `#resultados/${anoEscolhido}`; else desenha();
  });
  tela.addEventListener('change', (e) => { if (e.target.id === 'etapa') { const a = document.querySelector('#anos [aria-pressed=true]').dataset.ano; location.hash = `#resultados/${a}/${e.target.value}/${(document.getElementById('fluxo') || { dataset: {} }).dataset.tipo ? (document.getElementById('fluxo').dataset.tipo === 'sprint' && T[a].corridas.find((x) => String(x.r) === e.target.value).sprint ? 'fluxo-sprint' : 'fluxo') : 'corrida'}`; } });
  function tique() {
    const el = document.getElementById('conta'); if (!el || !PROX) return;
    if (!temHora(PROX.corrida)) { el.remove(); return; }
    let s = Math.floor((dt(PROX.corrida) - agora()) / 1000);
    if (s <= 0) { el.innerHTML = '<div style="padding-inline:14px"><b>Corrida em andamento</b></div>'; return; }
    const q = [[Math.floor(s / 86400), 'dias'], [Math.floor(s / 3600) % 24, 'horas'], [Math.floor(s / 60) % 60, 'min'], [s % 60, 'seg']];
    el.innerHTML = q.map((x) => `<div><b>${x[0]}</b><span>${x[1]}</span></div>`).join('');
  }
  setInterval(tique, 1000);
  window.addEventListener('hashchange', desenha);
  const cf = D.conferencia;
  document.getElementById('rod').textContent = `Dados atualizados em ${D.gerado}.` + (cf && cf.ok ? ` Pontuação conferida também na ${cf.fonte}.` : cf && cf.ok === false ? ` Atenção: a pontuação está diferente na ${cf.fonte}.` : '');
  desenha();
  // login dos palpites (@ e PIN), o mesmo dos outros simuladores
  window.PALPITES = { simulador: 'f1', chaves: [LSF], ancora: '#entrar i' };
  const lg = document.createElement('script'); lg.src = '../comum/palpites.js'; document.body.appendChild(lg);
})();
