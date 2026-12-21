const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck Mega-Sena - Aplicação de Conferência de Apostas
 * JavaScript Principal
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 60;
const REQUIRED_NUMBERS = 6;

// Aposta padrão do usuário
let selectedNumbers = new Set([1, 6, 24, 27, 28, 57]);

// Estado da aplicação
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeWheelGrid();
    updateSelectedCount();
    checkApiStatus();
    loadEliteHistory();
});

/**
 * Inicializa a grade do volante (Mega-Sena: 1-60)
 */
function initializeWheelGrid() {
    const grid = document.getElementById('wheelGrid');
    grid.innerHTML = '';

    for (let i = MIN_NUM; i <= MAX_NUM; i++) {
        const numElement = document.createElement('div');
        numElement.className = 'wheel-number';
        numElement.textContent = i.toString().padStart(2, '0');
        numElement.dataset.number = i;

        if (selectedNumbers.has(i)) {
            numElement.classList.add('selected');
        }

        numElement.addEventListener('click', () => toggleNumber(i));
        grid.appendChild(numElement);
    }
}

/**
 * Alterna a seleção de um número
 */
function toggleNumber(number) {
    const element = document.querySelector(`.wheel-number[data-number="${number}"]`);

    if (selectedNumbers.has(number)) {
        selectedNumbers.delete(number);
        if (element) element.classList.remove('selected');
    } else {
        if (selectedNumbers.size < REQUIRED_NUMBERS) {
            selectedNumbers.add(number);
            if (element) element.classList.add('selected');
        } else {
            element.classList.add('limit-shake');
            setTimeout(() => element.classList.remove('limit-shake'), 400);
            return;
        }
    }

    updateSelectedCount();
}

/**
 * Atualiza o contador de números selecionados
 */
function updateSelectedCount() {
    document.getElementById('selectedCount').textContent = selectedNumbers.size;
}

/**
 * Limpa toda a seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    document.querySelectorAll('.wheel-number').forEach(el => {
        el.classList.remove('selected');
    });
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
            document.getElementById('statusText').textContent = `Online - ${data.megasena.numeros_apostar} números por aposta`;
        }
    } catch (error) {
        document.getElementById('statusText').textContent = 'Erro de conexão';
    }
}

/**
 * Envia a aposta para conferir
 */
async function conferirAposta() {
    if (selectedNumbers.size !== REQUIRED_NUMBERS) {
        alert(`Por favor, selecione exatamente ${REQUIRED_NUMBERS} números.`);
        return;
    }

    showLoading(true);

    try {
        const response = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                numeros: Array.from(selectedNumbers)
            })
        });

        const data = await response.json();

        if (response.ok) {
            currentResults = data;
            displayResults(data);

            const hits5 = data.estatisticas.distribuicao_acertos[5] || 0;
            const hits6 = data.estatisticas.distribuicao_acertos[6] || 0;

            if ((hits5 > 0 || hits6 > 0) && !data.eliteSaved) {
                data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                    return salvarApostaVencedora(Array.from(selectedNumbers), data.estatisticas);
                }, true);
            }
            if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro || 'Erro ao processar solicitação');
        }
    } catch (error) {
        alert('Erro ao processar resultados: ' + error.message);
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

    document.getElementById('totalSorteios').textContent = stats.total_sorteios.toLocaleString('pt-BR');
    document.getElementById('totalPremiacoes').textContent = stats.total_premiacoes.toLocaleString('pt-BR');
    document.getElementById('totalGanho').textContent = formatCurrency(stats.total_ganho);
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;
    displayFrequency(stats);

    const selectedHits = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => parseInt(cb.value));
    displayPrizesTable(prizes, selectedHits);

    document.getElementById('resultsSection').style.display = 'block';
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
}

/**
 * Exibe a distribuição de acertos (Mega: 2-6)
 */
function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const maxValue = Math.max(...Object.values(distribution), 1);

    for (let hits = 2; hits <= 6; hits++) {
        const value = distribution[hits] || 0;
        const percentage = (value / maxValue) * 100;

        const barHtml = `
            <div class="dist-bar">
                <div class="dist-bar-value">${value}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${percentage}%"></div>
                </div>
                <div class="dist-bar-label">${hits} Pontos</div>
            </div>
        `;
        container.innerHTML += barHtml;
    }
}

/**
 * Exibe a frequência de premiações
 */
function displayFrequency(stats) {
    const intervals = stats.intervalos;

    document.getElementById('minInterval').textContent = intervals.minimo;
    document.getElementById('avgInterval').textContent = intervals.media;
    document.getElementById('maxInterval').textContent = intervals.maximo;

    const topList = document.getElementById('topIntervalsList');
    topList.innerHTML = '';

    if (intervals.top_3) {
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

    if (stats.alvo) {
        document.getElementById('targetContest').textContent = stats.alvo.proximo || '---';
        const targetStatusEl = document.getElementById('targetStatus');
        if (stats.alvo.em_atraso) {
            targetStatusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (${stats.alvo.gap_atual} conc. sem prêmio)`;
        } else {
            targetStatusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${stats.alvo.restantes}</strong> concursos para o próximo prêmio estimado.`;
        }
    }

    const tbody = document.getElementById('recurrenceTableBody');
    tbody.innerHTML = '';

    if (!intervals.recorrencia) return;

    const sortedRecurrence = Object.entries(intervals.recorrencia).slice(0, 15);
    const totalIntervals = Object.values(intervals.recorrencia).reduce((a, b) => a + b, 0);

    sortedRecurrence.forEach(([gap, count]) => {
        const percentage = ((count / totalIntervals) * 100).toFixed(1);
        tbody.innerHTML += `
            <tr>
                <td><strong>${gap} Concurso(s)</strong></td>
                <td>
                    <div class="freq-progress-wrapper">
                        <span class="freq-pct">${percentage}%</span>
                        <div class="freq-progress-track"><div class="freq-progress-bar" style="width: ${percentage}%"></div></div>
                    </div>
                </td>
                <td style="text-align: center;">${count}</td>
            </tr>
        `;
    });
}

/**
 * Exibe a tabela de premiações
 */
function displayPrizesTable(prizes, selectedHits) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const filteredPrizes = prizes.filter(p => selectedHits.includes(p.acertos));

    if (filteredPrizes.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align: center; padding: 40px;">Nenhuma premiação encontrada.</td></tr>';
        return;
    }

    filteredPrizes.forEach(prize => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${prize.concurso}</strong></td>
            <td class="text-center"><span class="interval-badge">${prize.distancia > 0 ? prize.distancia : '-'}</span></td>
            <td>${formatDate(prize.data)}</td>
            <td>
                <div class="draw-numbers-text">
                    ${prize.dezenas_sorteadas.map(n => {
            const isHit = selectedNumbers.has(n);
            return `<span class="${isHit ? 'hit-text' : ''}">${n.toString().padStart(2, '0')}</span>`;
        }).join(' ')}
                </div>
            </td>
            <td class="acertos">${prize.acertos}</td>
            <td class="faixa-${prize.acertos}">${prize.faixa}</td>
            <td class="premio">${formatCurrency(prize.premio)}</td>
        `;
        tbody.appendChild(row);
    });
}

/**
 * Helpers
 */
function formatDate(dateString) { return new Date(dateString).toLocaleDateString('pt-BR'); }
function formatCurrency(v) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v); }
function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}

function togglePrizesTable() {
    const wrapper = document.getElementById('prizesTableWrapper');
    wrapper.style.display = wrapper.style.display === 'none' ? 'block' : 'none';
}

function applyPrizesFilter() {
    if (!currentResults) return;
    const checkboxes = document.querySelectorAll('.filter-checkboxes input:checked');
    const selectedHits = Array.from(checkboxes).map(cb => parseInt(cb.value));
    displayPrizesTable(currentResults.premiacoes, selectedHits);
}

/**
 * SALVAR ELITE
 */
async function salvarApostaVencedora(numeros, stats) {
    try {
        const response = await fetch(apiUrl('/api/salvar_vencedora'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: numeros,
                acertos_5: stats.distribuicao_acertos[5] || 0,
                acertos_6: stats.distribuicao_acertos[6] || 0,
                total_ganho: stats.total_ganho
            })
        });
        const data = await response.json();
        if (data.status === 'sucesso' || data.status === 'existente') {
            if (data.status === 'sucesso' && !document.body.classList.contains('auto-playing')) {
                showToast(`🚀 ${data.msg}`, 'success');
                loadEliteHistory();
            }
            return true;
        }
        return false;
    } catch (error) {
        console.error('Erro ao salvar elite:', error);
        return false;
    }
}

async function loadEliteHistory(filteredData = null) {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        let history;
        if (filteredData) {
            history = filteredData;
        } else {
            const response = await fetch(apiUrl('/api/historico_vencedoras'));
            history = await response.json();
            cachedEliteHistory = history;
        }

        if (history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Vazio...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        history.forEach(item => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td><div class="elite-numbers-wrap">${item.numeros.map(n => `<span class="elite-number">${n.toString().padStart(2, '0')}</span>`).join('')}</div></td>
                <td class="text-center"><strong>${item.acertos_5}</strong></td>
                <td class="text-center"><strong>${item.acertos_6}</strong></td>
                <td class="text-success"><strong>${formatCurrency(item.total_ganho)}</strong></td>
                <td class="text-muted" style="font-size: 0.8rem">${new Date(item.data).toLocaleString('pt-BR')}</td>
                <td><button class="btn btn-secondary btn-sm" onclick='selectBetFromElite(${JSON.stringify(item.numeros)})'>Usar</button></td>
            `;
            tbody.appendChild(row);
        });
    } catch (error) { }
}

function selectBetFromElite(numbers) {
    selectedNumbers = new Set(numbers);
    initializeWheelGrid();
    updateSelectedCount();
    showToast('Aposta carregada!', 'info');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

function showToast(msg, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = msg;
    toast.className = `toast show ${type}`;
    setTimeout(() => toast.className = 'toast', 4000);
}

function exportElite(format) {
    const checkboxes = document.querySelectorAll('.elite-filters input:checked');
    const selectedHits = Array.from(checkboxes).map(cb => cb.value);
    const minHits = selectedHits.includes('6') && !selectedHits.includes('5') ? '6' : '5';
    window.location.href = apiUrl(`/api/vencedoras/exportar?formato=${format}&min_acertos=${minHits}`);
}

function applyEliteFilter() {
    if (!cachedEliteHistory) return;
    const checkboxes = document.querySelectorAll('.elite-filters input:checked');
    const selectedValues = Array.from(checkboxes).map(cb => parseInt(cb.value));
    const filtered = cachedEliteHistory.filter(item => {
        const has5 = item.acertos_5 > 0;
        const has6 = item.acertos_6 > 0;
        if (selectedValues.includes(5) && selectedValues.includes(6)) return has5 || has6;
        if (selectedValues.includes(5)) return has5 && !has6;
        if (selectedValues.includes(6)) return has6;
        return false;
    });
    loadEliteHistory(filtered);
}

// Globals
window.togglePrizesTable = togglePrizesTable;
window.applyPrizesFilter = applyPrizesFilter;
window.applyEliteFilter = applyEliteFilter;
window.exportElite = exportElite;
window.selectBetFromElite = selectBetFromElite;
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
const PLAY_TARGET = REQUIRED_NUMBERS;

window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 6,
    signalHits: [5, 6],
    jackpotOdds: 50063860,
    getSelected: function () { return selectedNumbers; },
    target: function () { return PLAY_TARGET; },
    refresh: function () {
        document.querySelectorAll('.wheel-number').forEach(function (el) {
            var num = parseInt(el.dataset.number, 10);
            el.classList.toggle('selected', selectedNumbers.has(num));
        });
        updateSelectedCount();
    },
    conferir: function () { return conferirAposta(); }
};
window.LotoCheckElite = {
    getHistory: function () { return cachedEliteHistory || []; },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || 0) || 0; }
};
