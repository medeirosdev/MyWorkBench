// forja: modelagem por histórico de operações.
import { Vista } from './vista.js';
import { icone } from './icones.js';

const $ = (s) => document.querySelector(s);
const fmt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const fmt1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const COR = { ok: 'var(--ok)', aviso: 'var(--warn)', erro: 'var(--err)' };
const TAG = { ok: 'Ok', aviso: 'Aviso', erro: 'Erro' };
const r1 = (x) => Math.round(x * 10) / 10;
const DESFAZER_MAX = 150;

const st = {
  est: null, mid: null, doc: null, sel: null, res: null,
  escolha: null,          // {tipo:'novo', op} | {tipo:'arestas'|'faces', id}
  desfazer: [], refazer: [], ultimaChave: null, ultimoTempo: 0,
  seq: 0, tGerar: null, tSalvar: null, editorAssinatura: '', provedor: 'claude', ocupadoIA: false,
};
let vista;

function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k === 'html') e.innerHTML = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) if (f !== null && f !== undefined && f !== false) e.append(f);
  return e;
}

async function api(caminho, corpo, metodo) {
  const op = corpo === undefined ? { method: metodo || 'GET' } : {
    method: metodo || 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
  };
  const r = await fetch(caminho, op);
  if (!r.ok) {
    let msg = `${r.status}`;
    try { msg = (await r.json()).detail || msg; } catch { /* sem corpo */ }
    throw new Error(msg);
  }
  return r;
}
const json = async (...a) => (await api(...a)).json();

const tipoOp = (id) => st.est.operacoes.find((t) => t.id === id);
const opSel = () => st.doc?.operacoes.find((o) => o.id === st.sel) || null;
const nomeOp = (o) => o.nome || tipoOp(o.tipo)?.nome || o.tipo;

// ---------------------------------------------------------------- documento, desfazer, salvar
function alterar(mudar, chave = null) {
  const agora = Date.now();
  if (!(chave && chave === st.ultimaChave && agora - st.ultimoTempo < 1200)) {
    st.desfazer.push(JSON.stringify(st.doc));
    if (st.desfazer.length > DESFAZER_MAX) st.desfazer.shift();
    st.refazer = [];
  }
  st.ultimaChave = chave;
  st.ultimoTempo = agora;
  mudar(st.doc);
  depoisDeMudar();
}

function depoisDeMudar({ reenquadrar = false } = {}) {
  if (st.sel && !st.doc.operacoes.some((o) => o.id === st.sel)) st.sel = null;
  desenharHistorico();
  desenharEditor();
  agendarGerar(reenquadrar);
  agendarSalvar();
  $('#desfazer').disabled = !st.desfazer.length;
  $('#refazer').disabled = !st.refazer.length;
  $('#material').value = st.doc.material;
  $('#orientacao').value = st.doc.impressao;
  if (document.activeElement !== $('#nome-modelo')) $('#nome-modelo').value = st.doc.nome;
}

function voltar(de, para) {
  if (!de.length) return;
  para.push(JSON.stringify(st.doc));
  st.doc = JSON.parse(de.pop());
  st.ultimaChave = null;
  st.editorAssinatura = '';
  sairEscolha(false);
  depoisDeMudar();
}

function agendarSalvar() {
  clearTimeout(st.tSalvar);
  $('#salvo').textContent = '';
  st.tSalvar = setTimeout(async () => {
    try {
      await api(`/api/modelos/${st.mid}`, { modelo: st.doc }, 'PUT');
      $('#salvo').textContent = 'salvo';
    } catch (e) {
      $('#salvo').textContent = 'não salvou';
      $('#salvo').title = e.message;
    }
  }, 700);
}

// ---------------------------------------------------------------- modelos
async function abrirModelo(mid) {
  st.doc = await json(`/api/modelos/${encodeURIComponent(mid)}`);
  st.doc.operacoes ||= [];
  st.mid = mid;
  st.sel = st.doc.operacoes.at(-1)?.id || null;
  st.desfazer = []; st.refazer = []; st.res = null; st.editorAssinatura = '';
  localStorage.setItem('forja:modelo', mid);
  history.replaceState(null, '', `#modelo=${encodeURIComponent(mid)}`);
  sairEscolha(false);
  depoisDeMudar({ reenquadrar: true });
  $('#salvo').textContent = '';
}

async function novoModelo(peca = null) {
  const r = await json('/api/modelos', { nome: 'Modelo sem nome', peca });
  await atualizarEstado();
  await abrirModelo(r.id);
}

async function atualizarEstado() {
  st.est = await json('/api/estado');
}

// ---------------------------------------------------------------- gerar
function agendarGerar(reenquadrar = false) {
  clearTimeout(st.tGerar);
  st.tGerar = setTimeout(() => gerar(reenquadrar), 60);
}

async function gerar(reenquadrar = false) {
  const seq = ++st.seq;
  const indicador = setTimeout(() => { $('#carregando').hidden = false; }, 180);
  // escolhendo arestas/faces de uma operação: mostra o modelo ANTES dela
  let doc = st.doc;
  const esc = st.escolha;
  if (esc && esc.tipo !== 'novo') {
    const i = st.doc.operacoes.findIndex((o) => o.id === esc.id);
    doc = { ...st.doc, operacoes: st.doc.operacoes.slice(0, Math.max(0, i)) };
  }
  try {
    const r = await json('/api/modelo/gerar', { modelo: doc });
    if (seq !== st.seq) return;
    vista.definirMalha(r.malha, { reenquadrar });
    if (esc && esc.tipo !== 'novo') {
      vista.definirModo(esc.tipo, opPorId(esc.id)?.ref?.[esc.tipo] || []);
      return;
    }
    st.res = r;
    // adota os parâmetros normalizados (padrões preenchidos, faixas conferidas)
    for (const o of r.modelo.operacoes) {
      const meu = st.doc.operacoes.find((x) => x.id === o.id);
      if (meu && meu.tipo === o.tipo) meu.params = { ...o.params };
    }
    const vazio = !st.doc.operacoes.length;
    $('#vazio').hidden = !vazio || !!st.escolha;
    if (r.dimensoes) {
      const [x, y, z] = r.dimensoes;
      $('#dims').textContent = `${fmt.format(x)} × ${fmt.format(y)} × ${fmt.format(z)} mm`;
      $('#volume').textContent = `${fmt.format(r.volume_cm3)} cm³ · ${fmt1.format(r.massa_g)} g maciça`;
    } else {
      $('#dims').textContent = ''; $('#volume').textContent = '';
    }
    mostrarChecagens(r.checagens, vazio);
    const auto = $('#orientacao').querySelector('option[value="Automática"]');
    if (auto) auto.textContent = r.orientacao && st.doc.impressao === 'Automática' ? `Automática (${r.orientacao})` : 'Automática';
    desenharHistorico();
    desenharEditor();
  } catch (e) {
    if (seq !== st.seq) return;
    mostrarChecagens([{ nivel: 'erro', texto: e.message }]);
  } finally {
    clearTimeout(indicador);
    if (seq === st.seq) $('#carregando').hidden = true;
  }
}

const opPorId = (id) => st.doc.operacoes.find((o) => o.id === id);

function mostrarChecagens(lista, vazio = false) {
  $('#checagens').replaceChildren(...lista.map((c) => el('li', {},
    el('span', { class: 'ponto', style: `background:${COR[c.nivel]}`, 'aria-hidden': 'true' }),
    el('span', {}, el('span', { class: 'tag', style: `color:${COR[c.nivel]}` }, TAG[c.nivel]), ' ', c.texto))));
  const ne = lista.filter((c) => c.nivel === 'erro').length;
  const na = lista.filter((c) => c.nivel === 'aviso').length;
  const r = $('#resumo-checagens');
  r.textContent = vazio ? '' : ne ? `${ne} ${ne > 1 ? 'erros' : 'erro'}` : na ? `${na} ${na > 1 ? 'avisos' : 'aviso'}` : 'Pronta para imprimir';
  r.style.color = ne ? 'var(--err)' : na ? 'var(--warn)' : 'var(--ok)';
}

// ---------------------------------------------------------------- ferramentas
function desenharFerramentas() {
  const nav = $('#ferramentas');
  const grupos = ['Sólidos', 'Recursos', 'Modificar'];
  const nos = [];
  grupos.forEach((g, gi) => {
    if (gi) nos.push(el('hr'));
    for (const t of st.est.operacoes.filter((o) => o.grupo === g && o.id !== 'peca')) {
      nos.push(el('button', {
        type: 'button', class: 'ferramenta', 'data-tipo': t.id, 'aria-label': t.nome, 'aria-pressed': 'false',
        html: icone(t.icone), onclick: () => usarFerramenta(t),
      }, el('span', { class: 'rotulo-dica' }, t.nome)));
    }
  });
  nav.replaceChildren(...nos);
}

function marcarFerramenta(tipo) {
  document.querySelectorAll('.ferramenta').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tipo === tipo)));
}

function novoId() {
  const n = Math.max(0, ...st.doc.operacoes.map((o) => Number(String(o.id).replace(/\D/g, '')) || 0)) + 1;
  return `op${n}`;
}

function usarFerramenta(t) {
  const ativa = st.escolha && ((st.escolha.tipo === 'novo' && st.escolha.op.id === t.id) ||
    (st.escolha.tipo !== 'novo' && opPorId(st.escolha.id)?.tipo === t.id));
  sairEscolha(true);
  if (ativa) return;                                     // clicar de novo desliga
  if (t.grupo === 'Sólidos' || t.precisa === 'face') {
    st.escolha = { tipo: 'novo', op: t };
    vista.definirModo(t.precisa === 'face' ? 'face' : 'ponto');
    marcarFerramenta(t.id);
    mostrarDica(t.precisa === 'face' ? `<b>${t.nome}</b>: clique numa face · <kbd>Esc</kbd> cancela`
      : `<b>${t.nome}</b>: clique na mesa ou numa face · <kbd>Esc</kbd> cancela`);
    $('#vazio').hidden = true;
    return;
  }
  const op = { id: novoId(), tipo: t.id, nome: '', params: {}, ref: {}, ativo: true };
  if (t.precisa === 'arestas') op.params.selecao = 'Escolhidas';
  alterar((d) => d.operacoes.push(op));
  st.sel = op.id;
  if (t.precisa === 'arestas' || t.precisa === 'faces') entrarEscolha(op.id, t.precisa);
  depoisDeMudar();
}

function entrarEscolha(id, tipo) {
  st.escolha = { tipo, id };
  st.sel = id;
  marcarFerramenta(opPorId(id)?.tipo);
  vista.definirModo(tipo, opPorId(id)?.ref?.[tipo] || []);
  const o = opPorId(id);
  const coisa = tipo === 'arestas' ? 'as arestas' : 'as faces que ficam abertas';
  mostrarDica(`<b>${nomeOp(o)}</b>: clique ${coisa} · <kbd>Enter</kbd> conclui`);
  depoisDeMudar();
}

function sairEscolha(regerar = true) {
  const tinha = st.escolha;
  st.escolha = null;
  vista?.definirModo(null);
  marcarFerramenta(null);
  mostrarDica(null);
  if (tinha && tinha.tipo !== 'novo' && regerar) depoisDeMudar();
}

function mostrarDica(html) {
  const d = $('#dica');
  d.hidden = !html;
  if (html) d.innerHTML = html;
}

function aoEscolher(a) {
  const esc = st.escolha;
  if (!esc) return;
  if (esc.tipo === 'novo') {
    const t = esc.op;
    const nz = a.normal;
    const rx = r1((Math.atan2(-nz[1], nz[2]) * 180) / Math.PI);
    const ry = r1((Math.asin(Math.max(-1, Math.min(1, nz[0]))) * 180) / Math.PI);
    const op = {
      id: novoId(), tipo: t.id, nome: '', ref: {}, ativo: true,
      params: { x: r1(a.ponto[0]), y: r1(a.ponto[1]), z: r1(a.ponto[2]), rx, ry, rz: 0 },
    };
    sairEscolha(false);
    alterar((d) => d.operacoes.push(op));
    st.sel = op.id;
    depoisDeMudar();
    return;
  }
  // alternar aresta/face escolhida
  const chave = esc.tipo;
  alterar((d) => {
    const o = d.operacoes.find((x) => x.id === esc.id);
    o.ref ||= {};
    const lista = o.ref[chave] || [];
    const i = lista.findIndex((p) => Math.hypot(p[0] - a.ponto[0], p[1] - a.ponto[1], p[2] - a.ponto[2]) < 0.5);
    if (i >= 0) lista.splice(i, 1); else lista.push(a.ponto.map((c) => Math.round(c * 1e4) / 1e4));
    o.ref[chave] = lista;
    if (chave === 'arestas') o.params.selecao = 'Escolhidas';
  });
  vista.definirModo(chave, opPorId(esc.id).ref[chave]);
}

// ---------------------------------------------------------------- histórico
function desenharHistorico() {
  const ol = $('#historico');
  const ops = st.doc.operacoes;
  if (!ops.length) {
    ol.replaceChildren(el('li', { class: 'vazio-hist' }, 'Nenhuma operação ainda.'));
    return;
  }
  const erros = st.res?.erros || {};
  ol.replaceChildren(...ops.map((o) => el('li', {
    class: `op${o.ativo === false ? ' inativa' : ''}`, 'aria-current': String(o.id === st.sel),
  },
  el('button', { type: 'button', class: 'op-abrir', onclick: () => { sairEscolha(false); st.sel = o.id; depoisDeMudar(); } },
    el('span', { html: icone(tipoOp(o.tipo)?.icone || 'caixa', 16), style: 'display:flex;flex:none' }),
    el('span', {}, nomeOp(o)),
    erros[o.id] ? el('span', { class: 'erro-ponto', title: erros[o.id], 'aria-label': 'com erro' }) : null),
  el('button', {
    type: 'button', class: 'op-acao', html: icone(o.ativo === false ? 'olho_fechado' : 'olho', 16),
    'aria-label': o.ativo === false ? 'Ativar' : 'Desativar', title: o.ativo === false ? 'Ativar' : 'Desativar',
    onclick: () => alterar((d) => { const x = d.operacoes.find((y) => y.id === o.id); x.ativo = x.ativo === false; }),
  }),
  el('button', {
    type: 'button', class: 'op-acao', html: icone('lixo', 16), 'aria-label': 'Apagar operação', title: 'Apagar (Delete)',
    onclick: () => apagarOp(o.id),
  }))));
}

function apagarOp(id) {
  if (st.escolha && st.escolha.id === id) sairEscolha(false);
  alterar((d) => { d.operacoes = d.operacoes.filter((o) => o.id !== id); });
}

// ---------------------------------------------------------------- editor da operação
function desenharEditor(forcar = false) {
  const ed = $('#editor');
  const o = opSel();
  if (!o) { ed.replaceChildren(); st.editorAssinatura = ''; return; }
  const sch = st.res?.esquemas?.[o.id] || tipoOp(o.tipo)?.params || [];
  const erro = st.res?.erros?.[o.id] || '';
  const assinatura = JSON.stringify([o.id, sch.map((p) => [p.id, p.opcoes]), erro, o.ref, o.params.selecao, st.escolha?.id]);
  if (!forcar && assinatura === st.editorAssinatura) return;
  st.editorAssinatura = assinatura;
  const t = tipoOp(o.tipo);

  const nome = el('input', { type: 'text', value: nomeOp(o), 'aria-label': 'Nome da operação', spellcheck: 'false' });
  nome.addEventListener('input', () => alterar((d) => { d.operacoes.find((x) => x.id === o.id).nome = nome.value; }, `${o.id}:nome`));
  const nos = [el('div', { class: 'editor-cabeca' }, nome, el('p', {}, t?.descricao || ''))];
  if (erro) nos.push(el('div', { class: 'editor-erro', role: 'alert' }, erro));

  if (t?.precisa === 'arestas' || t?.precisa === 'faces') {
    const lista = o.ref?.[t.precisa] || [];
    const usa = t.precisa === 'faces' || o.params.selecao === 'Escolhidas';
    if (usa) {
      const n = lista.length;
      const rot = t.precisa === 'arestas' ? `${n} ${n === 1 ? 'aresta escolhida' : 'arestas escolhidas'}`
        : `${n} ${n === 1 ? 'face aberta' : 'faces abertas'}`;
      const ativo = st.escolha?.id === o.id;
      nos.push(el('section', { class: 'grupo' }, el('div', { class: 'linha' }, el('span', { class: 'rotulo' }, rot),
        el('button', { type: 'button', class: 'escolher', 'aria-pressed': String(ativo),
          onclick: () => (ativo ? sairEscolha() : entrarEscolha(o.id, t.precisa)) }, ativo ? 'Concluir' : 'Escolher na vista'))));
    }
  }

  const grupos = new Map();
  for (const p of sch) {
    if (!grupos.has(p.grupo)) grupos.set(p.grupo, []);
    grupos.get(p.grupo).push(p);
  }
  for (const [g, ps] of grupos) {
    const fechado = g === 'Posição';
    nos.push(el('details', { class: 'grupo', open: !fechado },
      el('summary', {}, el('h2', {}, g), el('span', { class: 'seta', html: icone('seta', 12) })),
      ps.map((p) => controle(p, o.params[p.id] ?? p.padrao, (v) => definirParam(o.id, p.id, v)))));
  }
  ed.replaceChildren(...nos);
}

function definirParam(id, chave, v) {
  alterar((d) => { d.operacoes.find((x) => x.id === id).params[chave] = v; }, `${id}:${chave}`);
}

function controle(p, valor, definir) {
  const id = `p-${p.id}-${Math.random().toString(36).slice(2, 7)}`;
  const ajuda = p.ajuda ? el('p', { class: 'ajuda' }, p.ajuda) : null;
  if (p.tipo === 'numero') {
    const num = el('input', { type: 'number', min: p.min, max: p.max, step: p.passo, value: valor, 'aria-label': `${p.rotulo} (${p.unidade})`, id });
    const largo = p.max - p.min > 600;          // posições: só o campo numérico
    const faixa = largo ? null : el('input', { type: 'range', min: p.min, max: p.max, step: p.passo, value: valor, 'aria-label': p.rotulo });
    faixa?.addEventListener('input', () => { num.value = faixa.value; definir(Number(faixa.value)); });
    num.addEventListener('change', () => {
      let v = Number(num.value);
      if (Number.isNaN(v)) v = p.padrao;
      if (p.min !== null) v = Math.max(p.min, v);
      if (p.max !== null) v = Math.min(p.max, v);
      num.value = v; if (faixa) faixa.value = v; definir(v);
    });
    return el('div', { class: 'param' },
      el('div', { class: 'cab' }, el('label', { for: id }, p.rotulo), el('span', { class: 'valor' }, num, p.unidade)), faixa, ajuda);
  }
  if (p.tipo === 'booleano') {
    const b = el('button', { type: 'button', class: 'interruptor', role: 'switch', id, 'aria-checked': String(!!valor) });
    b.addEventListener('click', () => { const v = b.getAttribute('aria-checked') !== 'true'; b.setAttribute('aria-checked', String(v)); definir(v); });
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), b), ajuda);
  }
  if (p.tipo === 'texto') {
    const i = el('input', { type: 'text', class: 'campo-texto', id, value: valor });
    i.addEventListener('input', () => definir(i.value));
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), i), ajuda);
  }
  const curtas = p.opcoes.length <= 4 && p.opcoes.every((o) => o.length <= 12);
  if (curtas) {
    const mono = p.opcoes.every((o) => o.length <= 6);
    const g = el('div', { class: `segmentado${mono ? ' mono' : ''}`, role: 'group', 'aria-labelledby': `${id}-r` });
    const marcar = (v) => g.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === v)));
    for (const o of p.opcoes) g.append(el('button', { type: 'button', 'data-v': o, onclick: () => { marcar(o); definir(o); } }, o));
    marcar(valor);
    const rot = el('span', { class: 'rotulo', id: `${id}-r` }, p.rotulo);
    if (p.opcoes.join('').length > 18) {          // não cabe ao lado do rótulo: linha própria
      g.classList.add('largo');
      return el('div', { class: 'param' }, rot, g, ajuda);
    }
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, rot, g), ajuda);
  }
  const rotulos = p.id === 'alvo'
    ? Object.fromEntries(st.doc.operacoes.map((o) => [o.id, nomeOp(o)]))
    : p.id === 'peca' ? Object.fromEntries(st.est.pecas.map((x) => [x.id, x.nome])) : {};
  const sel = el('select', { id }, p.opcoes.map((o) => el('option', { value: o }, rotulos[o] || o)));
  sel.value = valor;
  sel.addEventListener('change', () => definir(sel.value));
  return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), sel), ajuda);
}

// ---------------------------------------------------------------- exportar
function montarExportar() {
  const botao = $('#abrir-exportar'), menu = $('#menu-exportar');
  menu.replaceChildren(...st.est.formatos.map((f) => el('button', { type: 'button', role: 'menuitem', onclick: () => baixar(f.id) },
    el('span', { class: 'ext' }, f.nome), el('span', { class: 'desc' }, f.descricao))));
  const fechar = () => { menu.hidden = true; botao.setAttribute('aria-expanded', 'false'); };
  botao.addEventListener('click', (ev) => {
    ev.stopPropagation();
    menu.hidden = !menu.hidden;
    botao.setAttribute('aria-expanded', String(!menu.hidden));
    if (!menu.hidden) menu.querySelector('button')?.focus();
  });
  document.addEventListener('click', (ev) => { if (!menu.contains(ev.target)) fechar(); });
  menu.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { fechar(); botao.focus(); } });
  st.fecharExportar = fechar;
}

async function baixar(formato) {
  st.fecharExportar();
  $('#carregando').hidden = false;
  try {
    const r = await api('/api/modelo/exportar', { modelo: st.doc, formato });
    const nome = (r.headers.get('content-disposition') || '').match(/filename="?([^";]+)/)?.[1] || `modelo.${formato}`;
    const url = URL.createObjectURL(await r.blob());
    el('a', { href: url, download: nome }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) {
    cartaoIA('Não consegui exportar', e.message, true);
  } finally {
    $('#carregando').hidden = true;
  }
}

// ---------------------------------------------------------------- biblioteca (Ctrl K)
let paletaItens = [], paletaSel = 0;

function abrirPaleta() {
  $('#paleta').hidden = false;
  $('#paleta-busca').value = '';
  atualizarEstado().then(filtrarPaleta);
  filtrarPaleta();
  $('#paleta-busca').focus();
}
const fecharPaleta = () => { $('#paleta').hidden = true; };

function inserirPeca(p) {
  const op = { id: novoId(), tipo: 'peca', nome: p.nome, params: { peca: p.id }, ref: {}, ativo: true };
  alterar((d) => d.operacoes.push(op));
  st.sel = op.id;
  depoisDeMudar({ reenquadrar: st.doc.operacoes.length === 1 });
}

function filtrarPaleta() {
  const q = $('#paleta-busca').value.trim().toLowerCase();
  const casa = (...t) => !q || t.join(' ').toLowerCase().includes(q);
  paletaItens = [
    ...(casa('novo modelo vazio') ? [{ secao: 'Ações', n: 'Novo modelo vazio', acao: () => novoModelo() }] : []),
    ...st.est.modelos.filter((m) => m.id !== st.mid && casa(m.nome)).map((m) => ({
      secao: 'Meus modelos', n: m.nome, d: `${m.operacoes} ${m.operacoes === 1 ? 'operação' : 'operações'}`, acao: () => abrirModelo(m.id),
    })),
    ...st.est.pecas.filter((p) => casa(p.nome, p.descricao, p.projeto)).map((p) => ({
      secao: 'Inserir peça da biblioteca', n: p.nome, d: p.descricao, acao: () => inserirPeca(p),
    })),
    ...(casa('apagar este modelo') ? [{ secao: 'Este modelo', n: 'Apagar este modelo', d: 'Vai para a lixeira (modelos/.lixeira)', acao: apagarModelo }] : []),
  ];
  paletaSel = 0;
  desenharPaleta();
}

async function apagarModelo() {
  if (!window.confirm(`Apagar "${st.doc.nome}"? O arquivo vai para modelos/.lixeira.`)) return;
  await api(`/api/modelos/${st.mid}`, undefined, 'DELETE');
  await atualizarEstado();
  const outro = st.est.modelos[0];
  if (outro) await abrirModelo(outro.id); else await novoModelo();
}

function desenharPaleta() {
  const nos = [];
  let secao = null;
  paletaItens.forEach((it, i) => {
    if (it.secao !== secao) { secao = it.secao; nos.push(el('li', { class: 'secao', role: 'presentation' }, secao)); }
    nos.push(el('li', { role: 'presentation' }, el('button', {
      type: 'button', role: 'option', 'aria-selected': String(i === paletaSel),
      onclick: () => { fecharPaleta(); it.acao(); },
      onmousemove: () => { if (paletaSel !== i) { paletaSel = i; desenharPaleta(); } },
    }, el('span', { class: 'n' }, it.n), it.d ? el('span', { class: 'd' }, it.d) : null)));
  });
  $('#paleta-lista').replaceChildren(...nos);
  $('#paleta-lista').querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' });
}

function montarPaleta() {
  $('#abrir-biblioteca').addEventListener('click', abrirPaleta);
  $('#paleta').addEventListener('click', (ev) => { if (ev.target.id === 'paleta') fecharPaleta(); });
  $('#paleta-busca').addEventListener('input', filtrarPaleta);
  $('#paleta-busca').addEventListener('keydown', (ev) => {
    if (ev.key === 'ArrowDown') { paletaSel = Math.min(paletaItens.length - 1, paletaSel + 1); desenharPaleta(); ev.preventDefault(); }
    else if (ev.key === 'ArrowUp') { paletaSel = Math.max(0, paletaSel - 1); desenharPaleta(); ev.preventDefault(); }
    else if (ev.key === 'Enter') { const it = paletaItens[paletaSel]; if (it) { fecharPaleta(); it.acao(); } }
    else if (ev.key === 'Escape') fecharPaleta();
  });
}

// ---------------------------------------------------------------- IA
function montarProvedores() {
  const caixa = $('#ia-provedores');
  const disp = st.est.provedores.filter((p) => p.disponivel);
  if (!disp.find((p) => p.id === st.provedor) && disp.length) st.provedor = disp[0].id;
  caixa.replaceChildren(...st.est.provedores.map((p) => el('button', {
    type: 'button', 'aria-pressed': String(p.id === st.provedor), disabled: !p.disponivel,
    title: p.disponivel ? p.nome : `${p.nome}: comando não encontrado`,
    onclick: () => { st.provedor = p.id; montarProvedores(); },
  }, p.id === 'claude' ? 'Claude' : 'agy')));
  if (!disp.length) {
    $('#ia-texto').disabled = true; $('#ia-enviar').disabled = true;
    $('#ia-texto').placeholder = 'Nenhum CLI de IA encontrado (claude ou agy)';
  }
}

function cartaoIA(titulo, texto, mono = false, trabalhando = false) {
  const c = $('#ia-cartao');
  c.hidden = false;
  const corpo = el('div', { class: 'corpo' },
    el('span', { class: 'titulo' }, trabalhando ? el('span', { class: 'pulso', 'aria-hidden': 'true' }) : null, titulo),
    texto ? (mono ? el('pre', {}, texto) : el('span', {}, texto)) : null);
  const fechar = trabalhando ? null : el('button', { type: 'button', class: 'fechar', 'aria-label': 'Fechar', onclick: () => { c.hidden = true; } },
    el('span', { 'aria-hidden': 'true' }, '×'));
  c.replaceChildren(corpo, ...(fechar ? [fechar] : []));
}

async function enviarIA(ev) {
  ev.preventDefault();
  const texto = $('#ia-texto').value.trim();
  if (!texto || st.ocupadoIA) { $('#ia-texto').focus(); return; }
  st.ocupadoIA = true;
  $('#ia-enviar').disabled = true;
  const nome = st.provedor === 'claude' ? 'Claude' : 'agy';
  const t0 = Date.now();
  const tick = () => cartaoIA(`${nome} está trabalhando… ${Math.round((Date.now() - t0) / 1000)} s`,
    'A forja recalcula o modelo que a IA devolver e manda os erros de volta para correção.', false, true);
  tick();
  const relogio = setInterval(tick, 1000);
  try {
    const r = await json('/api/ia/modelo', { pedido: texto, provedor: st.provedor, modelo: st.doc });
    clearInterval(relogio);
    if (r.ok) {
      const n = r.tentativas.length;
      alterar((d) => { d.operacoes = r.modelo.operacoes; if (!d.operacoes.length || d.nome === 'Modelo sem nome') d.nome = r.modelo.nome; });
      st.sel = st.doc.operacoes.at(-1)?.id || null;
      st.editorAssinatura = '';
      cartaoIA('Pronto', `${r.explicacao}${n > 1 ? ` (${n} tentativas)` : ''} Ctrl Z desfaz.`);
      $('#ia-texto').value = '';
      depoisDeMudar({ reenquadrar: true });
    } else {
      cartaoIA('Não deu certo', r.erro, true);
    }
  } catch (e) {
    clearInterval(relogio);
    cartaoIA('Não deu certo', e.message, true);
  } finally {
    st.ocupadoIA = false;
    $('#ia-enviar').disabled = false;
  }
}

// ---------------------------------------------------------------- teclado
function emCampo(ev) {
  const t = ev.target;
  return t.tagName === 'INPUT' || t.tagName === 'SELECT' || t.tagName === 'TEXTAREA' || t.isContentEditable;
}

function teclado(ev) {
  const ctrl = ev.ctrlKey || ev.metaKey;
  const k = ev.key.toLowerCase();
  if (ctrl && k === 'k') { ev.preventDefault(); $('#paleta').hidden ? abrirPaleta() : fecharPaleta(); return; }
  if (!$('#paleta').hidden) return;
  if (ctrl && k === 'z' && !emCampo(ev)) { ev.preventDefault(); ev.shiftKey ? voltar(st.refazer, st.desfazer) : voltar(st.desfazer, st.refazer); return; }
  if (ctrl && k === 'y' && !emCampo(ev)) { ev.preventDefault(); voltar(st.refazer, st.desfazer); return; }
  if (ev.key === 'Escape') {
    if (st.escolha) { ev.preventDefault(); sairEscolha(); }
    return;
  }
  if (ev.key === 'Enter' && st.escolha && st.escolha.tipo !== 'novo' && !emCampo(ev)) { ev.preventDefault(); sairEscolha(); return; }
  if ((ev.key === 'Delete' || ev.key === 'Backspace') && st.sel && !emCampo(ev)) { ev.preventDefault(); apagarOp(st.sel); }
}

// ---------------------------------------------------------------- início
async function iniciar() {
  await atualizarEstado();
  vista = new Vista($('#tela3d'), $('#gizmo'), st.est.impressora.mesa);
  vista.aoEscolher = aoEscolher;
  window.forja = { st, vista };          // para depurar no console
  $('#desfazer').innerHTML = icone('desfazer');
  $('#refazer').innerHTML = icone('refazer');
  $('#desfazer').addEventListener('click', () => voltar(st.desfazer, st.refazer));
  $('#refazer').addEventListener('click', () => voltar(st.refazer, st.desfazer));
  document.querySelectorAll('.vistas button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('.vistas button').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    vista.enquadrar(b.dataset.vista);
  }));
  $('#tela3d').addEventListener('dblclick', () => { if (!st.escolha) vista.enquadrar(); });
  $('#material').replaceChildren(...st.est.materiais.map((m) => el('option', { value: m.id }, m.nome)));
  $('#orientacao').replaceChildren(...st.est.orientacoes.map((o) => el('option', { value: o }, o[0].toUpperCase() + o.slice(1))));
  $('#material').addEventListener('change', (e) => alterar((d) => { d.material = e.target.value; }));
  $('#orientacao').addEventListener('change', (e) => alterar((d) => { d.impressao = e.target.value; }));
  $('#nome-modelo').addEventListener('input', (e) => alterar((d) => { d.nome = e.target.value || 'Sem nome'; }, 'nome'));
  $('#nome-modelo').addEventListener('keydown', (e) => { if (e.key === 'Enter') e.target.blur(); });
  $('#ia-form').addEventListener('submit', enviarIA);
  document.addEventListener('keydown', teclado);
  desenharFerramentas();
  montarProvedores();
  montarExportar();
  montarPaleta();

  const pedido = new URLSearchParams(location.hash.slice(1)).get('modelo') || localStorage.getItem('forja:modelo');
  const ids = st.est.modelos.map((m) => m.id);
  if (pedido && ids.includes(pedido)) await abrirModelo(pedido);
  else if (ids.length) await abrirModelo(ids[0]);
  else await novoModelo();
}

iniciar().catch((e) => cartaoIA('A forja não iniciou', e.message, true));
