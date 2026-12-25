/* Página da Fórmula 1 (25/12/2026). Lê dados.json (scripts/atualiza_f1.py) e desenha as telas pelo endereço:
   #inicio  #calendario  #resultados/2026/21/corrida  #classificacao/pilotos|equipes|corridas  #pilotos  #piloto/<id>  #equipes  #equipe/<id> */
(async function () {
  const tela = document.getElementById('tela');
  let D;
  try { const r = await fetch('dados.json', { cache: 'no-cache' }); if (!r.ok) throw 0; D = await r.json(); }
  catch (e) { tela.innerHTML = '<p class="vazio">Não consegui carregar os dados agora. Atualize a página em alguns minutos.</p>'; return; }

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
  const anoDe = (v) => anoEscolhido || (v === 'calendario' && PROX ? PROX.ano : COMRES);

  const pil = (id) => P[id] || { nome: '', sobrenome: id, sigla: '', pais: 'un' };
  const eqDe = (a, id) => T[a].equipes.find((e) => e.id === id);
  const pilDe = (a, id) => T[a].pilotos.find((p) => p.id === id);
  const nomeEq = (a, id) => { const e = eqDe(a, id); return e ? e.nome : id; };
  const ban = (c) => `<img class="ban" src="bandeiras/${esc(c)}.svg" alt="${esc(nomePais(c))}" width="24" height="18" loading="lazy">`;
  const nr = (num, eq) => `<span class="nr eq eq-${esc(eq)}"><b>${esc(num)}</b></span>`;
  // nos cartões coloridos, sem caixinha: quem sumiria na cor da própria equipe usa a versão clara
  const CLARO_CARTAO = ['mercedes', 'williams', 'aston-martin', 'racing-bulls', 'haas', 'audi', 'mclaren'];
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
      ${topo ? '' : ban(i.pais)}${f}<span class="gig" aria-label="Número ${esc(p.num)}">${esc(p.num)}</span><div class="pp">${meio}</div></a>`;
  }
  const linhaP = (a, p, max) => `<a class="lin eq eq-${esc(p.eq)}" href="#piloto/${esc(p.id)}"><span class="p">${p.pos || '–'}</span>${nr(p.num, p.eq)}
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
    const top = ok ? `<ol class="res3">${c.res.corrida.slice(0, 3).map((r) => `<li><em>${r[0]}</em>${nr(r[3], r[2])}${esc(pil(r[1]).sigla)}</li>`).join('')}</ol>`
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
    if (!tem.includes(s)) s = tem[0];
    let h = `<h1>${esc(c.nome)} ${a}</h1><div class="ctl"><select id="etapa" aria-label="Etapa">${t.corridas.map((x) => `<option value="${x.r}"${x === c ? ' selected' : ''}>${x.r}. ${esc(x.nome)}</option>`).join('')}</select>
      ${tem.length ? `<div class="chips">${tem.map((k) => `<a href="${link(a, c, k)}"${k === s ? ' aria-current="true"' : ''}>${SESS[k]}</a>`).join('')}</div>` : ''}</div>`;
    if (s) {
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
  const cel = (a, r) => `<td><a class="pil" href="#piloto/${esc(r[1])}">${nr(r[3], r[2])}${simbL(r[2])}<span class="nn"><b>${esc(pil(r[1]).nome)} ${esc(pil(r[1]).sobrenome)}</b><small>${esc(nomeEq(a, r[2]))}</small></span></a></td>`;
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
      `<tr><td><a class="pil" href="#piloto/${esc(p.id)}">${nr(p.num, p.eq)}<b>${esc(pil(p.id).sigla)}</b></a></td>${cs.map((c) => posicao(feita(c) && c.res.corrida.find((r) => r[1] === p.id))).join('')}<td class="d"><b>${n(p.pts)}</b></td></tr>`).join('')}</tbody></table></div>
      <p class="leg"><span><i style="background:var(--ouro)"></i>Vitória</span><span><i style="background:#ffffff2b"></i>Pódio</span><span><b style="color:var(--fg)">8</b> Nos pontos</span><span>14 Fora dos pontos</span><span>DNF e NC: não terminou · DNS: não largou</span></p>
      <p class="mut">Posição na corrida de domingo. O total inclui os pontos das Sprints.</p>`;
  }

  TELAS.pilotos = (a) => {
    const t = T[a], tit = t.pilotos.filter((p) => p.titular), out = t.pilotos.filter((p) => !p.titular);
    const meio = (p) => (t.feitas ? `<b>${p.pos}º</b><br>${n(p.pts)} pts` : '&nbsp;');
    return `<h1>Pilotos ${a}</h1><div class="grade">${tit.map((p) => cartao(a, p, meio(p))).join('')}</div>${out.length ? `<section class="sec">${cab(`Também correram em ${a}`)}<div class="grade">${out.map((p) => cartao(a, p, meio(p))).join('')}</div></section>` : ''}`;
  };
  TELAS.equipes = (a) => `<h1>Equipes ${a}</h1><div class="eqs">${T[a].equipes.map((e) => `<a class="ce eq eq-${esc(e.id)}" href="#equipe/${esc(e.id)}"><div class="cab"><div><b>${esc(e.nome)}</b>${e.pos && T[a].feitas ? `${e.pos}º · ${n(e.pts)} pts` : esc(e.chassi)}</div><div class="lgo">${logo(e.id, e.nome)}</div></div>
    <ul>${e.pilotos.map((d) => { const p = pilDe(a, d); return `<li>${nr(p.num, e.id)}<span>${esc(pil(d).nome)} ${esc(pil(d).sobrenome)}</span><span>${T[a].feitas ? `${n(p.pts)} pts` : ''}</span></li>`; }).join('')}</ul></a>`).join('')}</div>`;

  const est = (x) => `<dl class="fatos est">${[['Posição', x.pos ? `${x.pos}º` : '–'], ['Pontos', n(x.pts)], ['Vitórias', x.vit || 0], ['Pódios', x.pod || 0], ['Poles', x.pole || 0], ['Voltas rápidas', x.vmr || 0], ['Vitórias em Sprint', x.sprint || 0], ['Abandonos', x.dnf || 0]].map((k) => `<div><dt>${k[0]}</dt><dd class="g">${k[1]}</dd></div>`).join('')}</dl>`;
  TELAS.piloto = (a, [id]) => {
    if (!P[id]) return '<p class="vazio">Piloto não encontrado. <a href="#pilotos"><u>Ver todos</u></a></p>';
    if (!pilDe(a, id)) a = [...ANOS].reverse().find((x) => pilDe(x, id));
    const t = T[a], p = pilDe(a, id), i = P[id];
    const hoje = new Date(), nas = i.nasc ? i.nasc.split('-').map(Number) : null;
    const idade = nas ? hoje.getFullYear() - nas[0] - ((hoje.getMonth() + 1) * 100 + hoje.getDate() < nas[1] * 100 + nas[2] ? 1 : 0) : null;
    let h = `<section class="perfil eq eq-${esc(p.eq)}">${i.foto ? `<img class="foto" src="fotos/${esc(i.foto)}" alt="${esc(i.completo)}">` : `<span class="gig" aria-label="Número ${esc(p.num)}">${esc(p.num)}</span>`}<h1><span>${esc(i.nome)}</span>${esc(i.sobrenome)}</h1>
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

  // ---------- navegação
  const MENU = [['inicio', 'Início'], ['calendario', 'Calendário'], ['resultados', 'Resultados'], ['classificacao', 'Classificação'], ['pilotos', 'Pilotos'], ['equipes', 'Equipes']];
  const PAI = { piloto: 'pilotos', equipe: 'equipes' };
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
    cx.innerHTML = v === 'inicio' ? '' : ANOS.slice(-3).map((x) => `<button type="button" data-ano="${x}" aria-pressed="${x === a}">${x}</button>`).join('');
    document.title = `${at === 'inicio' ? '' : MENU.find((m) => m[0] === at)[1] + ' · '}Fórmula 1 · Tabelas e simuladores`;
    const ch = document.querySelector('.chips [aria-current]'); if (ch) ch.parentElement.scrollLeft = ch.offsetLeft - ch.parentElement.offsetLeft - 20;
    if (!primeira) { window.scrollTo(0, 0); tela.focus({ preventScroll: true }); }
    primeira = false; tique();
  }
  document.getElementById('anos').addEventListener('click', (e) => {
    const b = e.target.closest('[data-ano]'); if (!b) return;
    anoEscolhido = +b.dataset.ano;
    if (location.hash.startsWith('#resultados/')) location.hash = `#resultados/${anoEscolhido}`; else desenha();
  });
  tela.addEventListener('change', (e) => { if (e.target.id === 'etapa') { const a = document.querySelector('#anos [aria-pressed=true]').dataset.ano; location.hash = `#resultados/${a}/${e.target.value}/corrida`; } });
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
})();
