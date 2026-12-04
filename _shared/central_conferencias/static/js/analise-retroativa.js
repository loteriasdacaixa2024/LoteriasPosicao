(function () {
    var ranking = [];
    var conjuntos = [];
    var detalhe = [];
    var melhorDetalhe = 0;
    var selecionada = "";
    var pastas = [];
    var maiores = [];
    var listaAcertos = [];
    var listaProprio = [];
    var pastaAtual = -1;
    var minPremio = 4;
    var ordem = {
        ranking: { key: "melhor", dir: -1 },
        conjuntos: { key: "melhor", dir: -1 },
        detalhe: { key: "acertos", dir: -1 },
        pastas: { key: "melhor", dir: -1 },
        acertos: { key: "melhor", dir: -1 },
        proprio: { key: "acertos", dir: -1 }
    };
    var textoChave = { dezenas: 1, coincidiram: 1, sorteadas: 1, arquivo: 1, faixa: 1, origem: 1 };

    function el(id) {
        return document.getElementById(id);
    }

    function fmtNums(lista) {
        var posicional = window.__CC_MODALIDADE__ && window.__CC_MODALIDADE__.positional;
        return (lista || []).map(function (n) {
            var v = parseInt(n, 10);
            if (isNaN(v)) return String(n);
            if (posicional) return String(v);
            return v < 10 ? "0" + v : String(v);
        }).join(" ");
    }

    function fmtInt(n) {
        if (n == null || n === "") return "—";
        return Number(n).toLocaleString("pt-BR");
    }

    function esc(texto) {
        return String(texto == null ? "" : texto)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    function dezenasTxt(item) {
        var extra = item.mes ? " " + item.mes : "";
        return fmtNums(item.numeros) + extra;
    }

    function chaveOrigem(origem) {
        var partes = String(origem || "").split("/");
        return (parseInt(partes[0], 10) || 0) * 1000 + (parseInt(partes[1], 10) || 0);
    }

    function valorCampo(item, key) {
        if (key === "origem") return chaveOrigem(item.origem);
        if (key === "dezenas") return dezenasTxt(item);
        if (key === "coincidiram" || key === "sorteadas") return (item[key] || []).join(" ");
        if (key === "real") return item.real == null ? null : item.real;
        var valor = item[key];
        return valor == null || valor === "" ? null : valor;
    }

    function ordenar(lista, tabela) {
        var est = ordem[tabela];
        return lista.slice().sort(function (a, b) {
            var va = valorCampo(a, est.key);
            var vb = valorCampo(b, est.key);
            if (va == null && vb == null) return 0;
            if (va == null) return 1;
            if (vb == null) return -1;
            if (va < vb) return -est.dir;
            if (va > vb) return est.dir;
            return (a._ordem || 0) - (b._ordem || 0);
        });
    }

    function marcarSetas(tabela) {
        var est = ordem[tabela];
        document.querySelectorAll("#panel-retroativa [data-ar-table='" + tabela + "']").forEach(function (btn) {
            var th = btn.parentElement;
            var ativo = btn.dataset.arSort === est.key;
            th.classList.toggle("ar-ativo", ativo);
            var seta = btn.querySelector(".ar-seta");
            if (seta) seta.textContent = ativo ? (est.dir < 0 ? "▼" : "▲") : "";
        });
    }

    function ordenarPor(tabela, key) {
        var est = ordem[tabela];
        if (est.key === key) est.dir = -est.dir;
        else {
            est.key = key;
            est.dir = textoChave[key] ? 1 : -1;
        }
        marcarSetas(tabela);
        if (tabela === "ranking") renderRanking();
        else if (tabela === "conjuntos") renderConjuntos();
        else if (tabela === "pastas") renderPastas();
        else if (tabela === "acertos") renderAcertos();
        else if (tabela === "proprio") renderProprio();
        else renderDetalheCorpo();
    }

    function chs(valores) {
        var m = 1;
        valores.forEach(function (v) {
            var t = v == null || v === "" ? "—" : String(v);
            if (t.length > m) m = t.length;
        });
        return m;
    }

    function cel(texto, ch) {
        var v = texto == null || texto === "" ? "—" : String(texto);
        return "<td class='ar-cel'><span class='num-dir' style='min-width:" + ch + "ch'>" + esc(v) + "</span></td>";
    }

    function renderConjuntos() {
        var html = ordenar(conjuntos, "conjuntos").map(function (g) {
            return "<tr><td class='ar-num ar-origem'>" + esc(g.origem) + "</td><td class='ar-num'>" + g.apostas +
                "</td><td class='ar-num'>" + g.melhor + "</td><td class='ar-num'>" + g.media + "</td></tr>";
        }).join("");
        el("arConjuntos").innerHTML = html || "<tr><td colspan='4'>Nenhum conjunto.</td></tr>";
        el("arConjuntosCard").style.display = "block";
        marcarSetas("conjuntos");
    }

    function linhaRanking(item, pos) {
        var extra = item.mes ? " " + item.mes : "";
        var real = item.real == null ? "—" : item.real;
        var chave = item.origem + "#" + item.numero;
        var sel = chave === selecionada ? " ar-sel" : "";
        return "<tr class='" + sel + "' data-origem='" + esc(item.origem) + "' data-numero='" + esc(item.numero) + "'>" +
            "<td class='ar-mid'>" + pos + "</td>" +
            "<td class='ar-num ar-origem'>" + esc(item.origem) + "</td>" +
            "<td class='ar-num'>" + esc(item.numero) + "</td>" +
            "<td class='ar-dezenas'>" + esc(fmtNums(item.numeros) + extra) + "</td>" +
            "<td class='ar-num'>" + item.melhor + "</td>" +
            "<td class='ar-num'>" + item.no_melhor + "</td>" +
            "<td class='ar-num'>" + item.media + "</td>" +
            "<td class='ar-num'>" + item.concursos + "</td>" +
            "<td class='ar-num'>" + real + "</td></tr>";
    }

    function renderRanking() {
        var filtro = (el("arFiltro").value || "").trim().toLowerCase();
        var lista = ordenar(ranking, "ranking").filter(function (item) {
            if (!filtro) return true;
            var texto = (item.origem + " " + item.numero + " " + fmtNums(item.numeros) + " " + (item.mes || "")).toLowerCase();
            return texto.indexOf(filtro) !== -1;
        });
        var html = lista.map(function (item, i) { return linhaRanking(item, i + 1); });
        el("arRanking").innerHTML = html.join("") || "<tr><td colspan='9'>Nenhuma aposta nesse filtro.</td></tr>";
        el("arRankingCard").style.display = "block";
        marcarSetas("ranking");
    }

    function textoFiltro(item) {
        return (
            (item.origem || "") + " " + (item.arquivo || "") + " " + (item.numero || "") + " " +
            dezenasTxt(item) + " " + fmtNums(item.coincidiram) + " " + (item.faixa || "") + " " +
            (item.concurso || "")
        ).toLowerCase();
    }

    function renderPastas() {
        var lista = ordenar(pastas, "pastas");
        var cols = {
            concurso: chs(lista.map(function (p) { return p.concurso; })),
            arquivo: chs(lista.map(function (p) { return p.arquivo; })),
            apostas: chs(lista.map(function (p) { return fmtInt(p.apostas); })),
            melhor: chs(lista.map(function (p) { return p.melhor; })),
            quantas: chs(lista.map(function (p) { return fmtInt(p.quantas); })),
            onde: chs(lista.map(function (p) { return p.onde; })),
            proprio: chs(lista.map(function (p) {
                return p.proprio_disponivel ? p.proprio_melhor : "sem resultado";
            })),
            premiadas: chs(lista.map(function (p) { return fmtInt(p.premiadas); }))
        };
        el("arPastas").innerHTML = lista.map(function (p) {
            var i = pastas.indexOf(p);
            if (p.erro) {
                return "<tr data-i='" + i + "'><td class='ar-cel' colspan='8'><span class='num-dir'>" +
                    esc(p.origem + " · " + p.arquivo + " — " + p.erro) + "</span></td></tr>";
            }
            var sel = i === pastaAtual ? " ar-sel" : "";
            var proprio = p.proprio_disponivel ? p.proprio_melhor : "sem resultado";
            return "<tr class='" + sel + "' data-i='" + i + "'>" +
                cel(p.concurso, cols.concurso) +
                cel(p.arquivo, cols.arquivo) +
                cel(fmtInt(p.apostas), cols.apostas) +
                cel(p.melhor, cols.melhor) +
                cel(fmtInt(p.quantas), cols.quantas) +
                cel(p.onde, cols.onde) +
                cel(proprio, cols.proprio) +
                cel(fmtInt(p.premiadas), cols.premiadas) +
                "</tr>";
        }).join("") || "<tr><td colspan='8'>Nenhuma pasta.</td></tr>";
        el("arPastasCard").style.display = "block";
        marcarSetas("pastas");
    }

    function renderAcertos() {
        var filtro = (el("arFiltro").value || "").trim().toLowerCase();
        var lista = ordenar(listaAcertos, "acertos").filter(function (item) {
            if (!filtro) return true;
            return textoFiltro(item).indexOf(filtro) !== -1;
        });
        var cols = {
            origem: chs(lista.map(function (p) { return p.origem; })),
            numero: chs(lista.map(function (p) { return p.numero; })),
            dezenas: chs(lista.map(dezenasTxt)),
            melhor: chs(lista.map(function (p) { return p.melhor; })),
            vezes: chs(lista.map(function (p) { return fmtInt(p.vezes); })),
            concurso: chs(lista.map(function (p) { return p.concurso; })),
            coincidiram: chs(lista.map(function (p) { return fmtNums(p.coincidiram); })),
            faixa: chs(lista.map(function (p) { return p.faixa || "—"; })),
            proprio: chs(lista.map(function (p) { return p.proprio == null ? "—" : p.proprio; }))
        };
        el("arAcertos").innerHTML = lista.map(function (item) {
            var chave = item.origem + "|" + item.arquivo + "#" + item.numero;
            var cls = chave === selecionada ? "ar-sel" : "";
            if (item.melhor >= minPremio) cls += (cls ? " " : "") + "ar-premio";
            if (item.melhor >= 6) cls += " ar-topo";
            return "<tr class='" + cls + "' data-origem='" + esc(item.origem) + "' data-arquivo='" + esc(item.arquivo) +
                "' data-numero='" + esc(item.numero) + "'>" +
                cel(item.origem, cols.origem) +
                cel(item.numero, cols.numero) +
                cel(dezenasTxt(item), cols.dezenas) +
                cel(item.melhor, cols.melhor) +
                cel(fmtInt(item.vezes), cols.vezes) +
                cel(item.concurso, cols.concurso) +
                cel(fmtNums(item.coincidiram), cols.coincidiram) +
                cel(item.faixa || "—", cols.faixa) +
                cel(item.proprio == null ? "—" : item.proprio, cols.proprio) +
                "</tr>";
        }).join("") || "<tr><td colspan='9'>Nenhum acerto nesse recorte.</td></tr>";
        el("arAcertosCard").style.display = "block";
        marcarSetas("acertos");
    }

    function renderProprio() {
        if (!listaProprio.length) {
            el("arProprioCard").style.display = "none";
            return;
        }
        var lista = ordenar(listaProprio, "proprio");
        var cols = {
            numero: chs(lista.map(function (p) { return p.numero; })),
            dezenas: chs(lista.map(dezenasTxt)),
            acertos: chs(lista.map(function (p) { return p.acertos; })),
            coincidiram: chs(lista.map(function (p) { return fmtNums(p.coincidiram); })),
            faixa: chs(lista.map(function (p) { return p.faixa || "—"; }))
        };
        el("arProprio").innerHTML = lista.map(function (item) {
            return "<tr data-origem='" + esc(item.origem) + "' data-arquivo='" + esc(item.arquivo) +
                "' data-numero='" + esc(item.numero) + "'>" +
                cel(item.numero, cols.numero) +
                cel(dezenasTxt(item), cols.dezenas) +
                cel(item.acertos, cols.acertos) +
                cel(fmtNums(item.coincidiram), cols.coincidiram) +
                cel(item.faixa || "—", cols.faixa) +
                "</tr>";
        }).join("");
        el("arProprioCard").style.display = "block";
        marcarSetas("proprio");
    }

    function mostrarGlobais() {
        pastaAtual = -1;
        listaAcertos = maiores;
        listaProprio = [];
        el("arBtnTodas").style.display = "none";
        el("arAcertosTitulo").textContent = "Maiores acertos, do concurso 1 até o atual";
        var total = (el("arAcertosNota").dataset.total || "");
        el("arAcertosNota").textContent = total;
        renderPastas();
        renderAcertos();
        renderProprio();
    }

    function mostrarPasta(indice) {
        var pasta = pastas[indice];
        if (!pasta || pasta.erro) return;
        pastaAtual = indice;
        listaAcertos = pasta.destaques || [];
        listaProprio = pasta.no_concurso || [];
        el("arBtnTodas").style.display = "inline-block";
        el("arAcertosTitulo").textContent = "Acertos da pasta " + pasta.origem + " · " + pasta.arquivo;
        var nota = pasta.apostas + " apostas. Melhor marca na história: " + pasta.melhor + " dezenas";
        if (pasta.onde) nota += ", no concurso " + pasta.onde;
        nota += ". Clique numa linha para ver os concursos em que ela pontuou.";
        el("arAcertosNota").textContent = nota;
        el("arProprioTitulo").textContent = pasta.proprio_disponivel
            ? "Premiadas no concurso " + pasta.concurso + " · " + fmtInt(pasta.premiadas) + " no arquivo"
            : "Concurso " + pasta.concurso + " ainda sem resultado no banco";
        renderPastas();
        renderAcertos();
        renderProprio();
        el("arAcertosCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function renderCards(dados) {
        var resumo = dados.resumo || {};
        var por = resumo.por_melhor || {};
        var faixas = dados.faixas || [];
        var cards = [
            { n: fmtInt(resumo.pastas), t: "Pastas" },
            { n: fmtInt(resumo.total_apostas), t: "Apostas conferidas" },
            { n: fmtInt(resumo.sorteios_banco), t: "Sorteios no banco" },
            { n: resumo.concurso_inicial + "–" + resumo.concurso_atual, t: "Do concurso ao atual" }
        ];
        faixas.forEach(function (faixa) {
            cards.push({
                n: fmtInt(por[String(faixa.minimo)] || 0),
                t: "Melhor foi " + faixa.minimo
            });
        });
        cards.push({ n: fmtInt(resumo.premiadas_proprio), t: "Premiadas no próprio concurso" });
        el("arCards").innerHTML = cards.map(function (c) {
            return "<div class='ar-kpi'><b>" + esc(c.n) + "</b><span>" + esc(c.t) + "</span></div>";
        }).join("");
        el("arCards").style.display = "grid";
    }

    function renderVarredura(dados) {
        el("arConjuntosCard").style.display = "none";
        el("arRankingCard").style.display = "none";
        minPremio = dados.min_premio || 4;
        pastas = (dados.pastas || []).map(function (item, i) { item._ordem = i; return item; });
        maiores = (dados.maiores || []).map(function (item, i) { item._ordem = i; return item; });
        var resumo = dados.resumo || {};
        var eventos = resumo.eventos || {};
        var pedacos = [];
        (dados.faixas || []).forEach(function (faixa) {
            var qtd = eventos[String(faixa.minimo)];
            if (qtd) pedacos.push(fmtInt(qtd) + " vezes com " + faixa.minimo + " dezenas");
        });
        var frase = "Conferência do concurso " + resumo.concurso_inicial + " ao " + resumo.concurso_atual +
            " em " + resumo.segundos + "s. " + fmtInt(resumo.total_apostas) + " apostas em " +
            resumo.arquivos + " arquivos.";
        if (pedacos.length) frase += " As dezenas coincidiram " + pedacos.join(", ") + ".";
        if (resumo.meses_proprio) frase += " O mês da sorte do próprio concurso coincidiu em " +
            fmtInt(resumo.meses_proprio) + " apostas.";
        if (resumo.ignoradas === 1) frase += " 1 linha ignorada.";
        else if (resumo.ignoradas) frase += " " + fmtInt(resumo.ignoradas) + " linhas ignoradas.";
        el("arResumo").style.display = "block";
        el("arResumo").textContent = frase;
        var nota = "As " + fmtInt(maiores.length) + " apostas com mais acertos";
        if (resumo.maiores_total > maiores.length) {
            nota += " de " + fmtInt(resumo.maiores_total) + " que chegaram a " + minPremio + " dezenas ou mais";
        }
        nota += ". Clique a linha para ver cada concurso. Clique uma pasta para abrir só aquele arquivo.";
        el("arAcertosNota").dataset.total = nota;
        ordem.pastas = { key: "melhor", dir: -1 };
        ordem.acertos = { key: "melhor", dir: -1 };
        renderCards(dados);
        mostrarGlobais();
    }

    function renderDetalheCorpo() {
        var linhas = ordenar(detalhe, "detalhe");
        var cols = {
            concurso: chs(linhas.map(function (r) { return r.concurso; })),
            acertos: chs(linhas.map(function (r) { return r.acertos; })),
            faixa: chs(linhas.map(function (r) { return r.faixa || "—"; })),
            coincidiram: chs(linhas.map(function (r) { return (r.coincidiram || []).join(" "); })),
            sorteadas: chs(linhas.map(function (r) { return (r.sorteadas || []).join(" "); }))
        };
        el("arDetalhe").innerHTML = linhas.map(function (row) {
            var topo = row.acertos === melhorDetalhe && melhorDetalhe > 0 ? " class='ar-topo'" : "";
            return "<tr" + topo + ">" +
                cel(row.concurso, cols.concurso) +
                cel(row.acertos, cols.acertos) +
                cel(row.faixa || "—", cols.faixa) +
                cel((row.coincidiram || []).join(" "), cols.coincidiram) +
                cel((row.sorteadas || []).join(" "), cols.sorteadas) +
                "</tr>";
        }).join("") || "<tr><td colspan='5'>Nenhum concurso com essa premiação.</td></tr>";
        marcarSetas("detalhe");
    }

    function renderDetalhe(dados) {
        var titulo = "Aposta " + dados.numero + " · " + dados.origem;
        if (dados.arquivo) titulo += " · " + dados.arquivo;
        titulo += " · " + (dados.numeros || []).join(" ");
        if (dados.mes) titulo += " " + dados.mes;
        if (dados.real) {
            titulo += " · no concurso " + dados.real.concurso + ": " + dados.real.acertos + " acertos";
            if (dados.real.faixa) titulo += " (" + dados.real.faixa + ")";
        }
        el("arDetalheTitulo").textContent = titulo;
        var aviso = el("arDetalheAviso");
        if (dados.aviso) {
            aviso.style.display = "block";
            aviso.textContent = dados.aviso;
        } else {
            aviso.style.display = "none";
        }
        detalhe = (dados.comparacoes || []).map(function (row, i) {
            row._ordem = i;
            return row;
        });
        melhorDetalhe = 0;
        detalhe.forEach(function (row) {
            if (row.acertos > melhorDetalhe) melhorDetalhe = row.acertos;
        });
        ordem.detalhe = { key: "acertos", dir: -1 };
        el("arDetalheCard").style.display = "block";
        renderDetalheCorpo();
        el("arDetalheCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function executar() {
        var btn = el("arBtnExecutar");
        var status = el("arStatus");
        el("arErro").style.display = "none";
        btn.disabled = true;
        status.textContent = "Varrendo as pastas e conferindo do concurso 1 até o atual...";
        fetch("/central-conferencias/api/conferencia-apostas/analise-retroativa", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}"
        }).then(function (r) { return r.json(); }).then(function (dados) {
            btn.disabled = false;
            if (!dados.sucesso) {
                status.textContent = "";
                el("arErro").style.display = "block";
                el("arErro").textContent = dados.mensagem || "Falha na análise.";
                return;
            }
            status.textContent = "Concluída em " + (dados.resumo || {}).segundos + "s.";
            if (dados.modo === "varredura") {
                renderVarredura(dados);
                return;
            }
            ranking = (dados.ranking || []).map(function (item, i) {
                item._ordem = i;
                return item;
            });
            conjuntos = (dados.conjuntos || []).map(function (item, i) {
                item._ordem = i;
                return item;
            });
            ordem.ranking = { key: "melhor", dir: -1 };
            ordem.conjuntos = { key: "melhor", dir: -1 };
            var resumo = dados.resumo || {};
            el("arResumo").style.display = "block";
            el("arResumo").textContent = resumo.total_apostas + " apostas em " + resumo.arquivos +
                " arquivos, contra " + resumo.sorteios_banco + " sorteios no banco. " +
                (resumo.ignoradas ? resumo.ignoradas + " linhas ignoradas." : "");
            renderConjuntos();
            renderRanking();
        }).catch(function () {
            btn.disabled = false;
            status.textContent = "";
            el("arErro").style.display = "block";
            el("arErro").textContent = "Não foi possível concluir a análise.";
        });
    }

    function abrirDetalhe(origem, numero, arquivo) {
        selecionada = origem + "|" + (arquivo || "") + "#" + numero;
        if (el("arAcertosCard").style.display !== "none" && listaAcertos.length) renderAcertos();
        if (ranking.length) renderRanking();
        el("arStatus").textContent = "Carregando os concursos dessa aposta...";
        fetch("/central-conferencias/api/conferencia-apostas/analise-retroativa/detalhe", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ origem: origem, numero: numero, arquivo: arquivo || "" })
        }).then(function (r) { return r.json(); }).then(function (dados) {
            el("arStatus").textContent = "";
            if (!dados.sucesso) {
                el("arErro").style.display = "block";
                el("arErro").textContent = dados.mensagem || "Falha no detalhe.";
                return;
            }
            el("arErro").style.display = "none";
            renderDetalhe(dados);
        }).catch(function () {
            el("arStatus").textContent = "";
            el("arErro").style.display = "block";
            el("arErro").textContent = "Não foi possível carregar o detalhe.";
        });
    }

    function linhaClicada(ev) {
        var tr = ev.target.closest("tr");
        if (!tr || !tr.dataset.origem) return;
        abrirDetalhe(tr.dataset.origem, parseInt(tr.dataset.numero, 10), tr.dataset.arquivo || "");
    }

    document.addEventListener("DOMContentLoaded", function () {
        var btn = el("arBtnExecutar");
        if (!btn) return;
        btn.addEventListener("click", executar);
        el("arFiltro").addEventListener("input", function () {
            if (el("arAcertosCard").style.display !== "none" && (maiores.length || pastaAtual >= 0)) renderAcertos();
            else if (ranking.length) renderRanking();
        });
        el("arRanking").addEventListener("click", linhaClicada);
        el("arAcertos").addEventListener("click", linhaClicada);
        el("arProprio").addEventListener("click", linhaClicada);
        el("arPastas").addEventListener("click", function (ev) {
            var tr = ev.target.closest("tr");
            if (!tr || tr.dataset.i == null) return;
            mostrarPasta(parseInt(tr.dataset.i, 10));
        });
        el("arBtnTodas").addEventListener("click", mostrarGlobais);
        document.getElementById("panel-retroativa").addEventListener("click", function (ev) {
            var botao = ev.target.closest("[data-ar-sort]");
            if (!botao) return;
            ordenarPor(botao.dataset.arTable, botao.dataset.arSort);
        });
        marcarSetas("ranking");
        marcarSetas("conjuntos");
        marcarSetas("detalhe");
        marcarSetas("pastas");
        marcarSetas("acertos");
        marcarSetas("proprio");
    });
})();
