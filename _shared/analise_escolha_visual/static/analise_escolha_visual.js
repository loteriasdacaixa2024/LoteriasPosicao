/**
 * Escolha Visual — destaques no volante por concurso.
 */
(function () {
  'use strict';

  const root = document.getElementById('ev-root');
  if (!root) return;

  const API = root.dataset.api || '/analise/api/escolha-visual';
  const PAD = parseInt(root.dataset.padWidth || '2', 10) || 2;

  // Super Sete: 7 colunas, um número de 0 a 9 em cada uma. Só vale a ordem das colunas.
  const POS = root.dataset.modalityKey === 'supersete';

  let sorteios = [];
  let ordemNumeros = POS ? 'sorteio' : 'crescente'; // 'sorteio' | 'crescente'

  function fmt(n) {
    return String(Number(n)).padStart(POS ? 1 : PAD, '0');
  }

  // Posicional: marca as colunas vizinhas cujos números diferem em 1 (nos dois sentidos).
  function sequenciasPorColuna(numeros) {
    const nums = [...numeros].map(Number);
    const map = {};
    let seqId = 0;
    for (let i = 0; i < nums.length; i++) {
      const prev = i > 0 && Math.abs(nums[i] - nums[i - 1]) === 1;
      const next = i < nums.length - 1 && Math.abs(nums[i + 1] - nums[i]) === 1;
      if (prev || next) {
        if (!prev) seqId++;
        map[i] = seqId;
      }
    }
    return map;
  }

  // Posicional: o número repete quando a mesma coluna teve o mesmo número no concurso anterior.
  function repetidoNaColuna(nums, anterior, i) {
    if (!anterior) return false;
    const ant = anterior.numeros.map(Number);
    return ant[i] !== undefined && ant[i] === Number(nums[i]);
  }

  function identificarSequencias(numeros) {
    if (POS) return sequenciasPorColuna(numeros);
    const sorted = [...numeros].map(Number).sort((a, b) => a - b);
    const map = {};
    let seqId = 0;
    for (let i = 0; i < sorted.length; i++) {
      const hasPrev = i > 0 && sorted[i] - sorted[i - 1] === 1;
      const hasNext = i < sorted.length - 1 && sorted[i + 1] - sorted[i] === 1;
      if (hasPrev || hasNext) {
        if (!hasPrev) seqId++;
        map[sorted[i]] = seqId;
      }
    }
    return map;
  }

  function estaEmFinais(num, sorteio) {
    const digito = Number(num) % 10;
    return sorteio.numeros.filter((n) => Number(n) % 10 === digito).length > 1;
  }
  function atualizarResumo(lista) {
    if (!lista.length) return;
    const total = lista.length;
    const ordem = document.getElementById('evSelectOrdem').value;
    const counts = { pares: 0, impares: 0, repetidos: 0, sequencias: 0, finais: 0 };

    lista.forEach((sorteio, index) => {
      let anterior = null;
      if (ordem === 'desc') {
        if (index < lista.length - 1) anterior = lista[index + 1];
      } else if (index > 0) {
        anterior = lista[index - 1];
      }

      const nums = sorteio.numeros.map(Number);
      let temPar = false;
      let temImpar = false;
      let temFinais = false;
      const finaisCount = {};

      nums.forEach((n) => {
        if (n % 2 === 0) temPar = true;
        else temImpar = true;
        const d = n % 10;
        finaisCount[d] = (finaisCount[d] || 0) + 1;
        if (finaisCount[d] > 1) temFinais = true;
      });

      const temRepetido = POS
        ? nums.some((_n, i) => repetidoNaColuna(nums, anterior, i))
        : !!(anterior && nums.some((n) => anterior.numeros.map(Number).includes(n)));
      const temSequencia = Object.keys(identificarSequencias(nums)).length > 0;

      if (temPar) counts.pares++;
      if (temImpar) counts.impares++;
      if (temRepetido) counts.repetidos++;
      if (temSequencia) counts.sequencias++;
      if (temFinais) counts.finais++;
    });

    document.getElementById('evTotalStats').textContent = String(total);
    ['pares', 'impares', 'repetidos', 'sequencias', 'finais'].forEach((id) => {
      const el = document.getElementById(`ev-stat-${id}`);
      if (!el) return;
      const c = counts[id];
      const pct = Math.round((c / total) * 100);
      el.innerHTML = `${c} <small class="text-muted fw-normal">(${pct}%)</small>`;
    });
    atualizarSugestao(lista, ordem);
  }

  function anteriorNaLista(lista, index, ordem) {
    if (ordem === 'desc') return index < lista.length - 1 ? lista[index + 1] : null;
    return index > 0 ? lista[index - 1] : null;
  }

  function qtdFinaisIguais(nums) {
    const porFinal = {};
    nums.forEach((n) => {
      const d = n % 10;
      porFinal[d] = (porFinal[d] || 0) + 1;
    });
    return nums.filter((n) => porFinal[n % 10] > 1).length;
  }

  function somarContagem(mapa, chave) {
    mapa[chave] = (mapa[chave] || 0) + 1;
  }

  function repartirDez(contagem, base) {
    const partes = Object.keys(contagem).map((k) => {
      const freq = contagem[k];
      const exato = (10 * freq) / base;
      return { k: Number(k), n: Math.floor(exato), frac: exato - Math.floor(exato) };
    }).filter((p) => contagem[p.k] > 0);
    let falta = 10 - partes.reduce((s, p) => s + p.n, 0);
    partes.sort((a, b) => b.frac - a.frac || a.k - b.k);
    for (let i = 0; i < partes.length && falta > 0; i += 1) {
      partes[i].n += 1;
      falta -= 1;
    }
    return partes.filter((p) => p.n > 0).sort((a, b) => b.n - a.n || a.k - b.k);
  }

  function textoPartes(partes, frase) {
    return partes.map((p) => `${p.n} de 10 ${frase(p.k)}`).join('; ');
  }

  function atualizarSugestao(lista, ordem) {
    const box = document.getElementById('evSugestao');
    const ul = document.getElementById('evSugestaoLista');
    const totalEl = document.getElementById('evSugestaoTotal');
    if (!box || !ul) return;
    if (root.dataset.modalityKey !== 'diadesorte' || !lista.length) {
      box.hidden = true;
      return;
    }
    const pick = parseInt(root.dataset.sorteadas || '7', 10) || 7;
    const pares = {};
    const repetidos = {};
    const sequencias = {};
    const finais = {};
    let baseRep = 0;

    lista.forEach((sorteio, index) => {
      const nums = sorteio.numeros.map(Number);
      const nPares = nums.filter((n) => n % 2 === 0).length;
      somarContagem(pares, nPares);
      somarContagem(sequencias, Object.keys(identificarSequencias(nums)).length);
      somarContagem(finais, qtdFinaisIguais(nums));
      const anterior = anteriorNaLista(lista, index, ordem);
      if (anterior) {
        const ant = new Set(anterior.numeros.map(Number));
        somarContagem(repetidos, nums.filter((n) => ant.has(n)).length);
        baseRep += 1;
      }
    });

    const linhas = [
      ['Pares e ímpares', textoPartes(repartirDez(pares, lista.length), (k) => {
        const imp = Math.max(0, pick - k);
        const txtP = k === 1 ? '1 par' : `${k} pares`;
        const txtI = imp === 1 ? '1 ímpar' : `${imp} ímpares`;
        return `com ${txtP} e ${txtI}`;
      })],
      ['Repetidos', baseRep
        ? textoPartes(repartirDez(repetidos, baseRep), (k) => (
          k === 0 ? 'sem repetir dezena do anterior' : `com ${k} repetida${k > 1 ? 's' : ''} do anterior`
        ))
        : 'ainda não há concurso anterior nesta janela'],
      ['Sequências', textoPartes(repartirDez(sequencias, lista.length), (k) => (
        k === 0 ? 'sem dezenas em sequência' : `com ${k} dezenas em sequência`
      ))],
      ['Finais iguais', textoPartes(repartirDez(finais, lista.length), (k) => (
        k === 0 ? 'sem finais iguais' : `com ${k} dezenas de final igual`
      ))],
    ];

    if (totalEl) totalEl.textContent = lista.length.toLocaleString('pt-BR');
    ul.innerHTML = linhas.map(([nome, texto]) => `<li><strong>${nome}.</strong> ${texto}.</li>`).join('');
    box.hidden = false;
  }

  function renderNumeros(sorteio, tipo, anterior, highlightInfo) {
    const nums = (ordemNumeros === 'crescente' && !POS)
      ? [...sorteio.numeros].map(Number).sort((a, b) => a - b)
      : sorteio.numeros.map(Number);
    const seqMap = tipo === 'sequencias' ? identificarSequencias(sorteio.numeros) : {};

    return nums.map((num, idx) => {
      let classes = 'numero-escolha';
      let destacar = false;

      if (tipo === 'pares' && num % 2 === 0) {
        classes += ' dest-pares'; destacar = true;
      } else if (tipo === 'impares' && num % 2 !== 0) {
        classes += ' dest-impares'; destacar = true;
      } else if (tipo === 'repetidos' && (POS
        ? repetidoNaColuna(nums, anterior, idx)
        : (anterior && anterior.numeros.map(Number).includes(num)))) {
        classes += ' dest-repetidos'; destacar = true;
      } else if (tipo === 'sequencias' && seqMap[POS ? idx : num]) {
        classes += ` dest-sequencia-${Math.min(3, seqMap[POS ? idx : num])}`; destacar = true;
      } else if (tipo === 'finais' && estaEmFinais(num, sorteio)) {
        classes += ' dest-finais'; destacar = true;
      }

      if (destacar && highlightInfo) highlightInfo.teveDestaque = true;
      return `<div class="${classes}"${destacar ? ' title="Destacado"' : ''}>${fmt(num)}</div>`;
    }).join('');
  }

  function renderizar() {
    const container = document.getElementById('evDisplay');
    if (!container) return;
    if (!sorteios.length) {
      container.innerHTML = '<div class="text-center text-muted py-4">Nenhum sorteio carregado.</div>';
      return;
    }

    const toggle = document.querySelector('#ev-root .toggle-escolha:checked');
    const tipo = toggle ? toggle.dataset.tipo : null;
    const ordem = document.getElementById('evSelectOrdem').value;
    let totalComDestaque = 0;

    atualizarResumo(sorteios);
    container.innerHTML = '';

    sorteios.forEach((sorteio, index) => {
      let anterior = null;
      if (ordem === 'desc') {
        if (index < sorteios.length - 1) anterior = sorteios[index + 1];
      } else if (index > 0) {
        anterior = sorteios[index - 1];
      }

      const info = { teveDestaque: false };
      const htmlNums = renderNumeros(sorteio, tipo, anterior, info);
      if (info.teveDestaque) totalComDestaque++;

      const div = document.createElement('div');
      div.className = 'sorteio-escolha';
      div.dataset.concurso = String(sorteio.concurso);
      if (!POS) div.title = 'Clique para abrir Estatísticas deste concurso';
      div.innerHTML = `
        <div class="mb-2"><small class="text-muted">Concurso ${sorteio.concurso} — ${sorteio.data || ''}</small></div>
        <div class="numeros-sorteio">${htmlNums}</div>`;
      div.addEventListener('click', () => {
        if (POS) return; // a aba Estatísticas não existe no Super Sete
        window.dispatchEvent(new CustomEvent('ev:abrir-estatisticas', {
          detail: { concurso: sorteio.concurso },
        }));
      });
      container.appendChild(div);
    });

    document.querySelectorAll('#ev-root .badge-contagem').forEach((el) => { el.style.display = 'none'; });
    if (tipo) {
      const countEl = document.getElementById(`ev-count-${tipo}`);
      if (countEl) {
        countEl.textContent = String(totalComDestaque);
        countEl.style.display = 'inline-block';
      }
    }
  }

  async function carregar() {
    const container = document.getElementById('evDisplay');
    const ordem = document.getElementById('evSelectOrdem').value;
    const limite = document.getElementById('evSelectLimite').value;
    container.innerHTML = `
      <div class="text-center text-muted py-4">
        <div class="spinner-border spinner-border-sm text-primary"></div>
        <p class="mt-2 small mb-0">Carregando sorteios…</p>
      </div>`;

    try {
      const qs = new URLSearchParams({ ordem, limite: limite || '0', base: 'geral' });
      const r = await fetch(`${API}/sorteios?${qs}`);
      const data = await r.json();
      if (!data.sucesso) throw new Error(data.erro || 'Falha ao carregar');
      sorteios = data.sorteios || [];
      document.getElementById('evBadgeTotal').textContent =
        `${sorteios.length} de ${data.total_disponivel || sorteios.length} concursos`;
      renderizar();
    } catch (err) {
      container.innerHTML = `<div class="alert alert-danger mb-0"><i class="fas fa-exclamation-triangle"></i> ${err.message}</div>`;
    }
  }

  function setOrdemNumeros(modo) {
    ordemNumeros = modo;
    document.getElementById('evBtnOrdemSorteio').classList.toggle('active', modo === 'sorteio');
    document.getElementById('evBtnOrdemCrescente').classList.toggle('active', modo === 'crescente');
    renderizar();
  }

  function init() {
    document.getElementById('evBtnCarregar').addEventListener('click', carregar);
    document.getElementById('evSelectOrdem').addEventListener('change', carregar);
    document.getElementById('evSelectLimite').addEventListener('change', carregar);
    document.getElementById('evBtnOrdemSorteio').addEventListener('click', () => setOrdemNumeros('sorteio'));
    document.getElementById('evBtnOrdemCrescente').addEventListener('click', () => setOrdemNumeros(POS ? 'sorteio' : 'crescente'));
    if (POS) {
      // Não existe ordem crescente no Super Sete: o resultado vale na ordem das colunas.
      document.getElementById('evBtnOrdemCrescente').hidden = true;
      document.getElementById('evBtnOrdemSorteio').textContent = ' Colunas 1 a 7';
    }

    document.querySelectorAll('#ev-root .toggle-escolha').forEach((toggle) => {
      toggle.addEventListener('change', function () {
        if (this.checked) {
          document.querySelectorAll('#ev-root .toggle-escolha').forEach((other) => {
            if (other !== this) other.checked = false;
          });
        }
        renderizar();
      });
    });

    setOrdemNumeros(POS ? 'sorteio' : 'crescente');
    carregar();
  }

  // Expõe controles para a aba Estatísticas / Visualização reutilizarem a mesma janela
  window.EvEscolha = {
    getFiltros() {
      return {
        ordem: document.getElementById('evSelectOrdem').value,
        limite: document.getElementById('evSelectLimite').value || '0',
      };
    },
    getSorteios() {
      return sorteios.slice();
    },
    getMeta() {
      return {
        pad: PAD,
        dezenaMin: Number.isNaN(parseInt(root.dataset.dezenaMin, 10)) ? 1 : parseInt(root.dataset.dezenaMin, 10),
        dezenaMax: parseInt(root.dataset.dezenaMax || '31', 10) || 31,
        extraMes: String(root.dataset.extraMes || '') === '1',
      };
    },
    onCarregado(cb) {
      window.addEventListener('ev:sorteios-carregados', cb);
    },
  };

  const _carregarOrig = carregar;
  carregar = async function () {
    await _carregarOrig();
    window.dispatchEvent(new CustomEvent('ev:sorteios-carregados', {
      detail: { total: sorteios.length },
    }));
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
