/* Contas do simulador da F1 (31/12/2026): pontuação, desempate e quem ainda pode ser campeão. Sem nada de tela, para dar para testar.
   Estado = { pil: { id: { id, eq, pts, c } }, eq: { id: { id, pts, c } } }; c[i] = quantas vezes chegou em (i+1)º em corridas de domingo. */
(function (raiz) {
  const PTS = { c: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1], s: [8, 7, 6, 5, 4, 3, 2, 1] };   // pontuação de 2026, mantida em 2027
  const MAX = { pil: { c: 25, s: 8 }, eq: { c: 43, s: 15 } };                            // o máximo que um piloto / uma equipe faz por prova
  const DIA = 864e5;
  const feita = (c, k) => !!(c.res && c.res[k === 's' ? 'sprint' : 'corrida']);
  const quando = (c, k) => { const s = k === 's' ? (c.sessoes || {}).sprint || c.corrida : c.corrida; return +new Date(s.includes('T') ? s : s + 'T12:00:00Z'); };
  const provas = (t) => t.corridas.flatMap((c) => (c.sprint ? ['s', 'c'] : ['c']).map((k) => ({ c, k, id: `${c.gp}:${k}`, feita: feita(c, k) })));
  // prova sem resultado 10 dias depois da data: cancelada, não conta mais
  const abertas = (t, agora) => provas(t).filter((p) => !p.feita && quando(p.c, p.k) + 10 * DIA > agora);

  const novo = (x) => ({ ...x, pts: 0, c: [] });
  const zero = (t) => ({ pil: Object.fromEntries(t.pilotos.map((p) => [p.id, novo({ id: p.id, eq: p.eq })])), eq: Object.fromEntries(t.equipes.map((e) => [e.id, novo({ id: e.id })])) });
  function marca(E, pil, eq, pos, pts, k) {
    for (const x of [E.pil[pil], E.eq[eq]]) if (x) { x.pts += pts; if (k === 'c' && typeof pos === 'number') x.c[pos - 1] = (x.c[pos - 1] || 0) + 1; }
  }
  // soma os resultados reais das etapas até "ate" (todas, se vazio)
  function real(t, ate) {
    const E = zero(t);
    for (const p of provas(t)) if (p.feita && (ate == null || p.c.r <= ate)) for (const r of p.c.res[p.k === 's' ? 'sprint' : 'corrida']) marca(E, r[1], r[2], r[0], r[7] || 0, p.k);
    return E;
  }
  // situação de hoje: a tabela oficial manda nos pontos (punição no campeonato, por exemplo). Com a Sprint já disputada e a
  // corrida ainda não, a tabela oficial pode não ter a Sprint: aí vale a soma dos resultados.
  function hoje(t) {
    const E = real(t), meio = t.corridas.some((c) => feita(c, 's') && !feita(c, 'c'));
    if (!meio && t.feitas) { for (const p of t.pilotos) E.pil[p.id].pts = p.pts; for (const e of t.equipes) E.eq[e.id].pts = e.pts; }
    return E;
  }
  const palpite = (E, p, ordem) => ordem.forEach((id, i) => { if (id && E.pil[id]) marca(E, id, E.pil[id].eq, i + 1, PTS[p.k][i] || 0, p.k); });

  // desempate: mais vitórias, depois mais segundos lugares, e assim por diante (só corridas de domingo)
  const conta = (a, b) => { for (let i = 0; i < 30; i++) { const d = (b[i] || 0) - (a[i] || 0); if (d) return d; } return 0; };
  const ordena = (o) => Object.values(o).sort((a, b) => b.pts - a.pts || conta(a.c, b.c));

  const resto = (ps, tipo) => ps.reduce((s, p) => s + MAX[tipo][p.k], 0);
  // ainda pode ser campeão = ganhando tudo o que falta (equipe: dobradinha), com os rivais zerados, ninguém fica na frente
  function vivos(lista, ps, tipo) {
    const R = resto(ps, tipo), g = ps.filter((p) => p.k === 'c').length;
    return lista.filter((x) => {
      const c = [...x.c]; c[0] = (c[0] || 0) + g; if (tipo === 'eq') c[1] = (c[1] || 0) + g;
      return lista.every((y) => y === x || x.pts + R > y.pts || (x.pts + R === y.pts && conta(c, y.c) <= 0));
    }).map((x) => x.id);
  }
  // temporada já disputada: em que etapa cada um saiu da briga e em que etapa o título foi decidido
  function historia(t, tipo) {
    const saiu = {}; let campeao = null;
    for (const c of t.corridas) {
      if (!feita(c, 'c')) break;
      const L = ordena(real(t, c.r)[tipo]), v = vivos(L, provas(t).filter((p) => p.c.r > c.r), tipo);
      for (const x of L) if (!v.includes(x.id) && !saiu[x.id]) saiu[x.id] = c.r;
      if (v.length === 1 && !campeao) campeao = { id: v[0], r: c.r };
    }
    return { saiu, campeao };
  }
  const api = { PTS, MAX, provas, abertas, real, hoje, palpite, ordena, resto, vivos, historia };
  if (typeof module !== 'undefined') module.exports = api; else raiz.F1Conta = api;
})(typeof window === 'undefined' ? globalThis : window);
