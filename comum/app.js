/* Abas "app esportivo" comuns aos simuladores (14/12/2026).
   Cada página define window.APP_TABS = { chave, proximos, tabs: [{ id, rotulo, aba, paineis }] } e carrega este arquivo.
   - As abas antigas (Projeção / Simulador / Mata-mata...) continuam existindo, escondidas; cada aba nova clica na antiga
     correspondente e mostra só os painéis listados em "paineis" (sem "paineis" = a aba antiga inteira).
   - Textos explicativos longos dos painéis ficam recolhidos em "Como ler".
   - "proximos": monta a lista dos jogos da próxima rodada a partir dos dados da página. */
(function () {
  const C = window.APP_TABS;
  if (!C || !document.querySelector('.wrap')) return;
  const $ = (s, r = document) => r.querySelector(s);
  const mk = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };

  // ---- lista de próximos jogos (gerada dos dados da página)
  let D = null; try { D = JSON.parse($('#br-data').textContent); } catch (e) {}
  let ESC = {};
  const prox = C.proximos && D && (D.jogos || []).length ? mk('section', 'panel') : null;
  if (prox) {
    prox.id = 'p-proximos';
    prox.appendChild(mk('h2', '', 'Próximos jogos'));
    const lista = mk('div', 'jg-lista'); prox.appendChild(lista);
    const vista = $('#v-' + C.tabs.find((t) => t.paineis && t.paineis.includes('#p-proximos')).aba);
    vista.insertBefore(prox, vista.firstChild);
    const rod = (j) => (j.semana ?? j.rodada);
    const inicio = (j) => {
      if (j.inicio) return new Date(j.inicio + ':00-03:00');
      const m = String(j.data || '').match(/(\d\d)\/(\d\d)\/(\d{4})/); return m ? new Date(`${m[3]}-${m[2]}-${m[1]}T12:00:00-03:00`) : null;
    };
    const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
    const fmtDia = (d) => d ? `${DIAS[d.getDay()]} ${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}` : 'Data a definir';
    const fmtHora = (d, j) => (d && j.inicio) ? `${d.getHours()}h${d.getMinutes() ? String(d.getMinutes()).padStart(2, '0') : ''}` : '';
    const sigla = (c) => { const p = c.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/-[A-Z]{2}$/, '').replace(/[^A-Za-z ]/g, '').split(' ').filter(Boolean); return (p.length > 1 ? p.map((w) => w[0]).join('') : p[0] || '').slice(0, 3).toUpperCase(); };
    // NFL: campanha atual (V-D ou V-D-E) embaixo do nome (26/12/2026)
    const camp = {};
    for (const r of D.tabela || []) if (r.W != null) camp[r.time] = `${r.W}-${r.L}${r.T ? '-' + r.T : ''}`;
    // Champions: pontos e posição ATUAIS (27/12/2026). D.tabela.pos é a posição projetada; a atual é a 1ª foto de D.evol
    if (C.chave === 'ucl-app-aba') {
      const r0 = Object.keys(D.evol || {}).map(Number).sort((a, b) => a - b)[0];
      for (const r of (D.evol || {})[r0] || []) camp[r.clube] = `${r.P} pts · ${r.pos}º`;
    }
    // Paulistão: pontos e posição atuais, depois do primeiro jogo (01/01/2027)
    if (C.chave === 'pau-app-aba') {
      const r0 = Object.keys(D.evol || {}).map(Number).sort((a, b) => a - b)[0];
      const tb = (D.evol || {})[r0] || []; if (tb.some((r) => r.J)) for (const r of tb) camp[r.clube] = `${r.P} pts · ${r.pos}º`;
    }
    function lado(c, dir) {
      const t = mk('div', 't' + (dir ? ' r' : ''));
      let nm = mk('span', '', C.apelido ? c.split(' ').pop() : c); nm.title = c;
      if (camp[c]) { const n = mk('div', 'n'); n.append(nm, mk('small', '', camp[c])); nm = n; }
      let ic;
      if (ESC[c]) { ic = document.createElement('img'); ic.src = ESC[c]; ic.alt = ''; ic.loading = 'lazy'; ic.onerror = () => ic.replaceWith(mk('i', '', sigla(c))); }
      else ic = mk('i', '', sigla(c));
      if (dir) { t.append(nm, ic); } else { t.append(ic, nm); }
      // clicar no escudo ou no nome filtra o time (clicar de novo tira o filtro)
      t.style.cursor = 'pointer'; t.title = 'Filtrar ' + c;
      t.addEventListener('click', () => {
        const f = $('#f-time'); if (!f) return;
        f.value = f.value === c ? '' : c; f.dispatchEvent(new Event('change'));
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
      return t;
    }
    const nfl = D.jogos.some((j) => j.semana != null);
    function desenha() {
      lista.replaceChildren();
      const time = ($('#f-time') || {}).value || '';
      const rf = ($('#f-rod') || {}).value || '';            // filtro de semana/rodada da página
      let js = D.jogos.slice().sort((a, b) => rod(a) - rod(b) || ((inicio(a) || 0) - (inicio(b) || 0)));
      if (rf) js = js.filter((j) => String(rod(j)) === rf);
      if (time) js = js.filter((j) => j.mandante === time || j.visitante === time).slice(0, rf ? 99 : 6);
      else if (!rf) {
        const r0 = rod(js[0]); let rs = [r0];
        if (js.filter((j) => rod(j) === r0).length <= 2) rs.push(rod(js.find((j) => rod(j) !== r0) || js[0]));
        js = js.filter((j) => rs.includes(rod(j)));
      }
      let dia = null;
      for (const j of js) {
        const d = inicio(j); const fd = fmtDia(d);
        if (fd !== dia) { dia = fd; lista.appendChild(mk('div', 'jg-dia', fd)); }
        // NFL: visitante à esquerda (@); futebol: mandante à esquerda
        const [esq, dir, pe, pd] = nfl ? [j.visitante, j.mandante, j.p_visitante, j.p_mandante] : [j.mandante, j.visitante, j.p_mandante, j.p_visitante];
        const pemp = j.p_empate || 0;
        const row = mk('div', 'jg ' + (pe >= pd ? 'fav-a' : 'fav-c'));
        row.appendChild(lado(esq, false));
        const m = mk('div', 'm');
        m.appendChild(mk('span', '', [fmtHora(d, j), nfl ? '@' : 'x'].filter(Boolean).join(' · ')));
        const pb = mk('div', 'pb'); for (const [cl, v] of [['a', pe], ['e', pemp], ['c', pd]]) { const b = mk('b', cl); b.style.width = v + '%'; pb.appendChild(b); }
        m.appendChild(pb);
        const pp = mk('div', 'pp'); pp.append(mk('span', '', Math.round(pe) + '%'), mk('span', '', pemp >= 1 ? Math.round(pemp) + '%' : ''), mk('span', '', Math.round(pd) + '%'));
        m.appendChild(pp); row.appendChild(m);
        row.appendChild(lado(dir, true));
        row.title = nfl ? `${j.visitante} vence ${Math.round(pe)}% · ${j.mandante} vence ${Math.round(pd)}%`
          : `${j.mandante} ${Math.round(pe)}% · empate ${Math.round(pemp)}% · ${j.visitante} ${Math.round(pd)}%`;
        lista.appendChild(row);
      }
      if (!js.length) lista.appendChild(mk('p', 'sub', 'Nenhum jogo restante para este filtro.'));
      const nr = nfl ? 'Semana ' : '', sr = nfl ? '' : 'ª rodada';
      prox.querySelector('h2').textContent = rf ? `Jogos · ${nr}${rf}${sr}` : time ? `Próximos jogos · ${time}` : 'Próximos jogos';
    }
    try { fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { ESC = m || {}; desenha(); }).catch(() => {}); } catch (e) {}
    desenha();
    // o filtro de time da página (inclusive ao clicar num escudo) também atualiza esta lista
    const ft = $('#f-time');
    for (const f of [ft, $('#f-rod')]) if (f) { const orig = f.onchange; f.onchange = function (e) { if (orig) orig.call(this, e); setTimeout(desenha, 0); }; }
    const fr = $('#f-reset'); if (fr) fr.addEventListener('click', () => setTimeout(desenha, 0));
  }

  // ---- marca os painéis de cada aba nova
  for (const t of C.tabs) for (const s of (t.paineis || [])) {
    const e = $(s); if (e) e.dataset.app = ((e.dataset.app || '') + ' ' + t.id).trim();
  }

  // ---- barra de abas nova, logo abaixo do título (filtros vêm depois)
  const nav = mk('nav', 'app-tabs'); nav.setAttribute('role', 'tablist'); nav.setAttribute('aria-label', 'Seções');
  const header = $('.wrap > header');
  header.after(nav);
  const filtros = $('.filters'); if (filtros) nav.after(filtros);
  for (const t of C.tabs) {
    const b = mk('button', '', t.rotulo); b.type = 'button'; b.dataset.id = t.id; b.setAttribute('role', 'tab');
    b.addEventListener('click', () => mostra(t.id)); nav.appendChild(b);
  }
  let atual = null;
  function mostra(id) {
    const t = C.tabs.find((x) => x.id === id) || C.tabs[0];
    atual = t;
    const b = document.getElementById('tab-' + t.aba);
    if (b && b.getAttribute('aria-selected') !== 'true') b.click();
    const v = document.getElementById('v-' + t.aba);
    if (v) for (const ch of v.children) ch.classList.toggle('app-off', !!t.paineis && !(ch.dataset.app || '').split(' ').includes(t.id));
    for (const bt of nav.children) bt.setAttribute('aria-selected', String(bt.dataset.id === t.id));
    if (filtros) filtros.classList.toggle('app-off', !!t.semFiltros);
    try { localStorage.setItem(C.chave, t.id); } catch (e) {}
  }
  // aba inicial: a que a página escolheu (ex.: mata-mata depois da fase de liga); na "Projeção", a última usada
  const visivel = [...document.querySelectorAll('.view')].find((v) => !v.hidden);
  const abaPag = visivel ? visivel.id.slice(2) : C.tabs[0].aba;
  let salva = null; try { salva = localStorage.getItem(C.chave); } catch (e) {}
  const doSalvo = C.tabs.find((t) => t.id === salva && t.aba === abaPag);
  mostra((doSalvo || C.tabs.find((t) => t.aba === abaPag) || C.tabs[0]).id);
  // se a própria página trocar de aba (ex.: link de palpite abre o Simulador), acompanha
  new MutationObserver(() => {
    const v = [...document.querySelectorAll('.view')].find((x) => !x.hidden);
    if (v && atual && v.id.slice(2) !== atual.aba) { const t = C.tabs.find((x) => x.aba === v.id.slice(2)); if (t) mostra(t.id); }
  }).observe($('.wrap'), { subtree: true, attributes: true, attributeFilter: ['hidden'] });

  // ---- texto longo da base de dados no topo vira "Sobre os dados"
  for (const p of document.querySelectorAll('.wrap > header > p.sub')) {
    if ((p.textContent || '').length < 160 || p.closest('details')) continue;
    const d = mk('details', 'app-info'); d.appendChild(mk('summary', '', 'Sobre os dados'));
    p.replaceWith(d); d.appendChild(p);
  }

  // ---- textos explicativos longos recolhidos em "Como ler"
  for (const p of document.querySelectorAll('.panel > p.sub')) {
    if (p.closest('.app-info') || (p.textContent || '').length < 90 || p.id) continue;
    const d = mk('details', 'app-info'); d.appendChild(mk('summary', '', 'Como ler'));
    p.replaceWith(d); d.appendChild(p);
  }
})();
