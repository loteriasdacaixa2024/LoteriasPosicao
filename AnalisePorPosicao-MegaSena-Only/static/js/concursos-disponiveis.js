/**
 * Aba Concursos Disponíveis — pasta conferencia_apostas + banco Mega-Sena
 */
(function (global) {
    const API = '/central-conferencias/api/conferencia-apostas';
    const ENVIO_GERACAO_KEY = 'gp_envio_conferencia';
    let concursosDisponiveis = [];
    let concursosSelecionados = [];
    let resultadosProcessamento = {};
    let _inicializado = false;
    let concursoConfirmado = 0;

    function el(id) { return document.getElementById(id); }

    function mostrarErro(msg) {
        el('cdErrorState').style.display = 'block';
        el('cdErrorMessage').textContent = msg;
    }

    function esconderEstados() {
        el('cdLoading').style.display = 'none';
        el('cdLista').style.display = 'none';
        el('cdEmpty').style.display = 'none';
        el('cdErrorState').style.display = 'none';
    }

    async function carregarConcursos() {
        esconderEstados();
        el('cdLoading').style.display = 'block';
        concursosSelecionados = [];

        try {
            const r = await fetch(`${API}/concursos-disponiveis`);
            const data = await r.json();
            el('cdLoading').style.display = 'none';

            if (!data.sucesso) {
                mostrarErro(data.mensagem || 'Erro ao listar concursos');
                return;
            }

            concursosDisponiveis = data.concursos || [];
            if (concursosDisponiveis.length === 0) {
                el('cdEmpty').style.display = 'block';
                return;
            }

            renderizarGrid();
            el('cdEmpty').style.display = 'none';
            el('cdLista').style.display = 'block';
        } catch (e) {
            el('cdLoading').style.display = 'none';
            mostrarErro('Erro de conexão: ' + e.message);
        }
    }

    function renderizarGrid() {
        const container = el('cdContainer');
        const totalBadge = el('cdTotalBadge');
        if (!container) return;

        totalBadge.textContent = `${concursosDisponiveis.length} concurso(s) encontrado(s)`;
        container.innerHTML = '';

        concursosDisponiveis.forEach(c => {
            const podeProcessar = c.resultado_disponivel && c.tem_json;
            const statusBadge = c.resultado_disponivel
                ? '<span class="badge bg-success"><i class="fas fa-check"></i> Resultado no banco</span>'
                : '<span class="badge bg-warning text-dark"><i class="fas fa-exclamation"></i> Sem resultado no banco</span>';

            const fonte = c.tem_json
                ? `<i class="fas fa-file-code text-info"></i> JSON · ${c.total_apostas} aposta(s)`
                : `<i class="fas fa-images text-secondary"></i> ${c.total_screenshots} screenshot(s)`;

            const dezenasBanco = c.dezenas_banco?.length
                ? `<div class="small mt-2"><strong>Sorteadas:</strong> <span class="font-monospace">${c.dezenas_banco.join(' ')}</span></div>`
                : '';

            const col = document.createElement('div');
            col.className = 'col-md-6 col-lg-4';
            col.innerHTML = `
                <div class="card h-100 cd-card ${podeProcessar ? '' : 'opacity-75'}">
                    <div class="card-body">
                        <div class="form-check">
                            <input class="form-check-input cd-checkbox" type="checkbox"
                                value="${c.numero_concurso}" id="cd-c-${c.numero_concurso}"
                                ${podeProcessar ? '' : 'disabled'}>
                            <label class="form-check-label w-100" for="cd-c-${c.numero_concurso}">
                                <h6 class="mb-1 fw-bold text-success">Concurso ${c.numero_concurso}</h6>
                                <small class="text-muted d-block">${fonte}</small>
                                ${c.data_sorteio ? `<small class="text-muted d-block">${c.data_sorteio}</small>` : ''}
                                ${dezenasBanco}
                                <div class="mt-2">${statusBadge}</div>
                            </label>
                        </div>
                    </div>
                </div>`;
            container.appendChild(col);
        });

        container.querySelectorAll('.cd-checkbox').forEach(cb => {
            cb.addEventListener('change', atualizarSelecao);
        });
        atualizarSelecao();
    }

    function selecionarTodos(flag) {
        document.querySelectorAll('.cd-checkbox:not(:disabled)').forEach(cb => {
            cb.checked = flag;
        });
        atualizarSelecao();
    }

    function atualizarSelecao() {
        concursosSelecionados = Array.from(document.querySelectorAll('.cd-checkbox:checked'))
            .map(cb => parseInt(cb.value, 10));
        const disabled = concursosSelecionados.length === 0;
        el('cdBtnProcessar').disabled = disabled;
        if (el('cdBtnProcessarTopo')) el('cdBtnProcessarTopo').disabled = disabled;
    }

    async function processarSelecionados() {
        if (!concursosSelecionados.length) return;

        el('cdCardProgresso').style.display = 'block';
        const totalProc = concursosSelecionados.length;
        el('cdProgressoItems').innerHTML = `
            <div class="small mb-2">
                <div class="d-flex justify-content-between mb-1">
                    <span>Processando ${totalProc} concurso(s)...</span>
                    <span id="cdProgPct">0%</span>
                </div>
                <div class="progress" style="height:12px;background:var(--ms-90,#d4f7e9);">
                    <div class="progress-bar progress-bar-striped progress-bar-animated"
                         id="cdProgBar" role="progressbar" style="width:0%;background:var(--ms-35,#1b9a67);"></div>
                </div>
            </div>`;
        resultadosProcessamento = {};

        for (let i = 0; i < concursosSelecionados.length; i++) {
            const num = concursosSelecionados[i];
            await processarUm(num, i + 1, totalProc);
            const pct = Math.round(((i + 1) / totalProc) * 100);
            const bar = el('cdProgBar');
            const lbl = el('cdProgPct');
            if (bar) bar.style.width = pct + '%';
            if (lbl) lbl.textContent = pct + '%';
        }

        if (window.ConferenciaResultadosUI) {
            ConferenciaResultadosUI.mostrarResultados(resultadosProcessamento);
        }
    }

    async function processarUm(concurso, index, total) {
        const itemId = `cd-prog-${concurso}`;
        el('cdProgressoItems').insertAdjacentHTML('beforeend', `
            <div class="card mb-2" id="${itemId}">
                <div class="card-body py-2 small">
                    <strong>Concurso ${concurso}</strong>
                    <span class="badge bg-primary ms-2">${index}/${total}</span>
                    <div class="text-muted mt-1" id="${itemId}-status">Conferindo apostas...</div>
                </div>
            </div>`);

        const statusEl = el(`${itemId}-status`);
        try {
            const r = await fetch(`${API}/processar/${concurso}`, { method: 'POST' });
            const data = await r.json();
            if (data.sucesso) {
                resultadosProcessamento[concurso] = data;
                statusEl.innerHTML = `<span class="text-success"><i class="fas fa-check-circle"></i> OK — `
                    + `${data.resumo.quadras} quadra(s), ${data.resumo.quinas} quina(s), `
                    + `${data.resumo.senas} sena(s) · ${data.resumo.total_apostas_validas} apostas</span>`;
            } else {
                statusEl.innerHTML = `<span class="text-danger"><i class="fas fa-times-circle"></i> ${data.mensagem || 'Erro'}</span>`;
            }
        } catch (e) {
            statusEl.innerHTML = `<span class="text-danger">Erro: ${e.message}</span>`;
        }
    }

    function definirStatusSalvar(texto, ok) {
        const status = el('cdSalvarStatus');
        if (!status) return;
        status.textContent = texto || '';
        status.className = 'small ' + (ok ? 'text-success' : 'text-danger');
    }

    async function sugerirProximoConcurso() {
        const input = el('cdNumeroNovo');
        const hint = el('cdHintProximo');
        if (!input) return;
        try {
            const r = await fetch('/central-conferencias/api/proximo-concurso');
            const data = await r.json();
            if (!data.sucesso || !data.proximo_concurso) {
                if (hint) hint.textContent = data.erro || 'Não foi possível sugerir o próximo concurso.';
                return;
            }
            if (!concursoConfirmado && !input.value) input.value = data.proximo_concurso;
            if (hint) {
                hint.textContent = `Último no banco: ${data.ultimo_concurso_banco}. Próximo sugerido: ${data.proximo_concurso}.`;
            }
        } catch (e) {
            if (hint) hint.textContent = 'Não foi possível consultar o próximo concurso.';
        }
    }

    async function postSalvarApostas(substituir) {
        const numero = parseInt(el('cdNumeroNovo')?.value, 10);
        const texto = (el('cdTextoApostas')?.value || '').trim();
        const r = await fetch(`${API}/salvar`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ concurso: numero, texto, substituir: !!substituir })
        });
        const bruto = await r.text();
        try {
            return JSON.parse(bruto);
        } catch (e) {
            throw new Error(`O servidor respondeu ${r.status}.`);
        }
    }

    async function salvarApostas() {
        const btn = el('cdBtnSalvarApostas');
        const numero = parseInt(el('cdNumeroNovo')?.value, 10);
        const texto = (el('cdTextoApostas')?.value || '').trim();
        if (!numero) {
            definirStatusSalvar('Informe o número do concurso.', false);
            return;
        }
        if (!texto) {
            definirStatusSalvar('Cole as apostas, uma por linha.', false);
            return;
        }
        if (btn) btn.disabled = true;
        definirStatusSalvar('Gravando...', true);
        try {
            let data = await postSalvarApostas(false);
            if (data.ja_existe) {
                const ok = window.confirm(data.mensagem || `Substituir as apostas do concurso ${numero}?`);
                if (!ok) {
                    definirStatusSalvar('Nada foi alterado.', false);
                    return;
                }
                data = await postSalvarApostas(true);
            }
            if (!data.sucesso) {
                const extra = (data.erros || []).slice(1, 4).join(' ');
                definirStatusSalvar((data.mensagem || 'Não foi possível gravar.') + (extra ? ' ' + extra : ''), false);
                return;
            }
            const avisos = (data.avisos || []).slice(0, 3).join(' ');
            definirStatusSalvar(data.mensagem + (avisos ? ' ' + avisos : ''), true);
            await carregarConcursos();
        } catch (e) {
            definirStatusSalvar(e.message || 'Erro ao gravar.', false);
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    function lerEnvioGeracao() {
        let bruto = '';
        try {
            bruto = sessionStorage.getItem(ENVIO_GERACAO_KEY) || '';
            if (!bruto) return null;
            sessionStorage.removeItem(ENVIO_GERACAO_KEY);
            const dados = JSON.parse(bruto);
            const concurso = parseInt(dados && dados.concurso, 10);
            const linhas = Array.isArray(dados && dados.linhas)
                ? dados.linhas.map(linha => String(linha).trim()).filter(Boolean)
                : [];
            if (!concurso || !linhas.length) return null;
            return { concurso, linhas };
        } catch (e) {
            if (bruto) {
                try { sessionStorage.setItem(ENVIO_GERACAO_KEY, bruto); } catch (err) { /* a página segue sem o envio */ }
            }
            return null;
        }
    }

    function guardarEnvioGeracao(envio) {
        try {
            sessionStorage.setItem(ENVIO_GERACAO_KEY, JSON.stringify({
                concurso: envio.concurso,
                linhas: envio.linhas,
                origem: 'geracao_padrao'
            }));
        } catch (e) { /* sem o rascunho, a mensagem na página explica o que faltou */ }
    }

    function confirmarNumeroConcurso() {
        const n = parseInt(el('cdNumeroNovo')?.value, 10);
        concursoConfirmado = Number.isFinite(n) && n > 0 ? n : 0;
        return concursoConfirmado;
    }

    async function consumirEnvioGeracao() {
        const envio = lerEnvioGeracao();
        if (!envio) return;
        const input = el('cdNumeroNovo');
        const ta = el('cdTextoApostas');
        const btn = el('cdBtnSalvarApostas');
        if (!input || !ta || !btn) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar('Não encontrei a seção de apostas para receber a geração.', false);
            return;
        }
        input.value = String(envio.concurso);
        input.dispatchEvent(new KeyboardEvent('keydown', {
            key: 'Enter',
            code: 'Enter',
            bubbles: true,
            cancelable: true
        }));
        if (confirmarNumeroConcurso() !== envio.concurso) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar(`O concurso ${envio.concurso} não foi confirmado. As apostas geradas continuam guardadas.`, false);
            return;
        }
        await new Promise(resolve => setTimeout(resolve, 0));
        if (parseInt(input.value, 10) !== envio.concurso) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar(`O concurso ${envio.concurso} mudou antes das apostas entrarem. Nada foi gravado.`, false);
            return;
        }
        const atuais = String(ta.value || '').split(/\n/).map(s => s.trim()).filter(Boolean);
        const vistas = new Set(atuais);
        const novas = [];
        envio.linhas.forEach(linha => {
            const limpa = String(linha).trim().replace(/\s+/g, ' ');
            if (!limpa || vistas.has(limpa)) return;
            vistas.add(limpa);
            novas.push(limpa);
        });
        if (!novas.length) {
            definirStatusSalvar(`As ${envio.linhas.length} apostas geradas já estavam no concurso ${envio.concurso}.`, true);
            return;
        }
        ta.value = atuais.concat(novas).join('\n');
        definirStatusSalvar(`Concurso ${envio.concurso} confirmado. Inserindo ${novas.length} aposta(s).`, true);
        btn.click();
    }

    const EXTENSOES_ARQUIVO = ['.txt', '.csv', '.docx', '.doc', '.xlsx', '.xls', '.pdf'];
    const MAX_ARQUIVO_BYTES = 8 * 1024 * 1024;
    let arquivosFila = [];
    let arquivosSeq = 0;
    let processandoArquivos = false;

    function extensaoNome(nome) {
        const texto = String(nome || '').toLowerCase();
        const ponto = texto.lastIndexOf('.');
        return ponto >= 0 ? texto.slice(ponto) : '';
    }

    function definirStatusArquivos(texto, ok) {
        const status = el('cdArquivosStatus');
        if (!status) return;
        status.hidden = !texto;
        status.textContent = texto || '';
        status.className = 'small cd-arquivos-status ' + (ok ? 'text-success' : 'text-danger');
    }

    function renderArquivosFila() {
        const box = el('cdArquivosLista');
        if (!box) return;
        if (!arquivosFila.length) {
            box.hidden = true;
            box.innerHTML = '';
            return;
        }
        box.hidden = false;
        box.innerHTML = arquivosFila.map(item => `
            <div class="cd-arquivo-item">
                <span class="cd-arquivo-nome" title="${String(item.nome || '').replace(/"/g, '&quot;')}">${String(item.nome || '').replace(/</g, '&lt;')}</span>
                <span class="text-muted">${String(item.estado || '').replace(/</g, '&lt;')}</span>
            </div>`).join('');
    }

    function receberArquivos(lista) {
        const arquivos = Array.from(lista || []);
        if (!arquivos.length) return;
        const emLeitura = new Set(
            arquivosFila
                .filter(item => item.estado === 'aguardando' || item.estado === 'lendo')
                .map(item => item.chave)
        );
        let ignorados = 0;
        arquivos.forEach(arquivo => {
            const ext = extensaoNome(arquivo.name);
            const chave = `${arquivo.name}|${arquivo.size}|${arquivo.lastModified}`;
            if (!EXTENSOES_ARQUIVO.includes(ext) || !arquivo.size || arquivo.size > MAX_ARQUIVO_BYTES) {
                arquivosFila.push({
                    id: ++arquivosSeq,
                    nome: arquivo.name || 'arquivo',
                    chave,
                    arquivo: null,
                    estado: !EXTENSOES_ARQUIVO.includes(ext)
                        ? 'formato não suportado'
                        : (!arquivo.size ? 'arquivo vazio' : 'acima de 8 MB')
                });
                return;
            }
            if (emLeitura.has(chave)) {
                ignorados += 1;
                return;
            }
            arquivosFila = arquivosFila.filter(item => item.chave !== chave);
            emLeitura.add(chave);
            arquivosFila.push({
                id: ++arquivosSeq,
                nome: arquivo.name,
                chave,
                arquivo,
                estado: 'aguardando'
            });
        });
        renderArquivosFila();
        if (ignorados) {
            definirStatusArquivos(`${ignorados} arquivo(s) repetido(s) nesta seleção foram ignorados.`, false);
        }
        processarFilaArquivos();
    }

    async function processarFilaArquivos() {
        if (processandoArquivos) return;
        processandoArquivos = true;
        let incluidas = 0;
        let falhas = 0;
        try {
            for (const item of arquivosFila) {
                if (item.estado !== 'aguardando' || !item.arquivo) continue;
                item.estado = 'lendo';
                renderArquivosFila();
                definirStatusArquivos(`Lendo ${item.nome}...`, true);
                try {
                    const corpo = new FormData();
                    corpo.append('file', item.arquivo, item.nome);
                    const r = await fetch(`${API}/extrair-arquivo`, { method: 'POST', body: corpo });
                    const data = await r.json();
                    if (!data.sucesso) {
                        item.estado = data.mensagem || 'falha na leitura';
                        falhas += 1;
                        continue;
                    }
                    const novas = String(data.texto || '').split(/\n/).map(s => s.trim()).filter(Boolean);
                    if (!novas.length) {
                        item.estado = 'nenhuma aposta identificável';
                        falhas += 1;
                        continue;
                    }
                    const ta = el('cdTextoApostas');
                    const atuais = String(ta?.value || '').split(/\n/).map(s => s.trim()).filter(Boolean);
                    const vistas = new Set(atuais);
                    const acrescentar = novas.filter(linha => !vistas.has(linha));
                    if (ta) ta.value = atuais.concat(acrescentar).join('\n');
                    item.estado = 'recebido';
                    incluidas += acrescentar.length;
                } catch (e) {
                    item.estado = 'falha na leitura';
                    falhas += 1;
                }
            }
        } finally {
            processandoArquivos = false;
            renderArquivosFila();
            if (incluidas && !falhas) {
                definirStatusArquivos(`${incluidas} aposta(s) foram para o campo. Clique em Salvar na pasta para gravar.`, true);
            } else if (incluidas) {
                definirStatusArquivos(`${incluidas} aposta(s) foram para o campo. Algum arquivo não pôde ser lido. Depois clique em Salvar na pasta.`, false);
            } else if (falhas) {
                definirStatusArquivos('Nenhuma aposta foi incluída. Confira a mensagem de cada arquivo.', false);
            }
            if (arquivosFila.some(item => item.estado === 'aguardando')) processarFilaArquivos();
        }
    }

    function bindEntradaArquivos() {
        const zona = el('cdDropZone');
        const input = el('cdArquivoInput');
        const botao = el('cdBtnSelecionarArquivos');
        const area = el('cdRegistrarApostas');
        if (!zona || !input) return;
        const abrir = () => input.click();
        botao?.addEventListener('click', (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            abrir();
        });
        zona.addEventListener('click', (ev) => {
            if (ev.target.closest('#cdBtnSelecionarArquivos')) return;
            abrir();
        });
        zona.addEventListener('keydown', (ev) => {
            if (ev.key === 'Enter' || ev.key === ' ') {
                ev.preventDefault();
                abrir();
            }
        });
        input.addEventListener('change', () => {
            receberArquivos(input.files);
            input.value = '';
        });
        const marcar = (ativo) => zona.classList.toggle('cd-drop-ativo', !!ativo);
        ['dragenter', 'dragover'].forEach(nome => {
            (area || zona).addEventListener(nome, (ev) => {
                ev.preventDefault();
                marcar(true);
            });
        });
        ['dragleave', 'drop'].forEach(nome => {
            (area || zona).addEventListener(nome, (ev) => {
                ev.preventDefault();
                if (nome === 'dragleave' && area && area.contains(ev.relatedTarget)) return;
                marcar(false);
            });
        });
        (area || zona).addEventListener('drop', (ev) => {
            receberArquivos(ev.dataTransfer?.files);
        });
    }

    function bindEvents() {
        el('cdNumeroNovo')?.addEventListener('keydown', (ev) => {
            if (ev.key !== 'Enter') return;
            ev.preventDefault();
            confirmarNumeroConcurso();
        });
        bindEntradaArquivos();
        el('cdSelecionarTodos')?.addEventListener('change', e => selecionarTodos(e.target.checked));
        el('cdBtnSalvarApostas')?.addEventListener('click', salvarApostas);
        el('cdBtnProcessar')?.addEventListener('click', processarSelecionados);
        el('cdBtnProcessarTopo')?.addEventListener('click', processarSelecionados);
        el('cdBtnRecarregar')?.addEventListener('click', carregarConcursos);
        el('cdBtnRecarregarTopo')?.addEventListener('click', carregarConcursos);
    }

    function init() {
        if (_inicializado) {
            carregarConcursos();
            return;
        }
        _inicializado = true;
        bindEvents();
        consumirEnvioGeracao();
        sugerirProximoConcurso();
        carregarConcursos();
    }

    global.ConcursosDisponiveis = { init, recarregar: carregarConcursos };
})(window);
