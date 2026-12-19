/* Envio das apostas geradas para a Central de Conferências.
   Reusa o rascunho gp_envio_conferencia. A Central acrescenta e evita linha repetida. */
(function (global) {
  'use strict';

  var MESES = {
    1: 'Jan', 2: 'Fev', 3: 'Mar', 4: 'Abr', 5: 'Mai', 6: 'Jun',
    7: 'Jul', 8: 'Ago', 9: 'Set', 10: 'Out', 11: 'Nov', 12: 'Dez'
  };

  function regras(modality) {
    var key = String(modality || '').toLowerCase();
    if (key === 'supersete') return { positional: true, pad: 1 };
    if (key === 'maismilionaria') return { positional: false, pad: 2, exigeTrevo: true };
    if (key === 'timemania') return { positional: false, pad: 2, exigeTime: true };
    return { positional: false, pad: 2 };
  }

  function numsDe(ap) {
    if (Array.isArray(ap)) return ap.map(Number);
    if (!ap || typeof ap !== 'object') return [];
    if (Array.isArray(ap.dezenas) && ap.dezenas.length) return ap.dezenas.map(Number);
    if (Array.isArray(ap.numeros) && ap.numeros.length) return ap.numeros.map(Number);
    if (Array.isArray(ap.dezenas_ordem) && ap.dezenas_ordem.length) return ap.dezenas_ordem.map(Number);
    return [];
  }

  function mesDe(ap, mesArg) {
    if (ap && !Array.isArray(ap) && typeof ap === 'object') {
      if (ap.mes_abrev) return String(ap.mes_abrev).slice(0, 3);
      if (ap.extras && ap.extras.tipo === 'mes' && MESES[Number(ap.extras.num)]) {
        return MESES[Number(ap.extras.num)];
      }
      var n = Number(ap.mes_num != null ? ap.mes_num : ap.mes);
      if (MESES[n]) return MESES[n];
      if (typeof ap.mes === 'string' && /^[A-Za-z]{3}/.test(ap.mes)) return ap.mes.slice(0, 3);
    }
    var g = Number(mesArg);
    if (MESES[g]) return MESES[g];
    if (typeof mesArg === 'string' && /^[A-Za-z]{3}/.test(mesArg)) return mesArg.slice(0, 3);
    return '';
  }

  function trevosDe(ap) {
    if (!ap || Array.isArray(ap) || typeof ap !== 'object') return [];
    if (Array.isArray(ap.trevos) && ap.trevos.length) return ap.trevos.map(Number);
    if (ap.extras && ap.extras.tipo === 'trevo' && Array.isArray(ap.extras.numeros)) {
      return ap.extras.numeros.map(Number);
    }
    return [];
  }

  function timeDe(ap) {
    if (!ap || Array.isArray(ap) || typeof ap !== 'object') return '';
    if (ap.time_nome) return String(ap.time_nome).trim();
    if (ap.extras && ap.extras.tipo === 'time' && ap.extras.label) return String(ap.extras.label).trim();
    if (ap.time && isNaN(Number(ap.time))) return String(ap.time).trim();
    return '';
  }

  function linha(ap, opt) {
    var reg = regras(opt && opt.modality);
    var nums = numsDe(ap).filter(function (n) { return Number.isFinite(n); });
    if (!nums.length) return String((ap && ap.texto) || '').trim();
    var lista = reg.positional ? nums : nums.slice().sort(function (a, b) { return a - b; });
    var pad = reg.pad || 2;
    var corpo = lista.map(function (n) {
      return pad > 1 ? String(n).padStart(pad, '0') : String(n);
    }).join(' ');
    var mes = mesDe(ap, opt && opt.mes);
    if (mes) corpo += ' ' + mes;
    var trevos = trevosDe(ap);
    if (trevos.length) {
      corpo += ' T:' + trevos.map(function (n) { return String(n).padStart(2, '0'); }).join('-');
    }
    var time = timeDe(ap);
    if (time) corpo += ' Time:' + time;
    return corpo.trim();
  }

  function unicas(linhas) {
    var out = [];
    var visto = {};
    (linhas || []).forEach(function (l) {
      var t = String(l || '').trim().replace(/\s+/g, ' ');
      if (!t || visto[t]) return;
      visto[t] = true;
      out.push(t);
    });
    return out;
  }

  async function enviar(opts) {
    opts = opts || {};
    var reg = regras(opts.modality);
    var apostas = opts.apostas || [];
    var linhas;
    if (Array.isArray(opts.linhas) && opts.linhas.length && !apostas.length) {
      linhas = unicas(opts.linhas);
    } else {
      if (reg.exigeTrevo && apostas.some(function (ap) { return !trevosDe(ap).length; })) {
        window.alert('Estas apostas não têm os trevos. A +Milionária só entra na conferência com os trevos de cada jogo.');
        return { ok: false };
      }
      if (reg.exigeTime && apostas.some(function (ap) { return !timeDe(ap); })) {
        window.alert('Estas apostas não têm o Time do Coração. A Timemania só entra na conferência com o time de cada jogo.');
        return { ok: false };
      }
      linhas = unicas(apostas.map(function (ap) { return linha(ap, opts); }));
    }
    if (!linhas.length) {
      window.alert('Não há apostas geradas para enviar.');
      return { ok: false };
    }
    var botao = opts.botao;
    if (botao) botao.disabled = true;
    try {
      var r = await fetch('/central-conferencias/api/proximo-concurso');
      var data = await r.json();
      var concurso = data && data.proximo_concurso;
      if (!data || !data.sucesso || !concurso) {
        window.alert((data && (data.erro || data.mensagem)) || 'Não foi possível identificar o próximo concurso.');
        if (botao) botao.disabled = false;
        return { ok: false };
      }
      sessionStorage.setItem('gp_envio_conferencia', JSON.stringify({
        concurso: concurso,
        linhas: linhas,
        origem: opts.origem || 'geradores_elite'
      }));
      window.location.assign('/central-conferencias/#concursos');
      return { ok: true, total: linhas.length, concurso: concurso };
    } catch (e) {
      window.alert('Não foi possível preparar o envio para a conferência.');
      if (botao) botao.disabled = false;
      return { ok: false };
    }
  }

  global.LpEnvioConferencia = { linha: linha, enviar: enviar, regras: regras };
})(window);
