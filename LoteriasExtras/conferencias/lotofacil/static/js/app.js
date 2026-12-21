const APP_ROOT = (document.querySelector('meta[name="app-root"]')?.getAttribute('content') || '').replace(/\/$/, '');
function apiUrl(path) {
    if (!path.startsWith('/')) path = '/' + path;
    return APP_ROOT + path;
}

/**
 * LotoCheck - Aplicação de Conferência de Apostas
 * JavaScript Principal
 */

// Constantes
const MIN_NUM = 1;
const MAX_NUM = 25;
const REQUIRED_NUMBERS = 15;

// Aposta padrão do usuário
let selectedNumbers = new Set([1, 2, 4, 6, 8, 10, 11, 13, 15, 16, 19, 20, 22, 24, 25]);

// Estado da aplicação
let currentResults = null;
let cachedEliteHistory = [];

// Inicialização
document.addEventListener('DOMContentLoaded', function () {
    initializeWheelGrid();
    updateSelectedCount();
    checkApiStatus();
    loadEliteHistory(); // Carregar histórico ao iniciar
});

/**
 * Inicializa a grade 5x5 do volante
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
        // Sempre permitir desmarcar
        selectedNumbers.delete(number);
        if (element) element.classList.remove('selected');
    } else {
        // Não permitir selecionar mais de 15
        if (selectedNumbers.size < REQUIRED_NUMBERS) {
            selectedNumbers.add(number);
            if (element) element.classList.add('selected');
        } else {
            // Opcional: feedback visual de que atingiu o limite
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

    // Esconder resultados se estiverem visíveis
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
            document.getElementById('statusText').textContent = `Online - ${data.lotofacil.numeros_apostar} números por aposta`;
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
    // Validar quantidade de números
    if (selectedNumbers.size !== REQUIRED_NUMBERS) {
        alert(`Por favor, selecione exatamente ${REQUIRED_NUMBERS} números.`);
        return;
    }

    // Mostrar loading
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

            // Verificar se houve 14 ou 15 acertos para salvar AUTOMATICAMENTE
            const hits14 = data.estatisticas.distribuicao_acertos[14] || 0;
            const hits15 = data.estatisticas.distribuicao_acertos[15] || 0;

            if ((hits14 > 0 || hits15 > 0) && !data.eliteSaved) {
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
        if (error instanceof TypeError && error.message.includes('fetch')) {
            alert('Erro de conexão com o servidor. Verifique se o backend está rodando.');
        } else {
            alert('Erro ao processar resultados: ' + error.message);
        }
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
    document.getElementById('percentualPremio').textContent = (Number(stats.percentual_premiacao ?? stats.percentual ?? 0) || 0).toFixed(2) + '%';

    // Atualizar distribuição de acertos
    displayDistribution(stats.distribuicao_acertos || stats.distribuicao || {});
    if (document.body.classList.contains('auto-playing')) return;

    // Atualizar frequência de acertos (intervalos entre acertos)
    displayFrequency(stats);

    // Atualizar tabela de premiações com filtros ativos
    const selectedHits = Array.from(document.querySelectorAll('.filter-checkboxes input:checked')).map(cb => parseInt(cb.value));
    displayPrizesTable(prizes, selectedHits);

    // Mostrar seção de resultados
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll para resultados se for a primeira vez
    if (!currentResults) {
        document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
    }
}

/**
 * Exibe a distribuição de acertos
 */
function displayDistribution(distribution) {
    const container = document.getElementById('distributionBars');
    if (!container) return;
    distribution = distribution || {};
    container.innerHTML = '';

    const maxValue = Math.max(...Object.values(distribution), 1);

    for (let hits = 11; hits <= 15; hits++) {
        const value = distribution[hits] || 0;
        const percentage = (value / maxValue) * 100;

        const barHtml = `
            <div class="dist-bar">
                <div class="dist-bar-value">${value}</div>
                <div class="dist-bar-track">
                    <div class="dist-bar-fill" style="height: ${percentage}%"></div>
                </div>
                <div class="dist-bar-label">${hits}</div>
            </div>
        `;
        container.innerHTML += barHtml;
    }
}

/**
 * Exibe a análise de frequência (intervalos entre acertos)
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

        // Adicionar a soma total do Top 3
        topList.innerHTML += `
            <div class="top-sum">
                <span class="top-label">Subtotal (Top 3):</span>
                <span class="top-value">${sumTop3} vezes</span>
            </div>
        `;
    }

    // Renderizar Lista Completa (Oculta por padrão)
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

        // Adicionar a soma TOTAL GERAL de todas as premiações
        fullList.innerHTML += `
            <div class="top-sum highlight">
                <span class="top-label">TOTAL GERAL DE PREMIAÇÕES:</span>
                <span class="top-value">${sumAll} acertos</span>
            </div>
        `;
    }

    // Dicas Estratégicas
    const avg = intervals.media;
    document.getElementById('hintInterval').textContent = Math.floor(avg);
    const mostCommon = intervals.top_3 && intervals.top_3.length > 0 ? intervals.top_3[0].intervalo : '?';
    document.getElementById('repetitionPatternText').textContent = `Dominante: Premiações a cada ${mostCommon} concurso(s).`;

    // Próximo Alvo
    if (stats.alvo) {
        document.getElementById('targetContest').textContent = stats.alvo.proximo;
        const statusEl = document.getElementById('targetStatus');
        if (stats.alvo.em_atraso) {
            statusEl.innerHTML = `<strong>Status:</strong> <span class="badge-danger">ATRASADO</span> (Sua média é ganhar a cada ${Math.floor(avg)} concursos, e você está há ${stats.alvo.gap_atual} sem prêmio). 🔥 <strong>JOGO QUENTE!</strong>`;
        } else {
            statusEl.innerHTML = `<strong>Status:</strong> Faltam <strong>${stats.alvo.restantes}</strong> concursos para o alvo ideal.`;
        }
    }

    const tbody = document.getElementById('recurrenceTableBody');
    tbody.innerHTML = '';

    if (!intervals.recorrencia || Object.keys(intervals.recorrencia).length === 0) {
        tbody.innerHTML = '<tr><td colspan="3" class="text-muted" style="text-align: center; padding: 20px;">Dados insuficientes para análise.</td></tr>';
        return;
    }

    const totalIntervals = Object.values(intervals.recorrencia).reduce((a, b) => a + b, 0);
    const maxRecurrence = Math.max(...Object.values(intervals.recorrencia));

    // Pegar apenas os intervalos mais comuns ou os 15 primeiros para não ficar gigante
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
 * Exibe a tabela de premiações com filtro de múltipla seleção de acertos
 */
function displayPrizesTable(prizes, selectedHits = [11, 12, 13, 14, 15]) {
    const tbody = document.getElementById('prizesTableBody');
    tbody.innerHTML = '';

    const filteredPrizes = prizes.filter(p => selectedHits.includes(p.acertos));

    if (filteredPrizes.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="7" style="text-align: center; padding: 40px;">
                    Nenhuma premiação encontrada para os acertos selecionados.
                </td>
            </tr>
        `;
        return;
    }

    filteredPrizes.forEach(prize => {
        const row = document.createElement('tr');

        // Classes para diferentes faixas
        const faixaClass = `faixa-${prize.acertos}`;
        const isJackpot = prize.acertos === 15;

        row.innerHTML = `
            <td><strong>${prize.concurso}</strong></td>
            <td class="text-center"><span class="interval-badge ${prize.distancia <= 3 ? 'low' : ''}">${prize.distancia > 0 ? prize.distancia : '-'}</span></td>
            <td>${formatDate(prize.data)}</td>
            <td>
                <div class="draw-numbers-text">
                    ${prize.dezenas_sorteadas.map(n => {
            const isHit = selectedNumbers.has(n);
            const numStr = n.toString().padStart(2, '0');
            return `<span class="${isHit ? 'hit-text' : ''}">${numStr}</span>`;
        }).join(' ')}
                </div>
            </td>
            <td class="acertos">${prize.acertos}</td>
            <td class="${faixaClass}">${prize.faixa}</td>
            <td class="premio">${formatCurrency(prize.premio)}</td>
        `;

        tbody.appendChild(row);
    });
}

/**
 * Formata data para padrão brasileiro
 * Suporta DD/MM/YYYY (vido da API/BD) e outros formatos padrão
 */
function formatDate(dateString) {
    if (!dateString) return '-';

    // Se estiver no formato DD/MM/YYYY, fazemos o parsing manual
    if (typeof dateString === 'string' && dateString.includes('/')) {
        const parts = dateString.split('/');
        if (parts.length === 3) {
            const [day, month, year] = parts;
            // Usamos o construtor numérico para evitar ambiguidades de string
            const date = new Date(parseInt(year), parseInt(month) - 1, parseInt(day));
            if (!isNaN(date.getTime())) {
                return date.toLocaleDateString('pt-BR');
            }
        }
    }

    // Fallback para outros formatos
    const date = new Date(dateString);
    if (isNaN(date.getTime())) {
        return 'Data Inválida';
    }
    return date.toLocaleDateString('pt-BR');
}

/**
 * Formata valor em reais
 */
function formatCurrency(value) {
    return new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    }).format(value);
}

/**
 * Controla o estado do loading
 */
function showLoading(show) {
    if (show && document.body.classList.contains('auto-playing')) return;
    var overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.style.display = show ? 'flex' : 'none';
}

/**
 * Alterna a visualização da lista completa de intervalos
 */
function toggleFullIntervals() {
    const wrapper = document.getElementById('fullIntervalsWrapper');
    const btn = document.getElementById('toggleIntervals');
    const isHidden = wrapper.style.display === 'none';

    wrapper.style.display = isHidden ? 'block' : 'none';
    btn.querySelector('span').textContent = isHidden ? 'Ocultar lista completa' : 'Ver lista completa';
    btn.querySelector('.arrow').style.transform = isHidden ? 'rotate(180deg)' : 'rotate(0)';
}
/**
 * Alterna a visibilidade da tabela de premiações
 */
function togglePrizesTable() {
    const wrapper = document.getElementById('prizesTableWrapper');
    const btn = document.getElementById('togglePrizesBtn');
    const isHidden = wrapper.style.display === 'none';

    wrapper.style.display = isHidden ? 'block' : 'none';

    btn.querySelector('.text').textContent = isHidden ? 'Ocultar Tabela' : 'Mostrar Tabela';
    btn.querySelector('.icon').textContent = isHidden ? '👁️' : '🙈';
}

/**
 * Aplica o filtro de acertos na tabela de premiações
 */
function applyPrizesFilter() {
    if (!currentResults || !currentResults.premiacoes) return;

    const checkboxes = document.querySelectorAll('.filter-checkboxes input:checked');
    const selectedHits = Array.from(checkboxes).map(cb => parseInt(cb.value));

    displayPrizesTable(currentResults.premiacoes, selectedHits);

    // Se a tabela estiver oculta, mostrar automaticamente ao filtrar
    const wrapper = document.getElementById('prizesTableWrapper');
    if (wrapper.style.display === 'none') {
        togglePrizesTable();
    }
}

window.togglePrizesTable = togglePrizesTable;
window.applyPrizesFilter = applyPrizesFilter;
window.toggleFullIntervals = toggleFullIntervals;

// Função global para uso no onclick do HTML
/**
 * Salva uma aposta de 14 ou 15 pontos no SQLite via API
 */
async function salvarApostaVencedora(numeros, stats) {
    try {
        const response = await fetch(apiUrl('/api/salvar_vencedora'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                numeros: numeros,
                acertos_14: stats.distribuicao_acertos[14] || 0,
                acertos_15: stats.distribuicao_acertos[15] || 0,
                total_ganho: stats.total_ganho
            })
        });

        const data = await response.json();

        if (data.status === 'sucesso') {
            if (!document.body.classList.contains('auto-playing')) {
                showToast(`🚀 ${data.msg}`, 'success');
                loadEliteHistory(); // Atualizar visualmente a lista
            }
            return true;
        } else if (data.status === 'existente') {
            console.log('Aposta já existente no banco.');
            return true;
        }
        return false;
    } catch (error) {
        console.error('Erro ao salvar no histórico de elite:', error);
        return false;
    }
}

/**
 * Carrega e exibe a lista de apostas de elite do banco de dados
 */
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
            cachedEliteHistory = history; // Salvar para filtros rápidos
        }

        if (history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Nenhum registro elite encontrado para estes filtros...</td></tr>';
            return;
        }

        tbody.innerHTML = '';
        history.forEach(item => {
            const row = document.createElement('tr');
            const dataFmt = new Date(item.data.replace(' ', 'T')).toLocaleString('pt-BR');

            const numbersHtml = item.numeros.map(n =>
                `<span class="elite-number">${n.toString().padStart(2, '0')}</span>`
            ).join('');

            row.innerHTML = `
                <td><div class="elite-numbers-wrap">${numbersHtml}</div></td>
                <td class="text-center"><strong>${item.acertos_14}</strong></td>
                <td class="text-center"><strong>${item.acertos_15}</strong></td>
                <td class="text-success"><strong>${formatCurrency(item.total_ganho)}</strong></td>
                <td class="text-muted" style="font-size: 0.8rem">${dataFmt}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" onclick='selectBetFromElite(${JSON.stringify(item.numeros)})'>
                        Usar Jogo
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    } catch (error) {
        console.error('Erro ao carregar histórico:', error);
    }
}

/**
 * Seleciona um jogo do histórico para o volante
 */
function selectBetFromElite(numbers) {
    selectedNumbers = new Set(numbers);

    // Atualizar UI do volante
    document.querySelectorAll('.wheel-number').forEach(el => {
        const num = parseInt(el.dataset.number);
        if (selectedNumbers.has(num)) {
            el.classList.add('selected');
        } else {
            el.classList.remove('selected');
        }
    });

    updateSelectedCount();
    showToast('Aposta carregada no volante! Clique em Conferir.', 'info');

    // Scroll suave para o topo
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Exibe notificação personalizada
 */
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;

    setTimeout(() => {
        toast.className = 'toast';
    }, 4000);
}

/**
 * Exporta as apostas de elite nos formatos selecionados
 */
function exportElite(format) {
    const checkboxes = document.querySelectorAll('.elite-filters input:checked');
    const selectedHits = Array.from(checkboxes).map(cb => cb.value);

    // Fallback: se nada selecionado, usar 14 (mínimo)
    const minHits = selectedHits.includes('15') && !selectedHits.includes('14') ? '15' : '14';

    const url = `/api/vencedoras/exportar?formato=${format}&min_acertos=${minHits}`;

    // Iniciar download
    window.location.href = apiUrl(url);
    showToast(`Iniciando download exportação ${format.toUpperCase()}...`, 'info');
}

/**
 * Aplica o filtro de acertos na tabela de elite
 */
function applyEliteFilter() {
    if (!cachedEliteHistory) return;

    const checkboxes = document.querySelectorAll('.elite-filters input:checked');
    const selectedValues = Array.from(checkboxes).map(cb => parseInt(cb.value));

    const filtered = cachedEliteHistory.filter(item => {
        const has14 = item.acertos_14 > 0;
        const has15 = item.acertos_15 > 0;

        if (selectedValues.includes(14) && selectedValues.includes(15)) return has14 || has15;
        if (selectedValues.includes(14)) return has14 && !has15; // Apenas 14
        if (selectedValues.includes(15)) return has15;
        return false;
    });

    loadEliteHistory(filtered);
}

window.applyEliteFilter = applyEliteFilter;
window.exportElite = exportElite;
window.selectBetFromElite = selectBetFromElite;
window.conferirAposta = conferirAposta;
window.limparSelecao = limparSelecao;
const PLAY_TARGET = REQUIRED_NUMBERS;

window.LotoCheckWheelConfig = {
    min: MIN_NUM,
    max: MAX_NUM,
    drawn: 15,
    signalHits: [14, 15],
    jackpotOdds: 3268760,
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
