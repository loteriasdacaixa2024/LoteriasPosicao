const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck Dupla Sena - Aplicação de Conferência de Apostas
 * JavaScript Principal - Blueprint: Lotofácil Visual Standard
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 50;
const MIN_REQUIRED = 6;
const MAX_REQUIRED = 15;

// Aposta padrão inicial
let selectedNumbers = new Set([1, 6, 24, 26, 28, 50]);

// Estado da aplicação
let currentResults = null;
let currentDraw = 1;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeWheelGrid();
    setInitialState();
    checkApiStatus();
    loadEliteHistory();
    // NÃO auto-conferir conforme última instrução do usuário
});

/**
 * Inicializa a grade de números do volante
 */
function initializeWheelGrid() {
    const grid = document.getElementById('wheelGrid');
    grid.innerHTML = '';

    for (let i = MIN_NUM; i <= MAX_NUM; i++) {
        const numElement = document.createElement('div');
        numElement.className = 'wheel-number';
        numElement.textContent = i.toString().padStart(2, '0');
        numElement.dataset.number = i;

        numElement.addEventListener('click', () => toggleNumber(i));
        grid.appendChild(numElement);
    }
}

/**
 * Define o estado inicial (números pré-selecionados)
 */
function setInitialState() {
    selectedNumbers.forEach(n => {
        const el = document.querySelector(`.wheel-number[data-number="${n}"]`);
        if (el) el.classList.add('selected');
    });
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
    } else if (selectedNumbers.size < MAX_REQUIRED) {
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

/**
 * Atualiza o contador de selecionados
 */
function updateSelectedCount() {
    document.getElementById('selectedCount').textContent = selectedNumbers.size;
    const btn1 = document.getElementById('btnConferir1');
    const btn2 = document.getElementById('btnConferir2');
    const isValid = (selectedNumbers.size >= MIN_REQUIRED && selectedNumbers.size <= MAX_REQUIRED);
    btn1.disabled = !isValid;
    btn2.disabled = !isValid;
}

/**
 * Limpa a seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    document.querySelectorAll('.wheel-number').forEach(el => el.classList.remove('selected'));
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
            document.getElementById('statusText').textContent = 'Online - Dupla Sena Premium';
        }
    } catch (error) {
        document.getElementById('statusText').textContent = 'Servidor Offline';
        document.querySelector('.status-badge').style.background = '#f8d7da';
        document.querySelector('.status-badge').style.color = '#721c24';
    }
}

/**
 * Envia a aposta para conferir
 */
async function conferirAposta(sorteio) {
    if (selectedNumbers.size < MIN_REQUIRED) {
        alert(`Selecione pelo menos ${MIN_REQUIRED} números.`);
        return;
    }

    currentDraw = sorteio;
    showLoading(true);

    try {
        const response = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: Array.from(selectedNumbers),
                sorteio: sorteio
            })
        });

        const data = await response.json();
        if (response.ok) {
            currentResults = data;
            displayResults(data);
            var distDS = data.estatisticas.distribuicao || {};
            data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                return handleAutoSave(data, sorteio);
            }, (distDS["5"] > 0 || distDS["6"] > 0));
            if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro || 'Erro ao conferir');
        }
    } catch (error) {
        console.error('Erro na conferência:', error);
        alert('Erro de conexão com o servidor.');
    } finally {
        showLoading(false);
    }
}

/**
 * Exibe os resultados
 */
function displayResults(data) {
    const stats = data && data.estatisticas;
    if (!stats) return;
    const prizes = data.premiacoes;

    // Título dinâmico
    document.getElementById('resultsTitle').textContent = `Resultados da Conferência - ${currentDraw}º Sorteio`;

    // Cards
    document.getElementById('totalSorteios').textContent = stats.total_sorteios.toLocaleString('pt-BR');
    document.getElementById('totalPremiacoes').textContent = stats.total_premiacoes.toLocaleString('pt-BR');
    document.getElementById('totalGanho').textContent = formatCurrency(stats.total_ganho);
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    // Distribuição
    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Frequência
    const intervals = stats.intervalos;
    document.getElementById('minInterval').textContent = intervals.min || 0;
    document.getElementById('avgInterval').textContent = intervals.media || 0;
    document.getElementById('maxInterval').textContent = intervals.max || 0;

    if (intervals.proximo) {
        document.getElementById('targetContest').textContent = intervals.proximo;
        const statusEl = document.getElementById('targetStatus');
        if (intervals.atraso > intervals.media) {
            statusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (${intervals.atraso} conc. sem acerto).`;
        } else {
            const faltam = Math.max(0, intervals.media - intervals.atraso);
            statusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${faltam}</strong> concursos para o próximo acerto ideal.`;
        }
    }

    // Renderizar Top 3
    if (intervals.top_3) {
        const topList = document.getElementById('topIntervalsList');
        topList.innerHTML = '';
        intervals.top_3.forEach((item, index) => {
            const medal = index === 0 ? '🥇' : index === 1 ? '🥈' : '🥉';
            topList.innerHTML += `
                <div class="top-item">
                    <span class="medal">${medal}</span>
                    <span class="top-label">Intervalo de ${item.intervalo} concursos</span>
                    <span class="top-value">${item.vezes} vezes</span>
                </div>
            `;
        });
    }

    // Tabela de Premiações
    const selectedHits = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => parseInt(cb.value));
    displayPrizesTable(prizes, selectedHits);

    // Mostrar seção
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
}

function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const faixas = ["3", "4", "5", "6"];
    const values = faixas.map(f => distribution[f] || 0);
    const maxValue = Math.max(...values, 1);

    faixas.forEach(f => {
        const val = distribution[f] || distribution[Number(f)] || 0;
        const pct = (val / maxValue) * 100;
        container.innerHTML += `
            <div class="dist-bar">
                <div class="dist-bar-value">${val}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${pct}%"></div>
                </div>
                <div class="dist-bar-label">${f}</div>
            </div>
        `;
    });
}

function displayPrizesTable(prizes, selectedHits) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const filtered = prizes.filter(p => selectedHits.includes(p.hits));

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; padding: 40px;">Nenhuma premiação encontrada para os filtros aplicados.</td></tr>';
        return;
    }

    filtered.forEach(p => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${p.concurso}</strong></td>
            <td style="font-size: 0.8rem">${p.data}</td>
            <td>
                <div class="draw-numbers">
                    ${p.dezenas.map(n => `<span class="ball ${selectedNumbers.has(n) ? 'hit' : ''}">${n.toString().padStart(2, '0')}</span>`).join('')}
                </div>
            </td>
            <td><strong>${p.hits} acertos</strong></td>
            <td style="color:var(--success); font-weight:700">${formatCurrency(p.premio)}</td>
        `;
        tbody.appendChild(row);
    });
}

/**
 * Salva automaticamente no histórico se for Elite (5 ou 6 acertos)
 */
async function handleAutoSave(data, sorteio) {
    const dist = data.estatisticas.distribuicao || {};
    const acertos5 = dist["5"] || dist[5] || 0;
    const acertos6 = dist["6"] || dist[6] || 0;
    const isElite = acertos5 > 0 || acertos6 > 0;

    if (isElite) {
        const body = {
            numeros: Array.from(selectedNumbers),
            sorteio: sorteio,
            acertos_5: acertos5,
            acertos_6: acertos6,
            total: data.estatisticas.total_ganho
        };

        try {
            // Verificar duplicata primeiro (opcional, mas bom)
            const resp = await fetch(apiUrl('/api/elite/salvar'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            });
            if (resp.ok) {
                if (!document.body.classList.contains('auto-playing')) {
                    showToast('🚀 Jogo de Elite salvo!', 'success');
                    loadEliteHistory();
                }
                return true;
            }
        } catch (e) { console.error(e); }
    }
    return false;
}

/**
 * Carrega histórico de elite
 */
async function loadEliteHistory() {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        const response = await fetch(apiUrl('/api/elite/historico'));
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
                    <div class="draw-numbers">
                        ${(Array.isArray(item.numeros) ? item.numeros : String(item.numeros || "").split(",")).map(n => `<span class="ball" style="width:22px; height:22px; font-size:0.7rem">${String(n).padStart(2, '0')}</span>`).join('')}
                    </div>
                </td>
                <td class="text-center">${item.hits_s1 || ("5: " + (item.acertos_5_s1 || 0) + " · 6: " + (item.acertos_6_s1 || 0))}</td>
                <td class="text-center">${item.hits_s2 || ("5: " + (item.acertos_5_s2 || 0) + " · 6: " + (item.acertos_6_s2 || 0))}</td>
                <td style="color:var(--success); font-weight:700">${formatCurrency(item.total_ganho)}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='useElite(${JSON.stringify(Array.isArray(item.numeros) ? item.numeros.join(",") : item.numeros)})'>
                        Usar
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) { console.error(e); }
}

function useElite(numsStr) {
    const nums = numsStr.split(',').map(Number);
    selectedNumbers = new Set(nums);
    document.querySelectorAll('.wheel-number').forEach(el => {
        el.classList.toggle('selected', selectedNumbers.has(parseInt(el.dataset.number)));
    });
    updateSelectedCount();
    showToast('Aposta elite carregada!', 'info');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Auxiliares
 */
function formatCurrency(v) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v); }
function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}

function toggleTable() {
    const wrapper = document.getElementById('tableWrapper');
    const btn = document.getElementById('toggleTableBtn');
    const isHidden = (wrapper.style.display === 'none');
    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
    btn.querySelector('.icon').textContent = isHidden ? '👁️' : '🙈';
}

function applyPrizesFilter() {
    if (!currentResults) return;
    const selectedHits = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => parseInt(cb.value));
    displayPrizesTable(currentResults.premiacoes, selectedHits);
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;
    setTimeout(() => { toast.className = 'toast'; }, 3000);
}

// Global scope for HTML onclicks
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.toggleTable = toggleTable;
window.applyPrizesFilter = applyPrizesFilter;
window.useElite = useElite;
const PLAY_TARGET = MIN_REQUIRED;
window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 6,
    signalHits: [5, 6],
    jackpotOdds: 15890700,
    getSelected: function () { return selectedNumbers; },
    target: function () { return PLAY_TARGET; },
    refresh: function () {
        document.querySelectorAll('.wheel-number').forEach(function (el) {
            var num = parseInt(el.dataset.number, 10);
            el.classList.toggle('selected', selectedNumbers.has(num));
        });
        updateSelectedCount();
    },
    conferir: function () { return conferirAposta(currentDraw || 1); },
    getMonth: function () { return currentDraw === 2 ? "2º" : "1º"; },
    comboKey: function () {
        var nums = Array.from(selectedNumbers).map(Number).sort(function (a, b) { return a - b; });
        return nums.join("-") + "|" + (currentDraw === 2 ? "2º" : "1º");
    }
};
window.LotoCheckElite = {
    getHistory: function () {
        var out = [];
        (cachedEliteHistory || []).forEach(function (item) {
            var nums = item.numeros;
            if ((item.acertos_5_s1 || 0) || (item.acertos_6_s1 || 0)) {
                out.push({
                    numeros: nums,
                    mes: "1º",
                    acertos_5: item.acertos_5_s1,
                    acertos_6: item.acertos_6_s1,
                    total_ganho: item.total_ganho
                });
            }
            if ((item.acertos_5_s2 || 0) || (item.acertos_6_s2 || 0)) {
                out.push({
                    numeros: nums,
                    mes: "2º",
                    acertos_5: item.acertos_5_s2,
                    acertos_6: item.acertos_6_s2,
                    total_ganho: item.total_ganho
                });
            }
        });
        return out;
    },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || item.total || 0) || 0; }
};
