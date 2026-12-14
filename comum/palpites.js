/* Palpites salvos no seu @ (14/12/2026): login só com um nome de usuário, sem e-mail e sem senha.
   Os palpites ficam no Supabase (projeto "simuladores"), um registro por @ e por simulador; entrando com o mesmo @
   em outro aparelho, eles aparecem. Atenção: quem digitar o seu @ vê e pode mudar os seus palpites.
   Cada página define window.PALPITES = { simulador, chaves: [chaves do localStorage], ancora: seletor onde fica o login }. */
(function () {
  const C = window.PALPITES;
  if (!C) return;
  const URL = 'https://snrbohrcjmckehxhfpiw.supabase.co/rest/v1/rpc/';
  const CHAVE = 'sb_publishable_HptFVk_Luhw5vOIGnfLPow_D7UnEkSq';
  const LS = 'palpites-usuario';
  const ls = window.localStorage;
  const setOrig = Storage.prototype.setItem, remOrig = Storage.prototype.removeItem;
  const rpc = (nome, corpo) => fetch(URL + nome, {
    method: 'POST', headers: { apikey: CHAVE, Authorization: 'Bearer ' + CHAVE, 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  }).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  const normal = (s) => String(s || '').trim().replace(/^@+/, '').toLowerCase();
  const valido = (u) => /^[a-z0-9_.]{3,30}$/.test(u);
  let usuario = null; try { usuario = ls.getItem(LS); } catch (e) {}
  if (usuario && !valido(usuario)) usuario = null;
  const local = () => { const o = {}; for (const k of C.chaves) { try { const v = ls.getItem(k); if (v != null) o[k] = v; } catch (e) {} } return o; };
  const igual = (a, b) => JSON.stringify(a || {}) === JSON.stringify(b || {});
  function aplica(dados) {
    for (const k of C.chaves) {
      try { if (dados && dados[k] != null) setOrig.call(ls, k, dados[k]); else remOrig.call(ls, k); } catch (e) {}
    }
  }

  // ---- caixa de login (no lugar do "Copiar link do palpite")
  const anc = document.querySelector(C.ancora);
  if (!anc) return;
  if (/sim-share|s-link/.test(anc.id || '')) anc.hidden = true;
  const box = document.createElement('div'); box.className = 'palp';
  anc.parentNode.insertBefore(box, anc.nextSibling);
  const st = document.createElement('style');
  st.textContent = `.palp{display:flex;flex-wrap:wrap;align-items:center;gap:8px;width:100%}
  .palp input{font:inherit;font-size:.9rem;padding:8px 12px;border-radius:999px;border:1px solid var(--app-line,#ddd);background:var(--app-card,#fff);color:var(--app-fg,#111);width:170px}
  .palp .eu{font-weight:700} .palp .st{font-size:.78rem;color:var(--app-mut,#777)} .palp button{cursor:pointer}`;
  document.head.appendChild(st);
  const mk = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  let status = null;
  const msg = (t) => { if (status) status.textContent = t; };
  function desenha() {
    box.replaceChildren();
    if (!usuario) {
      const inp = mk('input'); inp.placeholder = 'seu @ (ex.: @juninho)'; inp.autocapitalize = 'none'; inp.spellcheck = false; inp.setAttribute('aria-label', 'Seu @');
      const b = mk('button', 'btn pri', 'Entrar'); b.type = 'button';
      status = mk('span', 'st', 'Entre com um @ para seus palpites ficarem salvos e aparecerem em qualquer aparelho.');
      const vai = () => entrar(inp.value);
      b.onclick = vai; inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') vai(); });
      box.append(inp, b, status);
    } else {
      box.append(mk('span', 'eu', '@' + usuario));
      status = mk('span', 'st', 'palpites salvos neste @');
      const s = mk('button', 'btn', 'Sair'); s.type = 'button'; s.onclick = sair;
      box.append(status, s);
    }
  }
  function entrar(txt) {
    const u = normal(txt);
    if (!valido(u)) { msg('Use de 3 a 30 letras, números, ponto ou _ (sem espaço).'); return; }
    msg('Entrando…');
    rpc('carregar_palpites', { p_usuario: u, p_simulador: C.simulador }).then((dados) => {
      usuario = u; try { setOrig.call(ls, LS, u); } catch (e) {}
      if (dados && Object.keys(dados).length) { aplica(dados); location.reload(); return; }
      // @ novo: guarda os palpites que já estão neste aparelho
      return salvaAgora().then(() => desenha());
    }).catch(() => msg('Sem conexão com o servidor agora. Tente de novo em instantes.'));
  }
  function sair() {
    try { remOrig.call(ls, LS); } catch (e) {}
    usuario = null; aplica(null); location.reload();
  }
  let timer = null, ultimo = null;
  function salvaAgora() {
    const dados = local(); ultimo = dados;
    msg('salvando…');
    return rpc('salvar_palpites', { p_usuario: usuario, p_simulador: C.simulador, p_dados: dados })
      .then(() => { const d = new Date(); msg(`salvo às ${d.getHours()}h${String(d.getMinutes()).padStart(2, '0')}`); })
      .catch(() => msg('sem conexão: o palpite ficou só neste aparelho; tento de novo na próxima mudança'));
  }
  // cada vez que a página grava um palpite, manda para o servidor (junta mudanças seguidas)
  Storage.prototype.setItem = function (k, v) {
    setOrig.call(this, k, v);
    if (this === ls && usuario && C.chaves.includes(k)) { clearTimeout(timer); timer = setTimeout(salvaAgora, 1200); }
  };
  Storage.prototype.removeItem = function (k) {
    remOrig.call(this, k);
    if (this === ls && usuario && C.chaves.includes(k)) { clearTimeout(timer); timer = setTimeout(salvaAgora, 1200); }
  };
  desenha();
  // já logado: traz a versão do servidor (pode ter mudado em outro aparelho)
  if (usuario) {
    rpc('carregar_palpites', { p_usuario: usuario, p_simulador: C.simulador }).then((dados) => {
      if (dados && !igual(dados, local())) {
        const ja = sessionStorage.getItem('palp-recarregou');
        aplica(dados);
        if (!ja) { sessionStorage.setItem('palp-recarregou', '1'); location.reload(); }
      } else if (!dados && Object.keys(local()).length) salvaAgora();
      sessionStorage.removeItem('palp-recarregou');
    }).catch(() => msg('sem conexão: mostrando os palpites deste aparelho'));
  }
})();
