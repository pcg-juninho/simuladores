/* Copa do Brasil 2027 (01/01/2027): chances, sorteio das fases e palpites. Dados em #br-data, gerados por simula.py.
   Palpite em localStorage "cdb-sim:2027" = { fase: { p: [[mandante, visitante]] (índices dos clubes), v: { jogo: 0|1 }, g: { jogo: [[gols h, gols a] por perna] } } } */
(function () {
  const D = JSON.parse(document.getElementById('br-data').textContent), M = D.meta, C = D.clubes, LS = 'cdb-sim:2027';
  const $ = (id) => document.getElementById(id);
  const el = (t, a, pai, txt) => { const e = document.createElement(t); for (const k in a || {}) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; if (pai) pai.appendChild(e); return e; };
  const IDX = {}; C.forEach((c, i) => { IDX[c.c] = i; });
  const pct = (p) => (p >= 99.95 ? (p >= 100 ? '100' : '>99,9') : p < 0.1 ? (p > 0 ? '<0,1' : '0') : p.toLocaleString('pt-BR', { maximumFractionDigits: 1 })) + '%';
  const F = (n) => D.fases[n - 1], T = D.tabela;
  const st = { time: '', todos: false, fase: M.fase || 9, placar: false };
  let ESC = {};

  const sigla = (n) => { const w = n.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/-[A-Z]{2}$/, '').replace(/[^A-Za-z ]/g, ' ').split(' ').filter((x) => x.length > 2 || /^[A-Z]+$/.test(x)); return (w.length > 1 ? w.map((x) => x[0]).join('') : w[0] || '').slice(0, 3).toUpperCase(); };
  function nome(pai, i, r) {
    const c = C[i], s = el('span', { class: 'cl' }, pai);
    const b = () => { const e = el('span', { class: 'badge ' + (ESC[c.c] ? 'esc' : 'sig'), 'aria-hidden': 'true' }); if (ESC[c.c]) { const im = el('img', { src: ESC[c.c], alt: '', loading: 'lazy' }, e); im.onerror = () => { e.className = 'badge sig'; e.textContent = sigla(c.c); }; } else e.textContent = sigla(c.c); return e; };
    const n = el('span', { class: 'nm' }, null, c.c.replace(/-[A-Z]{2}$/, '')); el('small', {}, n, c.uf);
    if (r) s.append(n, b()); else s.append(b(), n);
    return s;
  }

  // ---------- contas: as mesmas do simula.py
  const fat = [1]; for (let k = 1; k < 16; k++) fat[k] = fat[k - 1] * k;
  const poi = (l) => fat.map((f, k) => Math.exp(-l) * l ** k / f);
  const lams = (h, a, m) => { const x = Math.asinh((C[h].r - C[a].r + m) / (2 * M.mu)); return [M.mu * Math.exp(x), M.mu * Math.exp(-x)]; };
  const mando = (f, p) => (f === 9 ? 0 : p ? -M.mando : M.mando);
  const memo = {};
  function pPassa(f, h, a) {                              // chance do mandante (da ida) avançar: soma de Poissons = Poisson da soma
    const k = `${F(f).pernas}|${f === 9}|${h}|${a}`; if (memo[k] != null) return memo[k];
    let L = 0, A = 0; for (let p = 0; p < F(f).pernas; p++) { const [x, y] = lams(h, a, mando(f, p)); L += x; A += y; }
    const X = poi(L), Y = poi(A); let w = 0, e = 0;
    for (let i = 0; i < 16; i++) for (let j = 0; j < 16; j++) { const q = X[i] * Y[j]; if (i > j) w += q; else if (i === j) e += q; }
    return (memo[k] = w + e / 2);
  }
  const sorteiaGols = (l) => { let u = Math.random(), k = 0, p = Math.exp(-l), s = p; while (u > s && k < 15) { k++; p *= l / k; s += p; } return k; };
  const rad = Math.PI / 180;
  const km = (a, b) => { const x = C[a], y = C[b], h = Math.sin((y.la - x.la) * rad / 2) ** 2 + Math.cos(x.la * rad) * Math.cos(y.la * rad) * Math.sin((y.lo - x.lo) * rad / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
  const embaralha = (v) => { v = v.slice(); for (let i = v.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; } return v; };
  const proibido = (f, a, b) => (f <= 2 && C[a].uf === C[b].uf) || (f === 2 && C[a].b && C[b].b) || (f === 3 && C[a].f === 3 && C[b].f === 3);

  // sorteio dos confrontos de uma fase, com as regras do regulamento
  function sorteiaFase(f, times) {
    let pares = null;
    if (f === 5) { const o = times.slice().sort((a, b) => (C[b].rnc || 0) - (C[a].rnc || 0)), m = o.length / 2, v = embaralha(o.slice(m)); pares = o.slice(0, m).map((x, i) => [x, v[i]]); }
    else if (f > 5) { const v = embaralha(times); pares = []; for (let i = 0; i < v.length; i += 2) pares.push([v[i], v[i + 1]]); }
    else {
      const op = {}; for (const a of times) op[a] = times.reduce((s, b) => s + (b !== a && !proibido(f, a, b) ? 1 : 0), 0);
      for (let t = 0; t < 300 && !pares; t++) {
        const r = []; let livre = embaralha(times).sort((a, b) => op[a] - op[b]);
        while (livre.length) {
          const a = livre.shift(), cand = livre.filter((b) => !proibido(f, a, b)); if (!cand.length) break;
          const w = cand.map((b) => Math.exp(-km(a, b) / M.km)); let u = Math.random() * w.reduce((x, y) => x + y, 0), k = 0;
          while (k < w.length - 1 && (u -= w[k]) > 0) k++;
          r.push([a, cand[k]]); livre = livre.filter((x) => x !== cand[k]);
        }
        if (!livre.length && r.length === times.length / 2) pares = r;
      }
      if (!pares) return null;
    }
    return pares.map(([a, b]) => (f === 3 && C[a].f === 3 ? [a, b] : f === 3 && C[b].f === 3 ? [b, a] : Math.random() < 0.5 ? [a, b] : [b, a]));
  }

  // ---------- estado: o que é real fica travado; o resto é palpite
  let S = {}; try { S = JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) {}
  const REAL = {};                                        // { fase: [{ h, a, venc: 0|1|null, pernas: [[gh, ga]|null], pen, prov }] }
  for (const f in D.reais) REAL[f] = D.reais[f].map((c) => ({ h: IDX[c.h], a: IDX[c.a], venc: c.venc ? (c.venc === c.h ? 0 : 1) : null,
    pernas: c.jogos.map((j) => (j[1] == null ? null : j[0] === c.h ? [j[1], j[2]] : [j[2], j[1]])),
    pen: (() => { const j = c.jogos[c.jogos.length - 1]; return j[3] == null ? null : j[0] === c.h ? [j[3], j[4]] : [j[4], j[3]]; })(), prov: c.jogos.some((j) => j[7]), jogos: c.jogos }));
  const pares = (f) => (REAL[f] && REAL[f].length === F(f).times / 2 && f <= (M.fase || 9) ? REAL[f].map((c) => [c.h, c.a]) : (S[f] || {}).p || null);
  const travado = (f, k) => { const r = REAL[f] && f <= (M.fase || 9) ? REAL[f][k] : null; return r && r.venc != null ? r : null; };
  function gols(f, k) {                                   // gols por perna; perna real não muda
    const r = REAL[f] && f <= (M.fase || 9) ? REAL[f][k] : null, g = ((S[f] || {}).g || {})[k] || [];
    return Array.from({ length: F(f).pernas }, (_, p) => (r && r.pernas[p]) || g[p] || null);
  }
  const soma = (g) => (g.every((x) => x && x[0] != null && x[1] != null) ? g.reduce((s, x) => [s[0] + x[0], s[1] + x[1]], [0, 0]) : null);
  function venc(f, k) {
    const r = travado(f, k); if (r) return r.venc;
    const t = soma(gols(f, k)); if (t && t[0] !== t[1]) return t[0] > t[1] ? 0 : 1;
    const v = ((S[f] || {}).v || {})[k]; return v === 0 || v === 1 ? v : null;
  }
  const completa = (f) => { const p = pares(f); return !!p && p.every((_, k) => venc(f, k) != null); };
  const passou = (f) => pares(f).map((p, k) => p[venc(f, k)]);
  const participantes = (f) => (f === 1 ? [] : passou(f - 1)).concat(C.map((c, i) => (c.f === f ? i : -1)).filter((i) => i >= 0));
  function corta(f) { for (let x = f; x <= 9; x++) if (!(REAL[x] && x <= (M.fase || 9))) delete S[x]; else if (S[x] && x > f - 1) delete S[x]; }
  function confere() {                                    // palpite antigo que não combina mais com os resultados reais: descarta dali em diante
    for (let f = 2; f <= 9; f++) {
      if (!S[f] || !S[f].p || (REAL[f] && f <= (M.fase || 9))) continue;
      if (!completa(f - 1)) { corta(f); return; }
      const a = participantes(f).sort().join(), b = S[f].p.flat().sort().join(); if (a !== b) { corta(f); return; }
    }
  }
  function salva() { try { if (Object.keys(S).length) localStorage.setItem(LS, JSON.stringify(S)); else localStorage.removeItem(LS); } catch (e) {} }
  const guarda = (f) => (S[f] = S[f] || {});
  function poeGols(f, k, g) { const o = guarda(f); o.g = o.g || {}; if (g.some(Boolean)) o.g[k] = g; else delete o.g[k]; }
  function poeVenc(f, k, v) { const o = guarda(f); o.v = o.v || {}; if (v == null) delete o.v[k]; else o.v[k] = v; }
  const depois = (f) => { for (let x = f + 1; x <= 9; x++) if (S[x]) return true; return false; };
  function mexe(f) { if (!depois(f)) return true; if (!confirm('Mudar esta fase apaga o que você simulou nas fases seguintes. Continuar?')) return false; corta(f + 1); return true; }

  function sorteiaJogo(f, k) {
    const [h, a] = pares(f)[k], r = REAL[f] && f <= (M.fase || 9) ? REAL[f][k] : null, g = [];
    for (let p = 0; p < F(f).pernas; p++) { const [x, y] = lams(h, a, mando(f, p)); g.push((r && r.pernas[p]) || [sorteiaGols(x), sorteiaGols(y)]); }
    const t = soma(g); poeGols(f, k, g); poeVenc(f, k, t[0] === t[1] ? +(Math.random() < 0.5) : null);
  }
  function sorteiaPares(f) { const p = sorteiaFase(f, participantes(f)); if (!p) return false; S[f] = { p }; return true; }

  // ---------- simulador
  function campanha(i) {
    const L = [];
    for (let f = C[i].f; f <= 9; f++) { const p = pares(f); if (!p) break; const k = p.findIndex((x) => x.includes(i)); if (k < 0) break; const v = venc(f, k), l = p[k].indexOf(i); L.push({ f, k, l, adv: p[k][1 - l], v, ok: v == null ? null : v === l }); if (v !== l) break; }
    return L;
  }
  function textoPlacar(f, k, l) {
    const g = gols(f, k), t = soma(g), v = venc(f, k); if (!t) return v == null ? '' : l == null ? '' : v === l ? 'passou' : 'caiu';
    const s = l ? `${t[1]} a ${t[0]}` : `${t[0]} a ${t[1]}`; return s + (t[0] === t[1] ? ' (pên.)' : '');
  }
  function listaCampanha(pai, i) {
    const ul = el('ul', { class: 'cmn' }, pai);
    for (const c of campanha(i)) { const li = el('li', {}, ul); el('span', {}, li, F(c.f).curto); nome(el('span', {}, li), c.adv); el('b', { class: c.ok === false ? 'perdeu' : null }, li, textoPlacar(c.f, c.k, c.l) || 'a jogar'); }
  }
  function confronto(pai, f, k, par) {
    const [h, a] = par, real = travado(f, k), v = venc(f, k), ph = pPassa(f, h, a), g = gols(f, k), t = soma(g);
    const s = el('div', { class: 'ser' + (real ? ' real' : '') }, pai);
    const lado = (l) => { const b = el('button', { type: 'button', class: 'lado' + (l ? ' r' : '') + (v === l ? ' ven' : ''), 'aria-pressed': String(v === l) }, s); nome(b, par[l], !!l); if (real) b.disabled = true;
      b.addEventListener('click', () => {
        if (!mexe(f)) return;
        const emp = t && t[0] === t[1];
        if (v === l) { poeVenc(f, k, null); poeGols(f, k, []); }
        else { poeVenc(f, k, l); if (t && !emp) poeGols(f, k, []); }
        salva(); render(); }); };
    lado(0);
    const m = el('div', { class: 'p' }, s);
    if (t) { el('b', {}, m, `${t[0]}–${t[1]}`); const pen = real && real.pen ? `pên. ${real.pen[0]}–${real.pen[1]}` : t[0] === t[1] ? 'pênaltis' : F(f).pernas > 1 ? 'soma' : ''; if (pen) el('small', {}, m, pen); if (real && real.prov) el('small', {}, m, 'provisório'); }
    else { const q = Math.round(ph * 100); m.textContent = `${q} · ${100 - q}`; el('small', {}, m, '% de passar'); }
    lado(1);
    if (F(f).pernas > 1 && t) el('div', { class: 'legs' }, s, `Ida ${g[0][0]}–${g[0][1]} · volta ${g[1][0]}–${g[1][1]}`);
    if (st.placar && !real) {
      const cx = el('div', { class: 'scores' }, s), r = REAL[f] && f <= (M.fase || 9) ? REAL[f][k] : null;
      for (let p = 0; p < F(f).pernas; p++) {
        const sp = el('span', { class: 'par' }, cx); if (F(f).pernas > 1) el('span', { class: 'lg' }, sp, p ? 'Volta' : 'Ida');
        const inp = [0, 1].map((l) => { const i = el('input', { type: 'number', inputmode: 'numeric', min: 0, max: 20, 'aria-label': `Gols de ${C[par[l]].c}${F(f).pernas > 1 ? (p ? ' na volta' : ' na ida') : ''}` }); if (g[p] && g[p][l] != null) i.value = g[p][l]; if (r && r.pernas[p]) i.disabled = true; return i; });
        sp.append(inp[0], el('span', {}, null, 'x'), inp[1]);
        for (const i of inp) i.addEventListener('change', () => {
          const n = (x) => (x.value === '' ? null : Math.max(0, Math.min(20, Math.round(+x.value) || 0)));
          if (!mexe(f)) { render(); return; }
          const z = gols(f, k).map((x) => (x ? x.slice() : null)); const q = [n(inp[0]), n(inp[1])]; z[p] = q[0] == null && q[1] == null ? null : q;
          poeGols(f, k, z); poeVenc(f, k, null); salva(); if (q[0] != null && q[1] != null || q.every((x) => x == null)) render();
        });
      }
      if (t && t[0] === t[1] && v == null) el('span', { class: 'scl' }, cx, 'Empate: toque em quem vence nos pênaltis');
    }
  }
  const botao = (pai, txt, fn, pri) => { const b = el('button', { type: 'button', class: 'btn' + (pri ? ' pri' : '') }, pai, txt); b.addEventListener('click', fn); return b; };
  const irPara = (f) => { st.fase = f; render(); const y = $('s-fases').getBoundingClientRect().top + scrollY - 90; if (scrollY > y) scrollTo({ top: y }); };
  function simRender() {
    confere();
    const f = st.fase, fi = F(f), ps = pares(f), pronto = completa(f), ti = st.time ? IDX[st.time] : null;
    const bf = $('s-fases'), rol = bf.scrollLeft; bf.replaceChildren();
    for (const x of D.fases) { const b = el('button', { type: 'button', 'aria-pressed': String(x.n === f) }, bf, (completa(x.n) ? '✓ ' : '') + x.curto); if (!pares(x.n) && !(x.n > 1 && completa(x.n - 1))) b.disabled = true; b.addEventListener('click', () => { st.fase = x.n; render(); }); }
    bf.scrollLeft = rol; const at = bf.querySelector('[aria-pressed=true]'); if (at.offsetLeft < bf.scrollLeft + 16 || at.offsetLeft + at.offsetWidth > bf.scrollLeft + bf.clientWidth - 16) bf.scrollLeft = at.offsetLeft - (bf.clientWidth - at.offsetWidth) / 2;
    $('s-nome').textContent = fi.nome;
    const feitos = ps ? ps.filter((_, k) => venc(f, k) != null).length : 0;
    $('s-info').textContent = `${fi.datas} · ${fi.pernas > 1 ? 'ida e volta' : 'jogo único'}${ps ? ` · ${feitos} de ${ps.length} ${ps.length > 1 ? 'definidos' : 'definido'}` : ''}`;
    const ac = $('s-acoes'); ac.replaceChildren(); const meu = ps && !(REAL[f] && f <= (M.fase || 9));
    const abertos = ps ? ps.some((_, k) => !travado(f, k)) : false;
    if (abertos) {
      botao(ac, 'Sortear resultados', () => { if (!mexe(f)) return; ps.forEach((_, k) => { if (!travado(f, k)) sorteiaJogo(f, k); }); salva(); render(); });
      if (!pronto) botao(ac, 'Completar com os favoritos', () => { ps.forEach((p, k) => { if (venc(f, k) == null) { const t = soma(gols(f, k)); if (!t) poeGols(f, k, []); poeVenc(f, k, pPassa(f, p[0], p[1]) >= 0.5 ? 0 : 1); } }); salva(); render(); });
      if (f > 1 && meu) botao(ac, 'Sortear outros confrontos', () => { if (!mexe(f)) return; sorteiaPares(f); salva(); render(); });
      const bp = botao(ac, st.placar ? 'Esconder placares' : 'Digitar placares', () => { st.placar = !st.placar; render(); }); bp.setAttribute('aria-pressed', String(st.placar));
    }
    const cx = $('s-jogos'); cx.replaceChildren(); cx.classList.toggle('um', !ps || ps.length < 2 || ti != null);
    if (!ps) { el('p', { class: 'aviso' }, cx, 'Os confrontos desta fase ainda não foram sorteados.'); botao(cx, 'Sortear confrontos', () => { sorteiaPares(f); salva(); render(); }, true); }
    else {
      const L = ps.map((p, k) => [p, k]).filter(([p]) => ti == null || p.includes(ti));
      if (!L.length) { const c = campanha(ti), u = c[c.length - 1]; el('p', { class: 'aviso' }, cx, C[ti].f > f ? `${st.time} entra na ${F(C[ti].f).nome}.` : u && u.ok === false ? `${st.time} parou na ${F(u.f).nome}.` : `${st.time} não está nesta fase.`); }
      const meio = L.length > 1 ? Math.ceil(L.length / 2) : 1; let col = null;
      L.forEach(([p, k], i) => { if (i % meio === 0) col = el('div', { class: 'bcol' }, cx); confronto(col, f, k, p); });
    }
    const px = $('s-prox'); px.replaceChildren();
    if (pronto && f < 9) botao(px, pares(f + 1) ? `Ver: ${F(f + 1).nome}` : `Sortear confrontos: ${F(f + 1).nome}`, () => { if (!pares(f + 1)) { sorteiaPares(f + 1); salva(); } irPara(f + 1); }, true);
    const camp = completa(9) ? passou(9)[0] : null, cc = $('s-camp'); cc.hidden = camp == null; cc.replaceChildren();
    if (camp != null) { const d = el('div', { class: 'camp' }, cc); el('div', { class: 'lbl' }, d, M.campeao ? 'Campeão da Copa do Brasil 2027' : 'Campeão na sua simulação'); nome(el('div', { class: 'big' }, d), camp); listaCampanha(d, camp); }
    const pt = $('s-time'); pt.hidden = ti == null || ti === camp || !campanha(ti).length; pt.replaceChildren();
    if (!pt.hidden) { el('h2', {}, pt, `${st.time} na sua simulação`); listaCampanha(pt, ti); }
  }
  $('s-tudo').addEventListener('click', () => {
    const ini = M.fase || 9; if (Object.keys(S).length && completa(9) === false && !confirm('Simular até a final mantém o que você já definiu e sorteia o resto. Continuar?')) return;
    if (completa(9)) for (let f = 1; f <= 9; f++) delete S[f];
    for (let f = ini; f <= 9; f++) { confere(); if (!pares(f) && !sorteiaPares(f)) break; pares(f).forEach((_, k) => { if (venc(f, k) == null) sorteiaJogo(f, k); }); }
    st.fase = 9; salva(); render(); scrollTo({ top: 0 });
  });
  $('s-limpa').addEventListener('click', () => { if (Object.keys(S).length && !confirm('Apagar toda a sua simulação?')) return; S = {}; st.fase = M.fase || 9; salva(); render(); });

  // ---------- chances, resultados e fases
  function chances() {
    const um = st.time ? T[IDX[st.time]] : null; $('ch-todos').hidden = !!um; $('ch-um').hidden = !um;
    $('t-chances').textContent = um ? `Chances: ${st.time}` : 'Quem pode ser campeão';
    if (um) {
      const cx = $('ch-um'), i = IDX[st.time]; cx.replaceChildren();
      for (let f = Math.max(C[i].f, 1) + 1; f <= 10; f++) { const d = el('div', {}, cx); el('span', {}, d, f === 10 ? 'Título' : F(f).curto); el('i', { style: `--w:${um['f' + f]}%` }, d); el('b', {}, d, pct(um['f' + f])); }
      el('p', { class: 'aviso' }, cx, `${C[i].rnc ? `${C[i].rnc.toLocaleString('pt-BR')} pontos no Ranking Nacional de Clubes 2027` : 'Sem pontos no Ranking Nacional de Clubes 2027'}. Entra na ${F(C[i].f).nome}.`);
      if (um.adv && um.adv.fase <= 4 && um.adv.l.length) { el('h3', {}, cx, `Adversários mais prováveis na ${F(um.adv.fase).nome}`); const ul = el('ul', { class: 'cmn' }, cx); um.adv.l.forEach(([k, p], n) => { const li = el('li', {}, ul); el('span', {}, li, `${n + 1}º`); nome(el('span', {}, li), k); el('b', {}, li, pct(p)); }); }
      return;
    }
    const L = T.map((r, i) => ({ r, i })).filter((x) => x.r.f10 > 0 || C[x.i].f > (M.fase || 9) || st.todos).sort((a, b) => b.r.f10 - a.r.f10 || b.r.f6 - a.r.f6 || b.r.f5 - a.r.f5 || b.r.f3 - a.r.f3);
    const dz = $('dz'); dz.replaceChildren();
    for (const { r, i } of st.todos ? L : L.slice(0, 20)) {
      const d = el('div', { class: 'dz-row', role: 'button', tabindex: 0 }, dz); nome(el('span', { class: 'dz-t' }, d), i); el('b', { class: 'dz-n' }, d, pct(r.f10));
      const b = el('div', { class: 'dz-b' }, d);
      for (const [c, v] of [['zc1', r.f10], ['zc2', r.f8 - r.f10], ['zc3', r.f6 - r.f8], ['zc4', 100 - r.f6]]) if (v > 0.3) el('i', { class: c, style: `flex:${v} 0 0` }, b, v >= 9 ? Math.round(v) + '%' : '');
      const vai = () => filtra(C[i].c); d.addEventListener('click', vai); d.addEventListener('keydown', (e) => { if (e.key === 'Enter') vai(); });
    }
    $('ch-mais').textContent = st.todos ? 'Mostrar só os 20 primeiros' : 'Ver os 128 clubes';
  }
  function resultados() {
    const cx = $('reais'); cx.replaceChildren(); let algum = false; const guardaP = st.placar; st.placar = false;
    for (let f = 9; f >= 1; f--) { const L = (REAL[f] || []).map((c, k) => [c, k]).filter(([c]) => c.venc != null && (!st.time || [c.h, c.a].includes(IDX[st.time]))); if (!L.length) continue; algum = true; const col = el('div', { class: 'bcol' }, cx); el('h3', {}, col, F(f).nome); for (const [c, k] of L) confronto(col, f, k, [c.h, c.a]); }
    st.placar = guardaP; $('p-reais').hidden = !algum;
  }
  const ul = $('fases'); for (const f of D.fases) { const li = el('li', { class: f.n === M.fase ? 'ag' : null }, ul); el('b', {}, li, f.nome); el('span', { class: 'd' }, li, f.datas); el('small', {}, li, `${f.times} clubes · ${f.pernas > 1 ? 'ida e volta' : 'jogo único'} · ${f.quem}`); }

  // ---------- filtro e abas
  const sel = $('f-time'); C.map((c) => c.c).sort((a, b) => a.localeCompare(b, 'pt-BR')).forEach((c) => el('option', { value: c }, sel, `${c.replace(/-[A-Z]{2}$/, '')} (${C[IDX[c]].uf})`));
  const filtra = (t) => { sel.value = t; sel.dispatchEvent(new Event('change')); scrollTo({ top: 0 }); };
  sel.onchange = () => { st.time = sel.value; render(); };
  $('f-reset').addEventListener('click', () => filtra('')); $('ch-mais').addEventListener('click', () => { st.todos = !st.todos; chances(); });
  for (const k of ['proj', 'sim']) $('tab-' + k).addEventListener('click', () => { for (const x of ['proj', 'sim']) { $('tab-' + x).setAttribute('aria-selected', String(x === k)); $('v-' + x).hidden = x !== k; } });
  function render() { chances(); resultados(); simRender(); }
  $('base-txt').textContent = `Atualizado em ${M.gerado}. Dados de ${M.data_base}: ${M.nota}.`; $('m-fonte').textContent = 'Fontes: ' + M.fonte;
  render();
  fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { ESC = m; render(); }).catch(() => {});
})();
