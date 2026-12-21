(function () {
    var STORAGE_KEY = "lotocheck_auto_interval";
    var STORAGE_TARGET = "lotocheck_auto_target";
    var STORAGE_KEEP_LISTED = "lotocheck_reset_keep_listed";
    var STORAGE_MODE = "lotocheck_play_mode";
    var TITLE_ALEATORIO = "Aleatório: gera as dezenas ao acaso, como hoje, e confere no histórico.";
    var TITLE_ANALISES = "Análises: gera a partir das análises prontas (começa na diagonal e completa com o DNA já calculado) e confere no histórico do mesmo jeito.";
    var MAX_TARGET = 999999999;
    var sessionActive = false;
    var autoRunning = false;
    var autoPaused = false;
    var autoBusy = false;
    var autoTimer = null;
    var clockTimer = null;
    var autoCount = 0;
    var sessionCountA = 0;
    var sessionCountB = 0;
    var elapsedMs = 0;
    var runningSince = 0;
    var watchState = null;
    var origAlert = null;
    var holdTarget = false;
    var listedKeys = new Set();
    var listedNumsOnly = new Set();
    var listedRows = [];
    var listedCleared = false;
    var listedSortKey = "";
    var listedSortDir = 1;
    var bankCombos = 0;
    var bankHitsA = 0;
    var bankHitsB = 0;
    var bankReady = false;
    var sessaoNovas = 0;
    var bankKeys = new Set();
    var bankHistory = [];
    var MONTH_ABBR = {
        janeiro: "Jan", fevereiro: "Fev", "março": "Mar", marco: "Mar",
        abril: "Abr", maio: "Mai", junho: "Jun", julho: "Jul",
        agosto: "Ago", setembro: "Set", outubro: "Out", novembro: "Nov", dezembro: "Dez"
    };

    function ready(fn) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", fn);
        } else {
            fn();
        }
    }

    function pickRandom(min, max, count, used) {
        const taken = used instanceof Set ? used : new Set(used || []);
        const pool = [];
        for (let i = min; i <= max; i += 1) {
            if (!taken.has(i)) pool.push(i);
        }
        const out = [];
        const n = Math.min(count, pool.length);
        for (let i = 0; i < n; i += 1) {
            const idx = Math.floor(Math.random() * pool.length);
            out.push(pool.splice(idx, 1)[0]);
        }
        return out;
    }

    function bindStandardWheel(cfg) {
        window.LotoCheckWheel = {
            addRandom: function (n) {
                const selected = cfg.getSelected();
                const room = Math.max(0, cfg.target() - selected.size);
                if (!room) return;
                pickRandom(cfg.min, cfg.max, Math.min(n, room), selected).forEach(function (v) {
                    selected.add(v);
                });
                cfg.refresh();
            },
            fillAll: function () {
                const selected = cfg.getSelected();
                selected.clear();
                pickRandom(cfg.min, cfg.max, cfg.target(), new Set()).forEach(function (v) {
                    selected.add(v);
                });
                cfg.refresh();
            },
            afterFill: cfg.afterFill,
            conferir: cfg.conferir
        };
    }

    function bindWheelFromConfig() {
        if (!window.LotoCheckWheelConfig) return;
        if (window.LotoCheckWheelConfig.type === "custom") {
            window.LotoCheckWheel = window.LotoCheckWheelConfig;
        } else {
            bindStandardWheel(window.LotoCheckWheelConfig);
        }
    }

    function wheel() {
        if (!window.LotoCheckWheel) bindWheelFromConfig();
        return window.LotoCheckWheel || {};
    }

    function elite() {
        return window.LotoCheckElite || {};
    }

    function wheelCfg() {
        return window.LotoCheckWheelConfig || {};
    }

    function addRandom(n) {
        const w = wheel();
        if (typeof w.addRandom === "function") w.addRandom(n);
    }

    function fillAll() {
        fillUnlisted();
    }

    function monthAbbr(raw) {
        var s = String(raw || "").trim();
        if (!s) return "";
        var found = MONTH_ABBR[s.toLowerCase()];
        if (found) return found;
        if (s.length <= 3) return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase();
        return s.slice(0, 3).charAt(0).toUpperCase() + s.slice(1, 3).toLowerCase();
    }

    function pad2(n) {
        return String(Number(n)).padStart(2, "0");
    }

    function isSuperSete() {
        return slugModalidade() === "supersete";
    }

    function digitValue(n) {
        if (Array.isArray(n)) return Number(n.length ? n[0] : NaN);
        return Number(n);
    }

    function comboDigits(nums) {
        var list = (nums || []).map(digitValue).filter(function (n) { return isFinite(n); });
        if (!isSuperSete()) {
            list = list.slice().sort(function (a, b) { return a - b; });
        }
        return list;
    }

    function formatComboDigit(n) {
        if (isSuperSete()) return String(Number(n));
        return pad2(n);
    }

    function numsKey(nums) {
        return comboDigits(nums).join("-");
    }

    function comboLine(nums, mes) {
        var line = comboDigits(nums).map(formatComboDigit).join(" ");
        var raw = String(mes || "").trim();
        if (!raw) return line;
        if (MONTH_ABBR[raw.toLowerCase()]) return line + " " + monthAbbr(raw);
        return line + " " + raw;
    }

    function makeListedKey(nums, mes) {
        return numsKey(nums) + "|" + String(mes || "").trim();
    }

    function currentComboParts() {
        var cfg = wheelCfg();
        var nums = [];
        if (typeof cfg.getSelected === "function") {
            nums = Array.from(cfg.getSelected() || []).map(Number);
        }
        var mes = typeof cfg.getMonth === "function" ? (cfg.getMonth() || "") : "";
        return { nums: nums, mes: mes, key: typeof cfg.comboKey === "function" ? cfg.comboKey() : makeListedKey(nums, mes) };
    }

    function isListedKey(key, nums) {
        if (key && listedKeys.has(key)) return true;
        var nk = numsKey(nums || []);
        if (nk && listedNumsOnly.has(nk)) return true;
        return false;
    }

    function rememberListed(item) {
        if (!item || !item.numeros) return;
        var rawNums = item.numeros;
        var nums = Array.isArray(rawNums)
            ? rawNums.map(digitValue)
            : String(rawNums || "").split(/[,\s;]+/).map(Number);
        nums = nums.filter(function (n) { return isFinite(n); });
        var mes = item.mes || "";
        var key = makeListedKey(nums, mes);
        if (listedKeys.has(key)) {
            listedRows.forEach(function (row) {
                if (row.key === key) {
                    row.acertos_6 = item.acertos_6 || row.acertos_6;
                    row.acertos_7 = item.acertos_7 || row.acertos_7;
                    if (mes) row.mes = mes;
                }
            });
            if (!item.silent) renderListedTable();
            return;
        }
        listedKeys.add(key);
        if (!bankKeys.has(key)) {
            bankKeys.add(key);
            bankCombos += 1;
            if ((Number(item.acertos_6) || 0) > 0) bankHitsA += 1;
            if ((Number(item.acertos_7) || 0) > 0) bankHitsB += 1;
            if (sessionActive) sessaoNovas += 1;
        }
        if (!mes) listedNumsOnly.add(numsKey(nums));
        var row = {
            key: key,
            numeros: nums,
            mes: mes,
            acertos_6: Number(item.acertos_6) || 0,
            acertos_7: Number(item.acertos_7) || 0
        };
        if (item.append) listedRows.push(row);
        else listedRows.unshift(row);
        if (!item.silent) renderListedTable();
    }

    function countsFromHistory(item) {
        var hits = getSignalHits();
        var a = item["acertos_" + hits[0]];
        var b = item["acertos_" + hits[1]];
        if (a == null || a === "") a = item.acertos_6;
        if (b == null || b === "") b = item.acertos_7;
        return { acertos_6: Number(a) || 0, acertos_7: Number(b) || 0 };
    }

    function syncListed(history) {
        if (!Array.isArray(history)) return;
        history.forEach(function (item) {
            var counts = countsFromHistory(item);
            rememberListed({
                numeros: item.numeros,
                mes: item.mes || "",
                acertos_6: counts.acertos_6,
                acertos_7: counts.acertos_7,
                append: true,
                silent: true
            });
        });
        renderListedTable();
    }

    function comboVal(row, key) {
        if (key === "b") return Number(row.acertos_7) || 0;
        return Number(row.acertos_6) || 0;
    }

    function cycleListedSort(key) {
        if (listedSortKey !== key) {
            listedSortKey = key;
            listedSortDir = 1;
        } else if (listedSortDir === 1) {
            listedSortDir = -1;
        } else {
            listedSortKey = "";
            listedSortDir = 1;
        }
        renderListedTable();
    }

    function resetListedSort() {
        listedSortKey = "";
        listedSortDir = 1;
        renderListedTable();
    }

    function sortedListedRows() {
        var rows = listedRows.slice();
        if (!listedSortKey) return rows;
        rows.sort(function (a, b) {
            var av = comboVal(a, listedSortKey);
            var bv = comboVal(b, listedSortKey);
            if (av === bv) return 0;
            return (av - bv) * listedSortDir;
        });
        return rows;
    }

    function sortMark(key) {
        if (listedSortKey !== key) return "";
        return listedSortDir === 1 ? " ↑" : " ↓";
    }

    function listedTotals() {
        var totalA = 0;
        var totalB = 0;
        var sumA = 0;
        var sumB = 0;
        listedRows.forEach(function (row) {
            var a = Number(row.acertos_6) || 0;
            var b = Number(row.acertos_7) || 0;
            sumA += a;
            sumB += b;
            if (a > 0) totalA += 1;
            if (b > 0) totalB += 1;
        });
        return {
            totalA: totalA,
            totalB: totalB,
            sumA: sumA,
            sumB: sumB,
            grand: totalA + totalB
        };
    }

    function renderListedTable() {
        var tbody = document.getElementById("listedTableBody");
        if (!tbody) return;
        var hits = getSignalHits();
        var rows = sortedListedRows();
        var totals = listedTotals();
        if (!listedRows.length) {
            tbody.innerHTML = '<tr><td colspan="3" class="auto-listed-empty">Nenhuma combinação ' +
                hits[0] + "/" + hits[1] + " gravada ainda.</td></tr>";
        } else {
            tbody.innerHTML = rows.map(function (row) {
                return "<tr><td>" + comboLine(row.numeros, row.mes) + "</td><td>" +
                    (row.acertos_6 || 0) + "</td><td>" + (row.acertos_7 || 0) + "</td></tr>";
            }).join("");
        }
        var box = document.getElementById("autoListedBox");
        var head = box && box.querySelector("thead tr");
        var title = box && box.querySelector("h4");
        var chipA = document.getElementById("listedChipA");
        var chipB = document.getElementById("listedChipB");
        var chipT = document.getElementById("listedChipTotal");
        var sumT = document.getElementById("listedSumT");
        var sumA = document.getElementById("listedSumA");
        var sumB = document.getElementById("listedSumB");
        if (head && head.children[0]) {
            head.children[0].title = "Ordem original (mais recente primeiro)";
            head.children[0].classList.toggle("is-active", !listedSortKey);
        }
        if (head && head.children[1]) {
            head.children[1].innerHTML = '<span class="listed-hit-n">' + hits[0] + sortMark("a") +
                '</span><span class="listed-hit-l">acertos</span>';
            head.children[1].title = "Classificar por quantidade de " + hits[0] + " acertos (1, 2, 3…)";
            head.children[1].classList.toggle("is-active", listedSortKey === "a");
        }
        if (head && head.children[2]) {
            head.children[2].innerHTML = '<span class="listed-hit-n">' + hits[1] + sortMark("b") +
                '</span><span class="listed-hit-l">acertos</span>';
            head.children[2].title = "Classificar por quantidade de " + hits[1] + " acertos (1, 2, 3…)";
            head.children[2].classList.toggle("is-active", listedSortKey === "b");
        }
        if (title) {
            title.textContent = "Já saíram";
            title.title = "Clique para voltar à ordem original";
            title.classList.toggle("is-filtered", !!listedSortKey);
        }
        function fillBadge(el, label, value, active, titleText) {
            if (!el) return;
            var lab = el.querySelector(".listed-badge-label");
            var val = el.querySelector(".listed-badge-value");
            if (lab) lab.textContent = label;
            if (val) val.textContent = formatIntPt(value);
            el.classList.toggle("is-active", !!active);
            el.title = titleText;
        }
        fillBadge(
            chipA,
            hits[0] + " acertos",
            totals.totalA,
            listedSortKey === "a",
            formatIntPt(totals.totalA) + " combinações com " + hits[0] + " acertos" +
                (sessionCountA ? " · sessão " + sessionCountA : "")
        );
        fillBadge(
            chipB,
            hits[1] + " acertos",
            totals.totalB,
            listedSortKey === "b",
            formatIntPt(totals.totalB) + " combinações com " + hits[1] + " acertos" +
                (sessionCountB ? " · sessão " + sessionCountB : "")
        );
        fillBadge(
            chipT,
            "Combinações",
            listedRows.length,
            !listedSortKey && listedRows.length > 0,
            formatIntPt(listedRows.length) + " combinações acumuladas · " +
                formatIntPt(totals.totalA) + " com " + hits[0] + " · " +
                formatIntPt(totals.totalB) + " com " + hits[1]
        );
        var hint = document.getElementById("listedHintAcumulado");
        if (hint) hint.textContent = formatIntPt(acumuladoAtual()) + " acumuladas";
        if (sumT) sumT.textContent = formatIntPt(listedRows.length);
        if (sumA) sumA.textContent = formatIntPt(totals.totalA);
        if (sumB) sumB.textContent = formatIntPt(totals.totalB);
        var kpiA = document.querySelector('.auto-kpi-item[data-hit="' + hits[0] + '"]');
        var kpiB = document.querySelector('.auto-kpi-item[data-hit="' + hits[1] + '"]');
        if (kpiA) kpiA.classList.toggle("is-filter-on", listedSortKey === "a");
        if (kpiB) kpiB.classList.toggle("is-filter-on", listedSortKey === "b");
    }

    var SLUG_ARQUIVO = {
        "5555": "lotofacil",
        "5556": "dia-de-sorte",
        "5557": "quina",
        "5558": "megasena",
        "5559": "lotomania",
        "5560": "timemania",
        "5561": "duplasena",
        "5562": "mais-milionaria",
        "5563": "supersete",
        lotofacil: "lotofacil",
        diadesorte: "dia-de-sorte",
        "dia-de-sorte": "dia-de-sorte",
        quina: "quina",
        megasena: "megasena",
        lotomania: "lotomania",
        timemania: "timemania",
        duplasena: "duplasena",
        maismilionaria: "mais-milionaria",
        "mais-milionaria": "mais-milionaria",
        supersete: "supersete",
        super7: "supersete"
    };

    function slugModalidade() {
        var meta = document.querySelector('meta[name="lotocheck-modalidade"]');
        var fromMeta = meta ? String(meta.getAttribute("content") || "").trim() : "";
        if (fromMeta && SLUG_ARQUIVO[fromMeta]) return SLUG_ARQUIVO[fromMeta];
        if (fromMeta) return fromMeta;
        var byPort = SLUG_ARQUIVO[String(location.port || "")];
        if (byPort) return byPort;
        var parts = location.pathname.split("/").filter(Boolean);
        var i;
        for (i = parts.length - 1; i >= 0; i -= 1) {
            var key = String(parts[i] || "").toLowerCase();
            if (SLUG_ARQUIVO[key]) return SLUG_ARQUIVO[key];
        }
        var title = String(document.title || "").toLowerCase();
        if (title.indexOf("dia de sorte") >= 0) return "dia-de-sorte";
        if (title.indexOf("lotof") >= 0) return "lotofacil";
        if (title.indexOf("quina") >= 0) return "quina";
        if (title.indexOf("mega") >= 0) return "megasena";
        if (title.indexOf("lotomania") >= 0) return "lotomania";
        if (title.indexOf("timemania") >= 0) return "timemania";
        if (title.indexOf("dupla") >= 0) return "duplasena";
        if (title.indexOf("milion") >= 0) return "mais-milionaria";
        if (title.indexOf("super") >= 0) return "supersete";
        return "";
    }

    function nomeArquivoJaSairam() {
        var slug = slugModalidade();
        return slug ? ("combinacoes-ja-sairam_" + slug + ".txt") : "combinacoes-ja-sairam.txt";
    }

    function nomeModalidade() {
        var nomes = {
            lotofacil: "Lotofácil",
            "dia-de-sorte": "Dia de Sorte",
            quina: "Quina",
            megasena: "Mega-Sena",
            lotomania: "Lotomania",
            timemania: "Timemania",
            duplasena: "Dupla Sena",
            "mais-milionaria": "Mais Milionária",
            supersete: "Super Sete"
        };
        return nomes[slugModalidade()] || "";
    }

    function ensurePlayModalidadeLabel(dock) {
        if (!dock) return;
        if (!document.getElementById("autoPlayModalidadeStyle")) {
            var style = document.createElement("style");
            style.id = "autoPlayModalidadeStyle";
            style.textContent = ".auto-play-modalidade{display:none}body.auto-playing .auto-play-modalidade,body.auto-paused .auto-play-modalidade{display:block;grid-column:1/-1;margin:0 0 -6px;padding:0 2px;font-size:.78rem;font-weight:500;letter-spacing:.06em;text-transform:uppercase;color:#6c757d;opacity:.72;line-height:1.2}";
            document.head.appendChild(style);
        }
        var label = document.getElementById("autoPlayModalidade");
        if (!label) {
            label = document.createElement("div");
            label.id = "autoPlayModalidade";
            label.className = "auto-play-modalidade";
        }
        label.textContent = nomeModalidade();
        if (label.parentNode !== dock) dock.insertBefore(label, dock.firstChild);
    }

    function montarTxtJaSairam() {
        var rows = sortedListedRows();
        if (!rows.length) return "";
        return rows.map(function (row) {
            return comboLine(row.numeros, row.mes);
        }).join("\n") + "\n";
    }

    function exportListedTxt() {
        var txt = montarTxtJaSairam();
        if (!txt) return;
        var blob = new Blob([txt], { type: "text/plain;charset=utf-8" });
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = nomeArquivoJaSairam();
        document.body.appendChild(a);
        a.click();
        setTimeout(function () {
            URL.revokeObjectURL(a.href);
            a.remove();
        }, 500);
    }

    function listedExport() {
        if (!listedCleared && !listedRows.length) hydrateListed();
        var txt = montarTxtJaSairam();
        var linhas = txt ? txt.replace(/\n$/, "").split("\n").length : 0;
        return {
            nome: nomeArquivoJaSairam(),
            slug: slugModalidade(),
            linhas: linhas,
            texto: txt
        };
    }

    function labApiUrl(path) {
        var root = (document.querySelector('meta[name="app-root"]') || {}).getAttribute
            ? (document.querySelector('meta[name="app-root"]').getAttribute("content") || "")
            : "";
        root = String(root).replace(/\/$/, "");
        if (!path.startsWith("/")) path = "/" + path;
        return root + path;
    }

    function savedPlayMode() {
        try {
            var raw = localStorage.getItem(STORAGE_MODE);
            if (raw === "analises" || raw === "aleatorio") return raw;
        } catch (e) { /* ignore */ }
        return "aleatorio";
    }

    function playMode() {
        var el = document.querySelector('input[name="playMode"]:checked');
        var mode = el ? el.value : savedPlayMode();
        if (mode !== "analises") mode = "aleatorio";
        try { localStorage.setItem(STORAGE_MODE, mode); } catch (e) { /* ignore */ }
        return mode;
    }

    function applyNumbers(nums) {
        var cfg = wheelCfg();
        var selected = typeof cfg.getSelected === "function" ? cfg.getSelected() : null;
        if (!selected || typeof selected.clear !== "function") return false;
        selected.clear();
        (nums || []).forEach(function (n) {
            selected.add(Number(n));
        });
        if (typeof cfg.refresh === "function") cfg.refresh();
        if (typeof cfg.afterFill === "function") cfg.afterFill();
        return true;
    }

    async function fillFromAnalises() {
        var cfg = wheelCfg();
        var pick = typeof cfg.target === "function" ? Number(cfg.target()) : 0;
        var evitar = listedRows.map(function (row) { return row.numeros || []; });
        try {
            var res = await fetch(labApiUrl("/api/laboratorio/gerar"), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ pick: pick || null, evitar: evitar })
            });
            var data = await res.json();
            if (!data || !data.sucesso || !data.numeros || !data.numeros.length) return false;
            if (cfg.type === "custom") return false;
            return applyNumbers(data.numeros);
        } catch (err) {
            console.error("LotoCheck análises:", err);
            return false;
        }
    }

    async function fillUnlisted() {
        var w = wheel();
        var tries = 0;
        var maxTries = playMode() === "analises" ? 8 : 80;
        do {
            if (playMode() === "analises") {
                var ok = await fillFromAnalises();
                if (!ok) {
                    if (typeof w.fillAll === "function") w.fillAll();
                    if (typeof w.afterFill === "function") w.afterFill();
                }
            } else {
                if (typeof w.fillAll === "function") w.fillAll();
                if (typeof w.afterFill === "function") w.afterFill();
            }
            tries += 1;
            var parts = currentComboParts();
            if (!isListedKey(parts.key, parts.nums)) return;
        } while (tries < maxTries);
    }

    function savedInterval() {
        try {
            var raw = localStorage.getItem(STORAGE_KEY);
            var n = parseFloat(raw);
            if (isFinite(n) && n >= 2) return n;
        } catch (e) { /* ignore */ }
        return 7;
    }

    function getIntervalSec() {
        var el = document.getElementById("autoInterval");
        var n = el ? parseFloat(el.value) : savedInterval();
        if (!isFinite(n) || n < 2) n = 2;
        if (n > 180) n = 180;
        if (el) el.value = String(n);
        try { localStorage.setItem(STORAGE_KEY, String(n)); } catch (e) { /* ignore */ }
        return n;
    }

    function savedTarget() {
        try {
            var n = parseInt(localStorage.getItem(STORAGE_TARGET), 10);
            if (n === 100) return 0;
            if (isFinite(n) && n >= 0) return n;
        } catch (e) { /* ignore */ }
        return 0;
    }

    function getTargetGames() {
        var el = document.getElementById("autoTarget");
        var n = el ? parsePtInt(el.value) : savedTarget();
        if (!isFinite(n) || n < 0) n = 0;
        if (n > MAX_TARGET) n = MAX_TARGET;
        if (el && n) el.value = formatIntPt(n);
        else if (el) el.value = "";
        try { localStorage.setItem(STORAGE_TARGET, String(n)); } catch (e) { /* ignore */ }
        return n;
    }

    function savedKeepListed() {
        try {
            var raw = localStorage.getItem(STORAGE_KEEP_LISTED);
            if (raw === "0" || raw === "false") return false;
        } catch (e) { /* ignore */ }
        return true;
    }

    function keepListedOnReset() {
        var el = document.getElementById("resetKeepListed");
        var on = el ? !!el.checked : savedKeepListed();
        try { localStorage.setItem(STORAGE_KEEP_LISTED, on ? "1" : "0"); } catch (e) { /* ignore */ }
        var btn = document.getElementById("btnReset");
        if (btn) {
            btn.title = on
                ? "Resetar só o progresso (mantém a tabela)"
                : "Resetar progresso e limpar a tabela da sessão (banco permanece)";
        }
        return on;
    }

    function normalizeHitKey(value) {
        var raw = String(value == null ? "" : value).trim();
        if (!raw) return NaN;
        if (raw.indexOf("+") >= 0) return raw;
        var n = Number(raw);
        return isFinite(n) ? n : raw;
    }

    function hitKeysEqual(a, b) {
        if (String(a) === String(b)) return true;
        var na = Number(a);
        var nb = Number(b);
        return isFinite(na) && isFinite(nb) && na === nb;
    }

    function getSignalHits() {
        var hits = wheelCfg().signalHits;
        if (Array.isArray(hits) && hits.length >= 2) {
            return [normalizeHitKey(hits[0]), normalizeHitKey(hits[1])];
        }
        return [6, 7];
    }

    function logPlay(motivo, extra) {
        var msg = "LotoCheck PLAY: " + motivo;
        if (extra) msg += " | " + extra;
        console.info(msg);
    }

    function silenceScroll() {
        if (Element.prototype._lotoScrollPatched) return;
        Element.prototype._lotoOrigScroll = Element.prototype.scrollIntoView;
        Element.prototype.scrollIntoView = function () {
            if (document.body.classList.contains("auto-playing")) return;
            return Element.prototype._lotoOrigScroll.apply(this, arguments);
        };
        Element.prototype._lotoScrollPatched = true;
        if (!window._lotoScrollToPatched) {
            window._lotoOrigScrollTo = window.scrollTo.bind(window);
            window.scrollTo = function () {
                if (document.body.classList.contains("auto-playing")) return;
                return window._lotoOrigScrollTo.apply(this, arguments);
            };
            window._lotoScrollToPatched = true;
        }
    }

    function patchAlerts() {
        if (origAlert) return;
        origAlert = window.alert.bind(window);
        window.alert = function () {
            if (document.body.classList.contains("auto-playing")) return;
            return origAlert.apply(window, arguments);
        };
    }

    function restoreAlerts() {
        if (!origAlert) return;
        window.alert = origAlert;
        origAlert = null;
    }

    function isAutoPlaying() {
        return document.body.classList.contains("auto-playing");
    }

    function persistElite(saveFn, isHit) {
        if (!isHit) return Promise.resolve(false);
        return Promise.resolve().then(saveFn).then(function (ok) {
            if (ok !== true) {
                console.warn("LotoCheck persistElite: gravacao nao confirmada");
            }
            return ok === true;
        }).catch(function (err) {
            console.error("LotoCheck persistElite:", err);
            return false;
        });
    }

    function waitPaint() {
        return new Promise(function (resolve) {
            requestAnimationFrame(resolve);
        });
    }

    function combination(n, k) {
        if (k < 0 || k > n) return 0;
        if (k === 0 || k === n) return 1;
        k = Math.min(k, n - k);
        var c = 1;
        for (var i = 1; i <= k; i += 1) {
            c = (c * (n - k + i)) / i;
        }
        return c;
    }

    function hyperP(N, K, n, k) {
        var den = combination(N, n);
        if (!den) return 0;
        return combination(K, k) * combination(N - K, n - k) / den;
    }

    function formatIntPt(n) {
        n = Math.round(Number(n) || 0);
        if (!isFinite(n)) return "0";
        var sign = n < 0 ? "-" : "";
        return sign + String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    }

    function parsePtInt(raw) {
        var s = String(raw == null ? "" : raw).trim();
        if (!s) return 0;
        var n = parseInt(s.replace(/\./g, "").replace(/\s/g, ""), 10);
        return isFinite(n) ? n : 0;
    }

    function probabilityP() {
        var cfg = wheelCfg();
        var official = Number(cfg.jackpotOdds);
        if (isFinite(official) && official >= 1) return 1 / official;
        if (cfg.type === "custom" || cfg.min == null || cfg.max == null) return 0;
        var N = Number(cfg.max) - Number(cfg.min) + 1;
        var n = typeof cfg.target === "function" ? Number(cfg.target()) : Number(cfg.drawn || 0);
        var K = Number(cfg.drawn || n);
        var hits = getSignalHits();
        var k = hits.length >= 2 ? Number(hits[1]) : Number(hits[0]);
        if (!N || !n || !K || !isFinite(k)) return 0;
        return hyperP(N, K, n, k);
    }

    function oddsOneIn() {
        var p = probabilityP();
        if (!p || p <= 0 || !isFinite(p)) return 0;
        var oneIn = Math.round(1 / p);
        if (!isFinite(oneIn) || oneIn < 1) return 0;
        return Math.min(oneIn, MAX_TARGET);
    }

    function formatOdds(p) {
        if (!p || p <= 0 || !isFinite(p)) return "—";
        var oneIn = Math.round(1 / p);
        if (!isFinite(oneIn) || oneIn < 1) return "—";
        return "1 em " + formatIntPt(oneIn);
    }

    function peekTarget() {
        var el = document.getElementById("autoTarget");
        var n = el ? parsePtInt(el.value) : savedTarget();
        if (!isFinite(n) || n < 0) n = 0;
        if (n > MAX_TARGET) n = MAX_TARGET;
        if (!n) return oddsOneIn();
        return n;
    }

    function peekInterval() {
        var el = document.getElementById("autoInterval");
        var n = el ? parseFloat(el.value) : savedInterval();
        if (!isFinite(n) || n < 2) return 2;
        return n > 180 ? 180 : n;
    }

    function probabilityLabel() {
        return formatOdds(probabilityP());
    }

    function formatDuration(ms) {
        var total = Math.max(0, Math.floor(ms / 1000));
        var h = Math.floor(total / 3600);
        var m = Math.floor((total % 3600) / 60);
        var s = total % 60;
        var clock = String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
        if (h >= 24) {
            var d = Math.floor(h / 24);
            h = h % 24;
            return formatIntPt(d) + "d " + String(h).padStart(2, "0") + ":" + clock;
        }
        if (h > 0) return String(h).padStart(2, "0") + ":" + clock;
        return clock;
    }

    function formatEta(sec) {
        sec = Math.max(0, Math.round(sec));
        if (sec < 60) return sec + "s";
        var m = Math.floor(sec / 60);
        var s = sec % 60;
        if (m < 60) return m + "m " + String(s).padStart(2, "0") + "s";
        var h = Math.floor(m / 60);
        m = m % 60;
        var min = String(m).padStart(2, "0") + "m";
        if (h < 24) return h + "h " + min;
        var d = Math.floor(h / 24);
        h = h % 24;
        return formatIntPt(d) + "d " + h + "h " + min;
    }

    function elapsedNow() {
        return elapsedMs + (runningSince ? Date.now() - runningSince : 0);
    }

    function startClock() {
        stopClock(false);
        runningSince = Date.now();
        clockTimer = setInterval(updateSessionPanel, 250);
    }

    function stopClock(accumulate) {
        if (clockTimer) {
            clearInterval(clockTimer);
            clockTimer = null;
        }
        if (accumulate !== false && runningSince) {
            elapsedMs += Date.now() - runningSince;
        }
        runningSince = 0;
    }

    function kpiHtml() {
        return '' +
            '<dl class="auto-kpi-grid">' +
                '<div class="auto-kpi-item"><dt>Probabilidade</dt><dd id="kpiProb">—</dd></div>' +
                '<div class="auto-kpi-item"><dt>Processados</dt><dd id="kpiDone">0</dd></div>' +
                '<div class="auto-kpi-item"><dt>Acumulado</dt><dd id="kpiAcumulado">—</dd></div>' +
                '<div class="auto-kpi-item"><dt>Sessão</dt><dd id="kpiSessao">0</dd></div>' +
                '<div class="auto-kpi-item"><dt>Tempo decorrido</dt><dd id="kpiElapsed">00:00</dd></div>' +
                '<div class="auto-kpi-item"><dt>Restam</dt><dd id="kpiLeft">—</dd></div>' +
            "</dl>";
    }

    function ensureSessionPanel(dist) {
        if (!dist) return null;
        var panel = document.getElementById("autoSessionPanel");
        if (panel && dist.contains(panel)) return panel;
        if (panel) panel.remove();
        panel = document.createElement("div");
        panel.id = "autoSessionPanel";
        panel.className = "auto-session-panel";
        panel.innerHTML = kpiHtml() + listedTableHtml();
        dist.appendChild(panel);
        ensureRepeatAlert();
        bindListedFilters(panel);
        var exp = panel.querySelector("#btnExportListed");
        if (exp && !exp._bound) {
            exp._bound = true;
            exp.addEventListener("click", exportListedTxt);
        }
        renderListedTable();
        return panel;
    }

    function listedTableHtml() {
        return '' +
            '<div class="auto-listed" id="autoListedBox">' +
                '<div class="auto-listed-head">' +
                    '<div class="auto-listed-title">' +
                        '<h4>Já saíram</h4>' +
                        '<span class="auto-listed-hint" id="listedHintAcumulado">acumulado</span>' +
                    "</div>" +
                    '<div class="auto-listed-totals" role="group" aria-label="Totais de acertos">' +
                        '<button type="button" class="listed-badge listed-badge-a" id="listedChipA" data-listed-sort="a">' +
                            '<span class="listed-badge-label">6 acertos</span>' +
                            '<span class="listed-badge-value">0</span>' +
                        "</button>" +
                        '<button type="button" class="listed-badge listed-badge-b" id="listedChipB" data-listed-sort="b">' +
                            '<span class="listed-badge-label">7 acertos</span>' +
                            '<span class="listed-badge-value">0</span>' +
                        "</button>" +
                        '<button type="button" class="listed-badge listed-badge-sum" id="listedChipTotal" data-listed-sort="">' +
                            '<span class="listed-badge-label">Total</span>' +
                            '<span class="listed-badge-value">0</span>' +
                        "</button>" +
                    "</div>" +
                    '<button type="button" class="btn btn-ghost btn-sm" id="btnExportListed" title="Exportar TXT: dezenas com espaço e mês abreviado">TXT</button>' +
                "</div>" +
                '<div class="auto-listed-wrap"><table>' +
                    "<thead><tr>" +
                        '<th class="is-filter" data-listed-sort="" title="Ordem original">Combinação</th>' +
                        '<th class="is-filter listed-hit-col" data-listed-sort="a"><span class="listed-hit-n">6</span><span class="listed-hit-l">acertos</span></th>' +
                        '<th class="is-filter listed-hit-col" data-listed-sort="b"><span class="listed-hit-n">7</span><span class="listed-hit-l">acertos</span></th>' +
                    "</tr></thead>" +
                    '<tbody id="listedTableBody"></tbody>' +
                    '<tfoot><tr><td>Total <strong id="listedSumT">0</strong></td><td id="listedSumA">0</td><td id="listedSumB">0</td></tr></tfoot>' +
                "</table></div>" +
            "</div>";
    }

    function bindListedFilters(panel) {
        if (!panel || panel._listedFilterBound) return;
        panel._listedFilterBound = true;
        panel.addEventListener("click", function (ev) {
            var titleWrap = ev.target.closest("#autoListedBox .auto-listed-title, #autoListedBox h4");
            if (titleWrap) {
                resetListedSort();
                return;
            }
            var th = ev.target.closest("#autoListedBox [data-listed-sort]");
            if (th && !th.closest("h4")) {
                var which = th.getAttribute("data-listed-sort");
                if (!which) resetListedSort();
                else cycleListedSort(which);
                return;
            }
            var kpi = ev.target.closest(".auto-kpi-item[data-hit]");
            if (kpi) {
                var hitsKpi = getSignalHits();
                var n = kpi.getAttribute("data-hit");
                if (hitKeysEqual(n, hitsKpi[0])) cycleListedSort("a");
                else if (hitKeysEqual(n, hitsKpi[1])) cycleListedSort("b");
            }
        });
    }

    function removeSessionPanel() {
        var panel = document.getElementById("autoSessionPanel");
        if (panel) panel.remove();
    }

    function ensureDistributionPanel() {
        var dist = document.querySelector(".hits-distribution");
        if (dist) return dist;
        dist = document.createElement("div");
        dist.className = "hits-distribution";
        dist.innerHTML = '<h3>Distribuição de Acertos</h3><div class="distribution-bars" id="distributionBars"></div>';
        var results = document.getElementById("resultsSection");
        if (results) results.appendChild(dist);
        else document.querySelector(".main-content")?.appendChild(dist);
        return dist;
    }

    function hydrateListed() {
        if (listedCleared) {
            renderListedTable();
            return;
        }
        var history = bankHistory;
        var e = elite();
        if ((!history || !history.length) && typeof e.getHistory === "function") {
            history = e.getHistory();
        }
        if (Array.isArray(history) && history.length) syncListed(history);
        renderListedTable();
    }

    function historicoPath() {
        var slug = slugModalidade();
        if (slug === "timemania" || slug === "mais-milionaria") return "/api/historico_elite";
        if (slug === "duplasena") return "/api/elite/historico";
        return "/api/historico_vencedoras";
    }

    function acumuladoAtual() {
        if (listedRows.length > bankCombos) return listedRows.length;
        return bankCombos;
    }

    function applyBankHistory(history) {
        if (!Array.isArray(history)) return;
        bankHistory = history;
        bankKeys = new Set();
        bankHitsA = 0;
        bankHitsB = 0;
        history.forEach(function (item) {
            var rawNums = item && item.numeros;
            var nums = Array.isArray(rawNums)
                ? rawNums.map(digitValue)
                : String(rawNums || "").split(/[,\s;]+/).map(Number);
            nums = nums.filter(function (n) { return isFinite(n); });
            var key = makeListedKey(nums, (item && item.mes) || "");
            if (key) bankKeys.add(key);
            var counts = countsFromHistory(item || {});
            if (counts.acertos_6 > 0) bankHitsA += 1;
            if (counts.acertos_7 > 0) bankHitsB += 1;
        });
        bankCombos = history.length;
        bankReady = true;
        if (!listedCleared) syncListed(history);
        updateAcumuladoUi();
        renderListedTable();
    }

    function loadAcumulado() {
        return fetch(labApiUrl(historicoPath()), { cache: "no-store" })
            .then(function (res) { return res.json(); })
            .then(function (history) {
                if (Array.isArray(history)) applyBankHistory(history);
            })
            .catch(function () {
                var e = elite();
                if (typeof e.getHistory === "function") applyBankHistory(e.getHistory() || []);
            });
    }

    function mountAcumuladoBar() {
        var actions = document.querySelector(".bet-section .actions");
        if (!actions) return;
        var bar = document.getElementById("acumuladoBar");
        if (!bar) {
            bar = document.createElement("div");
            bar.id = "acumuladoBar";
            bar.className = "acumulado-bar";
            bar.innerHTML =
                '<div class="acumulado-main">' +
                    '<span class="acumulado-label">Acumulado até hoje</span>' +
                    '<strong class="acumulado-value" id="acumuladoValor">—</strong>' +
                    '<span class="acumulado-unit">combinações com acerto</span>' +
                "</div>" +
                '<div class="acumulado-detail" id="acumuladoDetalhe">carregando o banco…</div>';
        }
        var quick = actions.querySelector(".wheel-quick-actions");
        if (quick && quick.nextSibling !== bar) actions.insertBefore(bar, quick.nextSibling);
        else if (!bar.parentNode) actions.appendChild(bar);
        updateAcumuladoUi();
    }

    function updateAcumuladoUi() {
        var hits = getSignalHits();
        var total = acumuladoAtual();
        var valor = document.getElementById("acumuladoValor");
        var detalhe = document.getElementById("acumuladoDetalhe");
        var kpiA = document.getElementById("kpiAcumulado");
        var kpiS = document.getElementById("kpiSessao");
        if (valor) valor.textContent = bankReady || listedRows.length ? formatIntPt(total) : "—";
        if (detalhe) {
            var partes = [];
            if (bankReady) {
                partes.push(hits[0] + " acertos: " + formatIntPt(bankHitsA));
                partes.push(hits[1] + " acertos: " + formatIntPt(bankHitsB));
            } else {
                partes.push("carregando o banco…");
            }
            if (sessionActive) {
                partes.push("sessão: " + formatIntPt(sessaoNovas) + " novas");
                partes.push("total agora: " + formatIntPt(total));
            }
            detalhe.textContent = partes.join(" · ");
        }
        if (kpiA) kpiA.textContent = formatIntPt(total);
        if (kpiS) kpiS.textContent = formatIntPt(sessaoNovas);
    }

    function pinWatchPanels() {
        silenceScroll();
        patchAlerts();
        var bet = document.querySelector(".bet-section");
        var dist = ensureDistributionPanel();
        var results = document.getElementById("resultsSection");
        if (results) results.style.display = "block";
        if (!bet || !dist) return;
        if (document.getElementById("autoWatchDock")) {
            var dock = document.getElementById("autoWatchDock");
            if (dock && !dock.contains(dist)) dock.appendChild(dist);
            ensurePlayModalidadeLabel(dock);
            if (results) results.classList.add("auto-results-quiet");
            ensureSessionPanel(dist);
            hydrateListed();
            return;
        }
        watchState = {
            betParent: bet.parentNode,
            betNext: bet.nextSibling,
            distParent: dist.parentNode,
            distNext: dist.nextSibling
        };
        var dockEl = document.createElement("div");
        dockEl.id = "autoWatchDock";
        dockEl.className = "auto-watch-dock";
        bet.parentNode.insertBefore(dockEl, bet);
        ensurePlayModalidadeLabel(dockEl);
        dockEl.appendChild(bet);
        dockEl.appendChild(dist);
        ensureSessionPanel(dist);
        hydrateListed();
        if (results) results.classList.add("auto-results-quiet");
        window._lotoOrigScrollTo ? window._lotoOrigScrollTo(0, 0) : window.scrollTo(0, 0);
        pinToastToBody();
    }

    function ensureWatchPanels() {
        if (!sessionActive) return;
        var dock = document.getElementById("autoWatchDock");
        var dist = ensureDistributionPanel();
        if (dock && dist && !dock.contains(dist)) dock.appendChild(dist);
        if (!dock) pinWatchPanels();
        ensureSessionPanel(dist);
        if (dist && !dist.classList.contains("is-live")) {
            dist.classList.add("is-live");
        }
    }

    function unpinWatchPanels() {
        var results = document.getElementById("resultsSection");
        if (results) results.classList.remove("auto-results-quiet");
        var dock = document.getElementById("autoWatchDock");
        removeSessionPanel();
        if (!dock || !watchState) {
            watchState = null;
            restoreAlerts();
            return;
        }
        var bet = dock.querySelector(".bet-section");
        var dist = dock.querySelector(".hits-distribution");
        if (bet && watchState.betParent) {
            watchState.betParent.insertBefore(bet, watchState.betNext);
        }
        if (dist && watchState.distParent) {
            watchState.distParent.insertBefore(dist, watchState.distNext);
        }
        if (dist) {
            dist.classList.remove("is-live");
            dist.classList.remove("has-repeat");
        }
        dock.remove();
        watchState = null;
        restoreAlerts();
    }

    function setBtnState(id, enabled, extraClass, on) {
        var btn = document.getElementById(id);
        if (!btn) return;
        btn.disabled = !enabled;
        if (extraClass) btn.classList.toggle(extraClass, !!on);
    }

    function updatePlayUi() {
        setBtnState("btnPlay", !autoRunning, "is-ready", sessionActive && autoPaused);
        setBtnState("btnPause", autoRunning, "playing", autoRunning);
        setBtnState("btnStop", sessionActive, "", false);
        setBtnState("btnReset", sessionActive, "", false);

        document.body.classList.toggle("auto-playing", sessionActive);
        document.body.classList.toggle("auto-paused", sessionActive && autoPaused);

        var interval = document.getElementById("autoInterval");
        var target = document.getElementById("autoTarget");
        if (interval) interval.disabled = autoRunning;
        if (target) target.disabled = autoRunning;
        document.querySelectorAll('input[name="playMode"]').forEach(function (el) {
            el.disabled = autoRunning;
        });
        keepListedOnReset();
        updateSessionPanel();
    }

    function updateSessionPanel() {
        var hits = getSignalHits();
        var target = peekTarget();
        var left = target > 0 ? Math.max(0, target - autoCount) : null;
        var probEl = document.getElementById("kpiProb");
        var doneEl = document.getElementById("kpiDone");
        var timeEl = document.getElementById("kpiElapsed");
        var leftEl = document.getElementById("kpiLeft");
        if (probEl) {
            var odds = probabilityLabel();
            probEl.textContent = odds;
            probEl.parentNode.title = "Chance teórica do prêmio principal";
        }
        if (doneEl) {
            var shown = autoCount + (autoBusy && autoRunning ? 1 : 0);
            if (target > 0 && shown > target) shown = target;
            doneEl.textContent = target > 0 ? (formatIntPt(shown) + " / " + formatIntPt(target)) : formatIntPt(shown);
        }
        if (timeEl) timeEl.textContent = formatDuration(elapsedNow());
        updateAcumuladoUi();
        if (leftEl) {
            var shownLeft = autoCount + (autoBusy && autoRunning ? 1 : 0);
            if (target > 0 && shownLeft > target) shownLeft = target;
            var remain = target > 0 ? Math.max(0, target - shownLeft) : null;
            if (remain === null) leftEl.textContent = "sem limite";
            else if (remain === 0) leftEl.textContent = "0 · meta atingida";
            else {
                var avgMs = autoCount > 0 ? (elapsedNow() / autoCount) : (peekInterval() * 1000);
                leftEl.textContent = formatIntPt(remain) + " jogos · " + formatEta((remain * avgMs) / 1000);
            }
        }
    }

    function distValue(dist, k) {
        if (!dist) return 0;
        return Number(dist[k] || dist[String(k)] || 0) || 0;
    }

    function prizeHits(p) {
        if (p && p.faixa != null && String(p.faixa).indexOf("+") >= 0) return String(p.faixa);
        var n = Number(p && (p.acertos != null ? p.acertos : p.hits));
        return isFinite(n) ? n : 0;
    }

    function prizeDraws(p) {
        return p.dezenas_sorteadas || p.dezenas || p.numeros_sorteados || [];
    }

    function clearComboMarks() {
        document.querySelectorAll(".wheel-number.hit-repeat").forEach(function (el) {
            el.classList.remove("hit-repeat");
        });
        document.querySelectorAll(".dist-bar.is-repeat").forEach(function (el) {
            el.classList.remove("is-repeat");
        });
        var dist = document.querySelector(".hits-distribution");
        if (dist) dist.classList.remove("has-repeat");
    }

    function clearRepeatMarks() {
        clearComboMarks();
        var alertEl = document.getElementById("autoRepeatAlert");
        if (alertEl) {
            alertEl.hidden = true;
            alertEl.textContent = "";
            alertEl.classList.remove("is-jackpot");
        }
    }

    function markRepeatBars(hitsA, hitsB, countA, countB) {
        document.querySelectorAll(".dist-bar").forEach(function (el) {
            var label = (el.querySelector(".dist-bar-label") || {}).textContent || "";
            var n = parseInt(label, 10);
            var text = label.trim();
            var hot = (countA > 0 && (hitKeysEqual(n, hitsA) || hitKeysEqual(text, hitsA)))
                || (countB > 0 && (hitKeysEqual(n, hitsB) || hitKeysEqual(text, hitsB)));
            el.classList.toggle("is-repeat", hot);
        });
    }

    function markRepeatNumbers(prizes, signal) {
        document.querySelectorAll(".wheel-number.hit-repeat").forEach(function (el) {
            el.classList.remove("hit-repeat");
        });
        var nums = new Set();
        prizes.forEach(function (p) {
            if (signal.indexOf(prizeHits(p)) < 0) return;
            prizeDraws(p).forEach(function (n) { nums.add(Number(n)); });
        });
        nums.forEach(function (n) {
            var el = document.querySelector('.wheel-number[data-number="' + n + '"]');
            if (el && el.classList.contains("selected")) el.classList.add("hit-repeat");
        });
    }

    function ensureRepeatAlert() {
        var el = document.getElementById("autoRepeatAlert");
        if (el) return el;
        var dist = document.querySelector(".hits-distribution");
        if (!dist) return null;
        el = document.createElement("div");
        el.id = "autoRepeatAlert";
        el.hidden = true;
        el.className = "auto-repeat-alert";
        var bars = dist.querySelector(".distribution-bars");
        if (bars) bars.insertAdjacentElement("afterend", el);
        else dist.appendChild(el);
        return el;
    }

    function showRepeatAlert(repeats, countA, countB, hits) {
        var dist = document.querySelector(".hits-distribution");
        if (dist) dist.classList.toggle("has-repeat", !!(repeats.length || countA || countB));
        var alertEl = ensureRepeatAlert();
        if (!alertEl) return;
        if (!repeats.length && !countA && !countB) {
            alertEl.hidden = true;
            alertEl.textContent = "";
            alertEl.classList.remove("is-jackpot");
            return;
        }
        var jackpot = countB > 0;
        var faixa = jackpot ? hits[1] : hits[0];
        var extra = "";
        if (repeats.length) {
            var parts = repeats.slice(0, 6).map(function (p) {
                return "conc. " + p.concurso + " (" + prizeHits(p) + " pts)";
            });
            extra = " no histórico: " + parts.join(", ") + (repeats.length > 6 ? " +" + (repeats.length - 6) : "") + ".";
        } else {
            extra = " no histórico.";
        }
        alertEl.classList.toggle("is-jackpot", jackpot);
        alertEl.innerHTML =
            "<strong>Gravada no banco.</strong> Combinação já sorteada — o ciclo segue.<br>" +
            faixa + " acertos" + extra;
        alertEl.hidden = false;
    }

    function flagRepeats(data, options) {
        options = options || {};
        if (!data || !data.estatisticas) {
            if (!options.keep) clearRepeatMarks();
            return false;
        }
        var dist = data.estatisticas.distribuicao_acertos || data.estatisticas.distribuicao || {};
        var hits = getSignalHits();
        var countA = distValue(dist, hits[0]);
        var countB = distValue(dist, hits[1]);
        var prizes = data.premiacoes || [];
        var repeats = prizes.filter(function (p) {
            return hits.indexOf(prizeHits(p)) >= 0;
        });
        markRepeatBars(hits[0], hits[1], countA, countB);
        markRepeatNumbers(repeats, hits);
        showRepeatAlert(repeats, countA, countB, hits);
        return !!(countA || countB);
    }

    function ingestResult(data) {
        if (!data || !data.estatisticas) return false;
        var dist = data.estatisticas.distribuicao_acertos || data.estatisticas.distribuicao || {};
        var hits = getSignalHits();
        var countA = distValue(dist, hits[0]);
        var countB = distValue(dist, hits[1]);
        if (countA || countB) showHitToast(hits, countA, countB);
        if (!data.eliteSaved) return false;
        if (countA > 0) sessionCountA += 1;
        if (countB > 0) sessionCountB += 1;
        var parts = currentComboParts();
        rememberListed({
            numeros: parts.nums,
            mes: parts.mes,
            acertos_6: countA,
            acertos_7: countB
        });
        flagRepeats(data);
        return false;
    }

    function pinToastToBody() {
        var t = document.getElementById("toast");
        if (t && t.parentNode !== document.body) document.body.appendChild(t);
    }

    function showHitToast(hits, countA, countB) {
        pinToastToBody();
        var el = document.getElementById("toast");
        if (!el) {
            el = document.createElement("div");
            el.id = "toast";
            el.className = "toast";
            document.body.appendChild(el);
        }
        var jackpot = countB > 0;
        var txt;
        if (countA && countB) {
            txt = hits[0] + " e " + hits[1] + " acertos — gravada no banco.";
        } else if (jackpot) {
            txt = hits[1] + " acertos — gravada no banco.";
        } else {
            txt = hits[0] + " acertos — gravada no banco.";
        }
        el.textContent = txt;
        el.className = "toast show success" + (jackpot ? " is-jackpot" : "");
        el.hidden = false;
        clearTimeout(el._lotoHide);
        el._lotoHide = setTimeout(function () {
            el.className = "toast";
        }, 5000);
    }

    function resetSessionStats() {
        autoCount = 0;
        sessionCountA = 0;
        sessionCountB = 0;
        elapsedMs = 0;
        runningSince = 0;
        holdTarget = false;
        clearRepeatMarks();
    }

    async function runOnce() {
        clearComboMarks();
        await fillUnlisted();
        await waitPaint();
        var data = null;
        try {
            if (typeof wheel().conferir === "function") data = await wheel().conferir();
        } catch (err) {
            console.error("LotoCheck auto-play conferir:", err);
        }
        ensureWatchPanels();
        if (data && data.estatisticas) {
            autoCount += 1;
            ingestResult(data);
            if (data.eliteSaved) {
                logPlay("elite gravada", "ciclo=" + autoCount);
            }
        } else {
            console.warn("LotoCheck PLAY: conferencia sem estatisticas no ciclo " + (autoCount + 1));
        }
        updatePlayUi();
        return false;
    }

    async function loopTick() {
        if (!autoRunning || autoBusy) return;
        autoBusy = true;
        updateSessionPanel();
        try {
            await runOnce();
        } finally {
            autoBusy = false;
        }
        if (!autoRunning) return;
        var target = peekTarget();
        if (!holdTarget && target > 0 && autoCount >= target) {
            holdTarget = true;
            logPlay("meta de jogos atingida; ciclo segue ate STOP", "meta=" + target + " processados=" + autoCount);
        }
        autoTimer = setTimeout(loopTick, peekInterval() * 1000);
    }

    function resetProgress() {
        if (!sessionActive) return;
        autoCount = 0;
        sessionCountA = 0;
        sessionCountB = 0;
        elapsedMs = 0;
        runningSince = 0;
        holdTarget = false;
        clearRepeatMarks();
        if (!keepListedOnReset()) {
            listedKeys = new Set();
            listedNumsOnly = new Set();
            listedRows = [];
            listedCleared = true;
            listedSortKey = "";
            listedSortDir = 1;
            renderListedTable();
        }
        if (autoRunning) startClock();
        updatePlayUi();
    }

    function pauseAuto() {
        if (!sessionActive || !autoRunning) return;
        autoRunning = false;
        autoPaused = true;
        if (autoTimer) {
            clearTimeout(autoTimer);
            autoTimer = null;
        }
        stopClock(true);
        logPlay("pausado pelo operador", "processados=" + autoCount);
        updatePlayUi();
    }

    function startAuto(resume) {
        bindWheelFromConfig();
        var targetEl = document.getElementById("autoTarget");
        if (targetEl && !parsePtInt(targetEl.value)) {
            var oddsPlay = oddsOneIn();
            if (oddsPlay) targetEl.value = formatIntPt(oddsPlay);
        } else if (targetEl) {
            targetEl.value = formatIntPt(parsePtInt(targetEl.value));
        }
        if (!resume) {
            resetSessionStats();
            sessaoNovas = 0;
            listedCleared = false;
            pinWatchPanels();
        } else if (!document.getElementById("autoWatchDock")) {
            pinWatchPanels();
        }
        sessionActive = true;
        autoPaused = false;
        autoRunning = true;
        startClock();
        logPlay(resume ? "retomado" : "iniciado", "intervalo=" + peekInterval() + "s");
        updatePlayUi();
        loopTick();
    }

    function playAuto() {
        if (autoRunning) return;
        startAuto(sessionActive && autoPaused);
    }

    function stopAuto() {
        var wasActive = sessionActive || autoRunning;
        autoRunning = false;
        autoPaused = false;
        sessionActive = false;
        if (autoTimer) {
            clearTimeout(autoTimer);
            autoTimer = null;
        }
        stopClock(false);
        listedCleared = false;
        unpinWatchPanels();
        if (wasActive) logPlay("parado pelo operador", "processados=" + autoCount);
        resetSessionStats();
        sessaoNovas = 0;
        updatePlayUi();
        loadAcumulado();
    }

    function gainOf(item) {
        const e = elite();
        if (typeof e.gainOf === "function") return Number(e.gainOf(item)) || 0;
        return Number(item.total_ganho || item.total || 0) || 0;
    }

    function pointsOf(item) {
        const e = elite();
        if (typeof e.pointsOf === "function") return Number(e.pointsOf(item)) || 0;
        let score = 0;
        Object.keys(item || {}).forEach(function (k) {
            if (!k.startsWith("acertos_")) return;
            const n = parseInt(k.replace("acertos_", ""), 10);
            if (!isNaN(n)) score += (Number(item[k]) || 0) * (n * n);
        });
        if (score) return score;
        const label = String(item.hits_label || item.hits || "");
        const m = label.match(/(\d+)/);
        return m ? parseInt(m[1], 10) : 0;
    }

    function classify(mode) {
        const e = elite();
        if (typeof e.getHistory !== "function" || typeof e.render !== "function") return;
        const list = e.getHistory().slice();
        if (mode === "ganho") {
            list.sort(function (a, b) { return gainOf(b) - gainOf(a); });
        } else {
            list.sort(function (a, b) { return pointsOf(b) - pointsOf(a) || gainOf(b) - gainOf(a); });
        }
        e.render(list);
    }

    function filterMaxGain() {
        const e = elite();
        if (typeof e.getHistory !== "function" || typeof e.render !== "function") return;
        const src = e.getHistory();
        if (!src.length) return;
        const max = Math.max.apply(null, src.map(gainOf));
        e.render(src.filter(function (item) { return gainOf(item) === max; }));
    }

    function selectRows(how) {
        const boxes = document.querySelectorAll("#eliteTableBody input.elite-check");
        boxes.forEach(function (box, i) {
            if (how === "all") box.checked = true;
            else if (how === "none") box.checked = false;
            else box.checked = i < how;
        });
    }

    function enhanceEliteTable() {
        const tbody = document.getElementById("eliteTableBody");
        if (!tbody) return;
        const table = tbody.closest("table");
        const headRow = table && table.querySelector("thead tr");
        if (headRow && !headRow.querySelector(".elite-check-col")) {
            const th = document.createElement("th");
            th.className = "elite-check-col";
            th.title = "Selecionar";
            headRow.insertBefore(th, headRow.firstChild);
        }
        tbody.querySelectorAll("tr").forEach(function (tr) {
            if (tr.querySelector(".elite-check")) return;
            if (tr.cells.length <= 1) return;
            const td = document.createElement("td");
            td.className = "elite-check-col";
            td.innerHTML = '<input type="checkbox" class="elite-check" aria-label="Selecionar jogo">';
            tr.insertBefore(td, tr.firstChild);
        });
    }

    function mountWheelBar() {
        const actions = document.querySelector(".bet-section .actions");
        if (!actions || actions.querySelector(".wheel-quick-actions")) return;
        const bar = document.createElement("div");
        bar.className = "wheel-quick-actions";
        bar.innerHTML =
            '<div class="auto-transport" role="group" aria-label="Controles do ciclo automático">' +
                '<button type="button" class="btn-play" id="btnPlay" title="Iniciar ou retomar o ciclo automático">▶</button>' +
                '<button type="button" class="btn-pause" id="btnPause" title="Pausar o ciclo (mantém o painel)" disabled>❚❚</button>' +
                '<button type="button" class="btn-stop" id="btnStop" title="Parar e encerrar a sessão" disabled><span class="btn-stop-icon"></span></button>' +
                '<button type="button" class="btn-reset" id="btnReset" title="Resetar só o progresso (mantém a tabela)" disabled>↻</button>' +
            "</div>" +
            '<div class="play-mode-switch" role="radiogroup" aria-label="Modo de geração do PLAY">' +
                '<label class="play-mode-opt" title="' + TITLE_ALEATORIO + '">' +
                    '<input type="radio" name="playMode" value="aleatorio"' + (savedPlayMode() === "aleatorio" ? " checked" : "") + ">" +
                    "<span>Aleatório</span>" +
                "</label>" +
                '<label class="play-mode-opt" title="' + TITLE_ANALISES + '">' +
                    '<input type="radio" name="playMode" value="analises"' + (savedPlayMode() === "analises" ? " checked" : "") + ">" +
                    "<span>Análises</span>" +
                "</label>" +
            "</div>" +
            '<label class="reset-keep-wrap" title="Ligado: o Reset zera só o progresso. Desligado: zera o progresso e limpa a tabela desta sessão. O banco de elite permanece.">' +
                '<input type="checkbox" id="resetKeepListed"' + (savedKeepListed() ? " checked" : "") + ">" +
                "<span>Manter tabela</span>" +
            "</label>" +
            '<label class="auto-interval-wrap" title="Intervalo entre cada jogo automático">' +
                '<input type="number" id="autoInterval" min="2" max="180" step="1" value="' + savedInterval() + '">' +
                "<span>seg</span>" +
            "</label>" +
            '<label class="auto-interval-wrap auto-target-wrap" title="Quantidade de jogos desta sessão. Vazio ou 0 = a probabilidade (1 em N). O PLAY segue até STOP">' +
                '<input type="text" inputmode="numeric" id="autoTarget" autocomplete="off" value="' + (savedTarget() ? formatIntPt(savedTarget()) : "") + '">' +
                "<span>jogos</span>" +
            "</label>" +
            '<button type="button" class="btn btn-ghost btn-sm" data-act="plus1" title="Marcar +1 número">+1</button>' +
            '<button type="button" class="btn btn-ghost btn-sm" data-act="plus2" title="Marcar +2 números">+2</button>' +
            '<button type="button" class="btn btn-ghost btn-sm" data-act="all" title="Selecionar jogo completo">Todas</button>';
        actions.insertBefore(bar, actions.firstChild);
        bar.querySelector("#btnPlay").addEventListener("click", playAuto);
        bar.querySelector("#btnPause").addEventListener("click", pauseAuto);
        bar.querySelector("#btnStop").addEventListener("click", stopAuto);
        bar.querySelector("#btnReset").addEventListener("click", resetProgress);
        bar.querySelector("#resetKeepListed").addEventListener("change", keepListedOnReset);
        bar.querySelector("#autoInterval").addEventListener("change", getIntervalSec);
        bar.querySelector("#autoTarget").addEventListener("change", getTargetGames);
        bar.querySelectorAll('input[name="playMode"]').forEach(function (el) {
            el.addEventListener("change", playMode);
        });
        bar.querySelector("[data-act='plus1']").addEventListener("click", function () { addRandom(1); });
        bar.querySelector("[data-act='plus2']").addEventListener("click", function () { addRandom(2); });
        bar.querySelector("[data-act='all']").addEventListener("click", fillAll);
    }

    function mountEliteBar() {
        const section = document.querySelector(".elite-section");
        const results = document.getElementById("resultsSection");
        if (results && section && results.contains(section) && results.parentNode) {
            results.parentNode.insertBefore(section, results.nextSibling);
        }
        if (!section || section.querySelector(".elite-action-bar")) return;
        const bar = document.createElement("div");
        bar.className = "elite-action-bar";
        bar.innerHTML =
            '<button type="button" class="btn btn-sm btn-secondary" data-e="class-gain">Classificar ganho</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-e="class-pts">Classificar pontos</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-e="max">Maior ganho</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-e="all">Selecionar todas</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-e="1">Selecionar 1</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-e="2">Selecionar 2</button>';
        const controls = section.querySelector(".elite-controls");
        if (controls) controls.insertBefore(bar, controls.firstChild);
        else {
            const header = section.querySelector(".section-header");
            if (header) header.insertAdjacentElement("afterend", bar);
            else section.insertBefore(bar, section.firstChild);
        }
        bar.addEventListener("click", function (ev) {
            const act = ev.target.closest("[data-e]");
            if (!act) return;
            const key = act.getAttribute("data-e");
            if (key === "class-gain") classify("ganho");
            else if (key === "class-pts") classify("pontos");
            else if (key === "max") filterMaxGain();
            else if (key === "all") selectRows("all");
            else if (key === "1") selectRows(1);
            else if (key === "2") selectRows(2);
        });
    }

    function mount() {
        bindWheelFromConfig();
        pinToastToBody();
        mountWheelBar();
        mountAcumuladoBar();
        mountEliteBar();
        loadAcumulado();
        var targetEl = document.getElementById("autoTarget");
        if (targetEl && !parsePtInt(targetEl.value)) {
            var oddsMount = oddsOneIn();
            if (oddsMount) targetEl.value = formatIntPt(oddsMount);
        } else if (targetEl) {
            targetEl.value = formatIntPt(parsePtInt(targetEl.value));
        }
        if (!window._lotoPlayUnloadBound) {
            window._lotoPlayUnloadBound = true;
            window.addEventListener("pagehide", function () {
                if (autoRunning) logPlay("interrompido porque a pagina fechou ou recarregou", "processados=" + autoCount);
            });
        }
        const tbody = document.getElementById("eliteTableBody");
        if (tbody && !tbody._lotoEliteObserved) {
            tbody._lotoEliteObserved = true;
            new MutationObserver(enhanceEliteTable).observe(tbody, { childList: true });
            enhanceEliteTable();
        }
        updatePlayUi();
    }

    window.LotoCheckToolbar = {
        pickRandom: pickRandom,
        bindStandardWheel: bindStandardWheel,
        addRandom: addRandom,
        fillAll: fillAll,
        play: playAuto,
        pause: pauseAuto,
        stop: stopAuto,
        reset: resetProgress,
        flagRepeats: flagRepeats,
        persistElite: persistElite,
        isAutoPlaying: isAutoPlaying,
        syncListed: syncListed,
        listedExport: listedExport,
        nomeArquivoJaSairam: nomeArquivoJaSairam,
        classify: classify,
        filterMaxGain: filterMaxGain,
        selectRows: selectRows,
        mount: mount
    };

    ready(mount);
})();
