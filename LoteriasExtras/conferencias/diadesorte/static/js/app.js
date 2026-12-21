const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck - Dia de Sorte (Espelhado da Lotofácil)
 * JavaScript Principal
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 31;
const MIN_SELECT = 7;
const MAX_SELECT = 15;

const MONTHS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];

// Estado da aplicação
let selectedNumbers = new Set();
let selectedMonth = "Janeiro";
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeWheelGrid();
    initializeMonthGrid();
    updateSelectedCount();
    checkApiStatus();
    loadEliteHistory();
});

/**
 * Inicializa a grade do volante (1-31)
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
 * Inicializa a grade de meses
 */
function initializeMonthGrid() {
    const grid = document.getElementById('monthGrid');
    if (!grid) return;
    grid.innerHTML = '';

    MONTHS.forEach(month => {
        const monthEl = document.createElement('div');
        monthEl.className = 'month-item';
        if (month === selectedMonth) monthEl.classList.add('selected');
        monthEl.textContent = month;
        monthEl.addEventListener('click', () => {
            selectedMonth = month;
            document.querySelectorAll('.month-item').forEach(el => el.classList.remove('selected'));
            monthEl.classList.add('selected');
        });
        grid.appendChild(monthEl);
    });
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
        if (selectedNumbers.size < MAX_SELECT) {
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
    const count = selectedNumbers.size;
    document.getElementById('selectedCount').textContent = count;
    
    // Habilitar botão se tiver entre 7 e 15 números
    const btn = document.getElementById('btnConferir');
    if (btn) btn.disabled = (count < MIN_SELECT);
}

/**
 * Limpa toda a seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    document.querySelectorAll('.wheel-number').forEach(el => {
        el.classList.remove('selected');
    });
    // Reset month to first one
    selectedMonth = "Janeiro";
    document.querySelectorAll('.month-item').forEach((el, idx) => {
        el.classList.toggle('selected', idx === 0);
    });
    
    updateSelectedCount();

    // Esconder resultados se estiverem visíveis
    const resSec = document.getElementById('resultsSection');
    if (resSec) resSec.style.display = 'none';
    
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Verifica o status da API
 */
async function checkApiStatus() {
    try {
        const response = await fetch(apiUrl('/api/status'));
        const data = await response.json();

        if (data.status === 'online') {
            document.getElementById('statusText').textContent = `Online - Dia de Sorte - Sincronizado até conc. ${data.ultimo_concurso}`;
        }
    } catch (error) {
        document.getElementById('statusText').textContent = 'Erro de conexão';
        const badge = document.querySelector('.status-badge');
        if (badge) {
            badge.style.background = '#f8d7da';
            badge.style.color = '#721c24';
        }
    }
}

/**
 * Envia a aposta para conferir
 */
async function conferirAposta() {
    if (selectedNumbers.size < MIN_SELECT) {
        alert(`Por favor, selecione ao menos ${MIN_SELECT} números.`);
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
                numeros: Array.from(selectedNumbers),
                mes: selectedMonth
            })
        });

        const data = await response.json();

        if (response.ok) {
            currentResults = data;
            displayResults(data);

            const autoPlay = document.body.classList.contains('auto-playing');
            const dist = data.estatisticas.distribuicao_acertos || {};
            const isHit = (dist[6] || dist["6"] || 0) > 0 || (dist[7] || dist["7"] || 0) > 0;
            if (isHit && !data.eliteSaved) {
                if (window.LotoCheckToolbar && typeof window.LotoCheckToolbar.persistElite === "function") {
                    data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                        return salvarApostaVencedora(Array.from(selectedNumbers), data.estatisticas);
                    }, true);
                } else {
                    data.eliteSaved = await salvarApostaVencedora(Array.from(selectedNumbers), data.estatisticas) === true;
                }
            }
            if (data.eliteSaved && !autoPlay && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro || 'Erro ao processar solicitação');
        }
    } catch (error) {
        alert('Erro ao processar resultados: ' + error.message);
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

    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Atualizar cards de estatísticas
    document.getElementById('totalSorteios').textContent = stats.total_sorteios.toLocaleString('pt-BR');
    document.getElementById('totalPremiacoes').textContent = stats.total_premiacoes.toLocaleString('pt-BR');
    document.getElementById('totalGanho').textContent = formatCurrency(stats.total_ganho);
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    // Atualizar frequência de acertos (intervalos entre acertos)
    displayFrequency(stats);

    // Atualizar tabela de premiações com filtros ativos
    applyPrizesFilter();

    // Mostrar seção de resultados
    const resSec = document.getElementById('resultsSection');
    if (resSec) resSec.style.display = 'block';

    // Scroll para resultados
    window.scrollTo({ top: resSec.offsetTop - 20, behavior: 'smooth' });
}

/**
 * Exibe a distribuição de acertos (4, 5, 6, 7)
 */
function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const values = [
        distribution[4] || distribution["4"] || 0,
        distribution[5] || distribution["5"] || 0,
        distribution[6] || distribution["6"] || 0,
        distribution[7] || distribution["7"] || 0
    ];
    
    const maxValue = Math.max(...values, 1);

    [4, 5, 6, 7].forEach((hits, idx) => {
        const value = values[idx];
        const percentage = (value / maxValue) * 100;

        const barHtml = `
            <div class="dist-bar">
                <div class="dist-bar-value">${value}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${percentage}%"></div>
                </div>
                <div class="dist-bar-label">${hits} Pt</div>
            </div>
        `;
        container.innerHTML += barHtml;
    });
}

/**
 * Exibe a análise de frequência
 */
function displayFrequency(stats) {
    const intervals = stats.intervalos;

    document.getElementById('minInterval').textContent = intervals.minimo;
    document.getElementById('avgInterval').textContent = intervals.media;
    document.getElementById('maxInterval').textContent = intervals.maximo;

    // Renderizar Top 3
    const topList = document.getElementById('topIntervalsList');
    topList.innerHTML = '';

    if (intervals.top_3) {
        let sumTop3 = 0;
        intervals.top_3.forEach((item, index) => {
            sumTop3 += item.vezes;
            const medal = index === 0 ? '🥇' : index === 1 ? '🥈' : '🥉';
            topList.innerHTML += `
                <div class="top-item">
                    <span class="medal">${medal}</span>
                    <span class="top-label">Intervalo de ${item.intervalo} concursos</span>
                    <span class="top-value">${item.vezes} vezes</span>
                </div>
            `;
        });

        topList.innerHTML += `
            <div class="top-sum">
                <span class="top-label">Subtotal (Top 3):</span>
                <span class="top-value">${sumTop3} vezes</span>
            </div>
        `;
    }

    // Renderizar Lista Completa
    const fullList = document.getElementById('fullIntervalsList');
    fullList.innerHTML = '';

    if (intervals.todos) {
        let sumAll = 0;
        intervals.todos.forEach((item) => {
            sumAll += item.vezes;
            fullList.innerHTML += `
                <div class="top-item mini">
                    <span class="top-label">Intervalo de ${item.intervalo} concursos</span>
                    <span class="top-value">${item.vezes} vezes</span>
                </div>
            `;
        });

        fullList.innerHTML += `
            <div class="top-sum highlight">
                <span class="top-label">TOTAL GERAL:</span>
                <span class="top-value">${sumAll} acertos</span>
            </div>
        `;
    }

    // Dicas
    document.getElementById('hintInterval').textContent = Math.floor(intervals.media);
    const mostCommon = intervals.top_3 && intervals.top_3.length > 0 ? intervals.top_3[0].intervalo : '?';
    document.getElementById('repetitionPatternText').textContent = `Dominante: Premiações a cada ${mostCommon} concurso(s).`;

    // Próximo Alvo
    if (stats.alvo) {
        document.getElementById('targetContest').textContent = stats.alvo.proximo;
        const statusEl = document.getElementById('targetStatus');
        if (stats.alvo.em_atraso) {
            statusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (Sua média é ${Math.floor(intervals.media)} conc., e você está há ${stats.alvo.gap_atual} sem prêmio). 🎯 <strong>ALVO QUENTE!</strong>`;
        } else {
            statusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${stats.alvo.restantes}</strong> concursos para o alvo ideal.`;
        }
    }

    const tbody = document.getElementById('recurrenceTableBody');
    tbody.innerHTML = '';

    if (!intervals.recorrencia || Object.keys(intervals.recorrencia).length === 0) {
        tbody.innerHTML = '<tr><td colspan="3" class="text-muted" style="text-align: center; padding: 20px;">Dados insuficientes.</td></tr>';
        return;
    }

    const totalIntervals = Object.values(intervals.recorrencia).reduce((a, b) => a + b, 0);
    const maxRecurrence = Math.max(...Object.values(intervals.recorrencia));
    const entries = Object.entries(intervals.recorrencia).slice(0, 15);

    entries.forEach(([gap, count]) => {
        const percentage = ((count / totalIntervals) * 100).toFixed(1);
        const barWidth = (count / maxRecurrence) * 100;

        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${gap} Concurso(s)</strong></td>
            <td>
                <div class="freq-progress-wrapper">
                    <span class="freq-pct">${percentage}%</span>
                    <div class="freq-progress-track">
                        <div class="freq-progress-bar" style="width: ${barWidth}%"></div>
                    </div>
                </div>
            </td>
            <td style="text-align: center;">${count}</td>
        `;
        tbody.appendChild(row);
    });
}

/**
 * Exibe a tabela de premiações
 */
function displayPrizesTable(prizes, selectedHits = [4, 5, 6, 7]) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const sortedPrizes = [...prizes].reverse();
    const filteredPrizes = sortedPrizes.filter(p => selectedHits.includes(p.acertos));

    if (filteredPrizes.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; padding: 40px;">Nenhuma premiação encontrada.</td></tr>';
        return;
    }

    filteredPrizes.slice(0, 100).forEach(prize => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${prize.concurso}</strong></td>
            <td class="text-center"><span class="interval-badge ${prize.distancia <= 3 ? 'low' : ''}">${prize.distancia > 0 ? prize.distancia : '-'}</span></td>
            <td>${formatDate(prize.data)}</td>
            <td>
                <div class="draw-numbers-text">
                    ${prize.dezenas_sorteadas.map(n => {
                        const isHit = selectedNumbers.has(n);
                        return `<span class="${isHit ? 'hit-text' : ''}">${n.toString().padStart(2, '0')}</span>`;
                    }).join(' ')}
                </div>
            </td>
            <td><span class="${prize.mes_acerto ? 'hit-text' : ''}">${prize.mes_sorteado}</span></td>
            <td class="acertos">${prize.acertos}</td>
            <td class="faixa-${prize.acertos}">${prize.faixa}</td>
            <td class="premio">${formatCurrency(prize.premio)}</td>
        `;

        tbody.appendChild(row);
    });
}

/**
 * Utilitários
 */
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('pt-BR');
}

function formatCurrency(value) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value);
}

function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}

function toggleFullIntervals() {
    const wrapper = document.getElementById('fullIntervalsWrapper');
    const btn = document.getElementById('toggleIntervals');
    const isHidden = wrapper.style.display === 'none';
    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('span').textContent = isHidden ? 'Ocultar lista completa' : 'Ver lista completa';
    btn.querySelector('.arrow').style.transform = isHidden ? 'rotate(180deg)' : 'rotate(0)';
}

function togglePrizesTable() {
    const wrapper = document.getElementById('prizesTableWrapper');
    const btn = document.getElementById('togglePrizesBtn');
    const isHidden = wrapper.style.display === 'none';
    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
    btn.querySelector('.icon').textContent = isHidden ? '👁️' : '🙈';
}

function applyPrizesFilter() {
    if (!currentResults || !currentResults.premiacoes) return;
    const selectedHits = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => parseInt(cb.value));
    displayPrizesTable(currentResults.premiacoes, selectedHits);
}

/**
 * Salva aposta no histórico elite
 */
async function salvarApostaVencedora(numeros, stats) {
    try {
        const response = await fetch(apiUrl('/api/salvar_vencedora'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: numeros,
                mes: selectedMonth,
                acertos_6: stats.distribuicao_acertos[6] || stats.distribuicao_acertos["6"] || 0,
                acertos_7: stats.distribuicao_acertos[7] || stats.distribuicao_acertos["7"] || 0,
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
    } catch (error) { console.error('Erro ao salvar:', error); return false; }
}

/**
 * Carrega histórico elite
 */
async function loadEliteHistory(filteredData = null) {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        let history = filteredData;
        if (!history) {
            const response = await fetch(apiUrl('/api/historico_vencedoras'));
            history = await response.json();
            cachedEliteHistory = history;
        }

        if (!document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.syncListed === "function") {
            window.LotoCheckToolbar.syncListed(Array.isArray(history) ? history : cachedEliteHistory);
        }

        if (history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Nenhum registro elite encontrado...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        history.forEach(item => {
            const row = document.createElement('tr');
            const numbersHtml = item.numeros.map(n => `<span class="elite-number">${n.toString().padStart(2, '0')}</span>`).join('');

            row.innerHTML = `
                <td><div class="elite-numbers-wrap">${numbersHtml}</div></td>
                <td class="text-center"><strong>${item.acertos_6}</strong></td>
                <td class="text-center"><strong>${item.acertos_7}</strong></td>
                <td class="text-success"><strong>${formatCurrency(item.total_ganho)}</strong></td>
                <td class="text-muted" style="font-size: 0.8rem">${new Date(item.data).toLocaleString('pt-BR')}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='selectBetFromElite(${JSON.stringify(item.numeros)})'>
                        Usar Jogo
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (error) { console.error('Erro elite:', error); }
}

function selectBetFromElite(numbers) {
    selectedNumbers = new Set(numbers);
    document.querySelectorAll('.wheel-number').forEach(el => {
        const num = parseInt(el.dataset.number);
        el.classList.toggle('selected', selectedNumbers.has(num));
    });
    updateSelectedCount();
    window.scrollTo({ top: 0, behavior: 'smooth' });
    showToast('Aposta carregada! Clique em Conferir.', 'info');
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;
    setTimeout(() => { toast.className = 'toast'; }, 4000);
}

function exportElite(format) {
    const checkboxes = document.querySelectorAll('.elite-filters input:checked');
    const selectedHits = Array.from(checkboxes).map(cb => cb.value);
    const minHits = selectedHits.includes('7') && !selectedHits.includes('6') ? '7' : '6';
    window.location.href = apiUrl(`/api/vencedoras/exportar?formato=${format}&min_acertos=${minHits}`);
}

function applyEliteFilter() {
    if (!cachedEliteHistory) return;
    const selectedValues = Array.from(document.querySelectorAll('.elite-filters input:checked')).map(cb => parseInt(cb.value));
    const filtered = cachedEliteHistory.filter(item => {
        const has6 = item.acertos_6 > 0;
        const has7 = item.acertos_7 > 0;
        if (selectedValues.includes(6) && selectedValues.includes(7)) return has6 || has7;
        if (selectedValues.includes(6)) return has6 && !has7;
        if (selectedValues.includes(7)) return has7;
        return false;
    });
    loadEliteHistory(filtered);
}

// Globais
window.applyEliteFilter = applyEliteFilter;
window.exportElite = exportElite;
window.selectBetFromElite = selectBetFromElite;
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.togglePrizesTable = togglePrizesTable;
window.applyPrizesFilter = applyPrizesFilter;
window.toggleFullIntervals = toggleFullIntervals;
const PLAY_TARGET = MIN_SELECT;
window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 7,
    signalHits: [6, 7],
    jackpotOdds: 2629575,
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
        if (!selectedMonth) selectedMonth = MONTHS[0];
        var pick = MONTHS[Math.floor(Math.random() * MONTHS.length)];
        selectedMonth = pick;
        document.querySelectorAll('.month-item').forEach(function (el) {
            el.classList.toggle('selected', el.textContent === pick);
        });
    },
    conferir: function () { return conferirAposta(); },
    getMonth: function () { return selectedMonth; },
    comboKey: function () {
        var nums = Array.from(selectedNumbers).map(Number).sort(function (a, b) { return a - b; });
        return nums.join("-") + "|" + String(selectedMonth || "");
    }
};
window.LotoCheckElite = {
    getHistory: function () { return cachedEliteHistory || []; },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || 0) || 0; }
};
