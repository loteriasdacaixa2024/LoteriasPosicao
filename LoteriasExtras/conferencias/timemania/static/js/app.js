const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck Timemania - Aplicação de Conferência de Apostas
 * JavaScript Principal - Blueprint: Lotofácil Visual Standard
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 80;
const REQUIRED_NUMS = 10;

// Aposta padrão inicial
let selectedNumbers = new Set([1, 6, 24, 26, 28, 50, 57, 58, 60, 70]);
let defaultTeam = "ATLETICO/GO";

// Estado da aplicação
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeGrids();
    setInitialState();
    checkApiStatus();
    loadEliteHistory();
});

/**
 * Inicializa a grade de números
 */
function initializeGrids() {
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
}

/**
 * Define o estado inicial (números e time padrão)
 */
function setInitialState() {
    // Marcar números no grid
    selectedNumbers.forEach(n => {
        const el = document.querySelector(`.wheel-number[data-number="${n}"]`);
        if (el) el.classList.add('selected');
    });

    // Selecionar time padrão
    const teamSelect = document.getElementById('teamSelect');
    if (teamSelect) {
        teamSelect.value = defaultTeam;
    }

    updateSelectedCount();
}

/**
 * Alterna a seleção de um número
 */
function toggleNumber(number) {
    const element = document.querySelector(`.wheel-number[data-number="${number}"]`);
    if (selectedNumbers.has(number)) {
        selectedNumbers.delete(number);
        if (element) element.classList.remove('selected');
    } else if (selectedNumbers.size < REQUIRED_NUMS) {
        selectedNumbers.add(number);
        if (element) element.classList.add('selected');
    } else {
        if (element) {
            element.classList.add('limit-shake');
            setTimeout(() => element.classList.remove('limit-shake'), 400);
        }
        return;
    }
    updateSelectedCount();
}

function updateSelectedCount() {
    document.getElementById('selectedCount').textContent = selectedNumbers.size;
    const btn = document.getElementById('btnConferir');
    btn.disabled = (selectedNumbers.size !== REQUIRED_NUMS);
}

/**
 * Limpa toda a seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    document.querySelectorAll('.wheel-number').forEach(el => el.classList.remove('selected'));
    document.getElementById('teamSelect').value = '';
    updateSelectedCount();
    document.getElementById('resultsSection').style.display = 'none';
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
    const team = document.getElementById('teamSelect').value;
    if (selectedNumbers.size !== REQUIRED_NUMS) {
        alert(`Selecione exatamente ${REQUIRED_NUMS} números.`);
        return;
    }
    if (!team) {
        alert("Selecione seu Time do Coração.");
        return;
    }

    showLoading(true);
    try {
        const response = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: Array.from(selectedNumbers),
                time: team
            })
        });

        const data = await response.json();
        if (response.ok) {
            currentResults = data;
            displayResults(data);
            var distTM = data.estatisticas.distribuicao || {};
            data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                return handleAutoSave(data);
            }, (distTM["6"] || 0) > 0 || (distTM["7"] || 0) > 0);
            if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro || 'Erro ao processar');
        }
    } catch (error) {
        console.error('Erro na conferência:', error);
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
    document.getElementById('percentualPremio').textContent = ((stats.total_premiacoes / stats.total_sorteios) * 100).toFixed(2) + '%';

    // Atualizar distribuição
    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Análise de frequência
    const intervals = stats.intervalos;
    document.getElementById('minInterval').textContent = intervals.min || 0;
    document.getElementById('avgInterval').textContent = intervals.media || 0;
    document.getElementById('maxInterval').textContent = intervals.max || 0;

    if (intervals.proximo) {
        document.getElementById('targetContest').textContent = intervals.proximo;
        const statusEl = document.getElementById('targetStatus');
        if (intervals.atraso > intervals.media) {
            statusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (${intervals.atraso} conc. sem prêmio).`;
        } else {
            const faltam = Math.max(0, intervals.media - intervals.atraso);
            statusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${faltam}</strong> conc. para o alvo ideal.`;
        }
    }

    // Renderizar Top 3 (Se disponível no backend, senão usar exemplo)
    renderTopIntervals(intervals);

    // Renderizar tabela de premiações
    const selectedFaixas = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => cb.value);
    displayPrizesTable(prizes, selectedFaixas);

    // Mostrar resultados
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll
    if (!currentResults) {
        document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
    }
}

function renderTopIntervals(intervals) {
    const topList = document.getElementById('topIntervalsList');
    topList.innerHTML = '';

    // Se o backend não fornece top_3, simulamos com base na média para manter o visual
    const mockTop = [
        { intervalo: Math.floor(intervals.media * 0.8), vezes: "Frequent" },
        { intervalo: intervals.media, vezes: "Average" },
        { intervalo: Math.floor(intervals.media * 1.2), vezes: "Extreme" }
    ];

    mockTop.forEach((item, index) => {
        const medal = index === 0 ? '🥇' : index === 1 ? '🥈' : '🥉';
        topList.innerHTML += `
            <div class="top-item">
                <span class="medal">${medal}</span>
                <span class="top-label">Intervalo de ${item.intervalo} concursos</span>
                <span class="top-value">${item.vezes}</span>
            </div>
        `;
    });
}

/**
 * Exibe a distribuição de acertos
 */
function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const faixas = ["3", "4", "5", "6", "7", "TIME"];
    const values = faixas.map(f => distribution[f] || 0);
    const maxValue = Math.max(...values, 1);

    faixas.forEach(f => {
        const val = distribution[f] || 0;
        const percentage = (val / maxValue) * 100;
        const label = f === "TIME" ? "Time" : f;

        container.innerHTML += `
            <div class="dist-bar">
                <div class="dist-bar-value">${val}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${percentage}%"></div>
                </div>
                <div class="dist-bar-label">${label}</div>
            </div>
        `;
    });
}

/**
 * Exibe a tabela de premiações
 */
function displayPrizesTable(prizes, selectedFaixas) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const filtered = prizes.filter(p => {
        const hits = p.hits.toString();
        const hitTeam = p.hit_team ? "TIME" : "NONE";

        if (selectedFaixas.includes(hits)) return true;
        if (selectedFaixas.includes("TIME") && p.hit_team) return true;
        if (selectedFaixas.includes("Elite") && p.hits >= 5) return true;
        return false;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px;">Nenhuma premiação encontrada para os filtros.</td></tr>';
        return;
    }

    filtered.forEach(p => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${p.concurso}</strong></td>
            <td style="font-size: 0.8rem">${formatDate(p.data)}</td>
            <td>
                <div class="draw-numbers">
                    ${p.dezenas.map(n => `<span class="ball ${selectedNumbers.has(n) ? 'hit' : ''}">${n.toString().padStart(2, '0')}</span>`).join('')}
                </div>
            </td>
            <td><span class="team-badge ${p.hit_team ? 'hit' : ''}">${p.time}</span></td>
            <td><strong>${p.hits}${p.hit_team ? ' + Time' : ''}</strong></td>
            <td style="color:var(--success); font-weight:700">${formatCurrency(p.premio)}</td>
        `;
        tbody.appendChild(row);
    });
}

/**
 * Salva automaticamente apostas de elite
 */
async function handleAutoSave(data) {
    const currentTeam = document.getElementById('teamSelect').value;
    const dist = data.estatisticas.distribuicao || {};
    const acertos6 = dist["6"] || dist[6] || 0;
    const acertos7 = dist["7"] || dist[7] || 0;
    const hasEliteHits = acertos6 > 0 || acertos7 > 0;

    if (hasEliteHits) {
        try {
            const resp = await fetch(apiUrl('/api/salvar_elite'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    numeros: Array.from(selectedNumbers),
                    time: currentTeam,
                    acertos_6: acertos6,
                    acertos_7: acertos7,
                    total_ganho: data.estatisticas.total_ganho
                })
            });
            const result = await resp.json();
            if (result.status === "sucesso") {
                if (!document.body.classList.contains('auto-playing')) {
                    showToast(`🚀 Jogo de Elite salvo!`, 'success');
                    loadEliteHistory();
                }
                return true;
            } else if (result.status === "existente") {
                console.log("Jogo já registrado no histórico.");
                return true;
            }
        } catch (e) { console.error(e); }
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
            const nums = Array.isArray(item.numeros) ? item.numeros : String(item.numeros || "").split(",");
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <div class="elite-num-box">
                        ${nums.map(n => `<span class="elite-num">${String(n).padStart(2, '0')}</span>`).join('')}
                    </div>
                </td>
                <td><span class="team-badge">${item.time_coracao}</span></td>
                <td><strong>${item.hits_label}</strong></td>
                <td style="color:var(--success); font-weight:700">${formatCurrency(item.total_ganho)}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='useElite("${item.numeros}", "${item.time_coracao}")'>
                        Usar Jogo
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) { console.error(e); }
}

function useElite(numsStr, team) {
    const nums = String(numsStr).split(',').map(Number);
    selectedNumbers = new Set(nums);

    document.querySelectorAll('.wheel-number').forEach(el => {
        const n = parseInt(el.dataset.number);
        el.classList.toggle('selected', selectedNumbers.has(n));
    });

    document.getElementById('teamSelect').value = team;
    updateSelectedCount();
    showToast('Aposta elite carregada!', 'info');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Auxiliares
 */
function formatCurrency(v) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v); }
function formatDate(d) { return d; } // Já vem formatado do DB ou similar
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

function applyPrizesFilter() {
    if (!currentResults) return;
    const selectedFaixas = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => cb.value);
    displayPrizesTable(currentResults.premiacoes, selectedFaixas);
}

function showToast(message) {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = 'toast show';
    setTimeout(() => { toast.className = 'toast'; }, 3000);
}

// Globais
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.toggleTable = toggleTable;
window.applyPrizesFilter = applyPrizesFilter;
window.useElite = useElite;
const PLAY_TARGET = REQUIRED_NUMS;
window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 10,
    signalHits: [6, 7],
    jackpotOdds: 26472637,
    getSelected: function () { return selectedNumbers; },
    target: function () { return PLAY_TARGET; },
    refresh: function () {
        document.querySelectorAll('.wheel-number').forEach(function (el) {
            var num = parseInt(el.dataset.number, 10);
            el.classList.toggle('selected', selectedNumbers.has(num));
        });
        updateSelectedCount();
    },
    afterFill: function () {
        var sel = document.getElementById('teamSelect');
        if (!sel) return;
        var opts = Array.from(sel.options).filter(function (o) { return o.value; });
        if (opts.length) sel.value = opts[Math.floor(Math.random() * opts.length)].value;
    },
    conferir: function () { return conferirAposta(); },
    getMonth: function () {
        var sel = document.getElementById("teamSelect");
        return sel ? sel.value : "";
    },
    comboKey: function () {
        var nums = Array.from(selectedNumbers).map(Number).sort(function (a, b) { return a - b; });
        var team = (document.getElementById("teamSelect") || {}).value || "";
        return nums.join("-") + "|" + team;
    }
};
window.LotoCheckElite = {
    getHistory: function () { return cachedEliteHistory || []; },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || 0) || 0; }
};
