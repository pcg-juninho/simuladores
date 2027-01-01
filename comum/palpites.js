/* Palpites salvos no seu @ (14/12/2026): login com um nome de usuário e um PIN de 4 números, sem e-mail.
   Os palpites ficam no Supabase (projeto "simuladores"), um registro por @ e por simulador; entrando com o mesmo @
   em outro aparelho (com o mesmo PIN), eles aparecem. Na primeira vez com um @, a pessoa cria o PIN; 5 erros seguidos
   bloqueiam o @ por 15 minutos. O PIN fica guardado no servidor só como hash.
   Cada página define window.PALPITES = { simulador, chaves: [chaves do localStorage], ancora: seletor onde fica o login }. */
(function () {
  const C = window.PALPITES;
  if (!C) return;
  const URL = 'https://snrbohrcjmckehxhfpiw.supabase.co/rest/v1/rpc/';
  const CHAVE = 'sb_publishable_HptFVk_Luhw5vOIGnfLPow_D7UnEkSq';
  const LS = 'palpites-usuario', LP = 'palpites-pin';
  const ls = window.localStorage;
  const setOrig = Storage.prototype.setItem, remOrig = Storage.prototype.removeItem;
  const rpc = (nome, corpo) => fetch(URL + nome, {
    method: 'POST', headers: { apikey: CHAVE, Authorization: 'Bearer ' + CHAVE, 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  }).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  const normal = (s) => String(s || '').trim().replace(/^@+/, '').toLowerCase();
  const valido = (u) => /^[a-z0-9_.]{3,30}$/.test(u);
  let usuario = null, pin = null; try { usuario = ls.getItem(LS); pin = ls.getItem(LP); } catch (e) {}
  if (usuario && (!valido(usuario) || !/^[0-9]{4}$/.test(pin || ''))) { usuario = null; pin = null; }
  const pinOk = (x) => /^[0-9]{4}$/.test(x);
  const erroTxt = (r) => r.erro === 'PIN_ERRADO' ? `PIN errado. ${r.restantes ? `Restam ${r.restantes} tentativa(s) antes de bloquear por 15 minutos.` : ''}`
    : r.erro === 'BLOQUEADO' ? `Muitas tentativas erradas: este @ está bloqueado até ${r.ate}.`
    : r.erro === 'PIN_INVALIDO' ? 'O PIN tem 4 números.' : 'Não deu para entrar. Confira o @ e o PIN.';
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
  const campo = (ph, pinCampo) => {
    const inp = mk('input'); inp.placeholder = ph; inp.spellcheck = false; inp.autocapitalize = 'none';
    if (pinCampo) { inp.type = 'password'; inp.inputMode = 'numeric'; inp.maxLength = 4; inp.autocomplete = 'off'; inp.style.width = '110px'; }
    return inp;
  };
  function desenha(passo, u0) {
    box.replaceChildren();
    if (usuario) {
      box.append(mk('span', 'eu', '@' + usuario));
      status = mk('span', 'st', 'palpites salvos neste @');
      const s = mk('button', 'btn', 'Sair'); s.type = 'button'; s.onclick = sair;
      box.append(status, s); return;
    }
    if (!passo) {                                   // 1º passo: o @
      const inp = campo('seu @ (ex.: @juninho)');
      const b = mk('button', 'btn pri', 'Continuar'); b.type = 'button';
      status = mk('span', 'st', 'Entre com um @ e um PIN para seus palpites ficarem salvos e aparecerem em qualquer aparelho. Sem entrar, eles somem ao recarregar a página.');
      const vai = () => {
        const u = normal(inp.value);
        if (!valido(u)) { msg('Use de 3 a 30 letras, números, ponto ou _ (sem espaço).'); return; }
        msg('Conferindo…');
        rpc('situacao_usuario', { p_usuario: u }).then((sit) => desenha(sit === 'novo' ? 'criar' : 'pin', u))
          .catch(() => msg('Sem conexão com o servidor agora. Tente de novo em instantes.'));
      };
      b.onclick = vai; inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') vai(); });
      box.append(inp, b, status); return;
    }
    box.append(mk('span', 'eu', '@' + u0));
    const p1 = campo(passo === 'criar' ? 'crie um PIN' : 'seu PIN', true);
    const p2 = passo === 'criar' ? campo('repita o PIN', true) : null;
    const b = mk('button', 'btn pri', 'Entrar'); b.type = 'button';
    const v = mk('button', 'btn', 'Voltar'); v.type = 'button'; v.onclick = () => desenha();
    status = mk('span', 'st', passo === 'criar' ? '@ novo: crie um PIN de 4 números. Guarde bem, ele não tem recuperação automática.' : 'Digite o PIN de 4 números deste @.');
    const vai = () => {
      if (!pinOk(p1.value)) { msg('O PIN tem 4 números.'); return; }
      if (p2 && p1.value !== p2.value) { msg('Os dois PINs não são iguais.'); return; }
      entrar(u0, p1.value);
    };
    b.onclick = vai; for (const x of [p1, p2]) if (x) x.addEventListener('keydown', (e) => { if (e.key === 'Enter') vai(); });
    box.append(p1); if (p2) box.append(p2); box.append(b, v, status); p1.focus();
  }
  function entrar(u, p) {
    msg('Entrando…');
    rpc('carregar_palpites', { p_usuario: u, p_simulador: C.simulador, p_pin: p }).then((r) => {
      if (!r || !r.ok) { msg(erroTxt(r || {})); return; }
      usuario = u; pin = p; try { setOrig.call(ls, LS, u); setOrig.call(ls, LP, p); } catch (e) {}
      if (r.dados && Object.keys(r.dados).length) { aplica(r.dados); location.reload(); return; }
      return salvaAgora().then(() => desenha());     // @ sem palpites ainda: guarda os deste aparelho
    }).catch(() => msg('Sem conexão com o servidor agora. Tente de novo em instantes.'));
  }
  function sair() {
    try { remOrig.call(ls, LS); remOrig.call(ls, LP); } catch (e) {}
    usuario = null; pin = null; aplica(null); location.reload();
  }
  let timer = null, ultimo = null;
  function salvaAgora() {
    const dados = local(); ultimo = dados;
    msg('salvando…');
    return rpc('salvar_palpites', { p_usuario: usuario, p_simulador: C.simulador, p_dados: dados, p_pin: pin })
      .then((r) => {
        if (r && r.ok) { const d = new Date(); msg(`salvo às ${d.getHours()}h${String(d.getMinutes()).padStart(2, '0')}`); return; }
        msg('Não salvou: ' + erroTxt(r || {}) + ' Saia e entre de novo.');
      })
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
  // sem @, o palpite vale só até recarregar: a página limpa as chaves ao abrir (01/01/2027) e o liga.js não recarrega sozinho por cima dele
  window.palpiteSemSalvar = () => !usuario && Object.values(local()).some((v) => !['{}', '[]', 'null', ''].includes(v));
  desenha();
  // já logado: traz a versão do servidor (pode ter mudado em outro aparelho)
  if (usuario) {
    rpc('carregar_palpites', { p_usuario: usuario, p_simulador: C.simulador, p_pin: pin }).then((r) => {
      if (!r || !r.ok) {                              // PIN mudou ou @ bloqueado: sai deste aparelho
        try { remOrig.call(ls, LS); remOrig.call(ls, LP); } catch (e) {}
        usuario = null; pin = null; desenha(); msg(erroTxt(r || {}) + ' Entre de novo.'); return;
      }
      const dados = r.dados;
      if (dados && !igual(dados, local())) {
        const ja = sessionStorage.getItem('palp-recarregou');
        aplica(dados);
        if (!ja) { sessionStorage.setItem('palp-recarregou', '1'); location.reload(); }
      } else if (!dados && Object.keys(local()).length) salvaAgora();
      sessionStorage.removeItem('palp-recarregou');
    }).catch(() => msg('sem conexão: mostrando os palpites deste aparelho'));
  }
})();
