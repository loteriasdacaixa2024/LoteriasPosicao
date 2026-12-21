/**
 * Aba Concursos Disponíveis — pasta conferencia_apostas + banco Mega-Sena
 */
(function (global) {
    const API = '/central-conferencias/api/conferencia-apostas';
    const ESCOPO_PESQUISA_KEY = 'cd-escopo-pesquisa';
    const ENVIO_GERACAO_KEY = 'gp_envio_conferencia';
    let concursosDisponiveis = [];
    let concursosSelecionados = [];
    let apostaCarregada = { numero: null, texto: '', existe: false };
    let baseSalvaNoEditor = false;
    let cargaSeq = 0;
    let cargaTimer = null;
    let listaSilenciosa = false;
    let ultimoCheck = null;
    let resultadosProcessamento = {};
    let _inicializado = false;
    let _cacheListaCompleta = null;

    function _fmtMoeda(v) {
        const n = Number(v) || 0;
        const partes = Math.abs(n).toFixed(2).split('.');
        const inteiro = partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, '.');
        return (n < 0 ? '-R$ ' : 'R$ ') + inteiro + ',' + partes[1];
    }

    function aplicarEscopoLocal(data, escopo, concursoEspecifico) {
        const lista = data.concursos || [];
        if (escopo === 'ultimo') {
            // Maior pasta sempre; se ela não tem resultado, inclui o último conferível.
            const porNumero = new Map(lista.map(c => [Number(c.numero_concurso), c]));
            const ultimoPasta = data.ultimo_pasta != null
                ? Number(data.ultimo_pasta)
                : (lista[0] ? Number(lista[0].numero_concurso) : null);
            const ultimoConf = data.ultimo_conferivel != null
                ? Number(data.ultimo_conferivel)
                : (data.ultimo_apurado != null ? Number(data.ultimo_apurado) : null);
            const concursos = [];
            if (ultimoPasta != null && porNumero.has(ultimoPasta)) {
                concursos.push(porNumero.get(ultimoPasta));
            }
            if (ultimoConf != null && ultimoConf !== ultimoPasta && porNumero.has(ultimoConf)) {
                concursos.push(porNumero.get(ultimoConf));
            }
            if (!concursos.length && lista[0]) concursos.push(lista[0]);
            let mensagem = null;
            if (!concursos.length) {
                mensagem = 'Nenhuma pasta de concurso foi encontrada.';
            } else if (ultimoPasta != null && ultimoConf != null && ultimoPasta !== ultimoConf) {
                mensagem = `Pasta mais recente: ${ultimoPasta} (ainda sem resultado no banco). Último conferível: ${ultimoConf}.`;
                if (data.ultimo_banco != null) mensagem += ` Banco vai até ${data.ultimo_banco}.`;
            }
            return {
                ...data,
                escopo: 'ultimo',
                concursos,
                total: concursos.length,
                ultimo_apurado: ultimoConf,
                ultimo_conferivel: ultimoConf,
                ultimo_pasta: ultimoPasta,
                mensagem
            };
        }
        if (escopo === 'especifico') {
            const n = parseInt(concursoEspecifico, 10);
            const concursos = lista.filter(c => Number(c.numero_concurso) === n);
            return {
                ...data,
                escopo: 'especifico',
                concurso: n,
                concursos,
                total: concursos.length,
                mensagem: concursos.length ? null : `A pasta do concurso ${n} não foi encontrada.`
            };
        }
        return { ...data, escopo: 'todos', total: data.total || lista.length };
    }

    function obterEscopo() {
        const valor = el('cdEscopo') ? el('cdEscopo').value : 'ultimo';
        return ['todos', 'especifico', 'ultimo'].includes(valor) ? valor : 'ultimo';
    }

    function atualizarUiEscopo() {
        const escopo = obterEscopo();
        const grupo = el('cdGrupoEspecifico');
        const hint = el('cdHintEscopo');
        if (grupo) grupo.style.display = escopo === 'especifico' ? '' : 'none';
        if (!hint) return;
        if (escopo === 'ultimo') {
            hint.textContent = 'Varre a pasta mais recente (maior número). Se ainda não houver resultado no banco, também mostra o último concurso conferível.';
        } else if (escopo === 'especifico') {
            hint.textContent = 'Abre só a pasta do concurso escolhido.';
        } else {
            hint.textContent = 'Lê o apostas.json de cada pasta. Fica mais lento conforme a quantidade de concursos.';
        }
    }

    function salvarEscopo() {
        try {
            sessionStorage.setItem(ESCOPO_PESQUISA_KEY, JSON.stringify({
                escopo: obterEscopo(),
                concurso: el('cdSelectEspecifico')?.value || ''
            }));
        } catch (e) { /* armazenamento indisponível */ }
    }

    function restaurarEscopo() {
        try {
            const raw = sessionStorage.getItem(ESCOPO_PESQUISA_KEY);
            if (raw) {
                const data = JSON.parse(raw);
                const sel = el('cdEscopo');
                if (sel && ['todos', 'especifico', 'ultimo'].includes(data.escopo)) {
                    sel.value = data.escopo;
                }
                const concurso = el('cdSelectEspecifico');
                if (concurso && data.concurso) concurso.dataset.preferido = String(data.concurso);
            }
        } catch (e) { /* ignora preferência inválida */ }
        atualizarUiEscopo();
    }

    function preencherSelectEspecifico(concursos) {
        const select = el('cdSelectEspecifico');
        if (!select) return;
        const preferido = select.dataset.preferido || select.value;
        select.innerHTML = '<option value="">Selecione o concurso...</option>';
        (concursos || []).forEach(concurso => {
            const opt = document.createElement('option');
            opt.value = concurso.numero_concurso;
            const dataStr = concurso.data_sorteio ? ` (${concurso.data_sorteio})` : '';
            const marca = concurso.resultado_disponivel ? '' : ' — sem resultado';
            opt.textContent = `Concurso ${concurso.numero_concurso}${dataStr}${marca}`;
            select.appendChild(opt);
        });
        if (preferido) select.value = preferido;
    }

    function carregarIndice() {
        return fetch(`${API}/concursos-disponiveis?escopo=indice`)
            .then(r => r.json())
            .then(data => {
                if (!data.sucesso) return;
                preencherSelectEspecifico(data.concursos || []);
                if (data.escopo !== 'indice') _cacheListaCompleta = data;
            })
            .catch(err => console.warn('Índice de concursos:', err));
    }

    function textoResumoEscopo(data) {
        const escopo = data.escopo || obterEscopo();
        if (escopo === 'ultimo') {
            if (data.mensagem) return data.mensagem;
            const n = data.ultimo_pasta || data.ultimo_conferivel || data.ultimo_apurado
                || (data.concursos && data.concursos[0] && data.concursos[0].numero_concurso);
            return n
                ? `Pesquisa limitada ao último concurso da pasta: ${n}.`
                : 'Nenhuma pasta de concurso encontrada.';
        }
        if (escopo === 'especifico') {
            const n = data.concurso || el('cdSelectEspecifico')?.value;
            return `Pesquisa limitada ao concurso ${n}.`;
        }
        return `Pesquisa em todos os concursos (${data.total || (data.concursos || []).length}). O apostas.json de cada pasta foi lido.`;
    }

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
        const escopo = obterEscopo();
        const concursoEspecifico = el('cdSelectEspecifico')?.value || '';
        if (escopo === 'especifico' && !concursoEspecifico) {
            esconderEstados();
            mostrarErro('Escolha o concurso antes de pesquisar.');
            return;
        }

        esconderEstados();
        el('cdLoading').style.display = 'block';
        const loadingTexto = el('cdLoading')?.querySelector('p');
        if (loadingTexto) {
            loadingTexto.textContent = escopo === 'todos'
                ? 'Lendo o apostas.json de todos os concursos...'
                : (escopo === 'especifico'
                    ? `Lendo o concurso ${concursoEspecifico}...`
                    : 'Varrendo a pasta pelo concurso mais recente...');
        }
        concursosSelecionados = [];
        salvarEscopo();

        const params = new URLSearchParams({ escopo });
        if (escopo === 'especifico') params.set('concurso', concursoEspecifico);
        const timeoutMs = escopo === 'todos' ? 120000 : 30000;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

        try {
            let data;
            if (_cacheListaCompleta && escopo !== 'todos') {
                data = aplicarEscopoLocal(_cacheListaCompleta, escopo, concursoEspecifico);
                _cacheListaCompleta = null;
            } else {
                const r = await fetch(`${API}/concursos-disponiveis?${params.toString()}`, { signal: controller.signal });
                data = await r.json();
                if (data.sucesso && !data.escopo) {
                    data = aplicarEscopoLocal(data, escopo, concursoEspecifico);
                }
            }
            el('cdLoading').style.display = 'none';

            if (!data.sucesso) {
                mostrarErro(data.mensagem || 'Erro ao listar concursos');
                return;
            }

            concursosDisponiveis = data.concursos || [];
            if (concursosDisponiveis.length === 0) {
                const emptyMsg = el('cdEmpty')?.querySelector('p');
                if (emptyMsg && data.mensagem) emptyMsg.textContent = data.mensagem;
                el('cdEmpty').style.display = 'block';
                return;
            }

            renderizarGrid();
            // No escopo "último", pré-seleciona o mais recente que já dá para conferir.
            if (escopo === 'ultimo') {
                const conferivel = concursosDisponiveis.find(c => c.resultado_disponivel && c.tem_json)
                    || concursosDisponiveis.find(c => c.resultado_disponivel);
                if (conferivel) {
                    const cb = el(`cd-c-${conferivel.numero_concurso}`);
                    if (cb && !cb.disabled) {
                        cb.checked = true;
                        atualizarSelecao();
                    }
                }
            }
            const resumo = el('cdResumoEscopo');
            if (resumo) {
                resumo.style.display = 'block';
                resumo.textContent = textoResumoEscopo(data);
                resumo.className = data.mensagem && data.ultimo_pasta !== data.ultimo_conferivel
                    ? 'alert alert-warning py-2 small mb-3'
                    : 'alert alert-secondary py-2 small mb-3';
            }
            el('cdEmpty').style.display = 'none';
            el('cdLista').style.display = 'block';
        } catch (e) {
            el('cdLoading').style.display = 'none';
            const segundos = Math.round(timeoutMs / 1000);
            const msg = e.name === 'AbortError'
                ? `Tempo esgotado ao carregar concursos (${segundos}s). Tente Recarregar.`
                : ('Erro de conexão: ' + e.message);
            mostrarErro(msg);
        } finally {
            clearTimeout(timeoutId);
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
                ? `<i class="fas fa-file-code text-info"></i> JSON · ${c.total_apostas || 0} aposta(s)`
                : `<i class="fas fa-images text-secondary"></i> ${c.total_screenshots || 0} screenshot(s)`;

            const dezenasBanco = c.dezenas_banco?.length
                ? `<div class="small mt-2"><strong>Sorteadas:</strong> <span class="font-monospace">${c.dezenas_banco.map(n => String(n).padStart(specEnvio().pad, '0')).join(' ')}</span></div>`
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
                <div class="progress" style="height:12px;background:var(--accent-light,#fffaf0);">
                    <div class="progress-bar progress-bar-striped progress-bar-animated"
                         id="cdProgBar" role="progressbar" style="width:0%;background:var(--primary,#c08b00);"></div>
                </div>
            </div>`;
        resultadosProcessamento = {};
        const inicioMs = performance.now();

        for (let i = 0; i < concursosSelecionados.length; i++) {
            const num = concursosSelecionados[i];
            await processarUm(num, i + 1, totalProc);
            const pct = Math.round(((i + 1) / totalProc) * 100);
            const bar = el('cdProgBar');
            const lbl = el('cdProgPct');
            if (bar) bar.style.width = pct + '%';
            if (lbl) lbl.textContent = pct + '%';
        }

        const elapsedMs = performance.now() - inicioMs;
        Object.values(resultadosProcessamento).forEach(r => {
            if (r && r.sucesso) r._elapsedMs = elapsedMs;
        });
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
            const texto = await r.text();
            let data;
            try {
                data = JSON.parse(texto);
            } catch (parseErr) {
                const limpo = texto.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160);
                throw new Error(`O servidor respondeu ${r.status}${limpo ? ' — ' + limpo : ''}.`);
            }
            if (data.sucesso) {
                resultadosProcessamento[concurso] = data;
                const faixas = data.resumo.distribuicao_faixas || {};
                const partes = Object.entries(faixas)
                    .filter(([, d]) => d && d.quantidade)
                    .map(([nome, d]) => `${d.quantidade}× ${nome}`);
                const premio = partes.length ? partes.join(', ') : 'sem faixa premiada';
                statusEl.innerHTML = `<span class="text-success"><i class="fas fa-check-circle"></i> OK — `
                    + `${data.resumo.premiadas || 0} premiada(s) · ${premio} · `
                    + `${data.resumo.total_apostas_validas} apostas · investido `
                    + `${_fmtMoeda(data.resumo.total_investido)}</span>`;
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
            if (!input.value) input.value = data.proximo_concurso;
            agendarCargaApostas();
            if (hint) {
                hint.innerHTML =
                    `<span class="cd-marca cd-marca-banco">Último no banco <strong>${data.ultimo_concurso_banco}</strong></span>` +
                    `<span class="cd-marca cd-marca-proximo">Próximo sugerido <strong>${data.proximo_concurso}</strong></span>`;
            }
        } catch (e) {
            if (hint) hint.textContent = 'Não foi possível consultar o próximo concurso.';
        }
    }

    function numeroAtual() {
        return parseInt(el('cdNumeroNovo')?.value, 10);
    }

    function entradaPorArquivo() {
        return !!el('cdDropZone');
    }

    function linhasDe(texto) {
        return String(texto || '').split(/\n/).map(s => s.trim()).filter(Boolean);
    }

    function escAttr(valor) {
        return String(valor == null ? '' : valor)
            .replace(/&/g, '&amp;')
            .replace(/"/g, '&quot;')
            .replace(/</g, '&lt;');
    }

    function coletarLinhas(manterVazias) {
        const inputs = document.querySelectorAll('#cdLinhasApostas .cd-aposta-txt');
        if (!inputs.length) return linhasDe(el('cdTextoApostas')?.value || '');
        return Array.from(inputs)
            .map(input => input.value.trim())
            .filter(linha => manterVazias || linha);
    }

    function textoDoEditor() {
        if (entradaPorArquivo()) incorporarTextoPendente();
        const linhas = coletarLinhas(false);
        if (linhas.length) return linhas.join('\n');
        return (el('cdTextoApostas')?.value || '').trim();
    }

    function editorSujo() {
        return textoDoEditor() !== (apostaCarregada.texto || '');
    }

    function atualizarContagem(qtd) {
        const alvo = el('cdContagemApostas');
        if (!alvo) return;
        const n = Number(qtd) || 0;
        alvo.textContent = n
            ? `${n} aposta(s) no editor`
            : 'Nenhuma aposta no editor.';
    }

    function atualizarRotuloSalvar() {
        const btn = el('cdBtnSalvarApostas');
        if (!btn) return;
        const n = numeroAtual();
        const existe = baseSalvaNoEditor && apostaCarregada.existe && apostaCarregada.numero === n;
        btn.innerHTML = existe
            ? '<i class="fas fa-save"></i> Atualizar apostas'
            : '<i class="fas fa-save"></i> Salvar na pasta';
    }

    function atualizarHintSalvas() {
        const hint = el('cdHintSalvas');
        if (!hint) return;
        const n = numeroAtual();
        if (!n || apostaCarregada.numero !== n) {
            hint.textContent = '';
            return;
        }
        const qtdSalvas = linhasDe(apostaCarregada.texto).length;
        let base;
        if (apostaCarregada.existe && !baseSalvaNoEditor) {
            base = `${qtdSalvas} aposta(s) já salvas não estão neste editor. Salvar pergunta antes de substituir as apostas já gravadas.`;
        } else if (apostaCarregada.existe) {
            base = `${qtdSalvas} aposta(s) salvas neste concurso. Edite, retire ou adicione, e grave de novo.`;
        } else {
            base = 'Nenhuma aposta salva neste concurso.';
        }
        hint.textContent = editorSujo() && baseSalvaNoEditor ? `${base} Alterações ainda não gravadas.` : base;
    }

    function atualizarSelecaoApostas() {
        const boxes = Array.from(document.querySelectorAll('#cdLinhasApostas .cd-aposta-check'));
        const marcadas = boxes.filter(box => box.checked).length;
        const todas = el('cdSelTodas');
        if (todas) {
            todas.checked = boxes.length > 0 && marcadas === boxes.length;
            todas.indeterminate = marcadas > 0 && marcadas < boxes.length;
            todas.disabled = boxes.length === 0;
        }
        const btn = el('cdBtnRetirarSel');
        if (btn) {
            btn.disabled = marcadas === 0;
            btn.textContent = marcadas ? `Retirar selecionadas (${marcadas})` : 'Retirar selecionadas';
        }
    }

    function marcarTodasApostas(flag) {
        document.querySelectorAll('#cdLinhasApostas .cd-aposta-check').forEach(box => {
            box.checked = flag;
        });
        atualizarSelecaoApostas();
    }

    function retirarSelecionadas() {
        if (entradaPorArquivo()) incorporarTextoPendente();
        const marcar = new Set(
            Array.from(document.querySelectorAll('#cdLinhasApostas .cd-aposta-check:checked'))
                .map(box => Number(box.getAttribute('data-i')))
        );
        if (!marcar.size) return;
        const atuais = coletarLinhas(true).filter((_, i) => !marcar.has(i));
        ultimoCheck = null;
        aplicarLinhas(atuais, false);
    }

    function renderLista(linhas) {
        const box = el('cdLinhasApostas');
        if (!box) return;
        const itens = Array.isArray(linhas) ? linhas : [];
        ultimoCheck = null;
        if (!itens.length) {
            const vazio = entradaPorArquivo()
                ? 'Nenhuma linha. Cole no campo, envie um arquivo ou adicione uma aposta.'
                : 'Nenhuma linha. Cole no campo ou adicione uma aposta.';
            box.innerHTML = `<div class="cd-aposta-vazia">${vazio}</div>`;
            atualizarContagem(0);
            atualizarSelecaoApostas();
            atualizarHintSalvas();
            return;
        }
        box.innerHTML = itens.map((linha, i) => `
            <div class="cd-aposta-linha">
                <label class="cd-aposta-marca">
                    <input type="checkbox" class="cd-aposta-check" data-i="${i}" aria-label="Selecionar aposta ${i + 1}">
                </label>
                <span class="cd-aposta-n">${i + 1}</span>
                <input class="form-control form-control-sm font-monospace cd-aposta-txt" value="${escAttr(linha)}" aria-label="Aposta ${i + 1}">
                <button type="button" class="btn btn-outline-danger btn-sm cd-aposta-tirar" data-i="${i}">Retirar</button>
            </div>`).join('');
        atualizarContagem(itens.filter(linha => String(linha).trim()).length);
        atualizarSelecaoApostas();
        atualizarHintSalvas();
    }

    function aplicarLinhas(linhas, focarUltima) {
        const ta = el('cdTextoApostas');
        const gravadas = (linhas || []).map(linha => String(linha).trim()).filter(Boolean);
        if (ta) {
            listaSilenciosa = true;
            ta.value = entradaPorArquivo() ? '' : gravadas.join('\n');
            listaSilenciosa = false;
        }
        renderLista(linhas || []);
        if (focarUltima) {
            const inputs = document.querySelectorAll('#cdLinhasApostas .cd-aposta-txt');
            const ultimo = inputs[inputs.length - 1];
            if (ultimo) ultimo.focus();
        }
    }

    function aoEditarLinha() {
        const ta = el('cdTextoApostas');
        const linhas = coletarLinhas(true);
        if (ta && !entradaPorArquivo()) {
            listaSilenciosa = true;
            ta.value = linhas.filter(Boolean).join('\n');
            listaSilenciosa = false;
        }
        atualizarContagem(linhas.filter(Boolean).length);
        atualizarHintSalvas();
    }

    function aoColarTexto() {
        if (listaSilenciosa) return;
        renderLista(linhasDe(el('cdTextoApostas')?.value || ''));
    }

    function adicionarAposta() {
        if (entradaPorArquivo()) incorporarTextoPendente();
        const linhas = document.querySelector('#cdLinhasApostas .cd-aposta-txt')
            ? coletarLinhas(true)
            : linhasDe(el('cdTextoApostas')?.value || '');
        linhas.push('');
        aplicarLinhas(linhas, true);
    }

    function agendarCargaApostas() {
        clearTimeout(cargaTimer);
        cargaTimer = setTimeout(() => { aoMudarConcurso(); }, 400);
    }

    async function carregarApostasDoConcurso(numero) {
        const seq = ++cargaSeq;
        try {
            const r = await fetch(`${API}/ler?concurso=${encodeURIComponent(numero)}`);
            const data = await r.json();
            if (seq !== cargaSeq || numeroAtual() !== numero) return;
            if (!data.sucesso) {
                definirStatusSalvar(data.mensagem || 'Não foi possível ler as apostas salvas.', false);
                return;
            }
            const texto = (data.texto || '').trim();
            const textoNoInicio = textoDoEditor();
            const sujoNoInicio = textoNoInicio !== (apostaCarregada.texto || '');
            const mudouDurante = textoDoEditor() !== textoNoInicio;
            apostaCarregada = { numero, texto, existe: !!data.existe && !!texto };
            if (sujoNoInicio || mudouDurante) {
                baseSalvaNoEditor = false;
                atualizarRotuloSalvar();
                atualizarHintSalvas();
                if (texto) {
                    definirStatusSalvar('Este concurso já tem apostas salvas. Salvar pergunta antes de substituir.', false);
                }
                return;
            }
            baseSalvaNoEditor = true;
            const ta = el('cdTextoApostas');
            if (ta) {
                listaSilenciosa = true;
                ta.value = entradaPorArquivo() ? '' : texto;
                listaSilenciosa = false;
            }
            renderLista(linhasDe(texto));
            atualizarRotuloSalvar();
            definirStatusSalvar('', true);
        } catch (e) {
            if (seq !== cargaSeq) return;
            definirStatusSalvar('Não foi possível ler as apostas salvas.', false);
        }
    }

    async function aoMudarConcurso() {
        const numero = numeroAtual();
        if (!numero) return;
        const mudou = apostaCarregada.numero != null && apostaCarregada.numero !== numero;
        if (mudou && editorSujo()) {
            const seguir = window.confirm(
                `Há alterações não salvas do concurso ${apostaCarregada.numero}. Descartar e abrir o concurso ${numero}?`
            );
            if (!seguir) {
                const input = el('cdNumeroNovo');
                if (input) input.value = apostaCarregada.numero;
                return;
            }
        }
        if (!mudou && apostaCarregada.numero === numero) return;
        await carregarApostasDoConcurso(numero);
    }

    async function postSalvarApostas(substituir, incluir) {
        const numero = numeroAtual();
        const texto = textoDoEditor();
        const r = await fetch(`${API}/salvar`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                concurso: numero,
                texto,
                substituir: !!substituir,
                incluir: !!incluir
            })
        });
        const bruto = await r.text();
        try {
            return JSON.parse(bruto);
        } catch (e) {
            throw new Error(`O servidor respondeu ${r.status}.`);
        }
    }

    function aplicarRespostaSalva(data, numero) {
        const texto = (data.texto || textoDoEditor()).trim();
        baseSalvaNoEditor = true;
        apostaCarregada = { numero: data.numero_concurso || numero, texto, existe: true };
        const ta = el('cdTextoApostas');
        if (ta) {
            listaSilenciosa = true;
            ta.value = entradaPorArquivo() ? '' : texto;
            listaSilenciosa = false;
        }
        renderLista(linhasDe(texto));
        atualizarRotuloSalvar();
    }

    async function salvarApostas() {
        const btn = el('cdBtnSalvarApostas');
        const numero = numeroAtual();
        const texto = textoDoEditor();
        if (!numero) {
            definirStatusSalvar('Informe o número do concurso.', false);
            return;
        }
        if (!texto) {
            definirStatusSalvar('Informe ao menos uma aposta.', false);
            return;
        }
        if (btn) btn.disabled = true;
        definirStatusSalvar('Gravando...', true);
        try {
            let data = await postSalvarApostas(false, false);
            if (data.ja_existe) {
                const ok = window.confirm(data.mensagem || `Substituir as apostas do concurso ${numero}?`);
                if (!ok) {
                    definirStatusSalvar('Nada foi alterado.', false);
                    return;
                }
                data = await postSalvarApostas(true, false);
            }
            if (!data.sucesso) {
                const extra = (data.erros || []).slice(1, 4).join(' ');
                definirStatusSalvar((data.mensagem || 'Não foi possível gravar.') + (extra ? ' ' + extra : ''), false);
                return;
            }
            aplicarRespostaSalva(data, numero);
            const avisos = (data.avisos || []).slice(0, 3).join(' ');
            definirStatusSalvar(data.mensagem + (avisos ? ' ' + avisos : ''), true);
            const select = el('cdSelectEspecifico');
            if (select) select.dataset.preferido = String(data.numero_concurso || numero);
            const escopo = el('cdEscopo');
            if (escopo) escopo.value = 'especifico';
            atualizarUiEscopo();
            salvarEscopo();
            await carregarIndice();
            await carregarConcursos();
        } catch (e) {
            definirStatusSalvar(e.message || 'Erro ao gravar.', false);
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    function alternarInfoApostas(forcarFechar) {
        const btn = el('cdBtnInfoApostas');
        const pop = el('cdInfoApostas');
        if (!btn || !pop) return;
        const abrir = forcarFechar ? false : pop.hidden;
        pop.hidden = !abrir;
        btn.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    }

    function bindEvents() {
        el('cdEscopo')?.addEventListener('change', atualizarUiEscopo);
        el('cdBtnInfoApostas')?.addEventListener('click', (ev) => {
            ev.stopPropagation();
            alternarInfoApostas();
        });
        document.addEventListener('click', (ev) => {
            const pop = el('cdInfoApostas');
            if (!pop || pop.hidden) return;
            if (ev.target.closest('#cdInfoApostas') || ev.target.closest('#cdBtnInfoApostas')) return;
            alternarInfoApostas(true);
        });
        el('cdBtnSalvarApostas')?.addEventListener('click', salvarApostas);
        el('cdBtnAdicionarAposta')?.addEventListener('click', adicionarAposta);
        el('cdBtnRetirarSel')?.addEventListener('click', retirarSelecionadas);
        el('cdSelTodas')?.addEventListener('change', (ev) => marcarTodasApostas(ev.target.checked));
        el('cdLinhasApostas')?.addEventListener('input', (ev) => {
            if (ev.target.classList.contains('cd-aposta-txt')) aoEditarLinha();
        });
        el('cdLinhasApostas')?.addEventListener('click', (ev) => {
            const check = ev.target.closest('.cd-aposta-check');
            if (check) {
                const atual = Number(check.getAttribute('data-i'));
                if (ev.shiftKey && ultimoCheck != null && !Number.isNaN(atual)) {
                    const ini = Math.min(ultimoCheck, atual);
                    const fim = Math.max(ultimoCheck, atual);
                    document.querySelectorAll('#cdLinhasApostas .cd-aposta-check').forEach(box => {
                        const i = Number(box.getAttribute('data-i'));
                        if (i >= ini && i <= fim) box.checked = check.checked;
                    });
                }
                if (!Number.isNaN(atual)) ultimoCheck = atual;
                atualizarSelecaoApostas();
                return;
            }
            const tirar = ev.target.closest('.cd-aposta-tirar');
            if (!tirar) return;
            if (entradaPorArquivo()) incorporarTextoPendente();
            const atuais = coletarLinhas(true);
            atuais.splice(Number(tirar.getAttribute('data-i')), 1);
            ultimoCheck = null;
            aplicarLinhas(atuais, false);
        });
        el('cdTextoApostas')?.addEventListener('input', () => {
            if (entradaPorArquivo()) return;
            aoColarTexto();
        });
        el('cdTextoApostas')?.addEventListener('paste', () => {
            if (!entradaPorArquivo()) return;
            setTimeout(() => incorporarTextoPendente(), 0);
        });
        el('cdTextoApostas')?.addEventListener('blur', () => {
            if (entradaPorArquivo()) incorporarTextoPendente();
        });
        if (entradaPorArquivo()) bindEntradaArquivos();
        el('cdNumeroNovo')?.addEventListener('input', agendarCargaApostas);
        el('cdNumeroNovo')?.addEventListener('change', agendarCargaApostas);
        el('cdBtnPesquisarEscopo')?.addEventListener('click', () => {
            salvarEscopo();
            carregarConcursos();
        });
        el('cdSelecionarTodos')?.addEventListener('change', e => selecionarTodos(e.target.checked));
        el('cdBtnProcessar')?.addEventListener('click', processarSelecionados);
        el('cdBtnProcessarTopo')?.addEventListener('click', processarSelecionados);
        el('cdBtnRecarregar')?.addEventListener('click', carregarConcursos);
        el('cdBtnRecarregarTopo')?.addEventListener('click', carregarConcursos);
    }

    function specEnvio() {
        const mod = window.__CC_MODALIDADE__ || {};
        const temCfg = !!mod.key;
        const min = temCfg && mod.dezenaMin != null ? Number(mod.dezenaMin) : 1;
        const max = temCfg && mod.dezenaMax != null ? Number(mod.dezenaMax) : 31;
        return {
            min: Number.isFinite(min) ? min : 1,
            max: Number.isFinite(max) ? max : 31,
            positional: temCfg ? !!mod.positional : false,
            hasMes: temCfg ? !!mod.hasMes : true,
            hasTime: temCfg ? !!mod.hasTime : false,
            pad: Number.isFinite(max) && max >= 10 ? 2 : 1,
        };
    }

    function chaveAposta(linha) {
        const sp = specEnvio();
        const meses = {
            jan: 'jan', janeiro: 'jan',
            fev: 'fev', fevereiro: 'fev',
            mar: 'mar', marco: 'mar',
            abr: 'abr', abril: 'abr',
            mai: 'mai', maio: 'mai',
            jun: 'jun', junho: 'jun',
            jul: 'jul', julho: 'jul',
            ago: 'ago', agosto: 'ago',
            set: 'set', setembro: 'set',
            out: 'out', outubro: 'out',
            nov: 'nov', novembro: 'nov',
            dez: 'dez', dezembro: 'dez'
        };
        const partes = String(linha || '').trim().toLowerCase().replace(/ç/g, 'c').split(/\s+/).filter(Boolean);
        const nums = [];
        let mes = '';
        const resto = [];
        partes.forEach(parte => {
            if (/^\d+$/.test(parte)) {
                const n = parseInt(parte, 10);
                if (n >= sp.min && n <= sp.max) nums.push(n);
                return;
            }
            if (sp.hasMes && meses[parte]) {
                mes = meses[parte];
                return;
            }
            if (sp.hasTime) resto.push(parte);
        });
        if (!nums.length) return '';
        if (!sp.positional) nums.sort((a, b) => a - b);
        const corpo = nums.map(n => String(n).padStart(sp.pad, '0')).join(' ');
        const extra = [mes, resto.join(' ')].filter(Boolean).join('|');
        return extra ? `${corpo}|${extra}` : corpo;
    }

    function hintApostasPronta(texto) {
        return /^Nenhuma aposta salva neste concurso\./.test(texto)
            || /^\d+ aposta\(s\) salvas neste concurso\./.test(texto);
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

    async function esperarEditorApostas(concurso) {
        const limite = Date.now() + 30000;
        while (Date.now() < limite) {
            const n = parseInt(el('cdNumeroNovo')?.value, 10);
            const hint = (el('cdHintSalvas')?.textContent || '').trim();
            if (n === concurso && hintApostasPronta(hint)) return hint;
            await new Promise(resolve => setTimeout(resolve, 200));
        }
        return '';
    }

    async function consumirEnvioGeracao() {
        const envio = lerEnvioGeracao();
        if (!envio) return;
        const input = el('cdNumeroNovo');
        const btn = el('cdBtnSalvarApostas');
        if (!input || !btn) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar('Não encontrei a seção de apostas para receber a geração.', false);
            return;
        }
        const hintAtual = (el('cdHintSalvas')?.textContent || '').trim();
        const numeroAtualInput = parseInt(input.value, 10);
        if (numeroAtualInput !== envio.concurso || !hintApostasPronta(hintAtual)) {
            input.value = String(envio.concurso);
            input.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const hint = await esperarEditorApostas(envio.concurso);
        if (!hint) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar(`O concurso ${envio.concurso} não terminou de carregar. As apostas geradas continuam guardadas para a próxima abertura desta aba.`, false);
            return;
        }
        const atuais = coletarLinhas(false);
        const vistas = new Set(atuais.map(chaveAposta));
        const novas = [];
        envio.linhas.forEach(linha => {
            const chave = chaveAposta(linha);
            if (!chave || vistas.has(chave)) return;
            vistas.add(chave);
            novas.push(String(linha).trim().replace(/\s+/g, ' '));
        });
        if (!novas.length) {
            definirStatusSalvar(`As ${envio.linhas.length} apostas geradas já estavam no concurso ${envio.concurso}. Nenhuma linha foi repetida.`, true);
            return;
        }
        aplicarLinhas(atuais.concat(novas), false);
        const rotulo = (btn.textContent || '').replace(/\s+/g, ' ').trim();
        if (atuais.length && !rotulo.includes('Atualizar apostas')) {
            guardarEnvioGeracao(envio);
            definirStatusSalvar('As apostas novas estão no editor, mas o botão Atualizar apostas não estava disponível. Nada foi gravado.', false);
            return;
        }
        definirStatusSalvar(`Inserindo ${novas.length} aposta(s) no concurso ${envio.concurso}.`, true);
        btn.click();
    }

    const EXTENSOES_ARQUIVO = ['.txt', '.csv', '.docx', '.doc', '.xlsx', '.xls', '.pdf'];
    const MAX_ARQUIVO_BYTES = 8 * 1024 * 1024;
    let arquivosFila = [];
    let arquivosSeq = 0;
    let processandoArquivos = false;

    function limparCampoEntrada() {
        const ta = el('cdTextoApostas');
        if (!ta) return;
        listaSilenciosa = true;
        ta.value = '';
        listaSilenciosa = false;
    }

    function incorporarTextoPendente() {
        if (!entradaPorArquivo()) return 0;
        const novas = linhasDe(el('cdTextoApostas')?.value || '');
        if (!novas.length) {
            if ((el('cdTextoApostas')?.value || '').trim() === '') limparCampoEntrada();
            return 0;
        }
        const atuais = document.querySelector('#cdLinhasApostas .cd-aposta-txt')
            ? coletarLinhas(true)
            : [];
        aplicarLinhas(atuais.concat(novas), false);
        limparCampoEntrada();
        return novas.length;
    }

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
                <span class="cd-arquivo-nome" title="${escAttr(item.nome)}">${escAttr(item.nome)}</span>
                <span class="d-flex align-items-center gap-2">
                    <span class="text-muted">${escAttr(item.estado)}</span>
                    ${item.estado === 'aguardando' ? `<button type="button" class="btn btn-outline-danger btn-sm cd-arquivo-tirar" data-id="${item.id}">Remover</button>` : ''}
                </span>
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
            if (!EXTENSOES_ARQUIVO.includes(ext)) {
                arquivosFila.push({
                    id: ++arquivosSeq,
                    nome: arquivo.name || 'arquivo',
                    chave,
                    arquivo: null,
                    estado: 'formato não suportado'
                });
                return;
            }
            if (!arquivo.size) {
                arquivosFila.push({
                    id: ++arquivosSeq,
                    nome: arquivo.name,
                    chave,
                    arquivo: null,
                    estado: 'arquivo vazio'
                });
                return;
            }
            if (arquivo.size > MAX_ARQUIVO_BYTES) {
                arquivosFila.push({
                    id: ++arquivosSeq,
                    nome: arquivo.name,
                    chave,
                    arquivo: null,
                    estado: 'acima de 8 MB'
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
        let repetidas = 0;
        let falhas = arquivosFila.filter(item => item.estado !== 'aguardando' && item.estado !== 'recebido' && item.estado !== 'lendo' && !item.contado).length;
        arquivosFila.forEach(item => {
            if (item.estado !== 'aguardando' && item.estado !== 'recebido' && item.estado !== 'lendo') item.contado = true;
        });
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
                    const novas = linhasDe(data.texto || '');
                    if (!novas.length) {
                        item.estado = 'nenhuma aposta identificável';
                        falhas += 1;
                        continue;
                    }
                    incorporarTextoPendente();
                    const atuais = document.querySelector('#cdLinhasApostas .cd-aposta-txt')
                        ? coletarLinhas(true)
                        : [];
                    const jaTem = new Set(atuais.map(linha => String(linha).trim()).filter(Boolean));
                    const acrescentar = novas.filter(linha => !jaTem.has(linha));
                    aplicarLinhas(atuais.concat(acrescentar), false);
                    limparCampoEntrada();
                    item.estado = 'recebido';
                    incluidas += acrescentar.length;
                    repetidas += novas.length - acrescentar.length;
                } catch (e) {
                    item.estado = 'falha na leitura';
                    falhas += 1;
                }
            }
        } finally {
            processandoArquivos = false;
            renderArquivosFila();
            if (incluidas && !falhas) {
                definirStatusArquivos(`${incluidas} aposta(s) foram para a lista. Clique em Salvar na pasta para gravar.`, true);
            } else if (incluidas) {
                definirStatusArquivos(`${incluidas} aposta(s) foram para a lista. Algum arquivo não pôde ser lido. Depois clique em Salvar na pasta.`, false);
            } else if (!falhas && repetidas) {
                definirStatusArquivos('Essas apostas já estão na lista. Clique em Salvar na pasta para gravar.', true);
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
        el('cdArquivosLista')?.addEventListener('click', (ev) => {
            const btn = ev.target.closest('.cd-arquivo-tirar');
            if (!btn) return;
            const id = Number(btn.getAttribute('data-id'));
            arquivosFila = arquivosFila.filter(item => item.id !== id || item.estado !== 'aguardando');
            renderArquivosFila();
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

    function init() {
        if (_inicializado) {
            carregarConcursos();
            return;
        }
        _inicializado = true;
        restaurarEscopo();
        bindEvents();
        renderLista([]);
        sugerirProximoConcurso();
        carregarIndice().finally(() => carregarConcursos());
        consumirEnvioGeracao();
    }

    global.ConcursosDisponiveis = { init, recarregar: carregarConcursos };
})(window);
