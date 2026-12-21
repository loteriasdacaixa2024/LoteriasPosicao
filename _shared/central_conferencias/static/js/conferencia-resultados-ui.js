/**
 * UI "Resultados do Processamento" — Mega-Sena
 * Coberturas, Valor Ganhos, Cards e Análise de Variância (ABS)
 */
(function (global) {
    const DEZENAS_SORTEIO = 6;

    /** Paleta oficial Mega-Sena (#1B9A67) */
    const MS = {
        c0: '#000000', c5: '#04160f', c10: '#082b1d', c15: '#0b412c', c20: '#0f573a',
        c25: '#136c49', c30: '#178257', c35: '#1b9a67', c40: '#1fad74', c45: '#22c383',
        c50: '#26d991', c55: '#3cdd9c', c60: '#52e0a7', c65: '#67e4b2', c70: '#7de8bd',
        c75: '#93ecc8', c80: '#a8f0d3', c85: '#bef4de', c90: '#d4f7e9', c95: '#e9fbf4', c100: '#ffffff',
    };

    function _fmtNumero(v, casas) {
        const n = Number(v);
        const abs = Math.abs(Number.isFinite(n) ? n : 0);
        const partes = abs.toFixed(casas == null ? 2 : casas).split('.');
        const inteiro = partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, '.');
        return (n < 0 ? '-' : '') + inteiro + ',' + partes[1];
    }

    function _fmtValor(v) {
        return _fmtNumero(Math.abs(Number(v) || 0), 2);
    }

    function fmtMoeda(v) {
        const n = Number(v) || 0;
        return (n < 0 ? '-R$ ' : 'R$ ') + _fmtValor(n);
    }

    function _htmlLinhasFaixas(mapa, ganhoOverride) {
        const entradas = Object.entries(mapa || {}).map(([faixa, dados]) => ({
            faixa: String(faixa),
            qtd: Number(dados.quantidade) || 0,
            ganho: Number(dados.total_ganho) || 0,
        }));
        const qtdTotal = entradas.reduce((s, e) => s + e.qtd, 0);
        const ganhoTabela = entradas.reduce((s, e) => s + e.ganho, 0);
        const ganhoExibir = Number.isFinite(ganhoOverride) ? ganhoOverride : ganhoTabela;
        const nums = entradas.map(e => {
            const m = e.faixa.match(/^(\d+)/);
            return m ? m[1] : '';
        }).filter(Boolean);
        const numW = Math.max(2, ...nums.map(n => n.length), 0);
        const qtdW = Math.max(1, String(qtdTotal).length, ...entradas.map(e => String(e.qtd).length), 0);
        const vals = entradas.map(e => _fmtValor(e.ganho));
        const totalVal = _fmtValor(ganhoExibir);
        const valW = Math.max(totalVal.length, ...vals.map(v => v.length), 1);
        const celNome = (faixa) => {
            const m = String(faixa).match(/^(\d+)(.*)$/);
            if (!m) return escTxt(faixa);
            return `<span class="cr-alinha-num" style="width:${numW}ch">${m[1]}</span>${escTxt(m[2])}`;
        };
        const celQtd = (q) => `<span class="cr-alinha-num" style="width:${qtdW}ch">${q}</span><span class="cr-alinha-x">x</span>`;
        const celMoeda = (txt) => `<span class="cr-alinha-moeda"><span class="cr-alinha-rs">R$</span><span class="cr-alinha-val" style="width:${valW}ch">${txt}</span></span>`;
        const rows = entradas.map((e, i) => `
            <tr>
                <td class="cr-faixa-nome">${celNome(e.faixa)}</td>
                <td class="cr-qtd">${celQtd(e.qtd)}</td>
                <td class="cr-moeda cr-total-ganho fw-bold">${celMoeda(vals[i])}</td>
            </tr>`).join('');
        const rodape = rows ? `
            <tr class="fw-bold cr-faixa-total">
                <td>Total</td>
                <td class="cr-qtd">${celQtd(qtdTotal)}</td>
                <td class="cr-moeda cr-total-ganho">${celMoeda(totalVal)}</td>
            </tr>` : '';
        return { rows, rodape };
    }

    function escTxt(v) {
        return String(v == null ? '' : v)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');
    }

    function _mod() {
        return global.__CC_MODALIDADE__ || {};
    }

    function _ehDiaSorte() {
        return _mod().key === 'diasorte';
    }

    function _tempoLabel(ms) {
        if (ms == null || !isFinite(ms)) return '--';
        return (ms / 1000).toFixed(1).replace('.', ',') + 's';
    }

    const _MES_ABREV = {
        janeiro: 'Jan', fevereiro: 'Fev', março: 'Mar', marco: 'Mar', abril: 'Abr',
        maio: 'Mai', junho: 'Jun', julho: 'Jul', agosto: 'Ago', setembro: 'Set',
        outubro: 'Out', novembro: 'Nov', dezembro: 'Dez',
        jan: 'Jan', fev: 'Fev', mar: 'Mar', abr: 'Abr', mai: 'Mai', jun: 'Jun',
        jul: 'Jul', ago: 'Ago', set: 'Set', out: 'Out', nov: 'Nov', dez: 'Dez',
    };
    const _MES_NOME = {
        jan: 'Janeiro', fev: 'Fevereiro', mar: 'Março', abr: 'Abril', mai: 'Maio', jun: 'Junho',
        jul: 'Julho', ago: 'Agosto', set: 'Setembro', out: 'Outubro', nov: 'Novembro', dez: 'Dezembro',
    };

    function _nomeMes(mes) {
        const raw = String(mes || '').trim();
        if (!raw) return '';
        const low = raw.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
        const abrev = _MES_ABREV[low];
        if (abrev && _MES_NOME[abrev.toLowerCase()]) return _MES_NOME[abrev.toLowerCase()];
        const hit = Object.values(_MES_NOME).find(n => n.toLowerCase() === raw.toLowerCase());
        return hit || raw;
    }

    function _abrevMes(mes) {
        const nome = _nomeMes(mes);
        const low = nome.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
        return _MES_ABREV[low] || nome.slice(0, 3);
    }

    function _corMes(mes) {
        const nome = _nomeMes(mes);
        const cores = global.__MESES_CORES__ || {};
        return cores[nome] || '#6c757d';
    }

    function _textoSobreCor(hex) {
        const h = String(hex || '').replace('#', '');
        if (h.length < 6) return '#fff';
        const r = parseInt(h.slice(0, 2), 16);
        const g = parseInt(h.slice(2, 4), 16);
        const b = parseInt(h.slice(4, 6), 16);
        if ([r, g, b].some(n => Number.isNaN(n))) return '#fff';
        return (r * 299 + g * 587 + b * 114) / 1000 > 160 ? '#1a0a00' : '#fff';
    }

    function _badgeMes(mes) {
        if (!mes) return '';
        const nome = _nomeMes(mes);
        const cor = _corMes(mes);
        return `<span class="badge" title="${nome}" style="background:${cor};color:${_textoSobreCor(cor)};font-weight:700;">${_abrevMes(mes)}</span>`;
    }

    function _categoriaAposta(resultado) {
        return resultado.melhor_categoria ||
            (resultado.acertos >= 6 ? 'sena' : resultado.acertos === 5 ? 'quina' :
                resultado.acertos === 4 ? 'quadra' : 'outro');
    }

    function _proxAte1(n, setNums) {
        if (!setNums) return 99;
        if (setNums.has(n)) return 0;
        if (setNums.has(n - 1) || setNums.has(n + 1)) return 1;
        return 99;
    }

    function _classeDezenaCard(n, acertados, cat, idx, sorteadosSet) {
        const hit = acertados.has(n);
        const extra = idx >= DEZENAS_SORTEIO;
        let cls = extra ? 'cr-dez cr-dez-extra' : 'cr-dez cr-dez-neutro';
        if (hit) {
            cls += (cat === 'quadra') ? ' cr-dez-acerto-quadra' : ' cr-dez-acerto';
        } else if (_proxAte1(n, sorteadosSet) === 1) {
            cls += ' cr-dez-prox1';
        }
        return cls;
    }

    function renderizarApostaDiaSorte(aposta, sorteadosSet) {
        const resultado = aposta.resultado || {};
        const nums = aposta.numeros_apostados || aposta.numeros || [];
        const numsInt = nums.map(n => parseInt(n, 10));
        const ganho = Number(aposta.valor_ganho) || 0;
        const temPremio = ganho > 0 || !!resultado.premiado;
        const acertados = new Set((resultado.numeros_acertados || aposta.dezenas_acertadas || []).map(n => parseInt(n, 10)));
        const hitsMarcados = acertados.size
            ? acertados
            : new Set(numsInt.filter(n => (sorteadosSet || new Set()).has(n)));
        const acertosVolante = resultado.acertos_volante ?? resultado.acertos ?? hitsMarcados.size;
        const acertosN = Number.isFinite(Number(acertosVolante)) ? Number(acertosVolante) : hitsMarcados.size;
        const sete = acertosN >= 7 || !!resultado.premio_maximo;
        const faixaVerde = !sete && (acertosN >= 4 || resultado.mes_ok === true || temPremio);
        const cardStyle = faixaVerde ? 'background:#E7F5EE;' : '';
        const cardClass = sete ? 'cr-sete-pulso' : (faixaVerde ? 'cr-card-acerto' : '');
        const mes = aposta.mes ? String(aposta.mes) : '';

        const rotuloAcertos = acertosN === 1 ? '1 acerto' : `${acertosN} acertos`;
        const valorHtml = ganho > 0
            ? `<span class="fw-bold" style="color:var(--primary-dark,#996e00)">${fmtMoeda(ganho)}</span>`
            : '';
        const estiloAcerto = 'background:#198754;color:#fff;font-weight:700;';
        const estiloErro = 'background:color-mix(in srgb, var(--primary) 22%, white);color:var(--primary-dark);font-weight:700;';
        const badgeAcerto = acertosN > 0 ? estiloAcerto : estiloErro;

        return `
        <div class="col-md-6 col-lg-4">
            <div class="card h-100 ${cardClass}" style="${cardStyle}">
                <div class="card-body">
                    <h6 class="mb-2" style="color:var(--primary-dark,#996e00)">Aposta ${aposta.numero_aposta}</h6>
                    <div class="d-flex flex-wrap align-items-center gap-1 mb-2">
                        ${numsInt.map(n => {
                            const estilo = hitsMarcados.has(n) ? estiloAcerto : estiloErro;
                            return `<span style="display:inline-flex;align-items:center;justify-content:center;min-width:2rem;height:2rem;border-radius:8px;font-size:.85rem;${estilo}">${String(n).padStart(2, '0')}</span>`;
                        }).join('')}
                        ${mes ? _badgeMes(mes) : ''}
                    </div>
                    <div class="d-flex align-items-center gap-2">
                        <span class="badge" style="${badgeAcerto}">
                            ${rotuloAcertos}
                        </span>
                        ${valorHtml}
                    </div>
                    <a href="#" class="small d-block mt-2" style="color:var(--primary-dark,#996e00)"
                       onclick="ConferenciaResultadosUI.abrirHistoricoAposta([${numsInt.join(',')}], this); return false;">
                        <i class="fas fa-search"></i> Ver Histórico Jogo
                    </a>
                </div>
            </div>
        </div>`;
    }

    function renderizarAposta(aposta, sorteadosSet, sorteadosOrdem, sorteio2Set) {
        if (_ehDiaSorte()) return renderizarApostaDiaSorte(aposta, sorteadosSet);
        const resultado = aposta.resultado || {};
        const nums = aposta.numeros_apostados || aposta.numeros || [];
        const numsInt = nums.map(n => parseInt(n, 10));
        const positional = !!_mod().positional;
        const ordemOficial = (sorteadosOrdem || []).map(n => parseInt(n, 10));
        const oficiais = sorteadosSet || new Set();
        const segundo = sorteio2Set || new Set();
        const ganho = Number(aposta.valor_ganho) || Number(resultado.valor_premio) || 0;
        const premiada = !!(resultado.premiado || ganho > 0);
        const premioMaximo = premiada && !!resultado.premio_maximo;
        const fundoVerde = premiada && !premioMaximo;
        const acertouPrimeiro = (n, idx) => positional
            ? (ordemOficial[idx] !== undefined && n === ordemOficial[idx])
            : oficiais.has(n);
        const acertosN = positional
            ? numsInt.filter(acertouPrimeiro).length
            : new Set(numsInt.filter((n, idx) => acertouPrimeiro(n, idx))).size;
        const cardStyle = premiada ? 'background:#e8f6ee;' : '';
        const cardClass = premioMaximo ? 'cr-sete-pulso' : (fundoVerde ? 'cr-card-acerto' : '');
        const valorHtml = ganho > 0
            ? `<span class="fw-bold" style="color:var(--primary-dark)">${fmtMoeda(ganho)}</span>`
            : '';
        const trevos = (aposta.trevos || []).map(n => String(n).padStart(2, '0'));
        const timeTxt = aposta.time ? String(aposta.time) : '';
        const rotuloContagem = acertosN === 1 ? '1 acerto' : `${acertosN} acertos`;
        const faixaExtra = premiada && resultado.faixa && resultado.faixa !== rotuloContagem
            ? `<span class="badge" style="background:#fff;color:var(--primary-dark);border:1px solid var(--primary);">${escTxt(resultado.faixa)}</span>`
            : '';
        const largo = numsInt.length > 20;

        return `
        <div class="col-md-6 col-lg-4">
            <div class="card h-100 ${cardClass}" style="${cardStyle}">
                <div class="card-body">
                    <h6 class="mb-2" style="color:var(--primary-dark)">Aposta ${aposta.numero_aposta}</h6>
                    <div class="d-flex flex-wrap align-items-center gap-1 mb-2">
                        ${numsInt.map((n, idx) => {
                            const hit = acertouPrimeiro(n, idx);
                            const soSegundo = !hit && !positional && segundo.has(n);
                            const estilo = hit
                                ? 'background:var(--primary);color:var(--on-accent,#fff);border:2px solid var(--primary-dark);font-weight:800;'
                                : soSegundo
                                    ? 'background:#fff;color:var(--primary-dark);border:2px dashed var(--primary);font-weight:800;'
                                    : 'background:#6c757d;color:#fff;font-weight:700;';
                            const tam = largo ? 'min-width:1.45rem;height:1.45rem;font-size:.68rem;' : 'min-width:2rem;height:2rem;font-size:.85rem;';
                            return `<span style="display:inline-flex;align-items:center;justify-content:center;border-radius:8px;${tam}${estilo}">${_pad2(n)}</span>`;
                        }).join('')}
                        ${trevos.length ? `<span class="badge" style="background:var(--accent);color:var(--on-accent,#fff)">T ${trevos.join(' ')}</span>` : ''}
                        ${timeTxt ? `<span class="badge" style="background:var(--primary-dark);color:#fff">${escTxt(timeTxt)}</span>` : ''}
                    </div>
                    <div class="d-flex align-items-center flex-wrap gap-2">
                        <span class="badge" style="background:${acertosN > 0 ? 'var(--primary)' : '#e9ecef'};color:${acertosN > 0 ? 'var(--on-accent,#fff)' : '#495057'};">
                            ${rotuloContagem}
                        </span>
                        ${faixaExtra}
                        ${valorHtml}
                        ${premioMaximo ? '<span class="cr-trofeu-max" title="Prêmio máximo"><i class="fas fa-trophy"></i></span>' : ''}
                    </div>
                    <a href="#" class="small d-block mt-2" style="color:var(--primary-dark)"
                       onclick="ConferenciaResultadosUI.abrirHistoricoAposta([${numsInt.join(',')}], this); return false;">
                        <i class="fas fa-search"></i> Ver Histórico Jogo
                    </a>
                </div>
            </div>
        </div>`;
    }

    function renderizarCobertura(resultado) {
        const sorteados = _numerosOficiais(resultado);
        const dezenasJogadas = new Set();
        if (resultado.lista_parcial && Array.isArray(resultado.cobertura_dezenas)) {
            resultado.cobertura_dezenas.forEach(n => dezenasJogadas.add(parseInt(n, 10)));
        } else {
            (resultado.apostas || []).forEach(ap => {
                (ap.numeros_apostados || []).forEach(n => dezenasJogadas.add(parseInt(n, 10)));
            });
        }

        const cobertas = [];
        const perdidas = [];
        sorteados.forEach(n => {
            if (dezenasJogadas.has(parseInt(n, 10))) cobertas.push(n);
            else perdidas.push(n);
        });

        const pct = sorteados.length ? (cobertas.length / sorteados.length) * 100 : 0;
        const dia = _ehDiaSorte();
        const corCheia = dia ? '#1F8959' : 'var(--primary,#672666)';
        const corMedia = dia ? '#8FCBB0' : 'var(--accent,#930089)';
        const corBaixa = dia ? '#176B45' : 'var(--primary-dark,#4a1c4a)';
        const estiloCoberta = dia
            ? 'font-size:1.1em;background:#1F8959;color:#fff;border:2px solid #176B45;'
            : 'font-size:1.1em;background:var(--primary);color:var(--on-accent,#fff);border:2px solid var(--primary-dark);';
        const estiloPerdida = dia
            ? 'font-size:1.1em;background:#ECE5C8;color:#1a0a00;border:2px solid #D4CBA8;'
            : 'font-size:1.1em;border:2px dashed #dc3545;';
        const classePerdida = dia ? 'badge shadow-sm p-2 mb-1' : 'badge bg-light text-danger shadow-sm p-2 mb-1';
        const corRotuloCoberta = dia ? '#145238' : 'var(--primary-dark)';
        const corRotuloPerdida = dia ? '#8A7000' : '#dc3545';
        const barStyle = pct === 100
            ? `background:${corCheia}`
            : pct >= 60 ? `background:${corMedia}` : `background:${corBaixa}`;

        return `
        <div class="row mb-4">
            <div class="col-12">
                <div class="card border-0 shadow-sm cr-cobertura-card">
                    <div class="card-header bg-transparent border-0 d-flex justify-content-between align-items-center">
                        <h6 class="mb-0" style="color:var(--primary-dark)"><i class="fas fa-bullseye"></i> Cobertura de Acertos Inteligente</h6>
                        <span class="badge rounded-pill" style="background:${corCheia};color:${dia ? '#fff' : 'var(--on-accent,#fff)'}">${cobertas.length}/${sorteados.length} Cobertas</span>
                    </div>
                    <div class="card-body py-3">
                        <div class="row align-items-center">
                            <div class="col-md-5 mb-3 mb-md-0">
                                <small class="text-muted d-block mb-2">Eficiência da sua cobertura sobre o resultado oficial:</small>
                                <div class="progress" style="height: 25px;">
                                    <div class="progress-bar progress-bar-striped" style="width:${pct}%;${barStyle}">
                                        <strong>${pct.toFixed(0)}%</strong>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-7">
                                <div class="d-flex flex-wrap justify-content-md-end gap-2">
                                    ${cobertas.map(n => `
                                        <div class="text-center">
                                            <span class="badge shadow-sm p-2 mb-1" style="${estiloCoberta}">${_pad2(n)}</span>
                                            <div style="font-size:0.7em;color:${corRotuloCoberta};font-weight:bold;">COBERTA</div>
                                        </div>`).join('')}
                                    ${perdidas.map(n => `
                                        <div class="text-center">
                                            <span class="${classePerdida}" style="${estiloPerdida}">${_pad2(n)}</span>
                                            <div style="font-size:0.7em;color:${corRotuloPerdida};font-weight:bold;">PERDIDA</div>
                                        </div>`).join('')}
                                </div>
                                ${perdidas.length ? `
                                    <div class="text-end mt-2">
                                        <small class="${dia ? '' : 'text-danger'}" style="${dia ? 'color:#8A7000' : ''}"><i class="fas fa-exclamation-triangle"></i>
                                        Você não jogou ${perdidas.length === 1 ? 'este número' : 'estes ' + perdidas.length + ' números'} em nenhuma aposta!</small>
                                    </div>` : `
                                    <div class="text-end mt-2">
                                        <small class="${dia ? '' : 'text-success'}" style="${dia ? 'color:#1F8959' : ''}"><i class="fas fa-check-double"></i>
                                        Excelência! Todos os números sorteados estavam em seus jogos.</small>
                                    </div>`}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>`;
    }

    function renderizarDistribuicaoFaixas(resumo) {
        const faixas = resumo.distribuicao_faixas || {};
        const ganhoInformado = Number(resumo.total_ganho);
        const bloco = _htmlLinhasFaixas(faixas, Number.isFinite(ganhoInformado) ? ganhoInformado : undefined);

        return `
        <div class="row mb-4">
            <div class="col-12">
                <h6 style="color:var(--primary-dark)">Distribuição de Acertos por Faixa:</h6>
                <div class="table-responsive">
                    <table class="table table-sm mb-0 cr-faixas">
                        <thead><tr><th>Faixa</th><th class="cr-qtd">Quantidade</th><th class="cr-moeda">Total Ganho</th></tr></thead>
                        <tbody>
                            ${bloco.rows || `<tr><td colspan="3" class="text-center text-muted">Nenhuma aposta premiada neste concurso</td></tr>`}
                            ${bloco.rodape}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>`;
    }

    /** Destaque por conjunto (Mega-Sena: ordem não importa) — verde = acerto, amarelo = ±1 */
    function _bgClasseVolante(n, setRef) {
        const p = _proxAte1(n, setRef);
        if (p === 0) return 'bg-success text-white fw-bold shadow-sm';
        if (p === 1) return 'bg-warning text-dark fw-bold shadow-sm';
        return 'text-dark';
    }

    /** Tabela de variância — visual Dia de Sorte; destaque Mega-Sena por conjunto */
    function renderizarTabelaDesvio(concurso, resultado) {
        const positional = !!_mod().positional;
        const sorteadosBrutos = [..._numerosOficiais(resultado)].map(n => parseInt(n, 10)).filter(n => !isNaN(n));
        const sorteados = positional ? sorteadosBrutos : sorteadosBrutos.slice().sort((a, b) => a - b);
        if (!sorteados.length) {
            return '<div class="alert alert-warning">Resultado oficial não disponível.</div>';
        }
        const sorteadosSet = new Set(sorteados.map(n => parseInt(n, 10)));

        const oficiais = sorteados.length || DEZENAS_SORTEIO;
        let maxDezenas = oficiais;
        (resultado.apostas || []).forEach(ap => {
            const n = (ap.numeros_apostados || []).length;
            if (n > maxDezenas) maxDezenas = n;
        });
        const numColunas = Math.max(oficiais, Math.min(maxDezenas, 20));

        let tableRows = '';
        (resultado.apostas || []).forEach((aposta, rowIdx) => {
            const numeros = aposta.numeros_apostados || [];
            if (numeros.length < oficiais) return;

            const numerosInt = numeros.map(n => parseInt(n, 10)).filter(n => !isNaN(n));
            const volanteSet = new Set(numerosInt);
            const numerosOrdenados = positional
                ? numerosInt.slice(0, numColunas)
                : [...volanteSet].sort((a, b) => a - b).slice(0, numColunas);
            const dataLabel = `${resultado.resultado_sorteio?.data || resultado.data_sorteio || ''} - ${concurso} - ${aposta.numero_aposta ?? rowIdx + 1}`;

            const resLinha = aposta.resultado || {};
            const linhaMax = !!resLinha.premio_maximo;
            const linhaAcerto = !linhaMax && !!resLinha.premiado;
            const linhaPremio = linhaMax ? 'background:#fff3cd;' : '';
            let rowHtml = `<tr class="${linhaAcerto ? 'cr-linha-acerto' : ''}" style="height: 32px;${linhaPremio}">
                <td class="align-middle fw-bold text-muted text-center text-nowrap p-1" style="font-size: 0.85rem;">${dataLabel}${linhaMax ? ' ★' : ''}</td>`;

            let jogadosHtml = '';
            for (let i = 0; i < numColunas; i++) {
                const num = numerosOrdenados[i];
                if (num !== undefined) {
                    const bgClass = positional
                        ? (num === sorteados[i] ? 'bg-success text-white fw-bold shadow-sm' : 'text-dark')
                        : _bgClasseVolante(num, sorteadosSet);
                    jogadosHtml += `<td class="align-middle text-center bg-white" style="width:30px; border: 1px dashed #dee2e6; padding: 0.25rem;">
                        <div style="width: 26px; height: 26px; line-height: 26px; margin: 0 auto; border-radius: 4px; text-align: center;" class="${bgClass}">${_pad2(num)}</div>
                    </td>`;
                } else {
                    jogadosHtml += `<td class="align-middle text-center bg-white" style="width:30px; border: 1px dashed #dee2e6; padding: 0.25rem;">-</td>`;
                }
            }
            rowHtml += jogadosHtml;
            rowHtml += `<td style="width: 8px; background: #fff; border: none;"></td>`;

            let sorteadosHtml = '';
            for (let i = 0; i < numColunas; i++) {
                if (i < oficiais) {
                    const sort = sorteados[i];
                    const bgClass = positional
                        ? (sort === numerosOrdenados[i] ? 'bg-success text-white fw-bold shadow-sm' : 'text-dark')
                        : _bgClasseVolante(sort, volanteSet);
                    sorteadosHtml += `<td class="align-middle text-center bg-white" style="width:30px; border: 1px dashed #dee2e6; padding: 0.25rem;">
                        <div style="width: 26px; height: 26px; line-height: 26px; margin: 0 auto; border-radius: 4px;" class="${bgClass}">${_pad2(sort)}</div>
                    </td>`;
                } else {
                    sorteadosHtml += `<td class="align-middle text-center bg-white" style="width:30px; border: 1px dashed #dee2e6; padding: 0.25rem;"></td>`;
                }
            }
            rowHtml += sorteadosHtml;
            rowHtml += `<td style="width: 8px; background: #fff; border: none;"></td>`;

            let diffHtml = '';
            let somaAbsRow = 0;
            let countDeltasRow = 0;
            for (let i = 0; i < numColunas; i++) {
                if (i < oficiais && numerosOrdenados[i] !== undefined) {
                    const delta = numerosOrdenados[i] - sorteados[i];
                    somaAbsRow += Math.abs(delta);
                    countDeltasRow++;
                    const deltaStr = delta === 0 ? '' : delta;
                    const textClass = delta < 0 ? 'text-danger' : 'text-dark';
                    diffHtml += `<td class="align-middle text-center p-1 ${textClass}" style="width:30px; border: 1px dashed #dee2e6; font-size:0.9rem;">${deltaStr}</td>`;
                } else {
                    diffHtml += `<td class="align-middle text-center p-1 bg-white" style="width:30px; border: 1px dashed #dee2e6;"></td>`;
                }
            }
            rowHtml += diffHtml;
            rowHtml += `<td style="width: 8px; background: #fff; border: none;"></td>`;

            let absCor = 'text-dark';
            if (countDeltasRow > 0) {
                if (somaAbsRow <= 7) absCor = 'text-success fw-bold';
                else if (somaAbsRow <= 14) absCor = 'text-warning fw-bold';
            }
            rowHtml += `<td class="align-middle text-center p-1 ${absCor}" style="width:50px; font-size:0.9rem;">${countDeltasRow > 0 ? somaAbsRow : '-'}</td>`;
            rowHtml += `<td style="width: 8px; background: #fff; border: none;"></td>`;

            const res = aposta.resultado || {};
            const maxAc = res.acertos || 0;
            rowHtml += `<td class="align-middle text-center p-1" style="width:25px; border: 1px dashed #dee2e6; font-size:0.8rem; font-weight:bold;">${maxAc >= 4 && maxAc < 5 ? '★' : ''}</td>`;
            rowHtml += `<td class="align-middle text-center p-1" style="width:25px; border: 1px dashed #dee2e6; font-size:0.8rem; font-weight:bold;">${maxAc === 5 ? '★' : ''}</td>`;
            rowHtml += `<td class="align-middle text-center p-1" style="width:25px; border: 1px dashed #dee2e6; font-size:0.8rem; font-weight:bold; color: #27ae60;">${maxAc >= 6 ? '★' : ''}</td>`;
            rowHtml += '</tr>';
            tableRows += rowHtml;
        });

        let theadNums = '';
        for (let i = 1; i <= numColunas; i++) {
            theadNums += `<th class="text-center p-1" style="width:30px;">${i}</th>`;
        }

        return `
        <div class="card border-0 shadow-sm mb-4 cr-variancia-table" style="border-radius: 8px; border: 1px solid #ccc;">
            <div class="table-responsive" style="overflow-y: hidden;">
                <table class="table table-sm table-borderless mb-0" style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
                    <thead style="background-color: #f1f3f5; border-bottom: 2px solid #dee2e6;">
                        <tr>
                            <th class="align-middle text-center p-2" style="width: 195px; border-right: 2px solid #dee2e6;">DATA</th>
                            <th colspan="${numColunas}" class="text-center p-2 fw-bold" style="letter-spacing: 1px;">NÚMEROS JOGADOS</th>
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th colspan="${numColunas}" class="text-center p-2 fw-bold" style="letter-spacing: 1px;">SORTEADOS</th>
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th colspan="${numColunas}" class="text-center p-2 text-danger fw-bold" style="letter-spacing: 1px;">DIFERENÇA</th>
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th class="align-middle text-center p-2 fw-bold text-primary" style="width: 50px; border-right: 2px solid #dee2e6;" title="Valor Absoluto: Soma das diferenças sem sinal">ABS</th>
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th colspan="3" class="align-middle text-center p-2" style="width: 75px;">ACERTO</th>
                        </tr>
                        <tr style="border-bottom: 2px solid #dee2e6; font-size: 0.8rem; background-color: #f8f9fa;">
                            <th style="border-right: 2px solid #dee2e6;"></th>
                            ${theadNums}
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            ${theadNums}
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            ${theadNums}
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th style="border-right: 2px solid #dee2e6;"></th>
                            <th style="width: 8px; background: #fff; border: none;"></th>
                            <th class="text-center p-1" style="width:25px; background: #e0e0e0; color: #333; border: 1px dashed #dee2e6;">4</th>
                            <th class="text-center p-1" style="width:25px; background: #c0c0c0; color: #333; border: 1px dashed #dee2e6;">5</th>
                            <th class="text-center p-1" style="width:25px; background: #f1c40f; color: #000; border: 1px dashed #dee2e6;">6</th>
                        </tr>
                    </thead>
                    <tbody>${tableRows}</tbody>
                </table>
            </div>
        </div>`;
    }

    function _numerosOficiais(resultado) {
        if (resultado.resultado_sorteio?.numeros?.length) {
            return resultado.resultado_sorteio.numeros.map(n => parseInt(n, 10));
        }
        return (resultado.dezenas_sorteadas || []).map(n => parseInt(n, 10));
    }

    const _relatoriosVar = {};
    const _ordemCrescente = {};
    const _ordemSorteio = {};
    const _ordemExplicita = {};
    let _mapaOrdemSorteio = null;
    let _mapaOrdemPromise = null;

    function _pad2(n) {
        const v = parseInt(n, 10);
        const hi = _mod().dezenaMax != null ? Number(_mod().dezenaMax) : 31;
        if (!isFinite(v)) return String(n);
        return hi >= 10 ? String(v).padStart(2, '0') : String(v);
    }

    function _carregarMapaOrdemSorteio() {
        if (_mapaOrdemSorteio) return Promise.resolve(_mapaOrdemSorteio);
        if (!_mapaOrdemPromise) {
            _mapaOrdemPromise = fetch('/analise/api/ultimos')
                .then(r => r.json())
                .then(data => {
                    const mapa = {};
                    (data.sorteios || []).forEach(s => {
                        if (s.concurso == null || !Array.isArray(s.dezenas_ordem)) return;
                        mapa[String(s.concurso)] = s.dezenas_ordem.map(_pad2);
                    });
                    _mapaOrdemSorteio = mapa;
                    return mapa;
                })
                .catch(() => {
                    _mapaOrdemPromise = null;
                    return {};
                });
        }
        return _mapaOrdemPromise;
    }

    function _aplicarOrdemDoMapa(concurso) {
        const lista = _mapaOrdemSorteio && _mapaOrdemSorteio[String(concurso)];
        if (!lista || !lista.length) return false;
        _ordemSorteio[concurso] = lista;
        _ordemExplicita[concurso] = true;
        return true;
    }

    function _guardarOrdens(concurso, resultado, numsOficiais) {
        const crescente = numsOficiais
            .map(n => parseInt(n, 10))
            .filter(n => !isNaN(n));
        if (!_mod().positional) crescente.sort((a, b) => a - b);
        const explicita = resultado.dezenas_ordem_sorteio
            || (resultado.resultado_sorteio && resultado.resultado_sorteio.numeros_ordem_sorteio);
        const bruto = explicita && explicita.length ? explicita : crescente;
        const sorteio = bruto.map(n => parseInt(n, 10)).filter(n => !isNaN(n));
        _ordemCrescente[concurso] = crescente.map(_pad2);
        _ordemSorteio[concurso] = (sorteio.length ? sorteio : crescente).map(_pad2);
        _ordemExplicita[concurso] = !!(explicita && explicita.length);
        if (!_ordemExplicita[concurso] && _ehDiaSorte()) {
            if (_mapaOrdemSorteio) _aplicarOrdemDoMapa(concurso);
            else _carregarMapaOrdemSorteio().then(() => _aplicarOrdemDoMapa(concurso));
        }
    }

    function _numsAposta(aposta) {
        const raw = aposta.numeros_apostados || aposta.numeros || [];
        return raw.map(n => parseInt(n, 10)).filter(n => n >= 1 && n <= 31);
    }

    function renderizarInsightEParecer(concurso, resultado) {
        const est = resultado.lista_parcial && resultado.estatisticas ? resultado.estatisticas : null;
        const apostas = est ? [] : (resultado.apostas || []).filter(a => !a.erro && !a.erro_ocr && !a.dados_incompletos);
        if (!est && !apostas.length) return '';

        const pad = n => String(n).padStart(2, '0');
        const sorteados = _numerosOficiais(resultado).map(n => parseInt(n, 10)).filter(n => !isNaN(n));
        const setSaiu = new Set(sorteados);
        const resumo = resultado.resumo || {};
        const n = est
            ? (Number(est.total) || Number(resumo.total_apostas_validas) || 0)
            : apostas.length;
        if (!n) return '';
        const freq = {};
        const meses = {};
        const dist = {};
        let melhorAc = -1;
        let melhorAposta = null;
        let melhorNums = [];
        let melhorHits = [];
        let somaAcertos = 0;
        let acertouMes = false;

        if (est) {
            Object.entries(est.freq || {}).forEach(([k, v]) => { freq[parseInt(k, 10)] = Number(v) || 0; });
            Object.entries(est.meses || {}).forEach(([k, v]) => { meses[k] = Number(v) || 0; });
            Object.entries(est.dist_acertos || {}).forEach(([k, v]) => { dist[parseInt(k, 10)] = Number(v) || 0; });
            somaAcertos = Number(est.soma_acertos) || 0;
            acertouMes = !!est.acertou_mes;
            if (est.melhor) {
                melhorAc = Number(est.melhor.acertos);
                melhorAposta = est.melhor.numero;
                melhorNums = (est.melhor.numeros || []).map(x => parseInt(x, 10)).filter(x => !isNaN(x));
                melhorHits = (est.melhor.hits || []).map(x => parseInt(x, 10)).filter(x => !isNaN(x));
            }
        }

        if (!est) apostas.forEach(a => {
            const nums = _numsAposta(a);
            const mes = a.mes || (a.dados_extraidos && a.dados_extraidos.mes_apostado);
            if (mes != null && mes !== '') meses[String(mes)] = (meses[String(mes)] || 0) + 1;
            nums.forEach(num => { freq[num] = (freq[num] || 0) + 1; });
            const hits = nums.filter(num => setSaiu.has(num));
            const ac = (a.resultado && a.resultado.acertos != null) ? Number(a.resultado.acertos) : hits.length;
            somaAcertos += ac;
            dist[ac] = (dist[ac] || 0) + 1;
            if (a.resultado && (a.resultado.mes_ok || a.resultado.acertou_mes)) acertouMes = true;
            if (ac > melhorAc) {
                melhorAc = ac;
                melhorAposta = a.numero_aposta;
                melhorNums = nums.slice().sort((x, y) => x - y);
                melhorHits = hits;
            }
        });

        const setHitsMelhor = new Set(melhorHits);
        const furos = sorteados.filter(d => !freq[d]).sort((a, b) => a - b);
        const cobertas = sorteados.filter(d => freq[d]).sort((a, b) => a - b);
        const maxDist = Math.max(1, ...Object.values(dist));
        const media = somaAcertos / n;
        const mesSorte = resultado.mes_sorteado || (resultado.resultado_sorteio && resultado.resultado_sorteio.mes_sorte);
        const nucleo = Object.entries(freq)
            .filter(e => !setSaiu.has(parseInt(e[0], 10)))
            .sort((a, b) => b[1] - a[1])
            .slice(0, 6)
            .map(e => ({ n: parseInt(e[0], 10), c: e[1] }));

        const estiloBola = (bg, fg, extra) =>
            'display:inline-flex;align-items:center;justify-content:center;min-width:42px;height:42px;border-radius:8px;font-weight:700;font-size:15px;background:' + bg + ';color:' + fg + ';' + (extra || '');
        const bola = (num, tipo, vezes) => {
            const label = pad(num) + (vezes > 0 ? '<small style="font-size:9px;font-weight:600;margin-left:1px;">×' + vezes + '</small>' : '');
            if (tipo === 'furo') {
                return '<span class="me-1 mb-1" title="Saiu e ninguém jogou" style="' + estiloBola('#ECE5C8', '#1a0a00', 'border:2px solid #D4CBA8;') + '">' + pad(num) + '</span>';
            }
            if (tipo === 'hit') {
                return '<span class="me-1 mb-1" title="Saiu e estava nos jogos" style="' + estiloBola('#1F8959', '#fff', 'border:2px solid #176B45;') + '">' + label + '</span>';
            }
            if (tipo === 'vicio') {
                return '<span class="me-1 mb-1" title="Muito apostada e não saiu" style="' + estiloBola('#1a5276', '#fff', 'border:2px solid #154360;') + '">' + label + '</span>';
            }
            if (tipo === 'aposta') {
                return '<span class="me-1 mb-1" title="Apostada" style="' + estiloBola('#ECE5C8', '#1a0a00', 'border:2px solid #D4CBA8;') + '">' + label + '</span>';
            }
            return '<span class="me-1 mb-1" title="Fora dos jogos" style="' + estiloBola('#f4f6f7', '#95a5a6', 'border:1px dashed #bdc3c7;') + '">' + pad(num) + '</span>';
        };

        const volante = [];
        for (let d = 1; d <= 31; d++) {
            const vezes = freq[d] || 0;
            let tipo = 'fora';
            if (setSaiu.has(d) && vezes === 0) tipo = 'furo';
            else if (setSaiu.has(d)) tipo = 'hit';
            else if (vezes >= Math.max(5, Math.ceil(n * 0.5))) tipo = 'vicio';
            else if (vezes > 0) tipo = 'aposta';
            volante.push(bola(d, tipo, vezes));
        }

        const barras = [0, 1, 2, 3, 4, 5, 6, 7].map(k => {
            const q = Number(dist[k] || 0);
            const h = Math.max(q ? 8 : 2, Math.round((q / maxDist) * 56));
            const cor = k >= 4 ? '#1F8959' : (k === 3 ? '#ECE5C8' : '#adb5bd');
            return '<div class="text-center px-1" style="min-width:36px;">' +
                '<div class="d-flex align-items-end justify-content-center" style="height:60px;"><div style="width:18px;height:' + h + 'px;background:' + cor + ';border-radius:4px 4px 0 0;"></div></div>' +
                '<div class="fw-bold" style="font-size:12px;">' + k + '</div>' +
                '<div class="text-muted" style="font-size:11px;">' + q + '</div></div>';
        }).join('');

        const headline = furos.length
            ? furos.length + ' dezena(s) saíram e ninguém jogou — 7 acertos eram impossíveis neste arquivo.'
            : 'Todas as dezenas sorteadas estavam em algum jogo.';
        const mesesHtml = Object.entries(meses).sort((a, b) => b[1] - a[1]).map(e =>
            '<span class="me-2 mb-1 d-inline-flex align-items-center gap-1">' + _badgeMes(e[0]) + '<small class="text-muted">×' + e[1] + '</small></span>'
        ).join('');
        const mesSorteHtml = mesSorte ? _badgeMes(mesSorte) : '—';
        const premiadas = resumo.premiadas || resumo.apostas_premiadas || 0;
        const fato = furos.length
            ? 'No concurso ' + concurso + ', saíram ' + furos.map(pad).join(' e ') + ' e nenhum dos ' + n + ' jogos cobriu.'
            : 'No concurso ' + concurso + ', as 7 dezenas sorteadas apareceram em algum dos ' + n + ' jogos.';

        return `
        <div class="card border-0 shadow-sm mb-3" style="border-top:4px solid #1a5276 !important; background:#f3f6fb;">
            <div class="card-body py-3">
                <h6 class="mb-1" style="color:#1a5276;">
                    <i class="fas fa-lightbulb me-1"></i> Insight — concurso ${concurso}
                </h6>
                <p class="small mb-2"><strong>${fato}</strong> Média ${_fmtNumero(media, 1)} acerto(s). Mês sorteado ${acertouMes ? 'entrou em algum jogo' : 'ficou de fora'}.</p>
                <p class="small text-muted mb-2">Parecer geral do ABS, para o próximo palpite. Vale com o orçamento atual: 10 jogos de 7 dezenas.</p>
                <ol class="small mb-0 ps-3" style="line-height:1.45;">
                    <li class="mb-1"><strong>Dez jogos diferentes.</strong> Não gaste vagas variando ±1 a cartela que ficou verde ou amarela no concurso anterior.</li>
                    <li class="mb-1"><strong>Cubra os dois tetos.</strong> Pelo menos 3 jogos com a última dezena entre 20 e 24, e 3 com a última entre 28 e 31.</li>
                    <li class="mb-1"><strong>Descarte salto grande.</strong> P1 acima de 8, ou alguma posição a mais de 5 do envelope 04 · 08 · 12 · 16 · 20 · 24 · 28. Um ±1 não fecha esse buraco.</li>
                    <li class="mb-1"><strong>Leia o ABS assim.</strong> ≤ 20 só diz que o formato não ficou absurdo (em geral 1 ou 2 acertos). Quatro acertos costuma aparecer com ABS ≤ 7.</li>
                    <li><strong>Gap não substitui a régua.</strong> Gap é a distância entre vizinhos. O jogo 10 14 18 22 26 30 31 tem gaps de 4, vizinho perto de vizinho, e a posição 1 está em 10, seis acima do 04. Os buracos estão certos; o bloco inteiro subiu. A régua olha cada posição; o gap olha só o vizinho.</li>
                </ol>
            </div>
        </div>
        <div class="card border-0 shadow-sm mb-4" style="border-top:4px solid #C9A227 !important; background:#fbf8f0;">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2" style="background:#fbf8f0;">
                <h5 class="mb-0" style="color:#6b5710;">Parecer — concurso ${concurso}</h5>
                <span class="small text-muted">Bater o olho: ouro = saiu e você jogou · vermelho = saiu e ninguém jogou · azul = vício (muito jogado, não saiu)</span>
            </div>
            <div class="card-body">
                <div class="alert ${furos.length ? 'alert-danger' : 'alert-success'} py-2 mb-3">
                    <strong>${headline}</strong>
                    <span class="ms-2">${n} jogos · média ${_fmtNumero(media, 1)} acerto(s) · premiadas ${premiadas} · mês ${acertouMes ? 'sim' : 'não'}</span>
                </div>
                <div class="row g-3 mb-3">
                    <div class="col-lg-6">
                        <div class="small text-muted fw-bold mb-1">O QUE SAIU</div>
                        <div class="d-flex flex-wrap align-items-center gap-1 mb-2">
                            ${sorteados.map(d => bola(d, freq[d] ? 'hit' : 'furo', freq[d] || 0)).join('')}
                            <span class="ms-2">${mesSorteHtml}</span>
                        </div>
                        <div class="small text-muted">Ouro = você cobriu. Vermelho = furo (saiu fora dos jogos).</div>
                    </div>
                    <div class="col-lg-6">
                        <div class="small text-muted fw-bold mb-1">FUROS DESTE CONCURSO</div>
                        <div class="d-flex flex-wrap align-items-center mb-1">
                            ${furos.length ? furos.map(d => bola(d, 'furo')).join('') : '<span class="text-success fw-bold">Nenhum</span>'}
                        </div>
                        <div class="small text-muted">${cobertas.length ? 'Cobertas: ' + cobertas.map(pad).join(' ') : 'Nenhuma sorteada estava nos jogos.'}</div>
                    </div>
                </div>
                <div class="mb-3">
                    <div class="small text-muted fw-bold mb-1">VOLANTE 01–31 — o que você montou neste arquivo</div>
                    <div class="d-flex flex-wrap">${volante.join('')}</div>
                    <div class="small text-muted mt-1">O número pequeno é quantas vezes a dezena entrou nos ${n} jogos. Contorno tracejado = nem apareceu.</div>
                </div>
                <div class="row g-3 mb-3">
                    <div class="col-md-6">
                        <div class="small text-muted fw-bold mb-1">QUASE — melhor cartela (aposta ${melhorAposta != null ? pad(melhorAposta) : '—'}, ${Math.max(melhorAc, 0)} acerto(s))</div>
                        <div class="d-flex flex-wrap mb-1">
                            ${melhorNums.map(d => bola(d, setHitsMelhor.has(d) ? 'hit' : 'aposta')).join('')}
                        </div>
                        <div class="small text-muted">${furos.length && melhorAc < 4 ? 'Para chegar em 4, troque um cinza por um vermelho (furo).' : ''}</div>
                    </div>
                    <div class="col-md-6">
                        <div class="small text-muted fw-bold mb-1">VÍCIO — mais jogadas e não saíram</div>
                        <div class="d-flex flex-wrap mb-1">
                            ${nucleo.length ? nucleo.map(x => bola(x.n, 'vicio', x.c)).join('') : '<span class="text-muted">—</span>'}
                        </div>
                        <div class="small text-muted">No próximo concurso, não recicle esse bloco em 8 de 10 jogos.</div>
                    </div>
                </div>
                <div class="row g-3 align-items-end">
                    <div class="col-md-6">
                        <div class="small text-muted fw-bold mb-1">QUANTOS JOGOS FIZERAM CADA QUANTIDADE DE ACERTOS</div>
                        <div class="d-flex">${barras}</div>
                    </div>
                    <div class="col-md-6">
                        <div class="small text-muted fw-bold mb-1">MESES NOS JOGOS</div>
                        <div class="mb-1">${mesesHtml || '—'}</div>
                        <div class="small text-muted">Sorteado: ${mesSorteHtml} ${acertouMes ? '(algum jogo acertou)' : '(nenhum jogo neste mês)'}</div>
                    </div>
                </div>
            </div>
        </div>`;
    }

    const _POR_PAGINA_CARDS = [100, 500, 1000, 2000, 5000];
    const _pagCards = {};

    function _estadoCards(concurso) {
        if (!_pagCards[concurso]) _pagCards[concurso] = { pagina: 1, por: 100 };
        return _pagCards[concurso];
    }

    function _htmlPagerCards(concurso, total, pagina, por) {
        const totalPaginas = Math.max(1, Math.ceil(total / por) || 1);
        const ini = total ? ((pagina - 1) * por) + 1 : 0;
        const fim = Math.min(pagina * por, total);
        const btn = (rotulo, dest, off) =>
            `<button type="button" class="btn btn-outline-secondary btn-sm" ${off ? 'disabled' : ''} onclick="ConferenciaResultadosUI.paginarCards(${concurso}, ${dest})">${rotulo}</button>`;
        const opcoes = _POR_PAGINA_CARDS.map(n =>
            `<option value="${n}" ${n === por ? 'selected' : ''}>${n}</option>`
        ).join('');
        return `<div class="d-flex flex-wrap justify-content-between align-items-center gap-2 cr-cards-pager">
            <small class="text-muted">Apostas ${ini}–${fim} de ${total}</small>
            <div class="d-flex flex-wrap align-items-center gap-2">
                <label class="small mb-0 d-flex align-items-center gap-1">Por página
                    <select class="form-select form-select-sm" onchange="ConferenciaResultadosUI.mudarPorPaginaCards(${concurso}, this.value)">${opcoes}</select>
                </label>
                <div class="btn-group btn-group-sm">
                    ${btn('«', 1, pagina <= 1)}
                    ${btn('‹', pagina - 1, pagina <= 1)}
                    <button type="button" class="btn btn-outline-secondary btn-sm" disabled>${pagina}/${totalPaginas}</button>
                    ${btn('›', pagina + 1, pagina >= totalPaginas)}
                    ${btn('»', totalPaginas, pagina >= totalPaginas)}
                </div>
            </div>
        </div>`;
    }

    function _htmlCardsConcurso(concurso, resultado) {
        const apostas = resultado.apostas || [];
        const st = _estadoCards(concurso);
        const por = _POR_PAGINA_CARDS.includes(Number(st.por)) ? Number(st.por) : 100;
        st.por = por;
        const total = apostas.length;
        const totalPaginas = Math.max(1, Math.ceil(total / por) || 1);
        if (st.pagina > totalPaginas) st.pagina = totalPaginas;
        if (st.pagina < 1) st.pagina = 1;
        const ini = (st.pagina - 1) * por;
        const fatia = apostas.slice(ini, ini + por);
        const numsOficiais = _numerosOficiais(resultado);
        const sorteadosSet = new Set(numsOficiais.map(n => parseInt(n, 10)));
        const sorteio2Set = new Set((resultado.dezenas_sorteio2 || []).map(n => parseInt(n, 10)));
        const aviso = resultado.lista_parcial
            ? `<div class="alert alert-info py-2">${escTxt(resultado.aviso_lista || 'Lista resumida. Os totais usam o arquivo inteiro.')}</div>`
            : '';
        return `${aviso}
            <h6 class="text-muted"><i class="fas fa-list"></i> Apostas Processadas:</h6>
            ${_htmlPagerCards(concurso, total, st.pagina, por)}
            <div class="row g-3 mt-1">
                ${fatia.map(a => renderizarAposta(a, sorteadosSet, numsOficiais, sorteio2Set)).join('')}
            </div>
            ${total > por ? _htmlPagerCards(concurso, total, st.pagina, por) : ''}`;
    }

    function _pintarCards(concurso) {
        const box = document.getElementById(`container-cards-${concurso}`);
        const resultado = _relatoriosVar[concurso];
        if (!box || !resultado) return;
        box.innerHTML = _htmlCardsConcurso(concurso, resultado);
    }

    function paginarCards(concurso, pagina) {
        const st = _estadoCards(concurso);
        st.pagina = Math.max(1, Number(pagina) || 1);
        _pintarCards(concurso);
        const box = document.getElementById(`container-cards-${concurso}`);
        if (box) box.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function mudarPorPaginaCards(concurso, por) {
        const st = _estadoCards(concurso);
        const n = Number(por);
        st.por = _POR_PAGINA_CARDS.includes(n) ? n : 100;
        st.pagina = 1;
        _pintarCards(concurso);
    }

    function renderizarRelatorioConcurso(concurso, resultado) {
        const resumo = resultado.resumo || {};
        const investido = resumo.total_investido ?? 0;
        const ganho = resumo.total_ganho ?? 0;
        const lucro = ganho - investido;
        const roiNum = investido > 0 ? ((lucro / investido) * 100) : 0;
        const roi = _fmtNumero(roiNum, 2);

        const numsOficiais = _numerosOficiais(resultado);
        _guardarOrdens(concurso, resultado, numsOficiais);
        if (global.ConferenciaVolanteUi) global.ConferenciaVolanteUi.guardar(concurso, resultado);
        const sorteadosSet = new Set(numsOficiais.map(n => parseInt(n, 10)));
        const fonte = resultado.fonte_dados || resultado.origem || 'JSON';
        const fonteBadge = fonte === 'JSON'
            ? '<span class="badge bg-info"><i class="fas fa-file-code"></i> Dados: arquivo JSON</span>'
            : '<span class="badge bg-secondary"><i class="fas fa-images"></i> Dados: Screenshots OCR</span>';

        const resumoProc = renderizarResumoProcessamento(resultado, resultado._elapsedMs);
        _relatoriosVar[concurso] = resultado;
        _pagCards[concurso] = { pagina: 1, por: 100 };
        const fundoFin = lucro >= 0 ? (_ehDiaSorte() ? '#1F8959' : '#198754') : '#dc3545';
        const cardFinanceiro = `<div class="card text-white h-100" style="background:${fundoFin};border:none;">
                    <div class="card-body">
                        <h6 class="mb-2">Resultado Financeiro</h6>
                        <div class="mb-1"><small>Investido:</small><strong class="ms-2">${fmtMoeda(investido)}</strong></div>
                        <div class="mb-1"><small>Ganho:</small><strong class="ms-2">${fmtMoeda(ganho)}</strong></div>
                        <hr class="my-2" style="border-color:rgba(255,255,255,.75);opacity:1;">
                        <div>
                            <strong>${lucro >= 0 ? 'LUCRO' : 'PREJUÍZO'}:</strong>
                            <strong class="ms-2 fs-5">${fmtMoeda(Math.abs(lucro))}</strong>
                            <span class="ms-2">(${roiNum >= 0 ? '+' : ''}${roi}%)</span>
                        </div>
                    </div>
                </div>`;

        const blocoVariancia = `<div id="cr-variancia-mount-${concurso}"></div>`;

        return `
        ${resumoProc}
        <div class="alert alert-light border mb-4">
            ${fonteBadge}
            <small class="ms-2 text-muted">Apostas carregadas do arquivo apostas.json</small>
        </div>

        <div class="row mb-4">
            <div class="col-md-6">
                <div class="card bg-light">
                    <div class="card-body">
                        <div class="d-flex justify-content-between align-items-center mb-3">
                            <h6 class="text-muted mb-0">Resultado Oficial</h6>
                            <button type="button" class="btn btn-sm btn-warning fw-bold"
                                onclick="ConferenciaResultadosUI.toggleOrdemNumeros(${concurso})"
                                id="toggle-ordem-${concurso}"
                                data-ordem="crescente"
                                title="Alternar entre ordem crescente e ordem de sorteio">
                                <i class="fas fa-sort-amount-down"></i> Nº Ordem
                            </button>
                        </div>
                        <div class="d-flex flex-wrap gap-2${(_ordemCrescente[concurso] || []).length >= 12 ? ' cr-bolas-muitas' : ''}" id="numeros-resultado-${concurso}">
                            ${_ordemCrescente[concurso].map(n => `
                                <span class="cr-bola-oficial">${n}</span>`).join('')}
                        </div>
                        ${_ehDiaSorte() && resultado.mes_sorteado ? `<div class="mt-2">${_badgeMes(resultado.mes_sorteado)}</div>` : (resultado.mes_sorteado ? `<span class="badge bg-secondary mt-2">${resultado.mes_sorteado}</span>` : '')}
                        ${(resultado.trevos_sorteados || []).length ? `<div class="mt-2 small">Trevos sorteados: ${resultado.trevos_sorteados.join(' ')}</div>` : ''}
                        ${resultado.time_sorteado ? `<div class="mt-2 small">Time do Coração: ${escTxt(resultado.time_sorteado)}</div>` : ''}
                        ${(resultado.dezenas_sorteio2 || []).length ? `<div class="mt-2 small">2º sorteio: ${resultado.dezenas_sorteio2.join(' ')}</div>` : ''}
                    </div>
                </div>
            </div>
            <div class="col-md-6">
                ${cardFinanceiro}
            </div>
        </div>

        ${_ehDiaSorte() ? renderizarInsightEParecer(concurso, resultado) : ''}

        ${renderizarCobertura(resultado)}
        ${renderizarDistribuicaoFaixas(resumo)}

        <div class="d-flex justify-content-center mb-4 mt-2">
            <div class="btn-group shadow-sm cr-visao-toggle" role="group">
                <button type="button" class="btn btn-outline-primary active px-4 py-2"
                    id="btn-visao-cards-${concurso}"
                    onclick="ConferenciaResultadosUI.alternarVisao(${concurso}, 'cards')">
                    <i class="fas fa-th-large me-1"></i> Visão em Cards
                </button>
                <button type="button" class="btn btn-outline-primary px-4 py-2"
                    id="btn-visao-variancia-${concurso}"
                    onclick="ConferenciaResultadosUI.alternarVisao(${concurso}, 'variancia')">
                    <i class="fas fa-table me-1"></i> Análise de Variância
                </button>
                <button type="button" class="btn btn-outline-primary px-4 py-2"
                    id="btn-visao-volante-${concurso}"
                    onclick="ConferenciaResultadosUI.alternarVisao(${concurso}, 'volante')">
                    <i class="fas fa-clone me-1"></i> Volante
                </button>
            </div>
        </div>

        <div id="container-cards-${concurso}">
            ${_htmlCardsConcurso(concurso, resultado)}
        </div>

        <div id="container-variancia-${concurso}" style="display:none;">
            ${blocoVariancia}
        </div>

        <div id="container-volante-${concurso}" style="display:none;"></div>

        <div class="mt-4">
            <button type="button" class="btn btn-success me-2" onclick="ConferenciaResultadosUI.exportarRelatorio(${concurso}, 'csv')">
                <i class="fas fa-file-csv"></i> Exportar CSV
            </button>
            <button type="button" class="btn btn-warning text-dark" onclick="ConferenciaResultadosUI.exportarRelatorio(${concurso}, 'json')">
                <i class="fas fa-file-code"></i> Exportar JSON
            </button>
        </div>`;
    }

    function renderizarConsolidado(resultadosProcessamento) {
        let totalInvestido = 0, totalGanho = 0, totalApostas = 0, totalConcursos = 0;
        const distribuicaoGeral = {};

        Object.values(resultadosProcessamento).forEach(r => {
            if (!r.sucesso) return;
            totalConcursos++;
            totalInvestido += r.resumo?.total_investido || 0;
            totalGanho += r.resumo?.total_ganho || 0;
            totalApostas += r.resumo?.total_apostas_validas || r.resumo?.total_apostas || 0;
            Object.entries(r.resumo?.distribuicao_faixas || {}).forEach(([faixa, dados]) => {
                if (!distribuicaoGeral[faixa]) distribuicaoGeral[faixa] = { quantidade: 0, total_ganho: 0 };
                distribuicaoGeral[faixa].quantidade += dados.quantidade;
                distribuicaoGeral[faixa].total_ganho += dados.total_ganho;
            });
        });

        const lucro = totalGanho - totalInvestido;
        const roiNum = totalInvestido > 0 ? ((lucro / totalInvestido) * 100) : 0;
        const roi = _fmtNumero(roiNum, 2);

        const blocoFaixas = _htmlLinhasFaixas(distribuicaoGeral, totalGanho);
        const resumoTopo = renderizarResumoProcessamentoAgregado(resultadosProcessamento);

        return `
        ${resumoTopo}
        <div class="row mb-4 g-3">
            <div class="col-md-3"><div class="card text-center"><div class="card-body"><h6 class="text-muted">Concursos</h6><h3 class="mb-0">${totalConcursos}</h3></div></div></div>
            <div class="col-md-3"><div class="card text-center"><div class="card-body"><h6 class="text-muted">Apostas</h6><h3 class="mb-0">${totalApostas}</h3></div></div></div>
            <div class="col-md-3"><div class="card text-center bg-danger text-white"><div class="card-body"><h6>Investido</h6><h4 class="mb-0">${fmtMoeda(totalInvestido)}</h4></div></div></div>
            <div class="col-md-3"><div class="card text-center ${lucro >= 0 ? 'bg-success' : 'bg-danger'} text-white"><div class="card-body">
                <h6>${lucro >= 0 ? 'LUCRO' : 'PREJUÍZO'}</h6><h4 class="mb-0">${fmtMoeda(Math.abs(lucro))}</h4>
                <small>(${roiNum >= 0 ? '+' : ''}${roi}% ROI)</small>
            </div></div></div>
        </div>
        <h6 style="color:var(--primary-dark)">Distribuição consolidada por faixa:</h6>
        <table class="table table-sm cr-faixas"><thead><tr><th>Faixa</th><th class="cr-qtd">Quantidade</th><th class="cr-moeda">Total Ganho</th></tr></thead>
        <tbody>${blocoFaixas.rows || '<tr><td colspan="3" class="text-muted text-center">Sem prêmios</td></tr>'}${blocoFaixas.rodape}</tbody></table>`;
    }

    const _FIXOS_DS = { '4 acertos': 5, '5 acertos': 25, 'Mês': 2.5 };

    function _completarPremiosFixosDiaSorte(resultado) {
        if (!_ehDiaSorte() || !resultado || !resultado.sucesso) return;
        let mudou = false;
        (resultado.apostas || []).forEach(ap => {
            const res = ap.resultado || (ap.resultado = {});
            const detalhes = Array.isArray(res.detalhes_premios) ? res.detalhes_premios : (res.detalhes_premios = []);
            detalhes.forEach(d => {
                const unit = _FIXOS_DS[d.descricao];
                if (unit != null && !(Number(d.valor) > 0)) {
                    d.valor = Math.round(unit * (Number(d.quantidade) || 1) * 100) / 100;
                    mudou = true;
                }
            });
            if (res.mes_ok && !detalhes.some(d => d.descricao === 'Mês')) {
                detalhes.push({ descricao: 'Mês', quantidade: 1, valor: _FIXOS_DS['Mês'] });
                res.faixas_atingidas = (res.faixas_atingidas || []).concat(['Mês']);
                mudou = true;
            }
            const soma = detalhes.reduce((s, d) => s + (Number(d.valor) || 0), 0);
            if (soma > 0 && !(Number(ap.valor_ganho) > 0)) {
                ap.valor_ganho = Math.round(soma * 100) / 100;
                res.valor_premio = ap.valor_ganho;
                res.premiado = true;
                mudou = true;
            }
        });
        if (!mudou || resultado.lista_parcial) return;
        const dist = {};
        let total = 0;
        let premiadas = 0;
        (resultado.apostas || []).forEach(ap => {
            const g = Number(ap.valor_ganho) || 0;
            total += g;
            if (g > 0) premiadas++;
            (ap.resultado?.detalhes_premios || []).forEach(d => {
                if (!(Number(d.valor) > 0)) return;
                const slot = dist[d.descricao] || { quantidade: 0, total_ganho: 0 };
                slot.quantidade += Number(d.quantidade) || 1;
                slot.total_ganho = Math.round((slot.total_ganho + Number(d.valor)) * 100) / 100;
                dist[d.descricao] = slot;
            });
        });
        const resumo = resultado.resumo || (resultado.resumo = {});
        resumo.total_ganho = Math.round(total * 100) / 100;
        resumo.lucro = Math.round((resumo.total_ganho - (resumo.total_investido || 0)) * 100) / 100;
        resumo.roi = resumo.total_investido ? Math.round((resumo.lucro / resumo.total_investido) * 10000) / 100 : 0;
        resumo.distribuicao_faixas = dist;
        resumo.premiadas = premiadas;
    }

    function mostrarResultados(resultadosProcessamento) {
        Object.values(resultadosProcessamento || {}).forEach(_completarPremiosFixosDiaSorte);
        const area = document.getElementById('cdAreaResultados');
        const semRes = document.getElementById('cdSemResultados');
        const conteudo = document.getElementById('cdConteudoResultados');
        if (!area || !conteudo) return;

        const keys = Object.keys(resultadosProcessamento).filter(k => resultadosProcessamento[k].sucesso);
        if (!keys.length) return;

        area.style.display = 'block';
        if (semRes) semRes.style.display = 'none';
        conteudo.style.display = 'block';

        const tabsList = document.getElementById('cdTabsConcursos');
        const tabsContent = document.getElementById('cdTabsContent');
        tabsList.querySelectorAll('li').forEach(li => li.remove());
        tabsContent.querySelectorAll('[id^="cd-tab-pane-"]').forEach(el => el.remove());

        keys.sort((a, b) => b - a).forEach(concurso => {
            const resultado = resultadosProcessamento[concurso];
            const resumo = resultado.resumo || {};
            const temPremio = (resumo.total_ganho || 0) > 0;
            let trofeu = '';
            if (temPremio) {
                trofeu = `<span class="cr-valor-ganho-badge">${fmtMoeda(resumo.total_ganho)}</span>`;
            }

            const li = document.createElement('li');
            li.className = 'nav-item';
            li.innerHTML = `<button class="nav-link" data-bs-toggle="tab" data-bs-target="#cd-tab-pane-${concurso}" type="button">
                <i class="fas fa-trophy text-success"></i> Concurso ${concurso} ${trofeu}
            </button>`;
            tabsList.appendChild(li);

            const pane = document.createElement('div');
            pane.className = 'tab-pane fade';
            pane.id = `cd-tab-pane-${concurso}`;
            pane.innerHTML = renderizarRelatorioConcurso(concurso, resultado);
            tabsContent.appendChild(pane);
        });

        const consolidadoEl = document.getElementById('cdRelatorioConsolidado');
        const consolidadoPane = document.getElementById('cd-consolidado');
        const mostrarConsolidado = keys.length > 1;
        if (consolidadoEl) {
            consolidadoEl.innerHTML = mostrarConsolidado
                ? renderizarConsolidado(resultadosProcessamento)
                : '';
        }
        if (consolidadoPane) {
            consolidadoPane.classList.remove('show', 'active');
            consolidadoPane.style.display = '';
        }
        if (mostrarConsolidado && tabsList) {
            const liCons = document.createElement('li');
            liCons.className = 'nav-item';
            liCons.innerHTML = `<button class="nav-link" data-bs-toggle="tab" data-bs-target="#cd-consolidado" type="button">Consolidado</button>`;
            tabsList.insertBefore(liCons, tabsList.firstChild);
        }

        const firstTab = tabsList.querySelector('li:nth-child(2) button') || tabsList.querySelector('.nav-link');
        if (firstTab && typeof bootstrap !== 'undefined') {
            bootstrap.Tab.getOrCreateInstance(firstTab).show();
        } else if (firstTab) {
            firstTab.classList.add('active');
            const alvo = document.querySelector(firstTab.getAttribute('data-bs-target'));
            if (alvo) {
                alvo.classList.add('show', 'active');
                alvo.style.display = 'block';
            }
        }

        area.scrollIntoView({ behavior: 'smooth' });
    }

    function alternarVisao(concurso, visao) {
        const panes = [
            ['cards', `btn-visao-cards-${concurso}`, `container-cards-${concurso}`],
            ['variancia', `btn-visao-variancia-${concurso}`, `container-variancia-${concurso}`],
            ['volante', `btn-visao-volante-${concurso}`, `container-volante-${concurso}`],
        ];
        if (!document.getElementById(panes[0][2])) return;
        panes.forEach(([nome, btnId, boxId]) => {
            const btn = document.getElementById(btnId);
            const box = document.getElementById(boxId);
            const on = visao === nome;
            if (btn) btn.classList.toggle('active', on);
            if (box) box.style.display = on ? 'block' : 'none';
        });
        if (visao === 'variancia') {
            const mount = document.getElementById(`cr-variancia-mount-${concurso}`);
            if (mount && mount.dataset.pronto !== '1' && _relatoriosVar[concurso]) {
                mount.innerHTML = renderizarVarianciaDiaSorte(concurso, _relatoriosVar[concurso]);
                mount.dataset.pronto = '1';
            }
            const cVar = document.getElementById(`container-variancia-${concurso}`);
            const freq = cVar && cVar.querySelector('[id^="cr-freq-abs-pasta-"]');
            if (freq && freq.dataset.carregado !== '1') {
                freq.dataset.carregado = '1';
                carregarFrequenciaAbsPasta(freq.id);
            }
            const hist = cVar && cVar.querySelector('[id^="cr-hist-abs-pasta-"]');
            if (hist && hist.dataset.carregado !== '1') {
                hist.dataset.carregado = '1';
                carregarHistoricoAbsPasta(hist.id, 1);
            }
        }
        if (visao === 'volante' && global.ConferenciaVolanteUi) global.ConferenciaVolanteUi.montar(concurso);
    }

    async function toggleOrdemNumeros(concurso) {
        const container = document.getElementById(`numeros-resultado-${concurso}`);
        const btn = document.getElementById(`toggle-ordem-${concurso}`);
        if (!container || !btn || !_ordemCrescente[concurso]) return;
        if (!_ordemExplicita[concurso] && _ehDiaSorte()) {
            btn.disabled = true;
            await _carregarMapaOrdemSorteio();
            _aplicarOrdemDoMapa(concurso);
            btn.disabled = false;
        }
        const crescente = _ordemCrescente[concurso];
        const sorteio = _ordemSorteio[concurso];
        if (!crescente || !sorteio) return;

        const indoParaSorteio = (btn.dataset.ordem || 'crescente') !== 'sorteio';
        const display = indoParaSorteio ? sorteio : crescente;
        btn.dataset.ordem = indoParaSorteio ? 'sorteio' : 'crescente';
        btn.classList.toggle('btn-warning', !indoParaSorteio);
        btn.classList.toggle('btn-primary', indoParaSorteio);
        btn.innerHTML = indoParaSorteio
            ? '<i class="fas fa-random"></i> Ordem Sorteio'
            : '<i class="fas fa-sort-amount-down"></i> Nº Ordem';
        container.innerHTML = display.map(n => `<span class="cr-bola-oficial">${n}</span>`).join('');
    }

    function exportarRelatorio(concurso, formato) {
        window.open(`/central-conferencias/api/conferencia-apostas/exportar/${concurso}?formato=${formato}`, '_blank');
    }

    async function abrirHistoricoAposta(numeros, btnElement) {
        if (!numeros || !numeros.length) return;
        const btn = btnElement;
        const originalHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Buscando...';

        try {
            const resp = await fetch('/central-conferencias/api/conferencia-apostas/historico-aposta', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ numeros })
            });
            const data = await resp.json();
            btn.disabled = false;
            btn.innerHTML = originalHtml;

            if (!data.sucesso) {
                alert(data.mensagem || 'Erro ao buscar histórico.');
                return;
            }

            const historico = data.historico || [];
            const numerosStr = (data.numeros_apostados || numeros)
                .map(n => _pad2(n))
                .join(' ');

            let html = `<p class="mb-2">Histórico para a aposta: <strong>${numerosStr}</strong></p>`;
            if (!historico.length) {
                html += '<div class="alert alert-warning mb-0"><i class="fas fa-info-circle"></i> Nenhum concurso com 4 ou mais acertos encontrado no histórico.</div>';
            } else {
                html += '<div class="table-responsive" style="max-height:360px;overflow-y:auto;">';
                html += '<table class="table table-sm align-middle mb-0"><thead><tr><th>Concurso</th><th>Data</th><th>Acertos</th><th>Sorteados</th></tr></thead><tbody>';
                historico.forEach(h => {
                    let badgeClass = 'bg-secondary';
                    if (h.acertos >= 6) badgeClass = 'bg-success';
                    else if (h.acertos === 5) badgeClass = 'bg-success';
                    else if (h.acertos === 4) badgeClass = 'bg-warning text-dark';
                    html += `<tr>
                        <td>${h.concurso}</td>
                        <td>${h.data || ''}</td>
                        <td><span class="badge ${badgeClass}">${h.acertos} acertos</span></td>
                        <td class="font-monospace small">${(_mod().positional ? (h.sorteados || []) : (h.sorteados || []).slice().sort((a,b)=>a-b)).map(n => _pad2(n)).join(' ')}</td>
                    </tr>`;
                });
                html += '</tbody></table></div>';
            }

            let modalWrapper = document.getElementById('cr-modal-historico');
            if (!modalWrapper) {
                modalWrapper = document.createElement('div');
                modalWrapper.id = 'cr-modal-historico';
                modalWrapper.innerHTML = `
                <div class="modal fade" tabindex="-1" aria-hidden="true">
                    <div class="modal-dialog modal-lg modal-dialog-scrollable">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h5 class="modal-title"><i class="fas fa-search-plus me-2"></i>Histórico da Aposta</h5>
                                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                            </div>
                            <div class="modal-body"></div>
                        </div>
                    </div>
                </div>`;
                document.body.appendChild(modalWrapper);
            }
            const modalEl = modalWrapper.querySelector('.modal');
            const bodyEl = modalWrapper.querySelector('.modal-body');
            bodyEl.innerHTML = html;
            if (typeof bootstrap !== 'undefined') {
                const instance = bootstrap.Modal.getOrCreateInstance(modalEl);
                instance.show();
            }
        } catch (err) {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
            alert('Erro de conexão ao buscar histórico: ' + err.message);
        }
    }

    function _contagemResumo(resultado) {
        const resumo = resultado.resumo || {};
        const erros = (resultado.erros || []).length;
        const validas = Number(resumo.total_apostas_validas ?? resumo.total_apostas) || 0;
        const total = validas + erros;
        const premiadas = Number(resumo.premiadas) || 0;
        const taxa = total > 0 ? _fmtNumero((validas / total) * 100, 1) : '0,0';
        return { total, validas, erros, premiadas, taxa, tempo: resultado._elapsedMs };
    }

    function _htmlResumoProcessamento(dados) {
        return `
        <div class="card border-0 shadow-sm mb-4 cr-resumo-proc">
            <div class="card-header text-white fw-bold">
                <i class="fas fa-clipboard-check me-2"></i>Resumo Final do Processamento
            </div>
            <div class="card-body">
                <div class="row g-3">
                    <div class="col-6 col-md-3">
                        <div class="text-center p-3 rounded h-100" style="background:var(--accent-light,#fffaf0);">
                            <i class="fas fa-list-ol fa-2x mb-2" style="color:var(--primary,#c08b00)"></i>
                            <h5 class="mb-0">${dados.total}</h5>
                            <small class="text-muted">Total de Apostas</small>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="text-center p-3 rounded h-100" style="background:var(--accent-light,#fffaf0);">
                            <i class="fas fa-check-circle fa-2x mb-2" style="color:var(--primary-dark,#996e00)"></i>
                            <h5 class="mb-0" style="color:var(--primary-dark,#996e00)">${dados.validas}</h5>
                            <small class="text-muted">Apostas Válidas</small>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="text-center p-3 rounded h-100" style="background:#fff8e8;">
                            <i class="fas fa-exclamation-triangle fa-2x mb-2" style="color:#b28704"></i>
                            <h5 class="mb-0" style="color:#b28704">${dados.erros}</h5>
                            <small class="text-muted">Com Erros/Incompletas</small>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="text-center p-3 rounded h-100" style="background:var(--accent-light,#fffaf0);">
                            <i class="fas fa-trophy fa-2x mb-2" style="color:#e6a800"></i>
                            <h5 class="mb-0 cr-total-ganho">${dados.premiadas}</h5>
                            <small class="text-muted">Apostas Premiadas</small>
                        </div>
                    </div>
                </div>
                <div class="mt-3 mb-0 py-2 px-3 rounded d-flex flex-wrap justify-content-between align-items-center gap-2" style="background:var(--accent-light,#fffaf0);border:1px solid #f3e0a0;">
                    <div>
                        <i class="fas fa-info-circle me-1" style="color:var(--primary,#c08b00)"></i>
                        <strong>Taxa de Sucesso:</strong>
                        ${dados.taxa}% das apostas foram processadas com sucesso
                    </div>
                    <small class="text-muted">
                        <i class="fas fa-clock"></i>
                        Processado em: <strong>${_tempoLabel(dados.tempo)}</strong>
                    </small>
                </div>
            </div>
        </div>`;
    }

    function renderizarResumoProcessamento(resultado) {
        return _htmlResumoProcessamento(_contagemResumo(resultado || {}));
    }

    function renderizarResumoProcessamentoAgregado(resultadosProcessamento) {
        const acc = { total: 0, validas: 0, erros: 0, premiadas: 0, tempo: null };
        Object.values(resultadosProcessamento || {}).forEach(r => {
            if (!r || !r.sucesso) return;
            const c = _contagemResumo(r);
            acc.total += c.total;
            acc.validas += c.validas;
            acc.erros += c.erros;
            acc.premiadas += c.premiadas;
            if (c.tempo != null) acc.tempo = c.tempo;
        });
        acc.taxa = acc.total > 0 ? _fmtNumero((acc.validas / acc.total) * 100, 1) : '0,0';
        return _htmlResumoProcessamento(acc);
    }

    function _faixasUi() {
        const raw = _mod().faixas || [];
        const lista = raw.map(item => {
            if (Array.isArray(item)) return { minimo: Number(item[0]), rotulo: String(item[1]) };
            return { minimo: Number(item.minimo), rotulo: String(item.rotulo || '') };
        }).filter(f => f.rotulo);
        if (lista.length) return lista.slice().sort((a, b) => a.minimo - b.minimo);
        if (_ehDiaSorte()) return [4, 5, 6, 7].map(n => ({ minimo: n, rotulo: n + ' acertos' }));
        return [];
    }

    function _marcaFaixa(res, rotulo) {
        const lista = [];
        ((res && res.faixas_atingidas) || []).forEach(f => lista.push(String(f).trim()));
        if (!lista.length && res && res.faixa) {
            String(res.faixa).split(' + ').forEach(p => lista.push(p.trim()));
        }
        return lista.some(f => f === rotulo || f.endsWith(' ' + rotulo));
    }

    function _textoAcertosAbs(s) {
        const faixas = _faixasUi();
        const partes = faixas.map(f => `${f.minimo}→${(s.tiers && s.tiers[f.rotulo]) || 0}`);
        if (_mod().hasMes) partes.push(`M→${s.mes || 0}`);
        if (_mod().hasTime) partes.push(`T→${s.time || 0}`);
        return partes.length ? 'Acertos: ' + partes.join(' · ') : `${s.apostas} aposta(s)`;
    }

    function _legendaAbs(stats) {
        const linha = (fundo, rotulo, faixa, s) => `
            <div class="col-md-4">
                <div class="d-flex align-items-start gap-2 p-2 rounded border bg-white h-100">
                    <span class="badge mt-1" style="min-width:64px;${fundo}">${rotulo}</span>
                    <div class="small">
                        <div class="fw-semibold">${faixa}</div>
                        <div class="text-muted">${s.apostas} aposta(s) nesta faixa</div>
                        <div class="mt-1">${_textoAcertosAbs(s)}</div>
                    </div>
                </div>
            </div>`;
        return `
            <div class="border rounded mb-3 py-2 px-3 cr-var-legenda" style="font-size:.82rem;">
                <div class="fw-bold mb-2" style="color:var(--primary-dark,#996e00)">
                    <i class="fas fa-info-circle me-1"></i> Legenda ABS — erro do desvio posicional
                </div>
                <div class="row g-2">
                    ${linha('background:#d8f3e4;color:#146c43;', 'Verde', 'ABS ≤ 7', stats.verde)}
                    ${linha('background:#fff3cd;color:#664a00;', 'Amarelo', 'ABS 8–14', stats.amarelo)}
                    ${linha('background:#f1f3f5;color:#495057;', 'Neutro', 'ABS > 14', stats.neutro)}
                </div>
            </div>`;
    }

    function _podeMedirBolao() {
        const mod = _mod();
        if (mod.positional || mod.key === 'lotomania') return false;
        const combo = Number(mod.combo) || 0;
        const max = Number(mod.pickMax) || combo;
        return max > combo;
    }

    function _absBolaoAtivo() {
        if (!_podeMedirBolao()) return false;
        try { return sessionStorage.getItem('cr-abs-bolao') === '1'; } catch (e) { return false; }
    }

    function _nComb(n, k) {
        if (k < 0 || n < k) return Infinity;
        const kk = Math.min(k, n - k);
        let r = 1;
        for (let i = 1; i <= kk; i++) r = r * (n - kk + i) / i;
        return r;
    }

    function _melhorComboAbs(numeros, sorteados) {
        const k = sorteados.length;
        const base = [...numeros].sort((a, b) => a - b);
        const n = base.length;
        if (n < k || _nComb(n, k) > 50000) return null;
        let melhor = null;
        let melhorAbs = Infinity;
        let verdes = 0;
        let ate20 = 0;
        const escolhidos = [];
        function walk(start) {
            if (escolhidos.length === k) {
                let soma = 0;
                for (let i = 0; i < k; i++) soma += Math.abs(escolhidos[i] - sorteados[i]);
                if (soma < melhorAbs) {
                    melhorAbs = soma;
                    melhor = escolhidos.slice();
                }
                if (soma <= 7) verdes++;
                if (soma <= 20) ate20++;
                return;
            }
            const faltam = k - escolhidos.length;
            for (let i = start; i <= n - faltam; i++) {
                escolhidos.push(base[i]);
                walk(i + 1);
                escolhidos.pop();
            }
        }
        walk(0);
        return { dezenas: melhor, abs: melhorAbs, verdes, ate20, qtd: n };
    }

    function _linhasVarianciaDiaSorte(resultado, maxAbs, montarLinhas, maxLinhas) {
        const positional = !!_mod().positional;
        const hasMes = !!_mod().hasMes;
        const hasTime = !!_mod().hasTime;
        const faixas = _faixasUi();
        const topo = faixas.length ? Math.max(...faixas.map(f => f.minimo)) : null;
        const bruto = [..._numerosOficiais(resultado)].map(n => parseInt(n, 10)).filter(n => !isNaN(n));
        const sorteados = positional ? bruto : bruto.slice().sort((a, b) => a - b);
        const oficiais = sorteados.length || Number(_mod().combo) || 7;
        const bolao = _absBolaoAtivo();
        const mesSorteado = resultado.mes_sorteado || '';
        const novo = () => ({ apostas: 0, tiers: {}, mes: 0, time: 0 });
        const stats = { verde: novo(), amarelo: novo(), neutro: novo() };
        let totalValidas = 0;
        const linhas = [];
        let exibidas = 0;
        const valoresAbs = [];

        (resultado.apostas || []).forEach((aposta, rowIdx) => {
            const numeros = (aposta.numeros_apostados || []).map(n => parseInt(n, 10)).filter(n => !isNaN(n));
            if (numeros.length < oficiais) return;
            let ordenados = positional ? numeros.slice(0, oficiais) : [...numeros].sort((a, b) => a - b);
            let medida = null;
            if (bolao && !positional && numeros.length > oficiais) {
                medida = _melhorComboAbs(numeros, sorteados);
                if (medida && medida.dezenas) ordenados = medida.dezenas;
            }
            let somaAbs = 0;
            let deltas = 0;
            for (let i = 0; i < oficiais; i++) {
                if (ordenados[i] === undefined || sorteados[i] === undefined) continue;
                somaAbs += Math.abs(ordenados[i] - sorteados[i]);
                deltas++;
            }
            if (!deltas) return;
            if (!medida) {
                medida = {
                    qtd: numeros.length,
                    verdes: somaAbs <= 7 ? 1 : 0,
                    ate20: somaAbs <= 20 ? 1 : 0,
                };
            }
            totalValidas++;
            valoresAbs.push(somaAbs);
            if (maxAbs != null && somaAbs > maxAbs) return;

            const resAp = aposta.resultado || {};
            const bucket = somaAbs <= 7 ? 'verde' : somaAbs <= 14 ? 'amarelo' : 'neutro';
            stats[bucket].apostas++;
            faixas.forEach(f => {
                if (_marcaFaixa(resAp, f.rotulo)) stats[bucket].tiers[f.rotulo] = (stats[bucket].tiers[f.rotulo] || 0) + 1;
            });
            const mesOk = hasMes && (resAp.mes_ok === true || resAp.acertou_mes === true || _marcaFaixa(resAp, 'Mês'));
            const timeOk = hasTime && ((resAp.faixas_atingidas || []).some(f => /time/i.test(String(f))) || /time/i.test(String(resAp.faixa || '')));
            if (mesOk) stats[bucket].mes++;
            if (timeOk) stats[bucket].time++;
            exibidas++;
            if (montarLinhas === false || (maxLinhas && linhas.length >= maxLinhas)) return;

            const marcaQtd = bolao && medida.qtd > oficiais ? ` · ${medida.qtd} dez` : '';
            const dataLabel = `${resultado.data_sorteio || resultado.resultado_sorteio?.data || ''} - ${resultado.concurso || ''} - ${aposta.numero_aposta ?? rowIdx + 1}${marcaQtd}`;
            const sete = !!resAp.premio_maximo;
            const faixaVerde = !sete && !!resAp.premiado;
            const fundoLinha = faixaVerde ? 'background:#e8f6ee;' : '';
            const cel = (conteudo, extra) => `<td class="align-middle text-center p-1" style="${fundoLinha}border:1px dashed #dee2e6;${extra || ''}">${conteudo}</td>`;
            const bola = (n, classe, centro) => `<div style="width:26px;height:26px;line-height:26px;margin:0 auto;border-radius:4px;${centro ? 'text-align:center;' : ''}" class="${classe}">${_fmtDezenaAbs(n)}</div>`;

            let jogados = '';
            let sorteadosHtml = '';
            let diffHtml = '';
            const diffs = [];
            for (let i = 0; i < oficiais; i++) {
                const num = ordenados[i];
                const sort = sorteados[i];
                const perto = num !== undefined && sort !== undefined && Math.abs(num - sort) === 1;
                const igual = num !== undefined && num === sort;
                const cls = igual ? 'cr-var-hit' : perto ? 'cr-var-perto' : 'text-secondary';
                jogados += cel(num !== undefined ? bola(num, cls, true) : '-');
                sorteadosHtml += cel(sort !== undefined ? bola(sort, cls) : '');
                if (num !== undefined && sort !== undefined) {
                    const delta = num - sort;
                    diffs.push(String(delta));
                    diffHtml += cel(delta === 0 ? '' : delta, `color:${delta < 0 ? '#8b3a3a' : '#333'};`);
                } else {
                    diffs.push('');
                    diffHtml += cel('');
                }
            }
            if (hasMes) {
                const mesJogado = aposta.mes || '';
                jogados += cel(mesJogado ? _badgeMes(mesJogado) : '-');
                sorteadosHtml += cel(mesSorteado ? _badgeMes(mesSorteado) : '-');
            }
            const absCor = somaAbs <= 7 ? 'color:var(--primary-dark);font-weight:700;' : somaAbs <= 14 ? 'color:var(--accent);font-weight:700;' : '';
            const x = (v) => v ? 'X' : '';
            let acertosHtml = '';
            faixas.forEach(f => {
                const marca = _marcaFaixa(resAp, f.rotulo);
                const extra = f.minimo === topo ? 'color:var(--primary-dark);font-weight:700;' : '';
                acertosHtml += cel(x(marca), extra);
            });
            if (hasMes) acertosHtml += cel(x(mesOk));
            if (hasTime) acertosHtml += cel(x(timeOk));
            const ordemAposta = Number(aposta.numero_aposta) || (rowIdx + 1);
            linhas.push(`<tr class="linha-resumo-abs ${sete ? 'cr-linha-maximo' : (faixaVerde ? 'cr-linha-acerto' : '')}" data-sort-data="${ordemAposta}" data-filtro-jogados="${ordenados.slice(0, oficiais).map(_fmtDezenaAbs).join(' ')}" data-filtro-sorteados="${sorteados.map(_fmtDezenaAbs).join(' ')}" data-filtro-diff="${diffs.join(' ')}" data-filtro-abs="${somaAbs}" data-filtro-verde="${medida.verdes}" data-filtro-ate20="${medida.ate20}">
                <td class="align-middle text-center text-nowrap p-1 text-muted fw-bold" style="font-size:.8rem;${fundoLinha}">${dataLabel}</td>
                ${jogados}<td class="cr-var-sep"></td>
                ${sorteadosHtml}<td class="cr-var-sep-diff"></td>
                ${diffHtml}<td class="cr-var-sep-sm"></td>
                <td class="align-middle text-center" style="${fundoLinha}${absCor}">${somaAbs}</td>
                ${bolao ? `<td class="align-middle text-center" style="${fundoLinha}" data-filtro-verde="${medida.verdes}">${medida.verdes}</td><td class="align-middle text-center" style="${fundoLinha}" data-filtro-ate20="${medida.ate20}">${medida.ate20}</td>` : ''}
                <td style="width:8px;border:none;"></td>
                ${acertosHtml}
            </tr>`);
        });

        return { rows: linhas.join(''), stats, totalValidas, exibidas, oficiais, valoresAbs, bolao };
    }

    function _fmtDezenaAbs(n) {
        const hi = Number((window.__CC_MODALIDADE__ || {}).dezenaMax);
        return hi >= 10 ? String(n).padStart(2, '0') : String(n);
    }

    function _limitesAbsPossivel() {
        const mod = window.__CC_MODALIDADE__ || {};
        const k = Number(mod.combo) || 7;
        const lo = mod.dezenaMin != null ? Number(mod.dezenaMin) : 1;
        const hi = mod.dezenaMax != null ? Number(mod.dezenaMax) : 31;
        if (mod.positional) {
            const maximo = k * Math.abs(hi - lo);
            const baixo = Array.from({ length: k }, () => _fmtDezenaAbs(lo)).join(' ');
            const alto = Array.from({ length: k }, () => _fmtDezenaAbs(hi)).join(' ');
            return {
                minimo: 0,
                maximo,
                apostaIgual: baixo,
                apostaExtremo: baixo,
                sorteioExtremo: alto,
                conta: k + ' × ' + Math.abs(hi - lo) + ' = ' + maximo,
            };
        }
        const baixos = [];
        const altos = [];
        for (let i = 0; i < k; i++) {
            baixos.push(lo + i);
            altos.push(hi - k + 1 + i);
        }
        const partes = baixos.map((n, i) => Math.abs(altos[i] - n));
        const maximo = partes.reduce((s, v) => s + v, 0);
        return {
            minimo: 0,
            maximo,
            apostaIgual: baixos.map(_fmtDezenaAbs).join(' '),
            apostaExtremo: baixos.map(_fmtDezenaAbs).join(' '),
            sorteioExtremo: altos.map(_fmtDezenaAbs).join(' '),
            conta: partes.join(' + ') + ' = ' + maximo,
        };
    }

    function _htmlLimitesAbs() {
        const lim = _limitesAbsPossivel();
        return `
            <div class="cr-abs-limites mb-3">
                <div class="cr-abs-limite">
                    <div class="small text-uppercase text-muted fw-bold" style="letter-spacing:.04em;">Mínimo possível</div>
                    <div class="cr-abs-limite-valor mt-1">${lim.minimo}</div>
                    <div class="small mt-1">A aposta ordenada igual ao sorteio ordenado. Cada posição fecha em zero.</div>
                    <div class="cr-abs-exemplo">
                        aposta ${lim.apostaIgual}<br>
                        sorteio ${lim.apostaIgual}<br>
                        ABS = ${lim.minimo}
                    </div>
                </div>
                <div class="cr-abs-limite cr-abs-limite--max">
                    <div class="small text-uppercase text-muted fw-bold" style="letter-spacing:.04em;">Máximo possível</div>
                    <div class="cr-abs-limite-valor mt-1">${lim.maximo}</div>
                    <div class="small mt-1">Os menores números do volante contra os maiores, posição a posição.</div>
                    <div class="cr-abs-exemplo">
                        aposta ${lim.apostaExtremo}<br>
                        sorteio ${lim.sorteioExtremo}<br>
                        ${lim.conta}
                    </div>
                </div>
            </div>`;
    }

    function _colunaFrequenciaAbs(inicio, fim, contagem, pico) {
        let corpo = '';
        for (let i = inicio; i <= fim; i++) {
            const qtd = Number(contagem[String(i)] ?? contagem[i]) || 0;
            const zero = qtd === 0;
            const topo = pico > 0 && qtd === pico;
            const cls = 'cr-abs-row ' + (zero ? 'cr-abs-zero' : 'cr-abs-ok') + (topo ? ' cr-abs-pico' : '');
            const pct = pico > 0 ? Math.max(6, Math.round((qtd / pico) * 100)) : 0;
            const vezes = zero
                ? '<span class="cr-abs-vezes-zero" title="Nenhuma aposta neste ABS">0</span>'
                : `<span class="cr-abs-vezes-wrap"><span class="cr-abs-vezes-num">${qtd}</span>${topo ? '<span class="cr-abs-selo">maior</span>' : ''}<span class="cr-abs-track" aria-hidden="true"><span class="cr-abs-bar" style="width:${pct}%"></span></span></span>`;
            corpo += `<tr class="${cls}"><td class="cr-abs-col-abs">${i}</td><td class="cr-abs-col-vezes">${vezes}</td></tr>`;
        }
        return `
            <div class="cr-abs-card">
                <table class="cr-abs-tabela mb-0">
                    <thead>
                        <tr><th>ABS</th><th>Vezes</th></tr>
                    </thead>
                    <tbody>${corpo}</tbody>
                </table>
            </div>`;
    }

    function _textoPicoAbs(picos, pico) {
        if (!pico) return '';
        const lista = picos.length === 1
            ? String(picos[0])
            : picos.length === 2
                ? `${picos[0]} e ${picos[1]}`
                : `${picos.slice(0, -1).join(', ')} e ${picos[picos.length - 1]}`;
        const verbo = picos.length > 1
            ? `Os ABS ${lista} empataram no topo: cada um saiu <strong>${pico}</strong> vezes.`
            : `O ABS <strong>${lista}</strong> é o que mais saiu: <strong>${pico}</strong> vezes.`;
        return `
            <div class="cr-abs-pico-banner mb-3">
                <i class="fas fa-crown me-1" style="color:var(--primary)"></i>
                ${verbo}
                <span class="text-muted"> É a quantidade de apostas da pasta que fecharam nesse ABS.</span>
            </div>`;
    }

    function _htmlFrequenciaAbsPasta(data) {
        const max = Number(data.max_abs) || 0;
        const contagem = data.contagem || {};
        let pico = 0;
        const picos = [];
        for (let i = 0; i <= max; i++) {
            const qtd = Number(contagem[String(i)] ?? contagem[i]) || 0;
            if (qtd > pico) {
                pico = qtd;
                picos.length = 0;
                picos.push(i);
            } else if (qtd === pico && pico > 0) {
                picos.push(i);
            }
        }
        const bloco = 40;
        const colunas = [];
        for (let inicio = 0; inicio <= max; inicio += bloco) {
            colunas.push(_colunaFrequenciaAbs(inicio, Math.min(inicio + bloco - 1, max), contagem, pico));
        }
        return `
            <div class="cr-abs-freq mt-2 mb-4">
                <h6 class="fw-bold mb-1 cr-abs-titulo">
                    <i class="fas fa-list-ol me-1"></i> Frequência do ABS — pasta inteira
                </h6>
                <p class="small text-muted mb-2">
                    Da primeira aposta até a última que está na pasta.
                    ${data.total_apostas || 0} apostas em ${data.total_concursos || 0} concursos.
                    A tabela vai do ABS 0 até o maior que apareceu na pasta (${max}).
                    Entra aposta nova, a contagem soma de novo.
                </p>
                ${_htmlLimitesAbs()}
                <div class="cr-abs-legenda mb-2">
                    <span class="cr-abs-chip"><span class="cr-abs-swatch cr-abs-swatch--zero"></span> 0 — nenhuma aposta neste ABS</span>
                    <span class="cr-abs-chip"><span class="cr-abs-swatch cr-abs-swatch--ok"></span> número — apostas que fecharam nesse ABS</span>
                    <span class="cr-abs-chip"><span class="cr-abs-swatch cr-abs-swatch--pico"></span> destaque — ABS que mais saiu</span>
                </div>
                ${_textoPicoAbs(picos, pico)}
                <div class="row g-2">
                    ${colunas.map(html => `<div class="col-md-6 col-xl-4">${html}</div>`).join('')}
                </div>
            </div>`;
    }

    function _ligarMovimentoAbs(box) {
        if (!box || box.dataset.absHover === '1') return;
        box.dataset.absHover = '1';
        box.addEventListener('mousemove', (ev) => {
            const tr = ev.target.closest('.cr-abs-row');
            if (!tr || !box.contains(tr)) return;
            const r = tr.getBoundingClientRect();
            tr.style.setProperty('--mx', (ev.clientX - r.left) + 'px');
            tr.style.setProperty('--my', (ev.clientY - r.top) + 'px');
        });
    }

    function _absDaAposta(aposta, sorteados) {
        const nums = (aposta.numeros_apostados || []).map(n => parseInt(n, 10)).filter(n => !isNaN(n)).sort((a, b) => a - b);
        if (nums.length < sorteados.length) return null;
        let soma = 0;
        for (let i = 0; i < sorteados.length; i++) soma += Math.abs(nums[i] - sorteados[i]);
        return soma;
    }

    function _montarContagem(valores) {
        let max = 0;
        const contagem = {};
        valores.forEach(v => { if (v > max) max = v; });
        for (let i = 0; i <= max; i++) contagem[String(i)] = 0;
        valores.forEach(v => { contagem[String(v)] += 1; });
        return { sucesso: true, max_abs: max, contagem };
    }

    async function _frequenciaAbsPeloProcessamento(alvoId, lista) {
        const chave = lista.map(c => c.numero_concurso).join(',');
        const cacheKey = 'cr-freq-abs-pasta';
        try {
            const salvo = JSON.parse(sessionStorage.getItem(cacheKey) || 'null');
            if (salvo && salvo.chave === chave && salvo.data) return salvo.data;
        } catch (e) { /* cache inválido */ }
        const valores = [];
        let concursos = 0;
        for (let i = 0; i < lista.length; i++) {
            const box = document.getElementById(alvoId);
            if (box && i % 4 === 0) {
                box.innerHTML = `<div class="small text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Somando o ABS da pasta: ${i} de ${lista.length} concursos...</div>`;
            }
            const resp = await fetch(`/central-conferencias/api/conferencia-apostas/processar/${lista[i].numero_concurso}`, { method: 'POST' });
            let data;
            try {
                data = JSON.parse(await resp.text());
            } catch (parseErr) {
                continue;
            }
            if (!data || !data.sucesso) continue;
            if (data.lista_parcial && data.abs_contagem) {
                let nAbs = 0;
                Object.entries(data.abs_contagem).forEach(([k, q]) => {
                    const v = Number(k);
                    const vezes = Number(q) || 0;
                    for (let i = 0; i < vezes; i++) valores.push(v);
                    nAbs += vezes;
                });
                if (nAbs) concursos += 1;
                continue;
            }
            const sorteados = _numerosOficiais(data).map(n => parseInt(n, 10)).filter(n => !isNaN(n)).sort((a, b) => a - b);
            if (!sorteados.length) continue;
            let usou = false;
            (data.apostas || []).forEach(ap => {
                const abs = _absDaAposta(ap, sorteados);
                if (abs == null) return;
                valores.push(abs);
                usou = true;
            });
            if (usou) concursos += 1;
        }
        const data = _montarContagem(valores);
        data.total_apostas = valores.length;
        data.total_concursos = concursos;
        try { sessionStorage.setItem(cacheKey, JSON.stringify({ chave, data })); } catch (e) { /* armazenamento cheio */ }
        return data;
    }

    function carregarFrequenciaAbsPasta(alvoId) {
        const alvo = document.getElementById(alvoId);
        if (!alvo) return;
        const pintar = (data) => {
            const box = document.getElementById(alvoId);
            if (!box) return;
            if (!data || !data.sucesso) {
                box.innerHTML = `<div class="alert alert-warning mb-0">${(data && data.mensagem) || 'Não foi possível somar o ABS da pasta.'}</div>`;
                return;
            }
            box.innerHTML = _htmlFrequenciaAbsPasta(data);
            _ligarMovimentoAbs(box);
        };
        fetch('/central-conferencias/api/conferencia-apostas/frequencia-abs')
            .then(async r => {
                if (r.status === 404) {
                    const indice = await fetch('/central-conferencias/api/conferencia-apostas/concursos-disponiveis?escopo=indice').then(x => x.json());
                    const lista = (indice.concursos || []).filter(c => c.tem_json && c.resultado_disponivel);
                    return _frequenciaAbsPeloProcessamento(alvoId, lista);
                }
                return r.json();
            })
            .then(pintar)
            .catch(() => pintar(null));
    }

    function _tabelaVarianciaDiaSorte(resultado, bloco, titulo) {
        const n = bloco.oficiais;
        const hasMes = !!_mod().hasMes;
        const hasTime = !!_mod().hasTime;
        const faixas = _faixasUi();
        const extra = hasMes ? 1 : 0;
        const acertoCols = faixas.length + (hasMes ? 1 : 0) + (hasTime ? 1 : 0);
        let nums = '';
        for (let i = 1; i <= n; i++) nums += `<th class="text-center p-1">${i}</th>`;
        const mesTh = hasMes ? `<th class="text-center p-1 cr-var-mes">MÊS</th>` : '';
        const topo = faixas.length ? Math.max(...faixas.map(f => f.minimo)) : null;
        const thAcerto = faixas.map(f => `<th class="text-center cr-var-acerto${f.minimo === topo ? ' cr-var-acerto-top' : ''}">${f.minimo}</th>`).join('')
            + (hasMes ? `<th class="text-center cr-var-acerto">M</th>` : '')
            + (hasTime ? `<th class="text-center cr-var-acerto">T</th>` : '');
        const alvoId = `cr-resumo-abs-${resultado.concurso || '0'}`;
        const thGrupo = (col, label, colspan, classe) => {
            if (!titulo) {
                const cs = colspan ? ` colspan="${colspan}"` : '';
                return `<th class="text-center p-2 ${classe || ''}"${cs}>${label}</th>`;
            }
            const cs = colspan ? ` colspan="${colspan}"` : '';
            const dica = col === 'abs'
                ? 'Soma das diferenças sem sinal. Clique para ordenar do menor para o maior.'
                : 'Clique para ordenar';
            return `<th class="text-center p-2 cr-hist-sort ${classe || ''}"${cs} style="cursor:pointer;user-select:none;" title="${dica}" onclick="ConferenciaResultadosUI.ordenarResumoAbs('${alvoId}','${col}')">${label} <i class="fas fa-sort" id="cr-resumo-ico-${alvoId}-${col}" style="font-size:.65rem;opacity:.45;"></i></th>`;
        };
        const tituloHtml = titulo ? `
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 mt-2">
                <h6 class="fw-bold mb-0" style="color:var(--primary-dark)">
                    <i class="fas fa-filter me-1"></i> Resumo ABS ≤ 20 — todas as apostas do concurso
                </h6>
                <span class="badge cr-var-badge">${bloco.exibidas} de ${bloco.totalValidas} apostas</span>
                <small class="text-muted"><i class="fas fa-hand-pointer me-1"></i>Clique no título para ordenar. ABS sobe do menor para o maior.</small>
            </div>` : '';
        const legendaHtml = titulo ? '' : _legendaAbs(bloco.stats);
        if (!bloco.rows) {
            return `${legendaHtml}${tituloHtml}<div class="alert alert-light border text-muted">Nenhuma aposta neste recorte.</div>`;
        }
        return `${legendaHtml}${tituloHtml}
            <div class="card border-0 shadow-sm mb-4 cr-var-card">
                <div class="table-responsive">
                    <table class="table table-sm table-borderless mb-0 cr-var-table">
                        <thead>
                            <tr>
                                ${thGrupo('data', 'DATA')}
                                ${thGrupo('jogados', 'NÚMEROS JOGADOS', n + extra)}
                                <th class="cr-var-sep"></th>
                                ${thGrupo('sorteados', 'SORTEADOS', n + extra)}
                                <th class="cr-var-sep-diff"></th>
                                ${thGrupo('diff', 'DIFERENÇA', n, 'cr-var-diff')}
                                <th class="cr-var-sep-sm"></th>
                                ${thGrupo('abs', 'ABS')}
                                ${bloco.bolao ? `${thGrupo('verde', '≤7')}${thGrupo('ate20', '≤20')}` : ''}
                                <th style="width:8px;border:none;"></th>
                                <th colspan="${acertoCols || 1}" class="text-center p-2">ACERTO</th>
                            </tr>
                            <tr>
                                <th></th>
                                ${nums}${mesTh}
                                <th class="cr-var-sep"></th>
                                ${nums}${mesTh}
                                <th class="cr-var-sep-diff"></th>
                                ${nums}
                                <th class="cr-var-sep-sm"></th>
                                <th></th>
                                ${bloco.bolao ? '<th></th><th></th>' : ''}
                                <th style="width:8px;border:none;"></th>
                                ${thAcerto || '<th></th>'}
                            </tr>
                        </thead>
                        <tbody${titulo ? ` id="tbody-${alvoId}"` : ''}>${bloco.rows}</tbody>
                    </table>
                </div>
            </div>`;
    }

    function _htmlToggleBolao(concurso) {
        if (!_podeMedirBolao()) return '';
        const combo = Number(_mod().combo) || 7;
        const on = _absBolaoAtivo();
        return `<div class="form-check form-switch mb-2">
            <input class="form-check-input" type="checkbox" id="crAbsBolao-${concurso}" ${on ? 'checked' : ''} onchange="ConferenciaResultadosUI.alternarAbsBolao(${concurso}, this.checked)">
            <label class="form-check-label" for="crAbsBolao-${concurso}">Medir bolão</label>
            <div class="small text-muted">Desligado, a conta usa ${combo} dezenas. Ligado, o jogo com mais dezenas usa a melhor combinação de ${combo}. As colunas ≤7 e ≤20 contam quantas combinações ficaram nessa faixa.</div>
        </div>`;
    }

    function _mioloTabelasVariancia(resultado) {
        if (resultado.lista_parcial && resultado.estatisticas && resultado.estatisticas.abs) {
            const amostra = Object.assign({}, resultado, { apostas: resultado.apostas_variancia || [] });
            const resumo = _linhasVarianciaDiaSorte(amostra, null, true, null);
            resumo.totalValidas = Number(resultado.estatisticas.total) || Number((resultado.resumo || {}).total_apostas_validas) || resumo.totalValidas;
            return _tabelaVarianciaDiaSorte(resultado, resumo, true);
        }
        const grande = (resultado.apostas || []).length > 200;
        const completo = _linhasVarianciaDiaSorte(resultado, null, !grande);
        const resumo = _linhasVarianciaDiaSorte(resultado, 20, true, grande ? 200 : null);
        const aviso = grande
            ? `<p class="small text-muted mb-2">A legenda soma as ${completo.totalValidas} apostas do concurso. A tabela abaixo lista até 200 jogos com ABS ≤ 20.</p>`
            : '';
        return grande
            ? _legendaAbs(completo.stats) + aviso + _tabelaVarianciaDiaSorte(resultado, resumo, true)
            : _tabelaVarianciaDiaSorte(resultado, completo, false) + _tabelaVarianciaDiaSorte(resultado, resumo, true);
    }

    function renderizarVarianciaDiaSorte(concurso, resultado) {
        if (resultado.lista_parcial && resultado.estatisticas && resultado.estatisticas.abs) {
            const amostra = Object.assign({}, resultado, { apostas: resultado.apostas_variancia || [] });
            const totalArquivo = Number(resultado.estatisticas.total) || Number((resultado.resumo || {}).total_apostas_validas) || 0;
            const completo = { totalValidas: totalArquivo, stats: resultado.estatisticas.abs };
            const resumo = _linhasVarianciaDiaSorte(amostra, null, true, null);
            resumo.totalValidas = totalArquivo;
            const freqId = `cr-freq-abs-pasta-${concurso}`;
            const aviso = `<p class="small text-muted mb-2">A legenda soma as ${completo.totalValidas} apostas do concurso. A tabela lista as ${(amostra.apostas || []).length} melhores, as de menor ABS.</p>`;
            return `
            <h6 style="color:var(--primary-dark)"><i class="fas fa-balance-scale"></i> Análise de Variância Nominal (Desvio Posicional):</h6>
            ${_legendaAbs(completo.stats)}
            ${aviso}
            ${_htmlToggleBolao(concurso)}
            <div id="cr-abs-tabelas-${concurso}">${_tabelaVarianciaDiaSorte(resultado, resumo, true)}</div>
            ${_slotHistoricoAbs(concurso)}
            <div id="${freqId}" class="mb-4">
                <div class="small text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Somando o ABS de todas as apostas da pasta...</div>
            </div>`;
        }
        const grande = (resultado.apostas || []).length > 200;
        const completo = _linhasVarianciaDiaSorte(resultado, null, !grande);
        const resumo = _linhasVarianciaDiaSorte(resultado, 20, true, grande ? 200 : null);
        const freqId = `cr-freq-abs-pasta-${concurso}`;
        const aviso = grande
            ? `<p class="small text-muted mb-2">A legenda soma as ${completo.totalValidas} apostas do concurso. A tabela abaixo lista até 200 jogos com ABS ≤ 20.</p>`
            : '';
        return `
            <h6 style="color:var(--primary-dark)"><i class="fas fa-balance-scale"></i> Análise de Variância Nominal (Desvio Posicional):</h6>
            ${_htmlToggleBolao(concurso)}
            <div id="cr-abs-tabelas-${concurso}">${grande ? _legendaAbs(completo.stats) + aviso + _tabelaVarianciaDiaSorte(resultado, resumo, true) : _tabelaVarianciaDiaSorte(resultado, completo, false) + _tabelaVarianciaDiaSorte(resultado, resumo, true)}</div>
            ${_slotHistoricoAbs(concurso)}
            <div id="${freqId}" class="mb-4">
                <div class="small text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Somando o ABS de todas as apostas da pasta...</div>
            </div>`;
    }

    function _slotHistoricoAbs(concurso) {
        return `<div id="cr-hist-abs-pasta-${concurso}" class="mb-4">
            <div class="small text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Montando o resumo ABS ≤ 20 de todos os concursos da pasta...</div>
        </div>`;
    }

    function _fmtContagem(n) {
        return Number(n || 0).toLocaleString('pt-BR');
    }

    const _histAbsSort = {};
    const _resumoAbsSort = {};

    function _marcaHistorico(linha, rotulo) {
        return (linha.faixas || []).some(f => f === rotulo || String(f).endsWith(' ' + rotulo));
    }

    function _thHistorico(alvoId, col, label, colspan, classe) {
        const cs = colspan ? ` colspan="${colspan}"` : '';
        return `<th class="text-center p-2 cr-hist-sort ${classe || ''}"${cs} style="cursor:pointer;user-select:none;" title="Clique para ordenar" onclick="ConferenciaResultadosUI.ordenarHistoricoAbs('${alvoId}','${col}')">${label} <i class="fas fa-sort" id="cr-hist-ico-${alvoId}-${col}" style="font-size:.65rem;opacity:.45;"></i></th>`;
    }

    function _pintarIconeHistorico(alvoId, colAtiva, dir) {
        ['data', 'jogados', 'sorteados', 'diff', 'abs'].forEach(col => {
            const icon = document.getElementById(`cr-hist-ico-${alvoId}-${col}`);
            if (!icon) return;
            if (col === colAtiva) {
                icon.className = `fas fa-sort-${dir === 'asc' ? 'up' : 'down'}`;
                icon.style.opacity = '1';
            } else {
                icon.className = 'fas fa-sort';
                icon.style.opacity = '0.45';
            }
        });
    }

    function _linhaHistoricoAbs(linha) {
        const jogados = linha.jogados || [];
        const sorteados = linha.sorteados || [];
        const oficiais = Math.max(jogados.length, sorteados.length);
        const faixas = _faixasUi();
        const topo = faixas.length ? Math.max(...faixas.map(f => f.minimo)) : null;
        const hasMes = !!_mod().hasMes;
        const hasTime = !!_mod().hasTime;
        const cel = (conteudo, extra) => `<td class="align-middle text-center p-1" style="border:1px dashed #dee2e6;${extra || ''}">${conteudo}</td>`;
        const bola = (n, classe, centro) => `<div style="width:26px;height:26px;line-height:26px;margin:0 auto;border-radius:4px;${centro ? 'text-align:center;' : ''}" class="${classe}">${_fmtDezenaAbs(n)}</div>`;
        let jogadosHtml = '';
        let sorteadosHtml = '';
        let diffHtml = '';
        const diffs = [];
        for (let i = 0; i < oficiais; i++) {
            const num = jogados[i];
            const sort = sorteados[i];
            const igual = num !== undefined && num === sort;
            const perto = num !== undefined && sort !== undefined && Math.abs(num - sort) === 1;
            const cls = igual ? 'cr-var-hit' : perto ? 'cr-var-perto' : 'text-secondary';
            jogadosHtml += cel(num !== undefined ? bola(num, cls, true) : '-');
            sorteadosHtml += cel(sort !== undefined ? bola(sort, cls) : '');
            if (num !== undefined && sort !== undefined) {
                const delta = num - sort;
                diffs.push(String(delta));
                diffHtml += cel(delta === 0 ? '' : delta, delta < 0 ? 'color:#8b3a3a;' : '');
            } else {
                diffs.push('');
                diffHtml += cel('');
            }
        }
        if (hasMes) {
            jogadosHtml += cel(linha.mes ? _badgeMes(linha.mes) : '-');
            sorteadosHtml += cel(linha.mes_sorteado ? _badgeMes(linha.mes_sorteado) : '-');
        }
        const somaAbs = Number(linha.abs) || 0;
        const absCor = somaAbs <= 7 ? 'color:var(--primary-dark);font-weight:700;' : somaAbs <= 14 ? 'color:var(--accent);font-weight:700;' : '';
        let acertosHtml = '';
        faixas.forEach(f => {
            const extra = f.minimo === topo ? 'color:var(--primary-dark);font-weight:700;' : 'font-weight:700;';
            acertosHtml += cel(_marcaHistorico(linha, f.rotulo) ? 'X' : '', extra);
        });
        if (hasMes) acertosHtml += cel(linha.mes_ok ? 'X' : '', 'font-weight:700;');
        if (hasTime) acertosHtml += cel(linha.time_ok ? 'X' : '', 'font-weight:700;');
        const dataLabel = `${linha.data || ''} - ${linha.concurso_label || linha.concurso || ''} - ${linha.numero ?? ''}`;
        const sortData = (Number(linha.concurso) || 0) * 1000000 + (Number(linha.numero) || 0);
        return `<tr class="linha-historico-abs" data-sort-data="${sortData}" data-filtro-jogados="${jogados.map(_fmtDezenaAbs).join(' ')}" data-filtro-sorteados="${sorteados.map(_fmtDezenaAbs).join(' ')}" data-filtro-diff="${diffs.join(' ')}" data-filtro-abs="${somaAbs}">
            <td class="align-middle text-center text-nowrap p-1 text-muted fw-bold" style="font-size:.8rem;">${escTxt(dataLabel)}</td>
            ${jogadosHtml}<td class="cr-var-sep"></td>
            ${sorteadosHtml}<td class="cr-var-sep-diff"></td>
            ${diffHtml}<td class="cr-var-sep-sm"></td>
            <td class="align-middle text-center" style="${absCor}">${somaAbs}</td>
            <td style="width:8px;border:none;"></td>
            ${acertosHtml}
        </tr>`;
    }

    function _htmlHistoricoAbsPasta(alvoId, data) {
        const filtradas = Number(data.total_apostas_filtradas) || 0;
        const validas = Number(data.total_apostas_validas) || 0;
        const concursos = Number(data.total_concursos) || 0;
        const maxAbs = Number(data.max_abs) || 20;
        const titulo = `
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 mt-2">
                <h6 class="fw-bold mb-0" style="color:var(--primary-dark)">
                    <i class="fas fa-history me-1"></i> Resumo ABS ≤ ${maxAbs} — histórico de todos os concursos na pasta
                </h6>
                <span class="badge cr-var-badge">${_fmtContagem(filtradas)} de ${_fmtContagem(validas)} apostas · ${_fmtContagem(concursos)} concursos</span>
                <small class="text-muted"><i class="fas fa-hand-pointer me-1"></i>Clique no cabeçalho para ordenar</small>
            </div>`;
        if (!filtradas) {
            return `${titulo}<div class="alert alert-light border text-muted">Nenhuma aposta com ABS ≤ ${maxAbs} na pasta (${_fmtContagem(validas)} apostas em ${_fmtContagem(concursos)} concursos).</div>`;
        }
        const pagina = Number(data.pagina) || 1;
        const totalPaginas = Number(data.total_paginas) || 1;
        const por = Number(data.por_pagina) || 40;
        const ini = (pagina - 1) * por + 1;
        const fim = Math.min(pagina * por, filtradas);
        const btn = (rotulo, dest, off) => `<button type="button" class="btn btn-outline-secondary" ${off ? 'disabled' : ''} onclick="ConferenciaResultadosUI.paginarHistoricoAbs('${alvoId}', ${dest})">${rotulo}</button>`;
        const pager = `<div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 cr-hist-pager">
            <small class="text-muted">Linhas ${_fmtContagem(ini)}–${_fmtContagem(fim)} de ${_fmtContagem(filtradas)} · a ordenação vale para esta página</small>
            <div class="btn-group btn-group-sm">
                ${btn('«', 1, pagina <= 1)}
                ${btn('‹', pagina - 1, pagina <= 1)}
                <button type="button" class="btn btn-outline-secondary" disabled>${pagina}/${totalPaginas}</button>
                ${btn('›', pagina + 1, pagina >= totalPaginas)}
                ${btn('»', totalPaginas, pagina >= totalPaginas)}
            </div>
        </div>`;
        const amostra = (data.linhas || [])[0] || {};
        const n = (amostra.jogados || amostra.sorteados || []).length || Number(_mod().combo) || 7;
        const hasMes = !!_mod().hasMes;
        const hasTime = !!_mod().hasTime;
        const faixas = _faixasUi();
        const extra = hasMes ? 1 : 0;
        const acertoCols = faixas.length + (hasMes ? 1 : 0) + (hasTime ? 1 : 0);
        const topo = faixas.length ? Math.max(...faixas.map(f => f.minimo)) : null;
        let nums = '';
        for (let i = 1; i <= n; i++) nums += `<th class="text-center p-1">${i}</th>`;
        const mesTh = hasMes ? `<th class="text-center p-1 cr-var-mes">MÊS</th>` : '';
        const thAcerto = faixas.map(f => `<th class="text-center cr-var-acerto${f.minimo === topo ? ' cr-var-acerto-top' : ''}">${f.minimo}</th>`).join('')
            + (hasMes ? `<th class="text-center cr-var-acerto">M</th>` : '')
            + (hasTime ? `<th class="text-center cr-var-acerto">T</th>` : '');
        const rows = (data.linhas || []).map(_linhaHistoricoAbs).join('');
        return `${titulo}${pager}
            <div class="card border-0 shadow-sm mb-2 cr-var-card">
                <div class="table-responsive">
                    <table class="table table-sm table-borderless mb-0 cr-var-table">
                        <thead>
                            <tr>
                                ${_thHistorico(alvoId, 'data', 'DATA')}
                                ${_thHistorico(alvoId, 'jogados', 'NÚMEROS JOGADOS', n + extra)}
                                <th class="cr-var-sep"></th>
                                ${_thHistorico(alvoId, 'sorteados', 'SORTEADOS', n + extra)}
                                <th class="cr-var-sep-diff"></th>
                                ${_thHistorico(alvoId, 'diff', 'DIFERENÇA', n, 'cr-var-diff')}
                                <th class="cr-var-sep-sm"></th>
                                ${_thHistorico(alvoId, 'abs', 'ABS')}
                                <th style="width:8px;border:none;"></th>
                                <th colspan="${acertoCols || 1}" class="text-center p-2">ACERTO</th>
                            </tr>
                            <tr>
                                <th></th>
                                ${nums}${mesTh}
                                <th class="cr-var-sep"></th>
                                ${nums}${mesTh}
                                <th class="cr-var-sep-diff"></th>
                                ${nums}
                                <th class="cr-var-sep-sm"></th>
                                <th></th>
                                <th style="width:8px;border:none;"></th>
                                ${thAcerto || '<th></th>'}
                            </tr>
                        </thead>
                        <tbody id="tbody-${alvoId}">${rows}</tbody>
                    </table>
                </div>
            </div>`;
    }

    function carregarHistoricoAbsPasta(alvoId, pagina) {
        const box = document.getElementById(alvoId);
        if (!box) return;
        const pag = Math.max(1, Number(pagina) || 1);
        if (!box.querySelector('table')) {
            box.innerHTML = `<div class="small text-muted"><i class="fas fa-spinner fa-spin me-1"></i> Montando o resumo ABS ≤ 20 de todos os concursos da pasta...</div>`;
        }
        fetch(`/central-conferencias/api/conferencia-apostas/resumo-abs-historico?max_abs=20&pagina=${pag}&por_pagina=40`)
            .then(r => r.json())
            .then(data => {
                const alvo = document.getElementById(alvoId);
                if (!alvo) return;
                if (!data || !data.sucesso) {
                    alvo.innerHTML = `<div class="alert alert-warning mb-0">${(data && data.mensagem) || 'Não foi possível montar o histórico ABS da pasta.'}</div>`;
                    return;
                }
                alvo.innerHTML = _htmlHistoricoAbsPasta(alvoId, data);
                _histAbsSort[alvoId] = { col: 'abs', dir: 'asc' };
                _pintarIconeHistorico(alvoId, 'abs', 'asc');
            })
            .catch(err => {
                const alvo = document.getElementById(alvoId);
                if (alvo) alvo.innerHTML = `<div class="alert alert-danger mb-0">Erro ao carregar o histórico ABS: ${escTxt(err.message)}</div>`;
            });
    }

    function paginarHistoricoAbs(alvoId, pagina) {
        carregarHistoricoAbsPasta(alvoId, pagina);
    }

    function _ordenarLinhasAbs(tbody, col, estado, pintar) {
        if (!tbody) return;
        const prev = estado.atual;
        const dir = (prev && prev.col === col && prev.dir === 'asc') ? 'desc' : 'asc';
        estado.atual = { col, dir };
        const mult = dir === 'asc' ? 1 : -1;
        const valor = (tr) => {
            if (col === 'data') return parseInt(tr.dataset.sortData || '0', 10);
            if (col === 'abs') return parseFloat(tr.dataset.filtroAbs || '9999');
            if (col === 'verde') return parseFloat(tr.dataset.filtroVerde || '0');
            if (col === 'ate20') return parseFloat(tr.dataset.filtroAte20 || '0');
            if (col === 'jogados') return tr.dataset.filtroJogados || '';
            if (col === 'sorteados') return tr.dataset.filtroSorteados || '';
            if (col === 'diff') return tr.dataset.filtroDiff || '';
            return '';
        };
        const rows = Array.from(tbody.querySelectorAll('tr.linha-resumo-abs, tr.linha-historico-abs'));
        rows.sort((a, b) => {
            const va = valor(a);
            const vb = valor(b);
            if (col === 'data' || col === 'abs' || col === 'verde' || col === 'ate20') return (va - vb) * mult;
            return String(va).localeCompare(String(vb), 'pt-BR', { numeric: true }) * mult;
        });
        rows.forEach(r => tbody.appendChild(r));
        pintar(col, dir);
    }

    function ordenarResumoAbs(alvoId, col) {
        const tbody = document.getElementById(`tbody-${alvoId}`);
        const estado = { get atual() { return _resumoAbsSort[alvoId]; }, set atual(v) { _resumoAbsSort[alvoId] = v; } };
        _ordenarLinhasAbs(tbody, col, estado, (colAtiva, dir) => {
            ['data', 'jogados', 'sorteados', 'diff', 'abs', 'verde', 'ate20'].forEach(nome => {
                const icon = document.getElementById(`cr-resumo-ico-${alvoId}-${nome}`);
                if (!icon) return;
                if (nome === colAtiva) {
                    icon.className = `fas fa-sort-${dir === 'asc' ? 'up' : 'down'}`;
                    icon.style.opacity = '1';
                } else {
                    icon.className = 'fas fa-sort';
                    icon.style.opacity = '0.45';
                }
            });
        });
    }

    function ordenarHistoricoAbs(alvoId, col) {
        const tbody = document.getElementById(`tbody-${alvoId}`);
        if (!tbody) return;
        const prev = _histAbsSort[alvoId];
        const dir = (prev && prev.col === col && prev.dir === 'asc') ? 'desc' : 'asc';
        _histAbsSort[alvoId] = { col, dir };
        const mult = dir === 'asc' ? 1 : -1;
        const valor = (tr) => {
            if (col === 'data') return parseInt(tr.dataset.sortData || '0', 10);
            if (col === 'abs') return parseFloat(tr.dataset.filtroAbs || '9999');
            if (col === 'jogados') return tr.dataset.filtroJogados || '';
            if (col === 'sorteados') return tr.dataset.filtroSorteados || '';
            if (col === 'diff') return tr.dataset.filtroDiff || '';
            return '';
        };
        const rows = Array.from(tbody.querySelectorAll('tr.linha-historico-abs'));
        rows.sort((a, b) => {
            const va = valor(a);
            const vb = valor(b);
            if (col === 'data' || col === 'abs') return (va - vb) * mult;
            return String(va).localeCompare(String(vb), 'pt-BR', { numeric: true }) * mult;
        });
        rows.forEach(r => tbody.appendChild(r));
        _pintarIconeHistorico(alvoId, col, dir);
    }

    global.ConferenciaResultadosUI = {
        renderizarRelatorioConcurso,
        renderizarTabelaDesvio,
        renderizarConsolidado,
        mostrarResultados,
        alternarVisao,
        toggleOrdemNumeros,
        exportarRelatorio,
        abrirHistoricoAposta,
        paginarHistoricoAbs,
        paginarCards,
        mudarPorPaginaCards,
        ordenarHistoricoAbs,
        ordenarResumoAbs,
        alternarAbsBolao,
    };

    function alternarAbsBolao(concurso, ligado) {
        try { sessionStorage.setItem('cr-abs-bolao', ligado ? '1' : '0'); } catch (e) { /* ignora */ }
        const box = document.getElementById(`cr-abs-tabelas-${concurso}`);
        const resultado = _relatoriosVar[concurso];
        if (box && resultado) box.innerHTML = _mioloTabelasVariancia(resultado);
    }
})(window);
