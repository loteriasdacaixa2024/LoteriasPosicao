const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck Lotomania - JavaScript Principal
 * Blueprint: Lotofácil Visual Standard
 */

// Constantes
const MIN_NUM = 0;
const MAX_NUM = 99;
const REQUIRED_NUMBERS = 50;

// Aposta padrão inicial (50 números conforme imagem do usuário)
let selectedNumbers = new Set([
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9,
    10, 11, 12, 19,
    20, 21, 22, 29,
    30, 31, 32, 39,
    40, 41, 42, 49,
    50, 51, 52, 59,
    60, 61, 62, 69,
    70, 71, 79,
    80, 81, 89,
    90, 91, 92, 93, 94, 95, 96, 97, 98, 99
]);
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', () => {
    initializeWheelGrid();
    setInitialState(); // Carrega os números padrão visualmente
    updateSelectedCount();
    checkApiStatus();
    loadEliteHistory();
});

/**
 * Define o estado inicial (números pré-selecionados)
 */
function setInitialState() {
    selectedNumbers.forEach(n => {
        const el = document.querySelector(`.wheel-number[data-number="${n}"]`);
        if (el) el.classList.add('selected');
    });
}

/**
 * Inicializa a grade do volante (00-99)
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
 * Alterna a seleção de um número
 */
function toggleNumber(number) {
    const element = document.querySelector(`.wheel-number[data-number="${number}"]`);
    if (selectedNumbers.has(number)) {
        selectedNumbers.delete(number);
        element.classList.remove('selected');
    } else {
        if (selectedNumbers.size < REQUIRED_NUMBERS) {
            selectedNumbers.add(number);
            element.classList.add('selected');
        } else {
            element.classList.add('limit-shake');
            setTimeout(() => element.classList.remove('limit-shake'), 400);
            return;
        }
    }
    updateSelectedCount();
}

/**
 * Atualiza UI de contagem e botões
 */
function updateSelectedCount() {
    const count = selectedNumbers.size;
    document.getElementById('selectedCount').textContent = count;

    const btnConferir = document.getElementById('btnConferir');
    const btnMirror = document.getElementById('btnMirror');

    if (count === REQUIRED_NUMBERS) {
        btnConferir.disabled = false;
        btnMirror.disabled = false;
        btnMirror.classList.add('active');
    } else {
        btnConferir.disabled = true;
        btnMirror.disabled = true;
        btnMirror.classList.remove('active');
    }
}

/**
 * Gera o jogo espelho (os 50 números NÃO selecionados)
 */
function gerarEspelho() {
    if (selectedNumbers.size !== REQUIRED_NUMBERS) {
        showToast("Selecione 50 números primeiro para gerar o espelho!", "info");
        return;
    }

    const mirrorSet = new Set();
    for (let i = MIN_NUM; i <= MAX_NUM; i++) {
        if (!selectedNumbers.has(i)) {
            mirrorSet.add(i);
        }
    }

    // Aplicar mirror
    selectedNumbers = mirrorSet;

    // Atualizar visual do grid
    document.querySelectorAll('.wheel-number').forEach(el => {
        const n = parseInt(el.dataset.number);
        el.classList.toggle('selected', selectedNumbers.has(n));
    });

    updateSelectedCount();
    showToast("Jogo Espelho gerado com sucesso! 🔄", "success");
}

/**
 * Limpa seleção
 */
function limparSelecao() {
    selectedNumbers.clear();
    document.querySelectorAll('.wheel-number').forEach(el => el.classList.remove('selected'));
    updateSelectedCount();
    document.getElementById('resultsSection').style.display = 'none';
}

/**
 * Status da API
 */
async function checkApiStatus() {
    try {
        const res = await fetch(apiUrl('/api/status'));
        const data = await res.json();
        if (data.status === 'online') {
            document.getElementById('statusText').textContent = 'Online - Banco de Dados Sincronizado';
        }
    } catch (e) {
        document.getElementById('statusText').textContent = 'Servidor Offline';
        document.querySelector('.status-badge').style.background = '#f8d7da';
        document.querySelector('.status-badge').style.color = '#721c24';
    }
}

/**
 * Realiza conferência
 */
async function conferirAposta() {
    if (selectedNumbers.size !== REQUIRED_NUMBERS) {
        showToast(`Selecione exatamente ${REQUIRED_NUMBERS} números.`, 'error');
        return;
    }

    showLoading(true);
    try {
        const res = await fetch(apiUrl('/api/conferir'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ numeros: Array.from(selectedNumbers) })
        });
        const data = await res.json();

        if (res.ok) {
            currentResults = data;
            displayResults(data);

            // Elite Lotomania: somente 19 e 20 (os maiores pontos)
            const dist = data.estatisticas.distribuicao_acertos;
            if (((dist[19] || 0) > 0 || (dist[20] || 0) > 0) && !data.eliteSaved) {
                data.eliteSaved = await window.LotoCheckToolbar.persistElite(function () {
                    return salvarApostaVencedora(Array.from(selectedNumbers), data.estatisticas);
                }, true);
            }
            if (data.eliteSaved && !document.body.classList.contains('auto-playing') && window.LotoCheckToolbar && typeof window.LotoCheckToolbar.flagRepeats === "function") {
                window.LotoCheckToolbar.flagRepeats(data);
            }
            return data;
        } else {
            alert(data.erro);
        }
    } catch (e) {
        console.error(e);
        showToast("Erro ao processar dados histórico.", "error");
    } finally {
        showLoading(false);
    }
}

/**
 * Exibe resultados baseados no blueprint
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
    displayPrizesTable(prizes);

    document.getElementById('resultsSection').style.display = 'block';

    // Suaviza scroll até resultados
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
}

function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const maxValue = Math.max(...Object.values(distribution), 1);

    for (let hits = 0; hits <= 20; hits++) {
        // Fatias importantes para o gráfico visual
        if (hits !== 0 && (hits < 5 || hits > 20)) continue;

        const val = distribution[hits] || 0;
        const pct = (val / maxValue) * 100;

        container.innerHTML += `
            <div class="dist-bar">
                <div class="dist-bar-value">${val}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${pct}%"></div>
                </div>
                <div class="dist-bar-label">${hits}P</div>
            </div>
        `;
    }
}

function displayFrequency(stats) {
    const intervals = stats.intervalos;
    document.getElementById('minInterval').textContent = intervals.minimo || '0';
    document.getElementById('avgInterval').textContent = intervals.media || '0';
    document.getElementById('maxInterval').textContent = intervals.maximo || '0';

    if (stats.alvo) {
        document.getElementById('targetContest').textContent = stats.alvo.proximo || '---';
        const st = document.getElementById('targetStatus');
        if (stats.alvo.em_atraso) {
            st.innerHTML = `<span class="badge-danger">CONCURSO EM ATRASO</span>`;
        } else {
            st.innerHTML = `Faltam aproximadamente <strong>${stats.alvo.restantes}</strong> concursos.`;
        }
    }
}

function displayPrizesTable(prizes) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    // Read filters for contest details
    const filterEl = document.querySelector('.prizes-controls .filter-checkboxes');
    const checkedBoxes = filterEl ? Array.from(filterEl.querySelectorAll('input:checked')) : [];
    const selectedHits = checkedBoxes.length > 0 ? checkedBoxes.map(cb => parseInt(cb.value)) : [0, 15, 16, 17, 18, 19, 20];

    const filtered = prizes.filter(p => selectedHits.includes(p.acertos));
    const list = filtered.slice(0, 500);

    if (list.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center">Nenhum prêmio encontrado para os filtros selecionados.</td></tr>';
        return;
    }

    list.forEach(p => {
        tbody.innerHTML += `
            <tr>
                <td><strong>${p.concurso}</strong></td>
                <td><span class="interval-badge">${p.distancia || '-'}</span></td>
                <td style="font-size: 0.8rem">${formatDate(p.data)}</td>
                <td>
                    <div class="draw-numbers-text">
                        ${p.dezenas_sorteadas.map(n => `<span class="${selectedNumbers.has(n) ? 'hit-text' : ''}">${n.toString().padStart(2, '0')}</span>`).join(' ')}
                    </div>
                </td>
                <td style="font-weight: 700; color: var(--primary)">${p.acertos}</td>
                <td style="font-size: 0.8rem">${p.faixa}</td>
                <td style="color: var(--success); font-weight: 700">${formatCurrency(p.premio)}</td>
            </tr>
        `;
    });
}

/**
 * Salva automaticamente no banco de "Elite"
 */
async function salvarApostaVencedora(numeros, stats) {
    try {
        const resp = await fetch(apiUrl('/api/salvar_vencedora'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros,
                acertos_19: stats.distribuicao_acertos[19] || 0,
                acertos_20: stats.distribuicao_acertos[20] || 0,
                acertos_0: stats.distribuicao_acertos[0] || 0,
                total_ganho: stats.total_ganho
            })
        });
        const data = await resp.json();
        if (data.status === 'sucesso' || data.status === 'existente') {
            if (data.status === 'sucesso' && !document.body.classList.contains('auto-playing')) {
                showToast("🚀 Aposta PREMIUM salva no histórico de Elite!", "success");
                loadEliteHistory();
            }
            return true;
        }
        return false;
    } catch (e) {
        console.error("Erro ao salvar elite:", e);
        return false;
    }
}

/**
 * Carrega histórico Elite com filtros
 */
async function loadEliteHistory(filteredData = null) {
    const tbody = document.getElementById('eliteTableBody');
    if (!tbody) return;

    try {
        let history;
        if (filteredData) {
            history = filteredData;
        } else {
            const res = await fetch(apiUrl('/api/historico_vencedoras'));
            history = await res.json();
            cachedEliteHistory = history;
        }

        if (history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Nenhum registro elite encontrado para estes filtros...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        history.forEach(item => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <div class="elite-numbers-wrap">
                        ${item.numeros.map(n => `<span class="elite-number">${n.toString().padStart(2, '0')}</span>`).join('')}
                    </div>
                </td>
                <td class="text-center"><strong>${item.acertos_19}</strong></td>
                <td class="text-center"><strong>${item.acertos_20}</strong></td>
                <td class="text-center"><strong>${item.acertos_0}</strong></td>
                <td class="text-success" style="font-weight: 800">${formatCurrency(item.total_ganho)}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='selectBetFromElite(${JSON.stringify(item.numeros)})'>Usar</button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (e) {
        console.error("Erro ao carregar histórico:", e);
    }
}

/**
 * Aplica filtros no histórico de elite
 */
function applyEliteFilter() {
    if (!cachedEliteHistory) return;
    const filterEl = document.querySelector('.elite-controls .filter-checkboxes');
    if (!filterEl) return;

    const checkedBoxes = Array.from(filterEl.querySelectorAll('input:checked'));
    if (checkedBoxes.length === 0) {
        // Se nenhum filtro estiver marcado, mostra tudo
        loadEliteHistory(cachedEliteHistory);
        return;
    }

    const selectedValues = checkedBoxes.map(cb => parseInt(cb.value));

    const filtered = cachedEliteHistory.filter(item => {
        const has19 = item.acertos_19 > 0;
        const has20 = item.acertos_20 > 0;
        const has0 = item.acertos_0 > 0;

        if (selectedValues.includes(19) && has19) return true;
        if (selectedValues.includes(20) && has20) return true;
        if (selectedValues.includes(0) && has0) return true;
        return false;
    });

    loadEliteHistory(filtered);
}

/**
 * Aplica filtros na tabela de premiações
 */
function applyPrizesFilter() {
    if (currentResults) {
        displayPrizesTable(currentResults.premiacoes);
    }
}

/**
 * Carrega jogo da elite para o volante
 */
function selectBetFromElite(numbers) {
    selectedNumbers = new Set(numbers);
    document.querySelectorAll('.wheel-number').forEach(el => {
        const n = parseInt(el.dataset.number);
        el.classList.toggle('selected', selectedNumbers.has(n));
    });
    updateSelectedCount();
    showToast("Aposta Elite carregada no volante!", "info");
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Helpers
 */
function formatDate(ds) { return new Date(ds).toLocaleDateString('pt-BR'); }
function formatCurrency(v) { return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(v); }
function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}
function togglePrizesTable() {
    const w = document.getElementById('prizesTableWrapper');
    const btn = document.getElementById('toggleTableBtn');
    const isHidden = (w.style.display === 'none');
    w.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
    btn.querySelector('.icon').textContent = isHidden ? '👁️' : '🙈';
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;
    setTimeout(() => { toast.className = 'toast'; }, 4000);
}

function exportElite(format) {
    window.location.href = apiUrl(`/api/vencedoras/exportar?formato=${format}`);
}

// Globais para HTML
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
window.gerarEspelho = gerarEspelho;
window.togglePrizesTable = togglePrizesTable;
window.selectBetFromElite = selectBetFromElite;
window.exportElite = exportElite;
window.applyEliteFilter = applyEliteFilter;
window.applyPrizesFilter = applyPrizesFilter;
const PLAY_TARGET = REQUIRED_NUMBERS;

window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 20,
    signalHits: [19, 20],
    jackpotOdds: 11372635,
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
