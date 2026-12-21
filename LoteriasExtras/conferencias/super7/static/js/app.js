const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck - Super Sete Logic
 * Visual Blueprint: Lotofácil
 */

// Constantes
const TOTAL_COLUMNS = 7;
const NUMS_PER_COLUMN = 10; // 0-9

// Estado da aplicação
let currentBet = [null, null, null, null, null, null, null]; // Somente 1 por coluna conforme regra
let currentResults = null;
let cachedEliteHistory = [];

document.addEventListener('DOMContentLoaded', () => {
    initializeGrid();
    checkApiStatus();
    loadEliteHistory();

    // Inicializar com a aposta padrão vinda do Flask se existir
    if (typeof INITIAL_BET !== 'undefined' && INITIAL_BET) {
        // Se for uma lista de listas do backend, converter para o formato local
        if (Array.isArray(INITIAL_BET[0])) {
            INITIAL_BET.forEach((colArray, idx) => {
                if (colArray.length > 0) currentBet[idx] = colArray[0];
            });
        } else {
            currentBet = [...INITIAL_BET];
        }
        updateUI();
    }
});

/**
 * Inicializa a grade de 7 colunas
 */
function initializeGrid() {
    const grid = document.getElementById('wheelGrid');
    grid.innerHTML = '';

    for (let col = 0; col < TOTAL_COLUMNS; col++) {
        const colGroup = document.createElement('div');
        colGroup.className = 'column-group';

        const label = document.createElement('span');
        label.className = 'column-label';
        label.textContent = `COL ${col + 1}`;
        colGroup.appendChild(label);

        const numbersDiv = document.createElement('div');
        numbersDiv.className = 'column-numbers';

        for (let val = 0; val < NUMS_PER_COLUMN; val++) {
            const numBtn = document.createElement('div');
            numBtn.className = 'wheel-number';
            numBtn.textContent = val;
            numBtn.dataset.col = col;
            numBtn.dataset.val = val;

            numBtn.addEventListener('click', () => selectNumber(col, val));
            numbersDiv.appendChild(numBtn);
        }

        colGroup.appendChild(numbersDiv);
        grid.appendChild(colGroup);
    }
}

/**
 * Seleciona um número em uma coluna (limite de 1 por coluna)
 */
function selectNumber(col, val) {
    if (currentBet[col] === val) {
        currentBet[col] = null; // Desmarcar se clicar no mesmo
    } else {
        currentBet[col] = val; // Marcar novo (substitui o anterior na coluna)
    }
    updateUI();
}

/**
 * Atualiza a Interface
 */
function updateUI() {
    // Atualizar botões na grade
    document.querySelectorAll('.wheel-number').forEach(btn => {
        const col = parseInt(btn.dataset.col);
        const val = parseInt(btn.dataset.val);
        if (currentBet[col] === val) {
            btn.classList.add('selected');
        } else {
            btn.classList.remove('selected');
        }
    });

    // Atualizar Resumo
    const summary = currentBet.map(n => (n !== null ? n : '?')).join(' - ');
    document.getElementById('selectedSummary').textContent = summary;

    const count = currentBet.filter(n => n !== null).length;
    document.getElementById('selectedCount').textContent = count;

    // Validar botão
    document.getElementById('btnConferir').disabled = (count < TOTAL_COLUMNS);
}

/**
 * Limpa a seleção
 */
function limparSelecao() {
    currentBet = [null, null, null, null, null, null, null];
    updateUI();
    document.getElementById('resultsSection').style.display = 'none';
}

/**
 * Verifica Status da API
 */
async function checkApiStatus() {
    try {
        const response = await fetch(apiUrl('/api/status'));
        const data = await response.json();
        const badge = document.getElementById('statusBadge');
        const text = document.getElementById('statusText');

        if (response.ok) {
            text.textContent = `Online - ${data.total_registros || 'Ativo'}`;
            badge.style.background = '#ecf5d6';
            badge.style.color = '#90b62f';
        }
    } catch (e) {
        document.getElementById('statusText').textContent = 'Offline';
    }
}

/**
 * Confere a aposta
 */
async function conferirAposta() {
    if (currentBet.some(n => n === null)) {
        alert("Selecione um número em cada uma das 7 colunas.");
        return;
    }

    showLoading(true);
    try {
        // Preparar payload: o backend do Super7 espera lista de listas
        const formattedBet = currentBet.map(n => [n]);

        const response = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ numeros: formattedBet })
        });

        const data = await response.json();
        if (data.erro) {
            alert(data.erro);
            return;
        }

        currentResults = data;
        displayResults(data);

        var dist = data.estatisticas && (data.estatisticas.distribuicao_acertos || data.estatisticas.distribuicao) || {};
        if (data.eliteSaved == null) {
            data.eliteSaved = !!(Number(dist[6] || dist["6"] || 0) || Number(dist[7] || dist["7"] || 0));
        }
        if (data.eliteSaved && !document.body.classList.contains('auto-playing')) {
            loadEliteHistory();
        }
        if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
            window.LotoCheckToolbar.flagRepeats(data);
        }
        return data;

    } catch (err) {
        console.error(err);
        alert("Erro na conferência.");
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

    document.getElementById('totalSorteios').textContent = stats.total_sorteios;
    document.getElementById('totalPremiacoes').textContent = stats.total_premiacoes;
    document.getElementById('totalGanho').textContent = formatCurrency(stats.total_ganho);
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    // Distribuição
    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Frequência
    displayFrequency(stats);

    // Tabela
    applyPrizesFilter();

    document.getElementById('resultsSection').style.display = 'block';
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
}

function displayDistribution(dist) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    dist = dist || {};
    container.innerHTML = '';
    const max = Math.max(...Object.values(dist), 1);

    for (let h = 3; h <= 7; h++) {
        const val = dist[h] || 0;
        const pct = (val / max) * 100;
        container.innerHTML += `
            <div class="dist-bar">
                <div class="dist-bar-value">${val}</div>
                <div class="dist-bar-track"><div class="dist-bar-fill" style="height: ${pct}%"></div></div>
                <div class="dist-bar-label">${h} pts</div>
            </div>
        `;
    }
}

function displayFrequency(stats) {
    const inv = stats.intervalos || { minimo: 0, media: 0, maximo: 0, recorrencia: {} };
    document.getElementById('minInterval').textContent = inv.minimo;
    document.getElementById('avgInterval').textContent = Math.floor(inv.media);
    document.getElementById('maxInterval').textContent = inv.maximo;

    const tbody = document.getElementById('recurrenceTableBody');
    tbody.innerHTML = '';
    const rec = inv.recorrencia || {};
    const entries = Object.entries(rec).sort((a, b) => parseInt(a[0]) - parseInt(b[0])).slice(0, 10);

    const total = Object.values(rec).reduce((a, b) => a + b, 0) || 1;
    const maxRec = Math.max(...Object.values(rec), 1);

    entries.forEach(([gap, count]) => {
        const pct = ((count / total) * 100).toFixed(1);
        const barW = (count / maxRec) * 100;
        tbody.innerHTML += `
            <tr>
                <td><strong>${gap} Conc.</strong></td>
                <td>
                    <div class="freq-progress-wrapper">
                        <span class="freq-pct">${pct}%</span>
                        <div class="freq-progress-track"><div class="freq-progress-bar" style="width: ${barW}%"></div></div>
                    </div>
                </td>
                <td>${count}</td>
            </tr>
        `;
    });
}

function applyPrizesFilter() {
    if (!currentResults) return;
    const chosen = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(c => parseInt(c.value));
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const sorted = [...currentResults.premiacoes].reverse();
    const filtered = sorted.filter(p => chosen.includes(p.acertos));

    filtered.forEach(p => {
        let ballsHtml = '<div class="draw-balls">';
        p.dezenas_sorteadas.forEach((d, i) => {
            const isHit = currentBet[i] === d;
            ballsHtml += `<div class="ball-mini ${isHit ? 'hit' : ''}">${d}</div>`;
        });
        ballsHtml += '</div>';

        tbody.innerHTML += `
            <tr>
                <td><strong>${p.concurso}</strong></td>
                <td><small>${p.distancia} c.</small></td>
                <td>${formatDate(p.data)}</td>
                <td>${ballsHtml}</td>
                <td style="font-weight:700">${p.acertos} pts</td>
                <td class="text-success" style="font-weight:700">${formatCurrency(p.premio)}</td>
            </tr>
        `;
    });
}

function togglePrizesTable() {
    const wrapper = document.getElementById('prizesTableWrapper');
    const btn = document.getElementById('togglePrizesBtn');
    const isHidden = wrapper.style.display === 'none';
    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
}

/**
 * Elite Games
 */
async function salvarElite(numeros, stats) {
    try {
        await fetch(apiUrl('/api/salvar_vencedora'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: numeros.map(n => [n]),
                acertos_6: stats.distribuicao_acertos[6] || 0,
                acertos_7: stats.distribuicao_acertos[7] || 0,
                total_ganho: stats.total_ganho
            })
        });
        showToast("🚀 Jogo de Elite detectado e salvo!");
        loadEliteHistory();
    } catch (e) { }
}

async function loadEliteHistory(filtered = null) {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        let data;
        if (filtered) {
            data = filtered;
        } else {
            const res = await fetch(apiUrl('/api/historico_vencedoras'));
            data = await res.json();
            cachedEliteHistory = data;
        }

        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">Ainda sem registros...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        data.forEach(item => {
            const jogoStr = item.numeros.map(n => (Array.isArray(n) ? n[0] : n)).join(' - ');
            tbody.innerHTML += `
                <tr>
                    <td><strong>${jogoStr}</strong></td>
                    <td class="text-center">${item.acertos_6}</td>
                    <td class="text-center">${item.acertos_7}</td>
                    <td class="text-success"><strong>${formatCurrency(item.total_ganho)}</strong></td>
                    <td><button class="btn btn-secondary btn-sm" onclick='usarJogo(${JSON.stringify(item.numeros)})'>Usar</button></td>
                </tr>
            `;
        });
    } catch (e) { }
}

function usarJogo(nums) {
    nums.forEach((n, i) => {
        currentBet[i] = Array.isArray(n) ? n[0] : n;
    });
    updateUI();
    window.scrollTo({ top: 0, behavior: 'smooth' });
    showToast("Jogo carregado!", "success");
}

function applyEliteFilter() {
    const chosen = Array.from(document.querySelectorAll('.elite-filters input:checked')).map(c => parseInt(c.value));
    const filtered = cachedEliteHistory.filter(item => {
        if (chosen.includes(6) && item.acertos_6 > 0) return true;
        if (chosen.includes(7) && item.acertos_7 > 0) return true;
        return false;
    });
    loadEliteHistory(filtered);
}

function exportElite(fmt) {
    const chosen = Array.from(document.querySelectorAll('.elite-filters input:checked')).map(c => c.value);
    const min = chosen.includes('7') ? 7 : 6;
    window.location.href = apiUrl(`/api/vencedoras/exportar?formato=${fmt}&min_acertos=${min}`);
}

/**
 * Helpers
 */
function formatDate(dateString) {
    if (!dateString) return '-';
    if (typeof dateString === 'string' && dateString.includes('/')) {
        const parts = dateString.split('/');
        if (parts.length === 3) {
            const [day, month, year] = parts;
            const date = new Date(parseInt(year), parseInt(month) - 1, parseInt(day));
            if (!isNaN(date.getTime())) return date.toLocaleDateString('pt-BR');
        }
    }
    const date = new Date(dateString);
    return isNaN(date.getTime()) ? dateString : date.toLocaleDateString('pt-BR');
}

function formatCurrency(v) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v);
}

function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}

function showToast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.style.display = 'block';
    setTimeout(() => t.style.display = 'none', 3000);
}

// Global scope for HTML onclick
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.togglePrizesTable = togglePrizesTable;
window.applyPrizesFilter = applyPrizesFilter;
window.applyEliteFilter = applyEliteFilter;
window.exportElite = exportElite;
window.usarJogo = usarJogo;
    window.LotoCheckWheelConfig = {
    type: 'custom',
    drawn: 7,
    signalHits: [6, 7],
    jackpotOdds: 10000000,
    getSelected: function () {
        return currentBet.filter(function (n) { return n !== null; });
    },
    addRandom: function (n) {
        var empty = [];
        for (var i = 0; i < TOTAL_COLUMNS; i++) if (currentBet[i] === null) empty.push(i);
        var take = Math.min(n, empty.length);
        for (var j = 0; j < take; j++) {
            var idx = Math.floor(Math.random() * empty.length);
            var col = empty.splice(idx, 1)[0];
            currentBet[col] = Math.floor(Math.random() * NUMS_PER_COLUMN);
        }
        updateUI();
    },
    fillAll: function () {
        currentBet = [];
        for (var i = 0; i < TOTAL_COLUMNS; i++) currentBet.push(Math.floor(Math.random() * NUMS_PER_COLUMN));
        updateUI();
    },
    conferir: function () { return conferirAposta(); }
};
window.LotoCheckElite = {
    getHistory: function () { return cachedEliteHistory || []; },
    render: function (list) { return loadEliteHistory(list); },
    gainOf: function (item) { return Number(item.total_ganho || 0) || 0; }
};
