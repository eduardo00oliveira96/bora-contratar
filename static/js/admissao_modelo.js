// Construtor do formulário de admissão. O estado fica em `campos`; no envio vai como JSON no campo oculto.
(function () {
  const dados = JSON.parse(document.getElementById('dados-modelo').textContent);
  const lista = document.getElementById('campos-lista');
  const vazio = document.getElementById('campos-vazio');
  const campos = dados.campos.map(c => ({ ...c, opcoesTxt: (c.opcoes || []).join(', ') }));

  const INPUT = 'w-full px-3 py-1.5 text-sm border border-slate-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none';

  function el(tag, props = {}, ...filhos) {
    const e = Object.assign(document.createElement(tag), props);
    filhos.forEach(f => e.append(f));
    return e;
  }

  function checkbox(rotulo, valor, aoMudar) {
    const cb = el('input', { type: 'checkbox', checked: !!valor });
    cb.addEventListener('change', () => aoMudar(cb.checked));
    return el('label', { className: 'inline-flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-300' }, cb, rotulo);
  }

  function botao(icone, titulo, aoClicar, perigo) {
    const b = el('button', {
      type: 'button', title: titulo,
      className: 'p-1.5 ' + (perigo ? 'text-slate-400 hover:text-red-500' : 'text-slate-400 hover:text-brand-600'),
    }, el('i', { className: icone }));
    b.setAttribute('aria-label', titulo);
    b.addEventListener('click', aoClicar);
    return b;
  }

  function mover(i, delta) {
    const j = i + delta;
    if (j < 0 || j >= campos.length) return;
    [campos[i], campos[j]] = [campos[j], campos[i]];
    desenhar();
  }

  function linha(c, i) {
    const rotulo = el('input', { className: INPUT, value: c.rotulo || '', maxLength: 80, placeholder: 'Nome do campo (ex: CPF)' });
    rotulo.setAttribute('aria-label', 'Nome do campo');
    rotulo.addEventListener('input', () => { c.rotulo = rotulo.value; });

    const tipo = el('select', { className: INPUT });
    tipo.setAttribute('aria-label', 'Tipo do campo');
    Object.entries(dados.tipos).forEach(([v, t]) => tipo.append(el('option', { value: v, textContent: t, selected: v === c.tipo })));
    tipo.addEventListener('change', () => { c.tipo = tipo.value; desenhar(); });

    const ajuda = el('input', { className: INPUT, value: c.ajuda || '', maxLength: 200, placeholder: 'Texto de ajuda para o candidato (opcional)' });
    ajuda.setAttribute('aria-label', 'Texto de ajuda');
    ajuda.addEventListener('input', () => { c.ajuda = ajuda.value; });

    const topo = el('div', { className: 'flex gap-2 items-center' },
      el('div', { className: 'flex-1' }, rotulo),
      el('div', { className: 'w-48' }, tipo),
      botao('fa-solid fa-arrow-up', 'Subir', () => mover(i, -1)),
      botao('fa-solid fa-arrow-down', 'Descer', () => mover(i, 1)),
      botao('fa-solid fa-trash-can', 'Remover campo', () => { campos.splice(i, 1); desenhar(); }, true));

    const caixa = el('div', { className: 'p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/40 space-y-2' }, topo);

    if (c.tipo === 'selecao') {
      const op = el('input', { className: INPUT, value: c.opcoesTxt || '', placeholder: 'Opções separadas por vírgula (ex: Solteiro, Casado)' });
      op.setAttribute('aria-label', 'Opções');
      op.addEventListener('input', () => { c.opcoesTxt = op.value; });
      caixa.append(op);
    }
    caixa.append(ajuda, el('div', { className: 'flex gap-5' },
      checkbox('Obrigatório', c.obrigatorio, v => { c.obrigatorio = v; }),
      checkbox('Dado sensível', c.sensivel, v => { c.sensivel = v; })));
    return caixa;
  }

  function desenhar() {
    lista.replaceChildren(...campos.map(linha));
    vazio.classList.toggle('hidden', campos.length > 0);
  }

  const prontos = document.getElementById('pronto');
  dados.prontos.forEach((p, i) => prontos.append(el('option', { value: i, textContent: p.rotulo })));
  prontos.addEventListener('change', () => {
    if (prontos.value === '') return;
    campos.push({ ...dados.prontos[prontos.value], opcoesTxt: '' });
    prontos.value = '';
    desenhar();
  });
  document.getElementById('add-campo').addEventListener('click', () => {
    campos.push({ rotulo: '', tipo: 'texto', obrigatorio: false, sensivel: false, ajuda: '', opcoesTxt: '' });
    desenhar();
  });

  document.getElementById('form-modelo').addEventListener('submit', () => {
    const saida = campos.map(c => ({
      id: c.id, rotulo: c.rotulo, tipo: c.tipo, obrigatorio: !!c.obrigatorio, sensivel: !!c.sensivel, ajuda: c.ajuda || '',
      opcoes: c.tipo === 'selecao' ? (c.opcoesTxt || '').split(',').map(s => s.trim()).filter(Boolean) : [],
    }));
    document.getElementById('campos-json').value = JSON.stringify(saida);
  });

  desenhar();
})();
