// versão nova sozinha, em todas as páginas (01/01/2027): o celular guarda a página por uns 10 min (GitHub Pages) e o app da
// tela inicial volta de onde parou, sem recarregar. Ao abrir ou voltar para a tela, confere no servidor e recarrega se os dados
// ou o código mudaram. Não recarrega com um campo em uso, com palpite não salvo num @, nem duas vezes para a mesma versão.
(function () {
  if (window.versaoNova || !location.protocol.startsWith('http')) return; window.versaoNova = true;
  const CH = 'versao-nova:' + location.pathname; let ultima = 0;
  const ocupado = () => /^(INPUT|SELECT|TEXTAREA)$/.test((document.activeElement || {}).tagName || '') || !!(window.palpiteSemSalvar && window.palpiteSemSalvar());
  // o que identifica a versão: os scripts da página (com os dados) e os arquivos com ?v=. Só olha se falta algo da página nova
  // na que está aberta; o que a própria página acrescenta depois não conta.
  const partes = (d) => [...d.querySelectorAll('script,link[rel=stylesheet]')].map((e) => e.getAttribute('src') || e.getAttribute('href') || e.textContent);
  async function confere() {
    if (document.hidden || Date.now() - ultima < 30000) return; ultima = Date.now();
    try {
      const r = await fetch(location.pathname, { cache: 'no-cache' }); if (!r.ok) return;
      const aqui = new Set(partes(document)), nova = partes(new DOMParser().parseFromString(await r.text(), 'text/html'));
      if (!nova.length || nova.every((x) => aqui.has(x))) return;
      const t = nova.join('\n'); let h = 0; for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) | 0;
      if (sessionStorage.getItem(CH) === String(h)) return;
      if (ocupado()) { ultima = 0; return; }
      sessionStorage.setItem(CH, String(h)); location.reload();
    } catch (e) {}
  }
  confere();
  document.addEventListener('visibilitychange', confere); window.addEventListener('pageshow', confere);
})();
