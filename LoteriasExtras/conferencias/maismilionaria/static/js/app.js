const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck Mais Milionária - Aplicação de Conferência de Apostas
 * JavaScript Principal - Blueprint: Lotofácil Visual Standard
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 50;
const REQUIRED_NUMS = 6;
const MIN_TREVO = 1;
const MAX_TREVO = 6;
const REQUIRED_TREVOS = 2;

// Aposta padrão (vazia ou inicial)
let selectedNumbers = new Set([1, 6, 24, 26, 28, 50]);
let selectedTrevos = new Set([1, 2]);

// Estado da aplicação
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeGrids();
    updateUI(); // Garantir que os números padrão apareçam selecionados
    updateSelectedCount();
    checkApiStatus();
    loadEliteHistory();
    // conferirAposta(); // Auto-conferir desativado a pedido do usuário
});

/**
 * Inicializa as grades de números e trevos
 */
function initializeGrids() {
    // Grid de Números (1-50)
    const numGrid = document.getElementById('wheelGrid');
    numGrid.innerHTML = '';
    for (let i = MIN_NUM; i <= MAX_NUM; i++) {
        const numElement = document.createElement('div');
        numElement.className = 'wheel-number';
        numElement.textContent = i.toString().padStart(2, '0');
        numElement.dataset.number = i;
        numElement.onclick = () => toggleNumber(i);
        numGrid.appendChild(numElement);
    }

    // Grid de Trevos (1-6)
    const trevoGrid = document.getElementById('trevoGrid');
    trevoGrid.innerHTML = '';
    for (let i = MIN_TREVO; i <= MAX_TREVO; i++) {
        const trevoElement = document.createElement('div');
        trevoElement.className = 'trevo-number';
        trevoElement.textContent = i;
        trevoElement.dataset.trevo = i;
        trevoElement.onclick = () => toggleTrevo(i);
        trevoGrid.appendChild(trevoElement);
    }
}

/**
 * Alterna a seleção de um número
 */
function toggleNumber(number) {
    if (selectedNumbers.has(number)) {
        selectedNumbers.delete(number);
    } else if (selectedNumbers.size < REQUIRED_NUMS) {
        selectedNumbers.add(number);
    } else {
        const element = document.querySelector(`.wheel-number[data-number="${number}"]`);
        element.classList.add('limit-shake');
        setTimeout(() => element.classList.remove('limit-shake'), 400);
        return;
    }
    updateUI();
}

/**
 * Alterna a seleção de um trevo
 */
function toggleTrevo(trevo) {
    if (selectedTrevos.has(trevo)) {
        selectedTrevos.delete(trevo);
    } else if (selectedTrevos.size < REQUIRED_TREVOS) {
        selectedTrevos.add(trevo);
    } else {
        const element = document.querySelector(`.trevo-number[data-trevo="${trevo}"]`);
        element.classList.add('limit-shake');
        setTimeout(() => element.classList.remove('limit-shake'), 400);
        return;
    }
    updateUI();
}

/**
 * Atualiza o visual das grades e contadores
 */
function updateUI() {
    // Atualizar visual do grid de números
    document.querySelectorAll('.wheel-number').forEach(el => {
        const n = parseInt(el.dataset.number);
        el.className = selectedNumbers.has(n) ? 'wheel-number selected' : 'wheel-number';
    });

    // Atualizar visual do grid de trevos
    document.querySelectorAll('.trevo-number').forEach(el => {
        const n = parseInt(el.dataset.trevo);
        el.className = selectedTrevos.has(n) ? 'trevo-number selected' : 'trevo-number';
    });

    updateSelectedCount();
}

function updateSelectedCount() {
    document.getElementById('selectedCount').textContent = selectedNumbers.size;
    document.getElementById('selectedTrevoCount').textContent = selectedTrevos.size;

    const btn = document.getElementById('btnConferir');
    btn.disabled = (selectedNumbers.size !== REQUIRED_NUMS || selectedTrevos.size !== REQUIRED_TREVOS);
}

/**
 * Limpa toda a seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    selectedTrevos.clear();
    updateUI();
    document.getElementById('resultsSection').style.display = 'none';
    currentResults = null;
}

/**
 * Verifica o status da API
 */
async function checkApiStatus() {
    try {
        const response = await fetch(apiUrl('/api/status'));
        const data = await response.json();
        if (data.status === 'online') {
            document.getElementById('statusText').textContent = 'Online';
        }
    } catch (error) {
        document.getElementById('statusText').textContent = 'Erro de conexão';
        document.querySelector('.status-badge').style.background = '#f8d7da';
        document.querySelector('.status-badge').style.color = '#721c24';
    }
}

/**
 * Envia a aposta para conferir
 */
async function conferirAposta() {
    if (selectedNumbers.size !== REQUIRED_NUMS || selectedTrevos.size !== REQUIRED_TREVOS) {
        alert(`Selecione exatamente ${REQUIRED_NUMS} números e ${REQUIRED_TREVOS} trevos.`);
        return;
    }

    showLoading(true);
    try {
        const response = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: Array.from(selectedNumbers),
                trevos: Array.from(selectedTrevos)
            })
        });

        const data = await response.json();
        if (response.ok) {
            currentResults = data;
            displayResults(data);
            var distMM = data.estatisticas.distribuicao_acertos || {};
            if (!data.eliteSaved) {
                data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                    return handleAutoSave(data);
                }, (distMM["6+1"] || 0) > 0 || (distMM["6+2"] || 0) > 0);
            }
            if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro || 'Erro ao processar');
        }
    } catch (error) {
        console.error('Erro na conferência:', error);
        alert('Erro ao conectar com o servidor.');
    } finally {
        showLoading(false);
    }
}

/**
 * Exibe os resultados na tela
 */
function displayResults(data) {
    const stats = data && data.estatisticas;
    if (!stats) return;
    const prizes = data.premiacoes;

    // Atualizar cards de estatísticas
    document.getElementById('totalSorteios').textContent = stats.total_sorteios.toLocaleString('pt-BR');
    document.getElementById('totalPremiacoes').textContent = stats.total_premiacoes.toLocaleString('pt-BR');
    document.getElementById('totalGanho').textContent = formatCurrency(stats.total_ganho);
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    // Atualizar distribuição de acertos
    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Atualizar análise de frequência
    const intervals = stats.intervalos;
    document.getElementById('minInterval').textContent = intervals.minimo || 0;
    document.getElementById('avgInterval').textContent = Math.floor(intervals.media || 0);
    document.getElementById('maxInterval').textContent = intervals.maximo || 0;

    // Renderizar Top 3
    const topList = document.getElementById('topIntervalsList');
    topList.innerHTML = '';
    if (intervals.top_3) {
        intervals.top_3.forEach((item, index) => {
            const medal = index === 0 ? '🥇' : index === 1 ? '🥈' : '🥉';
            topList.innerHTML += `
                <div class="top-item" style="display: flex; justify-content: space-between; padding: 8px; background: white; border-radius: 4px; margin-bottom: 5px; border: 1px solid #eee;">
                    <span>${medal} ${item.intervalo} concursos</span>
                    <span style="font-weight: 700; color: var(--primary);">${item.vezes} vezes</span>
                </div>
            `;
        });
    }

    if (intervals.alvo) {
        document.getElementById('targetContest').textContent = intervals.alvo.proximo;
        const statusEl = document.getElementById('targetStatus');
        if (intervals.alvo.em_atraso) {
            statusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (Já se passaram ${intervals.alvo.gap_atual} sorteios).`;
        } else {
            statusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${intervals.alvo.restantes}</strong> concursos para o alvo ideal.`;
        }
    }

    // Renderizar tabela de premiações com filtros atuais
    const selectedFaixas = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => cb.value);
    displayPrizesTable(prizes, selectedFaixas);

    // Mostrar seção de resultados
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll para resultados
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
}

/**
 * Exibe a distribuição de acertos
 */
function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const faixas = ["2+1", "2+2", "3+1", "3+2", "4+1", "4+2", "5+1", "5+2", "6+1", "6+2"];
    const values = faixas.map(f => distribution[f] || 0);
    const maxValue = Math.max(...values, 1);

    faixas.forEach(f => {
        const val = distribution[f] || 0;
        const percentage = (val / maxValue) * 100;
        const barHtml = `
            <div class="dist-bar">
                <div class="dist-bar-value">${val}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${percentage}%"></div>
                </div>
                <div class="dist-bar-label">${f}</div>
            </div>
        `;
        container.innerHTML += barHtml;
    });
}

/**
 * Exibe a tabela de premiações
 */
function displayPrizesTable(prizes, selectedFaixas = ["2+1", "2+2", "3+1", "3+2", "4+1", "4+2", "5+1", "5+2", "6+1", "6+2"]) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const eliteFaixas = ["4+2", "5+1", "5+2", "6+1", "6+2"];
    const filteredPrizes = prizes.filter(p => {
        if (selectedFaixas.includes(p.faixa)) return true;
        if (selectedFaixas.includes("Elite") && eliteFaixas.includes(p.faixa)) return true;
        return false;
    });

    if (filteredPrizes.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 40px;">Nenhuma premiação encontrada para os filtros selecionados.</td></tr>';
        return;
    }

    filteredPrizes.forEach(p => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${p.concurso}</strong></td>
            <td style="font-size: 0.8rem">${formatDate(p.data)}</td>
            <td>
                <div class="draw-numbers">
                    ${p.dezenas_sorteadas.map(n => `<span class="ball ${selectedNumbers.has(n) ? 'hit' : ''}">${n.toString().padStart(2, '0')}</span>`).join('')}
                </div>
            </td>
            <td>
                <div class="draw-numbers">
                    ${p.trevos_sorteados.map(t => `<span class="trevo-badge ${selectedTrevos.has(t) ? 'hit' : ''}">${t}</span>`).join('')}
                </div>
            </td>
            <td><strong>${p.faixa}</strong></td>
            <td style="color:var(--success); font-weight:700">${formatCurrency(p.premio)}</td>
        `;
        tbody.appendChild(row);
    });
}

/**
 * Salva automaticamente apostas de elite
 */
async function handleAutoSave(data) {
    const dist = data.estatisticas.distribuicao_acertos || {};
    const c1 = dist["6+1"] || 0;
    const c2 = dist["6+2"] || 0;
    if (!(c1 > 0 || c2 > 0)) return false;
    try {
        const response = await fetch(apiUrl('/api/salvar_elite'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: Array.from(selectedNumbers),
                trevos: Array.from(selectedTrevos),
                acertos_6mais1: c1,
                acertos_6mais2: c2,
                total_ganho: data.estatisticas.total_ganho
            })
        });
        const resData = await response.json();
        if (resData.status === 'sucesso' || resData.status === 'existente') {
            if (resData.status === 'sucesso' && !document.body.classList.contains('auto-playing')) {
                showToast('🚀 Jogo de Elite salvo com sucesso!', 'success');
                loadEliteHistory();
            }
            return true;
        }
    } catch (e) {
        console.error('Erro ao salvar elite:', e);
    }
    return false;
}

/**
 * Carrega o histórico de elite
 */
async function loadEliteHistory() {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        const response = await fetch(apiUrl('/api/historico_elite'));
        const history = await response.json();
        cachedEliteHistory = history;

        if (history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">Aguardando novos registros elite...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        history.forEach(item => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <div class="elite-num-box">
                        ${item.numeros.map(n => `<span class="elite-num">${n.toString().padStart(2, '0')}</span>`).join('')}
                    </div>
                </td>
                <td>
                    <div class="draw-numbers">
                        ${item.trevos.map(t => `<span class="trevo-badge">${t}</span>`).join('')}
                    </div>
                </td>
                <td><strong>${item.hits_label}</strong></td>
                <td style="color:var(--success); font-weight:700">${formatCurrency(item.total_ganho)}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='useElite(${JSON.stringify(item.numeros)}, ${JSON.stringify(item.trevos)})'>
                        Usar Jogo
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) {
        console.error('Erro ao carregar elite:', e);
    }
}

function useElite(nums, trevos) {
    selectedNumbers = new Set(nums);
    selectedTrevos = new Set(trevos);
    updateUI();
    showToast('Aposta elite carregada!', 'info');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Auxiliares
 */
function formatCurrency(v) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v); }
function formatDate(d) { return new Date(d).toLocaleDateString('pt-BR'); }
function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}
function toggleTable() {
    const wrapper = document.getElementById('tableWrapper');
    const btn = document.getElementById('toggleTableBtn');
    const isHidden = wrapper.style.display === 'none';
    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
    btn.querySelector('.icon').textContent = isHidden ? '👁️' : '🙈';
}

/**
 * Aplica o filtro de faixas na tabela de premiações
 */
function applyPrizesFilter() {
    if (!currentResults || !currentResults.premiacoes) return;

    const checkboxes = document.querySelectorAll('.filter-checkboxes input:checked');
    const selectedFaixas = Array.from(checkboxes).map(cb => cb.value);

    displayPrizesTable(currentResults.premiacoes, selectedFaixas);

    // Se a tabela estiver oculta, mostrar automaticamente ao filtrar
    const wrapper = document.getElementById('tableWrapper');
    if (wrapper.style.display === 'none') {
        toggleTable();
    }
}

function exportElite(format) {
    window.location.href = apiUrl(`/api/elite/exportar?formato=${format}`);
    showToast('Exportando dados...', 'info');
}

function showToast(message) {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = 'toast show';
    setTimeout(() => { toast.className = 'toast'; }, 3000);
}

// Tornar globais para o HTML
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.toggleTable = toggleTable;
window.exportElite = exportElite;
window.useElite = useElite;
window.applyPrizesFilter = applyPrizesFilter;
const PLAY_TARGET = REQUIRED_NUMS;
window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 6,
    signalHits: ["6+1", "6+2"],
    jackpotOdds: 238360500,
    getSelected: function () { return selectedNumbers; },
    target: function () { return PLAY_TARGET; },
    refresh: function () { updateUI(); },
    afterFill: function () {
        selectedTrevos.clear();
        var pool = [1, 2, 3, 4, 5, 6];
        for (var i = 0; i < REQUIRED_TREVOS; i++) {
            var idx = Math.floor(Math.random() * pool.length);
            selectedTrevos.add(pool.splice(idx, 1)[0]);
        }
        updateUI();
    },
    conferir: function () { return conferirAposta(); },
    getMonth: function () {
        return Array.from(selectedTrevos).map(Number).sort(function (a, b) { return a - b; })
            .map(function (n) { return String(n).padStart(2, "0"); }).join(" ");
    },
    comboKey: function () {
        var nums = Array.from(selectedNumbers).map(Number).sort(function (a, b) { return a - b; });
        var trevos = Array.from(selectedTrevos).map(Number).sort(function (a, b) { return a - b; })
            .map(function (n) { return String(n).padStart(2, "0"); }).join(" ");
        return nums.join("-") + "|" + trevos;
    }
};
window.LotoCheckElite = {
    getHistory: function () { return cachedEliteHistory || []; },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || 0) || 0; }
};
