/* Cabeçalho no estilo do site de cada liga (25/12/2026): faixa, logo, abas e próximos jogos.
   Só monta o visual: as abas são as mesmas da página (movidas para a barra), com todas as funções de antes.
   Usa <html data-liga="nfl|champions|nba|brasileirao|paulistao|cfb|copadobrasil">. Cores e fontes em liga.css. */
(function () {
  const liga = document.documentElement.dataset.liga; const wrap = document.querySelector('.wrap');
  const abas = document.querySelector('.app-tabs'); if (!liga || !wrap || !abas) return;
  const L = { nfl: { nome: 'NFL', logo: '../logos/nfl.png', dono: 'a NFL' }, champions: { nome: 'Champions League', logo: '../logos/champions.png', dono: 'a UEFA' },
    nba: { nome: 'NBA', logo: '../logos/nba.png', dono: 'a NBA' }, brasileirao: { nome: 'Brasileirão', logo: '../estudos/logos/competicoes/brasileirao.png', dono: 'a CBF' },
    paulistao: { nome: 'Paulistão', logo: '../estudos/logos/competicoes/paulistao.png', dono: 'a FPF' },
    cfb: { nome: 'College Football', logo: '../logos/cfb.svg', dono: 'a NCAA, o College Football Playoff' },
    copadobrasil: { nome: 'Copa do Brasil', logo: '../estudos/logos/competicoes/copa-do-brasil.png', dono: 'a CBF' } }[liga];
  const mk = (tag, cls, txt, pai) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; if (pai) pai.appendChild(e); return e; };
  let D = {}; try { D = JSON.parse(document.getElementById('br-data').textContent); } catch (e) {}

  // faixa do topo com a volta para a página inicial
  const topo = mk('div', 'lg-topo');
  const volta = document.querySelector('.app-home');
  if (volta) {                             // dois caminhos de volta: início do site e o grupo do esporte (01/01/2027)
    volta.lastChild.textContent = 'Início'; volta.classList.add('lg-volta'); volta.title = 'Tabelas e simuladores';
    const cam = mk('nav', 'lg-cam', null, topo); cam.setAttribute('aria-label', 'Voltar'); cam.appendChild(volta);
    const g = liga === 'nfl' || liga === 'nba' || liga === 'cfb' ? ['americanos', 'Esportes americanos'] : ['futebol', 'Futebol'];
    const a = mk('a', 'lg-grupo', g[1], cam); a.href = '../#' + g[0];
  }
  mk('span', 'lg-temp', liga === 'nfl' || liga === 'cfb' ? 'Temporada 2026' : liga === 'brasileirao' ? 'Série A 2027' : liga === 'paulistao' ? 'Série A1 2027' : liga === 'copadobrasil' ? 'Temporada 2027' : 'Temporada 2026/27', topo);

  // barra com o logo e as abas (fica presa no topo)
  const barra = mk('div', 'lg-barra'); const marca = mk('span', 'lg-marca', null, barra);
  const im = mk('img', null, null, marca); im.src = L.logo; im.alt = L.nome; im.onerror = () => im.replaceWith(L.nome);
  barra.appendChild(abas);
  const centra = () => { const a = abas.querySelector('[aria-selected="true"]'); if (a) abas.scrollLeft = a.offsetLeft - (abas.clientWidth - a.offsetWidth) / 2; };
  new MutationObserver(centra).observe(abas, { subtree: true, attributes: true, attributeFilter: ['aria-selected'] });

  // próximos jogos, em cartões que rolam para o lado
  const placar = mk('div', 'lg-jogos'); placar.setAttribute('aria-label', 'Próximos jogos'); placar.setAttribute('role', 'group');
  const ini = (j) => { if (j.inicio) return new Date(j.inicio + ':00-03:00'); const m = String(j.data || '').match(/(\d\d)\/(\d\d)\/(\d{4})/); return m ? new Date(`${m[3]}-${m[2]}-${m[1]}T23:00:00-03:00`) : null; };
  const rod = (j) => j.semana ?? j.rodada;
  const agora = Date.now() - 3 * 36e5;
  let js = (liga === 'nba' ? D.prox : D.jogos) || [];
  js = js.map((j) => ({ ...j, d: ini(j) })).filter((j) => !j.d || +j.d > agora).sort((a, b) => (rod(a) || 0) - (rod(b) || 0) || (a.d || 0) - (b.d || 0));
  if (js.length && rod(js[0]) != null) js = js.filter((j) => rod(j) === rod(js[0]));
  const camp = {};
  for (const r of D.tabela || []) camp[r.time || r.clube] = r.W != null ? `${r.W}-${r.L}${r.T ? '-' + r.T : ''}` : liga === 'nba' ? `${r.V}-${r.D}` : r.P_atual != null ? `${r.P_atual} pts` : '';
  const curto = (t) => (liga === 'nfl' || liga === 'nba') ? (t === 'Portland Trail Blazers' ? 'Trail Blazers' : t.split(' ').pop()) : t;
  const fuso = { timeZone: 'America/Sao_Paulo' };
  const dia = (d) => d ? `${d.toLocaleDateString('pt-BR', { ...fuso, weekday: 'short' }).replace('.', '')} ${d.toLocaleDateString('pt-BR', { ...fuso, day: '2-digit', month: '2-digit' })}` : 'A definir';
  const hora = (j) => j.inicio ? j.d.toLocaleTimeString('pt-BR', { ...fuso, hour: '2-digit', minute: '2-digit' }).replace(/^0/, '').replace(':', 'h').replace('h00', 'h') : '';
  const imgs = [];
  if (js.length) {
    const rot = rod(js[0]) != null ? (liga === 'nfl' ? `Semana ${rod(js[0])}` : (D.meta || {}).rotulo_fase ? D.meta.rotulo_fase : `Rodada ${rod(js[0])}`) : null;
    if (rot) mk('div', 'lg-rot', rot, placar);
    let ult = null;
    for (const j of js) {
      if (!rot && dia(j.d) !== ult) { ult = dia(j.d); mk('div', 'lg-rot', ult, placar); }
      const b = mk('button', 'lg-jogo', null, placar); b.type = 'button'; b.title = 'Ver os próximos jogos';
      mk('span', 'q', [rot ? dia(j.d) : null, hora(j)].filter(Boolean).join(' · '), b);
      for (const t of (liga === 'nfl' || liga === 'nba') ? [j.visitante, j.mandante] : [j.mandante, j.visitante]) {
        const l = mk('span', 'l', null, b); const i = mk('i', null, null, l); imgs.push([i, t]);
        mk('b', null, curto(t), l); mk('small', null, camp[t] || '', l);
      }
      b.addEventListener('click', () => { const a = [...abas.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Jogos'); if (a) { a.click(); window.scrollTo({ top: 0 }); } });
    }
    fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((E) => {
      for (const [i, t] of imgs) if (E[t]) { const g = mk('img', null, null, i); g.src = E[t]; g.alt = ''; g.loading = 'lazy'; g.onerror = () => g.remove(); } else if (liga === 'copadobrasil') { i.className = 'sig'; i.textContent = t.replace(/-[A-Z]{2}$/, '').slice(0, 3).toUpperCase(); }
    }).catch(() => {});
  }

  const ordem = { nfl: [topo, placar, barra], champions: [topo, barra, placar], nba: [topo, barra, placar], brasileirao: [topo, barra, placar], paulistao: [topo, barra, placar], cfb: [topo, barra, placar], copadobrasil: [topo, barra, placar] }[liga];
  for (const e of ordem) if (e !== placar || js.length) document.body.insertBefore(e, wrap);
  const mede = () => document.documentElement.style.setProperty('--lg-barra', barra.offsetHeight + 'px'); mede(); window.addEventListener('resize', mede);
  setTimeout(centra, 0);

  const rp = mk('footer', 'lg-rodape'); mk('p', null, `Página de fã, sem vínculo com ${L.dono} ou os times. Marcas e logos pertencem aos seus donos. Horários de Brasília.`, rp);
  document.body.appendChild(rp);
})();

// versão nova sozinha: em comum/versao.js, o mesmo da página inicial e da F1
(function () { const s = document.createElement('script'); s.src = '../comum/versao.js'; document.body.appendChild(s); })();
