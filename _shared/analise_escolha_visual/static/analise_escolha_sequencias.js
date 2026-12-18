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
  const POSS_KEY = 'ev_seq_poss_modo';
  const LEGENDAS_MODO = {
    contida: 'Contida: conta sempre que a sequência aparece no resultado (inclusive dentro de uma maior). Ex.: 05 06 07 → 05 06, 06 07 e 05 06 07.',
    exata: 'Exata: conta só o bloco isolado, sem vizinhos consecutivos. Ex.: 05 06 07 → só a trinca.',
  };

  let analise = null;
  let apostas = [];
  let possiveis = null;
  let modoPoss = 'contida';
  let painelPoss = null;
  let criterioGer = 'ultimos_padroes';

  const sortState = {
    resumo: { key: 'tamanho', dir: 'asc' },
    detalhe: { key: 'ocorrencias', dir: 'desc' },
    concursos: { key: 'concurso', dir: 'desc' },
    possiveis: { key: 'texto', dir: 'asc' },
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
    const n = Number(p);
    if (!Number.isFinite(n)) return '—';
    return `${Math.round(n)}%`;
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

  function lerModoUrlOuStorage() {
    const q = new URLSearchParams(window.location.search);
    const urlModo = String(q.get('modo') || '').toLowerCase();
    if (urlModo === 'contida' || urlModo === 'exata') return urlModo;
    try {
      const salvo = String(localStorage.getItem(POSS_KEY) || '').toLowerCase();
      if (salvo === 'contida' || salvo === 'exata') return salvo;
    } catch (err) { /* ignore */ }
    return 'contida';
  }

  function gravarModo(modo) {
    modoPoss = modo === 'exata' ? 'exata' : 'contida';
    try { localStorage.setItem(POSS_KEY, modoPoss); } catch (err) { /* ignore */ }
    const url = new URL(window.location.href);
    url.searchParams.set('modo', modoPoss);
    window.history.replaceState({}, '', url);
    document.querySelectorAll('.ev-seq-poss-modo').forEach((btn) => {
      const ativo = btn.getAttribute('data-modo') === modoPoss;
      btn.classList.toggle('is-ativo', ativo);
      btn.setAttribute('aria-pressed', ativo ? 'true' : 'false');
    });
    const leg = document.getElementById('evSeqPossLegenda');
    if (leg) leg.textContent = LEGENDAS_MODO[modoPoss] || '';
  }

  function fmtDelta(diff) {
    if (diff == null || Number.isNaN(Number(diff))) {
      return `<span class="ev-seq-poss-delta-eq">—</span>`;
    }
    const n = Math.round(Number(diff));
    if (n > 0) return `<span class="ev-seq-poss-delta-up" title="Acima do esperado">▲ ${esc(String(n))}%</span>`;
    if (n < 0) return `<span class="ev-seq-poss-delta-dn" title="Abaixo do esperado">▼ ${esc(String(Math.abs(n)))}%</span>`;
    return `<span class="ev-seq-poss-delta-eq">= 0%</span>`;
  }

  function titleMetricas(item) {
    const partes = [
      `${item.texto} · ${item.nome}`,
      `Vezes: ${item.vezes}`,
      item.nunca ? 'Nunca sorteada' : `Último: ${fmtConc(item.ultimo_concurso)} (${item.ultimo_data || '—'})`,
      `Atraso atual: ${item.atraso_atual}`,
      item.atraso_medio != null ? `Atraso médio: ${String(item.atraso_medio).replace('.', ',')}` : null,
      item.atraso_max != null ? `Atraso máx.: ${item.atraso_max}` : null,
      item.esperado_vezes != null ? `Esperado: ${String(item.esperado_vezes).replace('.', ',')} vezes` : null,
      item.diff_pct != null ? `Diferença: ${Math.round(Number(item.diff_pct))}%` : null,
    ];
    return partes.filter(Boolean).join(' · ');
  }

  function cmpPossivel(a, b, key) {
    let va = a[key];
    let vb = b[key];
    if (key === 'nome' || key === 'texto') {
      va = String(va || '');
      vb = String(vb || '');
      if (va < vb) return -1;
      if (va > vb) return 1;
      return 0;
    }
    if (key === 'nunca') {
      va = a.nunca ? 1 : 0;
      vb = b.nunca ? 1 : 0;
    } else {
      va = Number(va);
      vb = Number(vb);
      if (Number.isNaN(va)) va = key === 'diff_pct' || key === 'ultimo_concurso' ? -Infinity : 0;
      if (Number.isNaN(vb)) vb = key === 'diff_pct' || key === 'ultimo_concurso' ? -Infinity : 0;
    }
    if (va < vb) return -1;
    if (va > vb) return 1;
    return String(a.texto || '').localeCompare(String(b.texto || ''));
  }

  function ordenarPossiveis(lista) {
    const st = sortState.possiveis || { key: 'texto', dir: 'asc' };
    const dir = st.dir === 'asc' ? 1 : -1;
    return lista.slice().sort((a, b) => dir * cmpPossivel(a, b, st.key));
  }

  function listaModoAtivo() {
    if (!possiveis || !possiveis.modos) return [];
    const bloco = possiveis.modos[modoPoss] || possiveis.modos.contida;
    return (bloco && bloco.sequencias) || [];
  }

  function preencherFiltroTamanhosPossiveis() {
    const sel = document.getElementById('evSeqPossFiltro');
    if (!sel || !possiveis) return;
    const atual = sel.value || '0';
    const nomes = possiveis.nomes_tamanho || {};
    const tams = Array.isArray(possiveis.tamanhos) ? possiveis.tamanhos : [];
    const opts = [`<option value="0">Todas</option>`].concat(
      tams.map((t) => {
        const nome = nomes[String(t)] || NOMES_SEQ[t] || (`Tam. ${t}`);
        return `<option value="${esc(String(t))}">${esc(nome)}</option>`;
      }),
    );
    sel.innerHTML = opts.join('');
    const ok = Array.from(sel.options).some((o) => o.value === atual);
    sel.value = ok ? atual : '0';
  }

  function resumoModoAtivo() {
    if (!possiveis || !possiveis.modos) return [];
    const bloco = possiveis.modos[modoPoss] || possiveis.modos.contida;
    return (bloco && bloco.resumo) || [];
  }

  function panoramaPorTamanho() {
    const seqs = listaModoAtivo();
    const resumo = resumoModoAtivo();
    return resumo.map((r) => {
      const doTipo = seqs.filter((s) => Number(s.tamanho) === Number(r.tamanho));
      const comVezes = doTipo.filter((s) => Number(s.vezes) > 0).slice().sort((a, b) => b.vezes - a.vezes || String(a.texto).localeCompare(String(b.texto)));
      const semVezes = doTipo.filter((s) => !Number(s.vezes));
      const menos = comVezes.length
        ? comVezes[comVezes.length - 1]
        : null;
      const mais = comVezes[0] || null;
      const menosTxt = menos ? `${menos.texto} (${menos.vezes}×)` : '—';
      const nuncaQtd = semVezes.length;
      const maiorAtraso = doTipo.reduce((m, s) => Math.max(m, Number(s.atraso_atual) || 0), 0);
      const vezes = doTipo.reduce((s, item) => s + (Number(item.vezes) || 0), 0);
      return {
        tamanho: r.tamanho,
        nome: r.nome || NOMES_SEQ[r.tamanho] || String(r.tamanho),
        possiveis: r.qtd_possiveis != null ? r.qtd_possiveis : doTipo.length,
        vezes,
        concursos_com: r.concursos_com,
        percentual_concursos: r.percentual_concursos,
        mais: mais ? `${mais.texto} (${mais.vezes}×)` : '—',
        menos: menosTxt,
        nunca: nuncaQtd,
        maior_atraso: maiorAtraso,
      };
    });
  }

  function renderResumoPossiveis() {
    const box = document.getElementById('evSeqPossResumo');
    if (!box) return;
    const modoNome = modoPoss === 'exata' ? 'Exata' : 'Contida';
    const linhas = panoramaPorTamanho();
    if (!linhas.length) {
      box.innerHTML = '';
      return;
    }
    box.innerHTML = `
      <div class="d-flex flex-wrap align-items-baseline gap-2 mb-1 px-1">
        <strong class="small">Panorama geral</strong>
        <span class="small text-muted">modo ${esc(modoNome)} · leitura rápida por tipo</span>
      </div>
      <div class="table-responsive">
        <table class="table table-sm mb-2 ev-seq-table ev-seq-poss-table ev-seq-poss-panorama" aria-label="Panorama geral das sequências possíveis">
          <thead>
            <tr>
              <th>Tipo</th>
              <th>Possíveis</th>
              <th>Vezes</th>
              <th>Em concursos</th>
              <th>% concursos</th>
              <th>Mais comum</th>
              <th>Menos</th>
              <th>Nunca</th>
              <th>Maior atraso</th>
            </tr>
          </thead>
          <tbody>
            ${linhas.map((r) => `
              <tr>
                <td>${esc(r.nome)}</td>
                <td>${numDir(String(r.possiveis))}</td>
                <td>${numDir(String(r.vezes))}</td>
                <td>${numDir(String(r.concursos_com))}</td>
                <td>${numDir(fmtPct(r.percentual_concursos))}</td>
                <td>${numDir(r.mais)}</td>
                <td>${numDir(r.menos)}</td>
                <td>${numDir(String(r.nunca))}</td>
                <td>${numDir(String(r.maior_atraso))}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>`;
  }

  function abrirPainelPossivel(item) {
    const titulo = document.getElementById('evSeqPossPainelTitulo');
    const body = document.getElementById('evSeqPossPainelBody');
    if (!body) return;
    if (titulo) titulo.textContent = `${item.texto} · ${item.nome}`;
    const concs = (item.concursos || []).slice().reverse();
    const lista = concs.length
      ? `<div class="table-responsive"><table class="table table-sm table-bordered ev-seq-table mb-0">
          <thead><tr><th>Concurso</th><th>Data</th></tr></thead>
          <tbody>${concs.map((c) => (
            `<tr><td class="ev-seq-td-conc">${numDir(fmtConc(c.concurso))}</td>`
            + `<td>${numDir(c.data || '—')}</td></tr>`
          )).join('')}</tbody></table></div>`
      : '<p class="text-muted small mb-0">Nunca sorteada neste histórico.</p>';
    body.innerHTML = `
      <p class="small mb-2"><strong>Modo:</strong> ${esc(modoPoss === 'exata' ? 'Exata' : 'Contida')}</p>
      <p class="small mb-2"><strong>Vezes:</strong> ${esc(String(item.vezes))}
        · <strong>Atraso:</strong> ${esc(String(item.atraso_atual))}
        · <strong>Esperado:</strong> ${esc(String(item.esperado_vezes != null ? String(item.esperado_vezes).replace('.', ',') : '—'))}</p>
      <p class="small text-muted mb-3">${esc(titleMetricas(item))}</p>
      <h3 class="h6">Concursos (${concs.length})</h3>
      ${lista}`;
    if (!painelPoss && window.bootstrap && window.bootstrap.Offcanvas) {
      const el = document.getElementById('evSeqPossPainel');
      if (el) painelPoss = bootstrap.Offcanvas.getOrCreateInstance(el);
    }
    if (painelPoss) painelPoss.show();
  }

  function renderSequenciasPossiveis() {
    const body = document.getElementById('evSeqPossBody');
    const info = document.getElementById('evSeqPossInfo');
    const filtroEl = document.getElementById('evSeqPossFiltro');
    if (!body) return;
    if (!possiveis) {
      body.innerHTML = '<tr><td colspan="7" class="text-muted text-center">Clique em Atualizar análise.</td></tr>';
      return;
    }
    const filtro = parseInt((filtroEl && filtroEl.value) || '0', 10) || 0;
    let lista = listaModoAtivo();
    if (filtro >= 2 && filtro <= 7) lista = lista.filter((x) => Number(x.tamanho) === filtro);
    lista = ordenarPossiveis(lista);
    renderResumoPossiveis();
    const modoNome = modoPoss === 'exata' ? 'Exata' : 'Contida';
    body.innerHTML = lista.map((item, idx) => {
      const nunca = item.nunca
        ? `<span class="ev-seq-poss-nunca" title="Prob. teórica de nunca: ${esc(String(item.prob_teorica_nunca ?? '—'))}">Nunca</span>`
        : '';
      return `<tr data-poss-idx="${idx}" title="${esc(titleMetricas(item))}">
        <td>${esc(item.nome)} <span class="small text-muted">· ${esc(modoNome)}</span></td>
        <td>${numDir(item.texto)}${nunca}</td>
        <td class="text-end">${numDir(String(item.vezes))}</td>
        <td class="text-end ev-seq-td-conc">${item.nunca ? '—' : numDir(fmtConc(item.ultimo_concurso))}</td>
        <td class="text-end">${numDir(String(item.atraso_atual))}</td>
        <td class="text-end">${numDir(String(item.vezes))} × ${numDir(String(item.esperado_vezes != null ? String(item.esperado_vezes).replace('.', ',') : '—'))} ${fmtDelta(item.diff_pct)}</td>
        <td class="text-center"><button type="button" class="ev-seq-poss-btn" data-poss-abrir="${idx}">Histórico</button></td>
      </tr>`;
    }).join('') || '<tr><td colspan="7" class="text-muted text-center">Nenhuma sequência.</td></tr>';

    body.querySelectorAll('[data-poss-abrir]').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        const i = parseInt(btn.getAttribute('data-poss-abrir'), 10);
        if (!Number.isNaN(i) && lista[i]) abrirPainelPossivel(lista[i]);
      });
    });
    body.querySelectorAll('tr[data-poss-idx]').forEach((tr) => {
      tr.style.cursor = 'pointer';
      tr.addEventListener('click', () => {
        const i = parseInt(tr.getAttribute('data-poss-idx'), 10);
        if (!Number.isNaN(i) && lista[i]) abrirPainelPossivel(lista[i]);
      });
    });

    if (info) {
      const dmin = padDez(possiveis.dezena_min ?? DEZ_MIN);
      const dmax = padDez(possiveis.dezena_max ?? DEZ_MAX);
      info.textContent = `${lista.length} seq. · ${dmin}–${dmax} · modo ${modoNome}`;
    }
    atualizarIndicadoresSort('possiveis');
  }

  async function carregarPossiveis() {
    const loading = document.getElementById('evSeqPossLoading');
    const erro = document.getElementById('evSeqPossErro');
    if (loading) loading.style.display = '';
    if (erro) erro.style.display = 'none';
    try {
      const base = document.getElementById('evSeqBase')?.value || 'geral';
      const r = await fetch(`${API}/possiveis?base=${encodeURIComponent(base)}`);
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha ao calcular sequências possíveis');
      possiveis = data;
      preencherFiltroTamanhosPossiveis();
      atualizarIndicadoresSort('possiveis');
      renderSequenciasPossiveis();
    } catch (err) {
      possiveis = null;
      if (erro) {
        erro.textContent = err.message || String(err);
        erro.style.display = '';
      }
      const body = document.getElementById('evSeqPossBody');
      if (body) body.innerHTML = '<tr><td colspan="7" class="text-muted text-center">Não foi possível carregar.</td></tr>';
    } finally {
      if (loading) loading.style.display = 'none';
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
    else if (tabela === 'possiveis') renderSequenciasPossiveis();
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
      carregarPossiveis();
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

  function syncCriterioGerador() {
    const ultimos = criterioGer === 'ultimos_padroes';
    document.querySelectorAll('.ev-seq-criterio').forEach((btn) => {
      const ativo = btn.getAttribute('data-criterio') === criterioGer;
      btn.classList.toggle('is-ativo', ativo);
      btn.setAttribute('aria-pressed', ativo ? 'true' : 'false');
    });
    const wrapN = document.getElementById('evSeqWrapN');
    const wrapMulti = document.getElementById('evSeqWrapMulti');
    const qtds = document.getElementById('evSeqQtds');
    const dist = document.getElementById('evSeqDistBox');
    if (wrapN) wrapN.hidden = !ultimos;
    if (wrapMulti) wrapMulti.hidden = ultimos;
    if (qtds) qtds.hidden = ultimos;
    if (dist) dist.hidden = !ultimos;
  }

  function dezenasMarcadas(a) {
    const univ = new Set((a.universo_dezenas || []).map(Number));
    const comp = new Set((a.complemento_dezenas || []).map(Number));
    return (a.dezenas || []).map((d) => {
      const txt = String(d).padStart(PAD, '0');
      if (comp.has(Number(d))) {
        return `<span class="ev-seq-dez-comp" title="Complemento: dezena fora do universo «não saíram».">${esc(txt)}</span>`;
      }
      if (univ.size && univ.has(Number(d))) {
        return `<span class="ev-seq-dez-univ" title="Dezenas que não saíram.">${esc(txt)}</span>`;
      }
      return `<span class="num-dir">${esc(txt)}</span>`;
    }).join(' ');
  }

  function resumoDist(a) {
    if (a.distanciamento_score == null) return '';
    const det = a.distanciamento_detalhes || {};
    const linhas = Object.keys(det).map((k) => {
      const d = det[k] || {};
      const ico = d.igual ? '＝' : '≠';
      return `${ico} ${k}`;
    }).slice(0, 12).join(' · ');
    const title = `Distanciamento: mede o quanto a aposta difere do perfil do último resultado. ${linhas}`;
    return `<button type="button" class="btn btn-sm btn-outline-secondary ev-seq-dist-btn" title="${esc(title)}" aria-label="Score de distanciamento ${esc(String(a.distanciamento_score))}">`
      + `<i class="fas fa-ruler-horizontal" aria-hidden="true"></i> ${esc(String(a.distanciamento_score))}`
      + `</button>`;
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
      const origem = a.padrao_origem
        ? `<span class="badge text-bg-light border" title="Padrão dos últimos concursos.">${esc(a.padrao_origem)}</span>`
        : '';
      const univInfo = a.universo_qtd != null
        ? `<span class="small text-muted" title="Dezenas que não saíram.">${esc(String(a.universo_qtd))}/7 do universo`
          + `${(a.complemento_dezenas || []).length ? ` · ${a.complemento_dezenas.length} complemento` : ''}</span>`
        : '';
      const conflito = a.conflito_sequencia
        ? `<span class="badge text-bg-warning" title="${esc(a.aviso_conflito || 'Conflito formação × distanciamento')}">conflito seq.</span>`
        : '';
      const dezenasHtml = (a.universo_dezenas || a.complemento_dezenas)
        ? dezenasMarcadas(a)
        : `<span class="num-dir" style="min-width:12rem">${esc((a.dezenas || []).map((d) => String(d).padStart(PAD, '0')).join(' '))}</span>`;
      return `<div class="ev-seq-aposta">
        <div class="d-flex flex-wrap align-items-center gap-2 justify-content-center">
          <strong class="num-dir" style="min-width:2rem">#${n}</strong>
          <span class="ev-seq-dez-linha">${dezenasHtml}</span>
          ${mes}${marca}${origem}${conflito}${resumoDist(a)}
          <span class="small text-muted">${esc(a.padrao_rotulo || a.tipo_pedido || '')}</span>
          ${univInfo}
        </div>
        <div class="mt-1 text-center">${seqs}</div>
      </div>`;
    }).join('')}</div>`;
  }

  async function gerar() {
    const qtd = parseInt(document.getElementById('evSeqQtdDez')?.value || '7', 10);
    const btn = document.getElementById('evSeqBtnGerar');
    if (btn) btn.disabled = true;
    setStatus('Gerando…');
    try {
      let body;
      if (criterioGer === 'ultimos_padroes') {
        const n = parseInt(document.getElementById('evSeqNApostas')?.value || '0', 10);
        if (!n) {
          setStatus('Informe a quantidade de apostas (N) > 0.', true);
          return;
        }
        const seedRaw = document.getElementById('evSeqSeed')?.value;
        body = {
          criterio: 'ultimos_padroes',
          quantidade: n,
          qtd_dezenas: qtd,
          base: document.getElementById('evSeqBase')?.value || 'geral',
          distanciamento: !!document.getElementById('evSeqDist')?.checked,
          k_dist: parseInt(document.getElementById('evSeqDistK')?.value || '1', 10) || 1,
          limite_min: parseInt(document.getElementById('evSeqDistLim')?.value || '60', 10) || 60,
          seed: seedRaw === '' || seedRaw == null ? null : parseInt(seedRaw, 10),
        };
      } else {
        const quantidades = lerQuantidades();
        const totalPed = Object.values(quantidades).reduce((a, b) => a + b, 0);
        if (!totalPed) {
          setStatus('Informe ao menos uma quantidade > 0.', true);
          return;
        }
        body = {
          criterio: 'classico',
          quantidades,
          qtd_dezenas: qtd,
          permitir_multiplas: !!document.getElementById('evSeqMulti')?.checked,
          base: document.getElementById('evSeqBase')?.value || 'geral',
        };
      }
      const r = await fetch(`${API}/gerar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha ao gerar');
      apostas = data.apostas || [];
      setBotoesGerador(apostas.length > 0);
      renderApostas();
      const avisos = document.getElementById('evSeqAvisos');
      if (avisos) {
        const lista = data.avisos || [];
        if (data.aviso_legal) lista.unshift(data.aviso_legal);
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
    document.querySelectorAll('.ev-seq-criterio').forEach((btn) => {
      btn.addEventListener('click', () => {
        criterioGer = btn.getAttribute('data-criterio') === 'classico' ? 'classico' : 'ultimos_padroes';
        syncCriterioGerador();
      });
    });
    syncCriterioGerador();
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

    gravarModo(lerModoUrlOuStorage());
    document.getElementById('evSeqPossFiltro')?.addEventListener('change', renderSequenciasPossiveis);
    document.querySelectorAll('.ev-seq-poss-modo').forEach((btn) => {
      btn.addEventListener('click', () => {
        gravarModo(btn.getAttribute('data-modo') || 'contida');
        renderSequenciasPossiveis();
      });
    });

    document.getElementById('ev-tab-sequencias')?.addEventListener('shown.bs.tab', () => {
      if (!analise) carregarAnalise();
      else if (!possiveis) carregarPossiveis();
      else renderSequenciasPossiveis();
    });

    abrirAbaPorUrl();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bind);
  } else {
    bind();
  }
})();
