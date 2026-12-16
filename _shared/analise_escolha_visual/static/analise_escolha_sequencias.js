/**
 * Escolha Visual — aba Sequências Consecutivas (análise + gerador).
 */
(function () {
  'use strict';

  const root = document.getElementById('ev-root');
  if (!root || !document.getElementById('ev-pane-sequencias')) return;

  const API = (root.dataset.api || '/analise/api/escolha-visual') + '/sequencias-consecutivas';
  const MOD_KEY = root.dataset.modalityKey || 'diadesorte';
  const PAD = parseInt(root.dataset.padWidth || '2', 10) || 2;
  const DEZ_MIN = parseInt(root.dataset.dezenaMin || '1', 10) || 1;
  const DEZ_MAX = parseInt(root.dataset.dezenaMax || '31', 10) || 31;

  const NOMES_SEQ = {
    2: 'Duplas',
    3: 'Trincas',
    4: 'Quadras',
    5: 'Quinas',
    6: 'Senas',
    7: 'Heptetos',
  };

  let analise = null;
  let apostas = [];

  const sortState = {
    resumo: { key: 'tamanho', dir: 'asc' },
    detalhe: { key: 'ocorrencias', dir: 'desc' },
    concursos: { key: 'concurso', dir: 'desc' },
  };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function numDir(txt, minW) {
    const style = minW ? ` style="min-width:${minW}"` : '';
    return `<span class="num-dir"${style}>${esc(txt)}</span>`;
  }

  /** Concurso com zero à esquerda (6 → 06). */
  function fmtConc(n) {
    const v = parseInt(n, 10);
    if (Number.isNaN(v)) return String(n == null ? '' : n);
    return String(v).padStart(2, '0');
  }

  function fmtPct(p) {
    return `${String(p).replace('.', ',')}%`;
  }

  function setStatus(msg, isErr) {
    const el = document.getElementById('evSeqGerStatus');
    if (!el) return;
    el.textContent = msg || '';
    el.classList.toggle('text-danger', !!isErr);
  }

  function badge(txt) {
    const el = document.getElementById('evSeqBadge');
    if (el) el.textContent = txt;
  }

  function padDez(n) {
    return String(n).padStart(PAD, '0');
  }

  function sequenciasPossiveis(tamanho) {
    const lista = [];
    const fim = DEZ_MAX - tamanho + 1;
    for (let ini = DEZ_MIN; ini <= fim; ini += 1) {
      const nums = [];
      for (let k = 0; k < tamanho; k += 1) nums.push(padDez(ini + k));
      lista.push(nums.join(' '));
    }
    return lista;
  }

  function renderSequenciasPossiveis() {
    const body = document.getElementById('evSeqPossBody');
    const info = document.getElementById('evSeqPossInfo');
    const filtroEl = document.getElementById('evSeqPossFiltro');
    if (!body) return;
    const filtro = parseInt((filtroEl && filtroEl.value) || '0', 10) || 0;
    const tamanhos = filtro >= 2 && filtro <= 7
      ? [filtro]
      : [2, 3, 4, 5, 6, 7].filter((t) => DEZ_MAX - DEZ_MIN + 1 >= t);
    let total = 0;
    const html = tamanhos.map((tam) => {
      const itens = sequenciasPossiveis(tam);
      total += itens.length;
      const nome = NOMES_SEQ[tam] || (`Tam. ${tam}`);
      const grid = itens.map((txt) => (
        `<div class="ev-seq-poss-item">${numDir(txt)}</div>`
      )).join('');
      return `<section class="ev-seq-poss-bloco" data-tam="${tam}">`
        + `<h3 class="ev-seq-poss-titulo">${esc(nome)}`
        + `<span class="ev-seq-poss-qtd">${itens.length}</span></h3>`
        + `<div class="ev-seq-poss-grid">${grid}</div></section>`;
    }).join('');
    body.innerHTML = html || '<p class="small text-muted mb-0">Nenhuma sequência possível neste volante.</p>';
    if (info) {
      info.textContent = total
        ? `${total} seq. · ${padDez(DEZ_MIN)}–${padDez(DEZ_MAX)}`
        : '—';
    }
  }

  function cmpVal(a, b, key) {
    let va = a[key];
    let vb = b[key];
    if (key === 'concursos') {
      va = Array.isArray(a.concursos) ? a.concursos.length : 0;
      vb = Array.isArray(b.concursos) ? b.concursos.length : 0;
    } else if (key === 'sequencias' || key === 'seq_tipo') {
      va = a.qtd_grupos != null ? a.qtd_grupos : ((a.grupos || []).length);
      vb = b.qtd_grupos != null ? b.qtd_grupos : ((b.grupos || []).length);
      if (va === vb) {
        va = String(a.combinacao_rotulo || '');
        vb = String(b.combinacao_rotulo || '');
      }
    } else if (key === 'seq_nums') {
      va = (a.grupos || []).map((g) => g.texto || g.sequencia || '').join(' ');
      vb = (b.grupos || []).map((g) => g.texto || g.sequencia || '').join(' ');
    } else if (key === 'dezenas') {
      va = (a.dezenas || []).join(' ');
      vb = (b.dezenas || []).join(' ');
    } else if (key === 'texto' || key === 'nome' || key === 'data') {
      va = String(va || '');
      vb = String(vb || '');
    } else {
      va = Number(va);
      vb = Number(vb);
      if (Number.isNaN(va)) va = 0;
      if (Number.isNaN(vb)) vb = 0;
    }
    if (va < vb) return -1;
    if (va > vb) return 1;
    return 0;
  }

  function ordenar(lista, tabela) {
    const st = sortState[tabela] || { key: '', dir: 'asc' };
    const dir = st.dir === 'asc' ? 1 : -1;
    return lista.slice().sort((a, b) => dir * cmpVal(a, b, st.key));
  }

  function atualizarIndicadoresSort(tabela) {
    const st = sortState[tabela];
    document.querySelectorAll(`.ev-seq-sort[data-table="${tabela}"]`).forEach((btn) => {
      const key = btn.getAttribute('data-sort');
      const ativo = st && key === st.key;
      btn.classList.toggle('is-asc', !!(ativo && st.dir === 'asc'));
      btn.classList.toggle('is-desc', !!(ativo && st.dir === 'desc'));
      const ind = btn.querySelector('.ev-seq-ind');
      if (ind) ind.textContent = !ativo ? '↕' : (st.dir === 'asc' ? '↑' : '↓');
    });
  }

  function toggleSort(tabela, key) {
    const st = sortState[tabela] || { key: '', dir: 'asc' };
    if (st.key === key) {
      st.dir = st.dir === 'asc' ? 'desc' : 'asc';
    } else {
      st.key = key;
      st.dir = (key === 'nome' || key === 'texto' || key === 'data' || key === 'dezenas') ? 'asc' : 'desc';
    }
    sortState[tabela] = st;
    if (tabela === 'resumo') renderResumo();
    else if (tabela === 'detalhe') renderDetalhe();
    else if (tabela === 'concursos') renderConcursos();
  }

  async function carregarAnalise() {
    const loading = document.getElementById('evSeqLoading');
    const erro = document.getElementById('evSeqErro');
    if (loading) loading.style.display = '';
    if (erro) erro.style.display = 'none';
    try {
      const base = document.getElementById('evSeqBase')?.value || 'geral';
      const r = await fetch(`${API}?base=${encodeURIComponent(base)}`);
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha na análise');
      analise = data;
      sortState.concursos = { key: 'concurso', dir: 'desc' };
      renderKpis();
      renderResumo();
      renderDetalhe();
      renderConcursos();
      badge(`${data.total_concursos} concursos · ${data.concursos_com_sequencia} com sequência (${fmtPct(data.percentual_com_sequencia)})`);
    } catch (err) {
      analise = null;
      if (erro) {
        erro.textContent = err.message || String(err);
        erro.style.display = '';
      }
      badge('Erro');
    } finally {
      if (loading) loading.style.display = 'none';
    }
  }

  function renderKpis() {
    const box = document.getElementById('evSeqKpis');
    if (!box || !analise) return;
    const cards = [
      ['Concursos', analise.total_concursos],
      ['Com sequência', analise.concursos_com_sequencia],
      ['% com sequência', fmtPct(analise.percentual_com_sequencia)],
      ['Faixa', `${fmtConc(analise.primeiro_concurso || '—')} → ${fmtConc(analise.ultimo_concurso || '—')}`],
    ];
    box.innerHTML = cards.map(([lbl, val]) => `
      <div class="col-6 col-md-3">
        <div class="ev-seq-kpi">
          <div class="lbl">${esc(lbl)}</div>
          <div class="val">${numDir(val)}</div>
        </div>
      </div>`).join('');
  }

  function renderResumo() {
    const tbody = document.querySelector('#evSeqTabelaResumo tbody');
    if (!tbody || !analise) return;
    atualizarIndicadoresSort('resumo');
    const rows = ordenar(analise.resumo || [], 'resumo');
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="text-muted text-center">Sem dados</td></tr>';
      return;
    }
    tbody.innerHTML = rows.map((r) => `
      <tr data-tam="${r.tamanho}" class="ev-seq-resumo-row" style="cursor:pointer" title="Filtrar detalhe">
        <td>${numDir(r.nome, '4.5rem')}</td>
        <td>${numDir(r.ocorrencias, '3.2rem')}</td>
        <td>${numDir(r.concursos_com, '3.2rem')}</td>
        <td>${numDir(fmtPct(r.percentual_concursos), '4.2rem')}</td>
        <td>${numDir(r.sequencias_distintas, '3.2rem')}</td>
      </tr>`).join('');
    tbody.querySelectorAll('.ev-seq-resumo-row').forEach((tr) => {
      tr.addEventListener('click', () => {
        const sel = document.getElementById('evSeqFiltroTam');
        if (sel) sel.value = tr.dataset.tam;
        sortState.detalhe = { key: 'ocorrencias', dir: 'desc' };
        renderDetalhe();
      });
    });
  }

  function fmtListaConcursos(concursos) {
    const concs = (concursos || []).map(fmtConc);
    return concs.slice(0, 12).join(', ') + (concs.length > 12 ? '…' : '');
  }

  function renderDetalhe() {
    const tbody = document.querySelector('#evSeqTabelaDetalhe tbody');
    if (!tbody || !analise) return;
    atualizarIndicadoresSort('detalhe');
    const tam = document.getElementById('evSeqFiltroTam')?.value || '2';
    const bloco = (analise.por_tamanho || {})[tam] || {};
    const lista = ordenar(bloco.sequencias_lista || [], 'detalhe');
    if (!lista.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="text-muted text-center">Nenhuma sequência deste tamanho</td></tr>';
      return;
    }
    const textosConc = lista.map((s) => fmtListaConcursos(s.concursos));
    const maxConcCh = Math.max(4, ...textosConc.map((t) => t.length));
    const wConc = `${maxConcCh}ch`;
    tbody.innerHTML = lista.map((s, i) => `
      <tr>
        <td>${numDir(s.texto, '7rem')}</td>
        <td>${numDir(s.ocorrencias, '3.2rem')}</td>
        <td>${numDir(fmtPct(s.percentual_ocorrencias), '4.2rem')}</td>
        <td class="ev-seq-td-conc">${numDir(textosConc[i], wConc)}</td>
      </tr>`).join('');
  }

  function linhasPorConcurso() {
    if (!analise) return [];
    return ordenar(analise.linhas || [], 'concursos');
  }

  function mapaCorDezenas(grupos) {
    const map = {};
    (grupos || []).forEach((g) => {
      const tam = Number(g.tamanho) || 0;
      const nums = g.nums || String(g.texto || g.sequencia || '')
        .split(/\s+/)
        .map((x) => parseInt(x, 10))
        .filter((n) => !Number.isNaN(n));
      nums.forEach((n) => { map[Number(n)] = tam; });
    });
    return map;
  }

  function renderDezenasColoridas(r) {
    const dez = r.dezenas_nums || (r.dezenas || []).map((x) => parseInt(x, 10));
    const cores = mapaCorDezenas(r.grupos);
    const bolas = dez.map((n) => {
      const tam = cores[Number(n)] || 0;
      const cls = tam ? ` ev-seq-dez tam-${tam}` : ' ev-seq-dez';
      return `<span class="${cls.trim()}">${esc(String(n).padStart(PAD, '0'))}</span>`;
    }).join('');
    return `<span class="num-dir ev-seq-dez-wrap" style="min-width:12.5rem">${bolas}</span>`;
  }

  function renderConcursos() {
    const tbody = document.querySelector('#evSeqTabelaConcursos tbody');
    if (!tbody || !analise) return;
    atualizarIndicadoresSort('concursos');
    const all = linhasPorConcurso();
    const info = document.getElementById('evSeqConcInfo');
    if (info) info.textContent = `${all.length} concursos`;

    if (!all.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="text-muted text-center">Nenhum concurso</td></tr>';
      return;
    }

    const numsTxt = all.map((r) => (r.grupos || []).map((g) => g.texto || g.sequencia || '').join(' · ') || '—');
    const tiposTxt = all.map((r) => (r.grupos || []).map((g) => g.nome || '').join(' · ') || '—');
    const maxNums = Math.max(2, ...numsTxt.map((t) => t.length));
    const maxTipos = Math.max(4, ...tiposTxt.map((t) => t.length));

    tbody.innerHTML = all.map((r) => {
      const grupos = r.grupos || [];
      const multipla = !!r.multipla || grupos.length >= 2;
      const cellNums = grupos.length
        ? `<span class="num-dir" style="min-width:${maxNums}ch">${grupos.map((g) => {
          const txt = g.texto || g.sequencia || '';
          return `<span class="ev-seq-chip tam-${g.tamanho}">${esc(txt)}</span>`;
        }).join(' ')}</span>`
        : numDir('—', '2rem');
      const cellTipos = grupos.length
        ? `<span class="num-dir" style="min-width:${maxTipos}ch">${grupos.map((g) => (
          `<span class="ev-seq-chip tam-${g.tamanho}">${esc(g.nome || '')}</span>`
        )).join(' ')}${multipla
          ? ` <span class="ev-seq-coin" title="${esc(r.combinacao_rotulo || 'Mais de uma sequência')}">coincidência</span>`
          : ''}</span>`
        : numDir('—', '2rem');
      return `<tr${multipla ? ' class="ev-seq-row-coin"' : ''}>
        <td>${numDir(fmtConc(r.concurso), '3.2rem')}</td>
        <td>${numDir(r.data || '—', '5.5rem')}</td>
        <td>${renderDezenasColoridas(r)}</td>
        <td>${cellNums}</td>
        <td>${cellTipos}</td>
      </tr>`;
    }).join('');
  }

  function lerQuantidades() {
    const out = {};
    document.querySelectorAll('.ev-seq-qtd').forEach((inp) => {
      out[inp.dataset.tipo] = parseInt(inp.value || '0', 10) || 0;
    });
    return out;
  }

  function setBotoesGerador(on) {
    ['evSeqBtnValidar', 'evSeqBtnConferir', 'evSeqBtnExport'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.disabled = !on;
    });
  }

  function renderApostas(extraMap) {
    const box = document.getElementById('evSeqResultados');
    if (!box) return;
    if (!apostas.length) {
      box.innerHTML = '';
      return;
    }
    box.innerHTML = `<div class="ev-seq-lista">${apostas.map((a) => {
      const n = a.numero;
      const extra = extraMap && extraMap[n];
      let marca = '';
      if (extra && extra.ja_sorteada) marca = '<span class="badge bg-danger ms-1">já sorteada</span>';
      if (extra && extra.acertos != null) {
        marca += `<span class="badge bg-success ms-1">${extra.acertos} acerto(s)</span>`;
      }
      const seqs = (a.sequencias || []).map((s) => `<span class="ev-seq-chip tam-${s.tamanho}">${esc(s.texto)}</span>`).join(' ');
      const mes = a.mes_abrev ? ` <span class="badge text-bg-warning">${esc(a.mes_abrev)}</span>` : '';
      return `<div class="ev-seq-aposta">
        <div class="d-flex flex-wrap align-items-center gap-2 justify-content-center">
          <strong class="num-dir" style="min-width:2rem">#${n}</strong>
          <span class="num-dir" style="min-width:12rem">${esc((a.dezenas || []).map((d) => String(d).padStart(PAD, '0')).join(' '))}</span>
          ${mes}${marca}
          <span class="small text-muted">${esc(a.tipo_pedido || '')}</span>
        </div>
        <div class="mt-1 text-center">${seqs}</div>
      </div>`;
    }).join('')}</div>`;
  }

  async function gerar() {
    const qtd = parseInt(document.getElementById('evSeqQtdDez')?.value || '7', 10);
    const quantidades = lerQuantidades();
    const totalPed = Object.values(quantidades).reduce((a, b) => a + b, 0);
    if (!totalPed) {
      setStatus('Informe ao menos uma quantidade > 0.', true);
      return;
    }
    const btn = document.getElementById('evSeqBtnGerar');
    if (btn) btn.disabled = true;
    setStatus('Gerando…');
    try {
      const r = await fetch(`${API}/gerar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          quantidades,
          qtd_dezenas: qtd,
          permitir_multiplas: !!document.getElementById('evSeqMulti')?.checked,
          base: document.getElementById('evSeqBase')?.value || 'geral',
        }),
      });
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha ao gerar');
      apostas = data.apostas || [];
      setBotoesGerador(apostas.length > 0);
      renderApostas();
      const avisos = document.getElementById('evSeqAvisos');
      if (avisos) {
        const lista = data.avisos || [];
        avisos.innerHTML = lista.length
          ? `<div class="alert alert-warning py-2 small mb-0">${lista.map((a) => esc(a)).join('<br>')}</div>`
          : '';
      }
      const rej = data.validacao_global && data.validacao_global.rejeitadas
        ? ` · rejeitadas ${data.validacao_global.rejeitadas}`
        : '';
      setStatus(`Geradas ${apostas.length} apostas${rej}.`);
    } catch (err) {
      setStatus(err.message || String(err), true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function limpar() {
    apostas = [];
    setBotoesGerador(false);
    renderApostas();
    const avisos = document.getElementById('evSeqAvisos');
    if (avisos) avisos.innerHTML = '';
    setStatus('Resultados limpos.');
  }

  async function validar() {
    if (!apostas.length) return;
    setStatus('Validando…');
    try {
      const r = await fetch(`${API}/validar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ apostas }),
      });
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha na validação');
      const map = {};
      (data.apostas || []).forEach((a) => { map[a.numero] = a; });
      renderApostas(map);
      setStatus(`${data.ineditas} inéditas · ${data.ja_sorteadas} já sorteadas.`);
    } catch (err) {
      setStatus(err.message || String(err), true);
    }
  }

  async function conferir() {
    if (!apostas.length) return;
    setStatus('Conferindo…');
    try {
      const r = await fetch(`${API}/conferir`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ apostas }),
      });
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha na conferência');
      const map = {};
      (data.apostas || []).forEach((a) => { map[a.numero] = a; });
      renderApostas(map);
      setStatus(`Conferido no concurso ${fmtConc(data.concurso)}: ${data.oficial_fmt}`);
    } catch (err) {
      setStatus(err.message || String(err), true);
    }
  }

  function exportar() {
    if (!apostas.length) return;
    const lines = apostas.map((a) => {
      const dez = (a.dezenas || []).map((d) => String(d).padStart(PAD, '0')).join(' ');
      const parts = [dez];
      if (a.mes_abrev) parts.push(a.mes_abrev);
      return parts.join(' ');
    });
    const corpo = window.comRotaExport ? window.comRotaExport(lines.join('\n')) : (lines.join('\n') + '\n');
    const blob = new Blob([corpo], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const slug = window.slugArquivo ? window.slugArquivo(MOD_KEY) : MOD_KEY;
    a.download = `apostas_sequencias_consecutivas_${slug}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function abrirAbaPorUrl() {
    const q = new URLSearchParams(window.location.search);
    const aba = (q.get('aba') || '').toLowerCase();
    if (aba !== 'sequencias' && aba !== 'sequencias-consecutivas') return;
    const btn = document.getElementById('ev-tab-sequencias');
    if (btn && window.bootstrap?.Tab) {
      window.bootstrap.Tab.getOrCreateInstance(btn).show();
    } else if (btn) {
      btn.click();
    }
    const sub = (q.get('sub') || '').toLowerCase();
    if (sub === 'gerador') {
      const g = document.getElementById('ev-seq-sub-gerador');
      if (g && window.bootstrap?.Tab) window.bootstrap.Tab.getOrCreateInstance(g).show();
      else if (g) g.click();
    }
  }

  function bind() {
    document.getElementById('evSeqBtnAnalisar')?.addEventListener('click', carregarAnalise);
    document.getElementById('evSeqBase')?.addEventListener('change', carregarAnalise);
    document.getElementById('evSeqFiltroTam')?.addEventListener('change', () => {
      sortState.detalhe = { key: 'ocorrencias', dir: 'desc' };
      renderDetalhe();
    });
    document.getElementById('evSeqBtnGerar')?.addEventListener('click', gerar);
    document.getElementById('evSeqBtnLimpar')?.addEventListener('click', limpar);
    document.getElementById('evSeqBtnValidar')?.addEventListener('click', validar);
    document.getElementById('evSeqBtnConferir')?.addEventListener('click', conferir);
    document.getElementById('evSeqBtnExport')?.addEventListener('click', exportar);

    document.getElementById('ev-pane-sequencias')?.addEventListener('click', (ev) => {
      const btn = ev.target.closest('.ev-seq-sort');
      if (!btn) return;
      const tabela = btn.getAttribute('data-table');
      const key = btn.getAttribute('data-sort');
      if (tabela && key) toggleSort(tabela, key);
    });

    document.getElementById('evSeqPossFiltro')?.addEventListener('change', renderSequenciasPossiveis);

    document.getElementById('ev-tab-sequencias')?.addEventListener('shown.bs.tab', () => {
      if (!analise) carregarAnalise();
      renderSequenciasPossiveis();
    });

    renderSequenciasPossiveis();
    abrirAbaPorUrl();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bind);
  } else {
    bind();
  }
})();
