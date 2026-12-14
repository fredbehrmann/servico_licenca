const el = id => document.getElementById(id);
const listas = {
  lic: {rota: "licencas", colunas: 6, vazio: "Nenhuma licença corresponde à busca."},
  inst: {rota: "instalacoes", colunas: 6, vazio: "Nenhuma instalação encontrada."},
  rel: {rota: "vinculos", colunas: 7, vazio: "Nenhum vínculo corresponde aos filtros."},
  trial: {rota: "trial", colunas: 7, vazio: "Nenhum município configurado para avaliação."},
  munic: {rota: "revogados", colunas: 2, vazio: "Nenhum município revogado."},
  tent: {rota: "consultas", colunas: 5, vazio: "Nenhuma consulta registrada."},
  hist: {rota: "historico", colunas: 3, vazio: "Nenhum evento registrado."},
  destinos: {rota: "destinos", colunas: 3, vazio: "Nenhuma licença encontrada."},
  rec: {colunas: 6, vazio: "Nenhuma recuperação registrada."},
};
for (const lista of Object.values(listas)) {
  Object.assign(lista, {pagina: 1, tamanho: 10, chave: "", itens: [], versao: 0});
}
const vistas = {
  licencas: ["lic"], instalacoes: ["inst", "rel"], municipios: ["trial", "munic"],
  consultas: ["tent"], recuperacao: [],
};
let areaAtual = "recuperacao";
let vistaAtual = {instalacoes: "inst", municipios: "trial"};
let abaRec = "atendimento";
let consultaInfo = null;
let consultaResumo = null;
let destinoSeletor = "";
let filtroMunicipio = "";
let licencaHistorico = "";
let sugestoesFiltro = [];
let sessaoPainel = 0;

function marcarAtual(botao, ativo) {
  if (ativo) botao.setAttribute("aria-current", "page");
  else botao.removeAttribute("aria-current");
}

async function abrirArea(area) {
  if (area !== "recuperacao" && !podeLicencas()) return;
  areaAtual = area;
  for (const nome of Object.keys(vistas)) {
    const ativa = nome === area;
    el("area-" + nome).hidden = !ativa;
    const botao = el("aba-" + nome);
    marcarAtual(botao, ativa);
    botao.classList.toggle("ativa", ativa);
  }
  if (area === "recuperacao") {
    atualizarDisponibilidadeRecuperacao();
    return abrirRecuperacao(abaRec);
  }
  if (!consultaInfo) {
    const sessao = sessaoPainel;
    consultaInfo = chamar("GET", "/admin/contexto", null, false).then(info => {
      if (sessao === sessaoPainel) {
        el("amb").textContent = info.ambiente + " · Trial " + (info.trial_ativo ? "habilitado" : "desabilitado");
      }
      return info;
    }).catch(() => { if (sessao === sessaoPainel) consultaInfo = null; });
  }
  if (area === "instalacoes") carregarIndicadores();
  return abrirSub(area, vistaAtual[area] || vistas[area][0]);
}

function abrirSub(area, id) {
  vistaAtual[area] = id;
  for (const nome of vistas[area]) {
    el("lista-" + nome).hidden = nome !== id;
    if (el("sub-" + nome)) marcarAtual(el("sub-" + nome), nome === id);
  }
  if (id === "inst" && !listas.inst.consultaLegado) {
    const sessao = sessaoPainel;
    listas.inst.consultaLegado = chamar("GET", "/admin/migracao-legado/status", null, false)
      .then(dados => {
        if (sessao === sessaoPainel) el("autorizar-legado").hidden = dados.concluida;
      }).catch(() => {
        if (sessao === sessaoPainel) {
          listas.inst.consultaLegado = null;
          aviso("Não foi possível verificar a disponibilidade das autorizações legadas.", false);
        }
      });
  }
  return carregarLista(id);
}

function parametrosLista(id) {
  const q = new URLSearchParams({pagina: listas[id].pagina, por_pagina: listas[id].tamanho});
  if (id === "lic" || id === "inst" || id === "destinos") {
    q.set("termo", el(id === "inst" ? "busca" : "busca-" + id).value.trim());
  }
  if (id === "rel") {
    q.set("ibge", filtroMunicipio);
    q.set("licenca", el("f_licenca").value);
    q.set("estado_instalacao", el("f_estado").value);
  }
  if (id === "hist") q.set("licenca", licencaHistorico);
  return q;
}

function linhaEstado(lista, texto, acao = "") {
  return '<tr><td colspan="' + lista.colunas + '" class="vazio">' + esc(texto) + " " + acao + "</td></tr>";
}

function mostrarPaginacao(id, dados) {
  const alvo = document.querySelector('[data-paginacao="' + id + '"]');
  if (!dados) {
    alvo.innerHTML = "";
    return;
  }
  const {total, pagina, por_pagina: tamanho} = dados;
  const inicio = total ? (pagina - 1) * tamanho + 1 : 0;
  const fim = Math.min(pagina * tamanho, total);
  const texto = total ? inicio + "–" + fim + " de " + total : "0 registros";
  alvo.innerHTML = '<div class="paginacao"><output aria-live="polite">' + texto + '</output>' +
    '<label>Por página <select aria-label="Registros por página" onchange="mudarTamanho(this,\'' + id + '\')">' +
    [10, 25, 50].map(n => '<option' + (tamanho === n ? ' selected' : '') + '>' + n + '</option>').join("") +
    '</select></label><button class="sec peq" onclick="mudarPagina(this,\'' + id + '\',-1)"' +
    (pagina === 1 ? " disabled" : "") + '>Anterior</button>' +
    '<button class="sec peq" onclick="mudarPagina(this,\'' + id + '\',1)"' +
    (fim >= total ? " disabled" : "") + '>Próxima</button></div>';
}

async function carregarLista(id, forcar = false, pagina = listas[id].pagina) {
  const lista = listas[id];
  const corpo = el("tab-" + id);
  if (id === "rec" && !recuperacaoDisponivel()) {
    corpo.innerHTML = linhaEstado(lista, "Histórico indisponível para a credencial ou ambiente atual.");
    return;
  }
  lista.pagina = pagina;
  const q = parametrosLista(id);
  const chave = q.toString() + (id === "destinos" ? destinoSeletor : "");
  if (!forcar && (chave === lista.chave || chave === lista.carregando)) return;
  const versao = ++lista.versao;
  lista.carregando = chave;
  corpo.setAttribute("aria-busy", "true");
  corpo.innerHTML = linhaEstado(lista, "Carregando registros…");
  mostrarPaginacao(id, null);
  const rota = id === "rec" ? "/admin/painel/recuperacoes" : "/admin/painel/listas/" +
    (id === "destinos" && destinoSeletor === "filtro" ? "licencas" : lista.rota);
  try {
    const dados = await chamar("GET", rota + "?" + q, null, false);
    if (lista.versao !== versao) return;
    lista.pagina = dados.pagina;
    q.set("pagina", dados.pagina);
    lista.chave = q.toString() + (id === "destinos" ? destinoSeletor : "");
    lista.itens = dados.itens;
    corpo.innerHTML = dados.itens.length
      ? dados.itens.map((item, pos) => "<tr>" + celulas(id, item, pos) + "</tr>").join("")
      : linhaEstado(lista, lista.vazio);
    mostrarPaginacao(id, dados);
  } catch (erro) {
    if (lista.versao !== versao) return;
    lista.chave = "";
    lista.itens = [];
    if (erro.status === 401) el("box-acesso").open = true;
    corpo.innerHTML = linhaEstado(lista, "Não foi possível carregar. " + erro.message,
      '<button class="sec peq" onclick="carregarLista(\'' + id + '\',true)">Tentar novamente</button>');
  } finally {
    if (lista.versao === versao) {
      lista.carregando = "";
      corpo.removeAttribute("aria-busy");
    }
  }
}

async function mudarPagina(botao, id, delta) {
  await carregarLista(id, true, listas[id].pagina + delta);
  const botoes = document.querySelectorAll('[data-paginacao="' + id + '"] button');
  const novo = botoes[delta > 0 ? 1 : 0];
  if (novo) (novo.disabled ? botoes[delta > 0 ? 0 : 1] : novo).focus();
}
async function mudarTamanho(campo, id) {
  listas[id].tamanho = Number(campo.value);
  await carregarLista(id, true, 1);
  document.querySelector('[data-paginacao="' + id + '"] select')?.focus();
}
function buscarLista(id) {
  const lista = listas[id];
  clearTimeout(lista.espera);
  lista.versao++;
  lista.carregando = "";
  lista.espera = setTimeout(() => carregarLista(id, true, 1), 250);
}

function celula(valor, classe = "") {
  return '<td class="' + classe + '">' + esc(valor ?? "—") + "</td>";
}
function municipioCelula(item) {
  return "<td><strong>" + esc(nomeMunicipio(item)) +
    '</strong><br><span class="cod auxiliar">' + esc(item.codigo_ibge) + "</span></td>";
}
function estadoCelula(estado) { return "<td>" + tagStatus(estado) + "</td>"; }
function botao(texto, acao, tipo = "sec") {
  return '<button class="' + tipo + ' peq" onclick="' + acao + '">' + texto + "</button>";
}
function acoesCelula(acoes) { return '<td class="numero">' + acoes + "</td>"; }
function vigencia(item) {
  return dataBrasileira(item.inicio_em) + " a " + dataBrasileira(item.expira_em);
}
function estadoDaInstalacao(item) {
  return item.status_instalacao || (item.revogada ? "revogada" : "ativa");
}
function celulas(id, item, pos) {
  const detalhes = acoesCelula(botao("Detalhes", "verDetalhe('" + id + "'," + pos + ")"));
  if (id === "lic") {
    return municipioCelula(item) + celula(item.plano || "contratado") + estadoCelula(item.status) +
      celula(vigencia(item)) + celula(item.instalacoes_ativas + " / " + item.max_instalacoes_ativas, "numero") + detalhes;
  }
  if (id === "inst" || id === "rel") {
    const plano = item.plano || (item.licenca_id ? "contratado" : "legado");
    if (id === "inst") {
      return municipioCelula(item) + celula(item.instalacao_id, "cod") + celula(plano) +
        estadoCelula(estadoDaInstalacao(item)) + celula(quando(item.ultima_consulta_em)) + detalhes;
    }
    return municipioCelula(item) + celula(item.licenca_id, "cod") + celula(item.instalacao_id, "cod") +
      celula(item.ultima_versao_app) + estadoCelula(estadoDaInstalacao(item)) +
      "<td>" + esc(quando(item.associada_em || item.criada_em)) +
      '<br><span class="auxiliar">' + esc(quando(item.ultima_consulta_em)) + "</span></td>" + detalhes;
  }
  if (id === "trial") {
    const codigo = arg(item.codigo_ibge);
    return celula(item.nome_municipio) + celula(item.uf) + celula(item.codigo_ibge, "cod") +
      estadoCelula(item.ativo ? "habilitado" : "desabilitado") + celula(item.max_instalacoes_trial, "numero") +
      celula(item.instalacoes, "numero") +
      acoesCelula(botao("Ver instalações", "verInstalacoesMunicipio('" + codigo + "'," + pos + ")") + " " +
        botao(item.ativo ? "Desabilitar" : "Habilitar",
          "alterarMunicipioTrial('" + codigo + "'," + !item.ativo + "," + item.max_instalacoes_trial + ")"));
  }
  if (id === "munic") {
    return celula(item.codigo_ibge, "cod") +
      acoesCelula(botao("Reativar", "reativarMunicipio('" + arg(item.codigo_ibge) + "')"));
  }
  if (id === "tent") {
    return celula(quando(item.quando)) + celula(item.instalacao_id, "cod") +
      celula(item.codigo_ibge, "cod") + celula(item.versao_app) + estadoCelula(item.status);
  }
  if (id === "hist") {
    return celula(quando(item.quando)) + celulasHistorico(item);
  }
  if (id === "destinos") {
    const status = item.status ? " · " + item.status : " (criar ao associar)";
    return municipioCelula(item) + celula((item.plano || "contratado") + status) +
      acoesCelula(botao("Selecionar", "selecionarLicenca(" + pos + ")"));
  }
  return celula(dataEpoch(item.atualizado_em)) + celula(item.protocolo) + celula(item.installation_id, "cod") +
    estadoCelula(item.estado) + "<td>Preparou " + esc(item.operador_preparou || "—") +
    "<br>Aprovou " + esc(item.aprovador || "—") + "</td>" +
    acoesCelula(botao("Selecionar", "selecionarRecuperacao(" + pos + ")"));
}

function celulasHistorico(item) {
  if (item.acao === "trial_prorrogado") {
    try {
      const dados = JSON.parse(item.detalhes);
      const linhas = [
        "Vencimento anterior: " + dataBrasileira(dados.expira_em_anterior),
        "Novo vencimento: " + dataBrasileira(dados.expira_em),
        "Operador: " + dados.operador,
      ];
      if (dados.status_anterior !== dados.status_atual) {
        linhas.push("Estado: " + dados.status_anterior + " → " + dados.status_atual);
      }
      return celula("Trial prorrogado") + celula(linhas.join("\n"), "historico-detalhes");
    } catch {
      return celula(item.acao) + celula(item.detalhes, "historico-detalhes cod");
    }
  }
  if (item.acao === "plano_retificado") {
    try {
      const {antes, depois, motivo, operador} = JSON.parse(item.detalhes);
      const resumo = [
        "Plano: " + antes.plano + " → " + depois.plano,
        "Vigência anterior: " + vigencia(antes),
        "Vigência de avaliação: " + vigencia(depois),
        "Limite de instalações: " + antes.max_instalacoes_ativas + " → " + depois.max_instalacoes_ativas,
        "Operador: " + operador,
        "Motivo: " + motivo,
      ].join("\n");
      return celula("Plano retificado") + celula(resumo, "historico-detalhes");
    } catch (erro) {
      // O histórico original ainda pode ser lido se o conteúdo não seguir este formato.
    }
  }
  return celula(item.acao) + celula(item.detalhes, "historico-detalhes cod");
}

function ficha(campos) {
  return '<dl class="ficha">' + campos.map(([rotulo, valor]) =>
    "<div><dt>" + esc(rotulo) + "</dt><dd>" + esc(valor ?? "—") + "</dd></div>").join("") + "</dl>";
}
async function carregarIndicadores() {
  if (!el("indicadores").open || consultaResumo) return;
  const sessao = sessaoPainel;
  const alvo = el("dados-indicadores");
  alvo.innerHTML = "<div>Carregando totais…</div>";
  consultaResumo = chamar("GET", "/admin/painel/resumo", null, false);
  try {
    const dados = await consultaResumo;
    if (sessao !== sessaoPainel) return;
    alvo.innerHTML = [
      ["Instalações", dados.instalacoes], ["Ativas", dados.ativas],
      ["Revogadas", dados.instalacoes - dados.ativas], ["Municípios revogados", dados.municipios_revogados],
    ].map(([rotulo, valor]) => "<div><dt>" + rotulo + "</dt><dd>" + valor + "</dd></div>").join("");
  } catch (erro) {
    if (sessao !== sessaoPainel) return;
    consultaResumo = null;
    alvo.innerHTML = "<div>Não foi possível carregar. Reabra o resumo para tentar novamente.</div>";
  }
}

function abrirDialogo(id) {
  const dialogo = el(id);
  dialogo.querySelector(".erro-formulario").textContent = "";
  if (!dialogo.open) dialogo.showModal();
  const campo = dialogo.querySelector('input:not([readonly]):not([type="hidden"]),textarea');
  if (campo) campo.focus();
}
function fecharDialogo(botao) { botao.closest("dialog").close(); }

function verDetalhe(id, pos) {
  const item = listas[id].itens[pos];
  if (!item) return;
  if (id === "lic") mostrarLicenca(item);
  else mostrarInstalacao(item);
}
function mostrarLicenca(item) {
  const id = arg(item.licenca_id);
  const nome = nomeMunicipio(item);
  const campos = [
    ["Município", nome], ["Código IBGE", item.codigo_ibge], ["Licença", item.licenca_id],
    ["Plano", item.plano || "contratado"], ["Estado", item.status], ["Vigência", vigencia(item)],
    ["Limite de auditores", item.max_auditores ?? "Sem limite"],
    ["Instalações ativas / limite", item.instalacoes_ativas + " / " + item.max_instalacoes_ativas],
    ["Dias sem internet", item.dias_offline], ["Versão mínima", item.versao_minima],
  ];
  el("detalhe-titulo").textContent = "Licença · " + nome;
  el("ficha-detalhe").innerHTML = ficha(campos) +
    '<div class="acoes">' + botao("Ver instalações", "verVinculosDaLicenca()") +
    botao("Histórico", "verHistorico('" + id + "')") + '</div><div class="acoes">' +
    botao("Editar nome", "editarLicenca('nome')") +
    (item.plano === "trial"
      ? (item.status === "revogada" ? "" : botao("Prorrogar trial", "editarLicenca('prorrogar')"))
      : botao("Renovar", "editarLicenca('renovar')")) +
    (item.plano === "trial" ? botao("Converter em contrato", "editarLicenca('converter')") :
      botao("Retificar para trial", "abrirRetificacaoTrial()")) +
    botao("Ativar", "alterarStatusLicenca('" + id + "','ativa')") +
    botao("Suspender", "alterarStatusLicenca('" + id + "','suspensa')") +
    botao("Revogar", "alterarStatusLicenca('" + id + "','revogada')", "perigo") + "</div>";
  el("ficha-detalhe").licenca = item;
  abrirDialogo("detalhe");
}
function mostrarInstalacao(item) {
  const id = arg(item.instalacao_id);
  const lic = arg(item.licenca_id);
  const campos = [
    ["Instalação", item.instalacao_id], ["Município", nomeMunicipio(item)], ["Código IBGE", item.codigo_ibge],
    ["Licença", item.licenca_id || "Legado"], ["Plano", item.plano || (lic ? "contratado" : "legado")],
    ["Estado", estadoDaInstalacao(item)], ["Versão", item.ultima_versao_app],
    ["Cadastrada em", quando(item.criada_em)], ["Associada em", quando(item.associada_em)],
    ["Última consulta", quando(item.ultima_consulta_em)],
  ];
  const vinculo = () => botao("Ver licença", "verLicencaVinculada('" + lic + "')") +
    botao("Ativar", "mudarStatusInstalacao('" + lic + "','" + id + "','ativa')") +
    botao("Contingência", "mudarStatusInstalacao('" + lic + "','" + id + "','contingencia')") +
    botao("Revogar", "mudarStatusInstalacao('" + lic + "','" + id + "','revogada')", "perigo");
  const legado = () => item.revogada
    ? botao("Reativar", "reativar('" + id + "','" + arg(item.codigo_ibge) + "'," +
        (item.max_usuarios == null ? "null" : Number(item.max_usuarios)) + ")")
    : botao("Revogar", "revogar('" + id + "')", "perigo");
  el("detalhe-titulo").textContent = "Instalação";
  el("ficha-detalhe").innerHTML = ficha(campos) + '<div class="acoes">' +
    botao("Associar a uma licença", "abrirAssociacao('" + id + "')") + (lic ? vinculo() : legado()) + "</div>";
  abrirDialogo("detalhe");
}
async function verLicencaVinculada(id) {
  try {
    const dados = await chamar("GET", "/admin/painel/listas/licencas?licenca=" + id);
    if (dados.itens.length) mostrarLicenca(dados.itens[0]);
  } catch (erro) { aviso(erro.message, false); }
}
function verHistorico(id) {
  licencaHistorico = decodeURIComponent(id);
  abrirDialogo("historico");
  return carregarLista("hist", true, 1);
}

function aplicarFiltroLicenca(item) {
  el("f_licenca").value = item ? item.licenca_id : "";
  const resumo = el("filtros-rel");
  resumo.hidden = !item;
  resumo.innerHTML = item ? "Licença selecionada " + esc(rotuloLicenca(item)) +
    " " + botao("Ver licença", "verLicencaVinculada('" + arg(item.licenca_id) + "')") +
    " " + botao("Remover", "aplicarFiltroLicenca(null);carregarLista('rel',true,1)") : "";
}
function verVinculosDaLicenca() {
  aplicarFiltroLicenca(el("ficha-detalhe").licenca);
  el("f_municipio").value = filtroMunicipio = "";
  el("f_estado").value = "";
  el("detalhe").close();
  listas.rel.pagina = 1;
  vistaAtual.instalacoes = "rel";
  return abrirArea("instalacoes");
}
function verInstalacoesMunicipio(codigo, pos) {
  const item = listas.trial.itens[pos];
  aplicarFiltroLicenca(null);
  filtroMunicipio = decodeURIComponent(codigo);
  el("f_municipio").value = item ? item.nome_municipio + "/" + item.uf + " — " + filtroMunicipio : filtroMunicipio;
  el("f_estado").value = "";
  listas.rel.pagina = 1;
  vistaAtual.instalacoes = "rel";
  return abrirArea("instalacoes");
}
async function buscarMunicipioFiltro() {
  const resultado = await buscarMunicipios("f_municipio", "f_municipios_opcoes");
  if (resultado !== null) sugestoesFiltro = resultado;
}
function filtrarMunicipio() {
  const valor = el("f_municipio").value.trim();
  const selecionado = sugestoesFiltro.find(m => m.rotulo === valor);
  if (!valor || selecionado || /^\d{7}$/.test(valor)) {
    filtroMunicipio = selecionado ? selecionado.codigo_ibge : valor;
    return carregarLista("rel", true, 1);
  }
  el("f_municipio").value = filtroMunicipio;
  aviso("Selecione um município da lista ou informe os sete dígitos do IBGE.", false);
}
function limparFiltrosRelacionamentos() {
  aplicarFiltroLicenca(null);
  el("f_municipio").value = filtroMunicipio = "";
  el("f_estado").value = "";
  return carregarLista("rel", true, 1);
}
function abrirSeletor(destino) {
  destinoSeletor = destino;
  el("busca-destinos").value = "";
  abrirDialogo("seletor-licenca");
  return carregarLista("destinos", true, 1);
}
function selecionarLicenca(pos) {
  const item = listas.destinos.itens[pos];
  if (!item) return;
  el("seletor-licenca").close();
  if (destinoSeletor === "associacao") {
    el("v_lic").value = item.licenca_id;
    el("v_rotulo").textContent = rotuloLicenca(item);
  } else {
    aplicarFiltroLicenca(item);
    carregarLista("rel", true, 1);
  }
}

function abrirAssociacao(instalacao) {
  if (instalacao) el("v_inst").value = decodeURIComponent(instalacao);
  abrirDialogo("associacao");
}
async function associarInstalacao() {
  const lid = el("v_lic").value;
  const iid = el("v_inst").value.trim();
  const status = el("v_status").value;
  if (!lid || !iid) {
    aviso("Selecione a licença e informe o identificador da instalação.", false);
    return;
  }
  const trialVirtual = lid.startsWith("trial:");
  if (trialVirtual && status !== "ativa") {
    aviso("A associação inicial de um trial deve usar o estado ativa.", false);
    return;
  }
  const botaoAssociar = el("associacao").querySelector("button[onclick='associarInstalacao()']");
  botaoAssociar.disabled = true;
  try {
    const contexto = await chamar("GET", "/admin/painel/instalacao/" + encodeURIComponent(iid));
    const anterior = contexto.licenca;
    const existente = contexto.instalacao;
    const transferencia = existente && (trialVirtual || (existente.licenca_id && existente.licenca_id !== lid));
    const corpo = {instalacao_id: iid, status};
    if (transferencia) {
      const mensagem = anterior
        ? "Esta instalação está vinculada à licença de " + nomeMunicipio(anterior) + " (" + anterior.codigo_ibge + ").\n\n" +
          "A licença anterior continua válida até " + dataBrasileira(anterior.expira_em) +
          ".\n\nConfirma a alteração da instalação para a licença selecionada?"
        : "Esta instalação já possui uma autorização legada. Confirma a associação à licença selecionada?";
      if (!confirm(mensagem)) return;
      corpo.confirmar_transferencia = true;
    } else if (!confirm("Associar a instalação como " + status + "?")) {
      return;
    }
    const rota = trialVirtual ? "/admin/municipios-trial/" + encodeURIComponent(lid.slice(6)) :
      "/admin/licencas/" + encodeURIComponent(lid);
    await chamar("POST", rota + "/instalacoes", corpo);
    aviso(transferencia ? "Vínculo da instalação atualizado." : "Instalação associada.", true);
    atualizarAposAcao();
  } catch (erro) {
    aviso(erro.message, false);
  } finally {
    botaoAssociar.disabled = false;
  }
}

async function abrirRetificacaoTrial() {
  const licenca = el("ficha-detalhe").licenca;
  const sessao = sessaoPainel;
  let contexto;
  try {
    contexto = await consultaInfo || await chamar("GET", "/admin/contexto");
  } catch (erro) { return; }
  if (sessao !== sessaoPainel || !el("detalhe").open || el("ficha-detalhe").licenca !== licenca) return;
  if (!contexto.trial_ativo) {
    aviso("A avaliação está desabilitada neste ambiente.", false);
    return;
  }
  el("editar-titulo").textContent = "Retificar licença para trial";
  const salvar = el("editar-confirmar");
  salvar.textContent = "Confirmar retificação";
  el("editar-campos").innerHTML =
    '<p><strong>' + esc(nomeMunicipio(licenca)) + '</strong> · ' + esc(licenca.codigo_ibge) +
    ' · contratado → trial</p><p class="auxiliar">O estado e os vínculos serão preservados. ' +
    'O município deve estar habilitado para avaliação e a versão mínima do SICOF passará a ser ' +
    esc(contexto.versao_trial_minima) + '.</p>' +
    '<label>Início da avaliação (UTC)<input name="inicio_em" type="date" required></label>' +
    '<p id="retificacao-vigencia" class="auxiliar" aria-live="polite"></p>' +
    '<label>Motivo da retificação<textarea name="motivo" maxlength="500" required></textarea></label>' +
    '<p class="auxiliar">O motivo ficará no histórico da licença. Evite incluir dados pessoais ou credenciais.</p>';
  const formulario = el("editar-form");
  const campoInicio = formulario.elements.inicio_em;
  campoInicio.value = dataCurta(licenca.inicio_em || licenca.criada_em);
  function mostrarVigencia() {
    const inicio = new Date(campoInicio.value + "T00:00:00Z");
    if (Number.isNaN(inicio.getTime())) {
      el("retificacao-vigencia").textContent = "Informe a data de início da avaliação.";
      return "";
    }
    const fim = new Date(inicio);
    fim.setUTCDate(fim.getUTCDate() + contexto.trial_dias);
    const termino = dataBrasileira(fim.toISOString());
    el("retificacao-vigencia").textContent = "A avaliação dura " + contexto.trial_dias +
      " dias e expira em " + termino + " às 00:00 UTC.";
    return termino;
  }
  campoInicio.addEventListener("input", mostrarVigencia);
  mostrarVigencia();
  formulario.onsubmit = async evento => {
    evento.preventDefault();
    const motivo = formulario.elements.motivo.value.trim();
    const termino = mostrarVigencia();
    if (!motivo || !termino) {
      aviso("Informe a data de início e o motivo da retificação.", false);
      return;
    }
    if (!confirm("Retificar o plano de " + nomeMunicipio(licenca) +
      " de contratado para trial? A avaliação expira em " + termino + " às 00:00 UTC.")) return;
    salvar.disabled = true;
    try {
      const id = arg(licenca.licenca_id);
      await chamar("POST", "/admin/licencas/" + id + "/retificar-trial", {
        inicio_em: campoInicio.value + "T00:00:00Z", motivo, confirmar: true,
      });
      aviso("Plano retificado para trial. A alteração foi registrada no histórico.", true);
      atualizarAposAcao();
      verHistorico(id);
    } catch (erro) {
      aviso(erro.message, false);
    } finally {
      salvar.disabled = false;
    }
  };
  abrirDialogo("editar");
}

function editarLicenca(acao) {
  const licenca = el("ficha-detalhe").licenca;
  const converter = acao === "converter";
  const nome = acao === "nome";
  const prorrogar = acao === "prorrogar";
  const titulos = {
    nome: ["Editar nome do município", "Salvar nome"],
    converter: ["Converter em contrato", "Converter"],
    renovar: ["Renovar licença", "Renovar"],
    prorrogar: ["Prorrogar trial", "Prorrogar"],
  };
  const [titulo, textoBotao] = titulos[acao];
  el("editar-titulo").textContent = titulo;
  el("editar-confirmar").textContent = textoBotao;
  el("editar-campos").innerHTML = nome
    ? '<label>Nome do município<input name="nome" value="' + esc(licenca.nome_municipio || "") + '"></label>'
    : (prorrogar ? '<p class="auxiliar">Vencimento atual: ' + esc(dataBrasileira(licenca.expira_em)) +
      '. O plano trial e os vínculos serão preservados.' +
      (licenca.status === "expirada" ? " A prorrogação reativa a licença." : "") + '</p>' : "") +
      '<label>Nova data final da vigência<input name="fim" type="date" required></label>' +
      (converter ? '<div class="linha"><div><label>Máximo de auditores<input name="aud" type="number" value="5"></label></div>' +
        '<div><label>Máximo de instalações ativas<input name="inst" type="number" value="1"></label></div></div>' : "");
  el("editar-form").onsubmit = async evento => {
    evento.preventDefault();
    const dados = new FormData(evento.currentTarget);
    const rota = "/admin/licencas/" + encodeURIComponent(licenca.licenca_id);
    const fim = dados.get("fim");
    const nomeMunicipio = String(dados.get("nome") || "").trim();
    const aud = parseInt(dados.get("aud"), 10);
    const inst = parseInt(dados.get("inst"), 10);
    if (nome ? !nomeMunicipio : (!fim || (converter && (!aud || !inst)))) {
      aviso("Preencha os campos da operação.", false);
      return;
    }
    const confirmacoes = {
      converter: "Converter o trial no contrato até " + fim + "? O mesmo vínculo será preservado.",
      renovar: "Renovar esta licença até " + fim + "?",
      prorrogar: "Prorrogar o trial até " + dataBrasileira(fim) + "?",
    };
    if (!nome && !confirm(confirmacoes[acao])) return;
    const expira_em = fim + "T23:59:59+00:00";
    const corpo = nome ? {nome_municipio: nomeMunicipio} :
      (prorrogar ? {expira_em} : {status: "ativa", expira_em});
    if (converter) Object.assign(corpo, {
      inicio_em: new Date().toISOString().slice(0, 10) + "T00:00:00+00:00",
      max_auditores: aud, max_instalacoes_ativas: inst, dias_offline: 7, versao_minima: "1.0.0",
    });
    const salvar = el("editar-confirmar");
    salvar.disabled = true;
    try {
      const caminho = converter ? "/converter-contrato" : (prorrogar ? "/prorrogar-trial" : "");
      await chamar(caminho ? "POST" : "PATCH", rota + caminho, corpo);
      const mensagens = {
        nome: "Nome do município atualizado.", converter: "Trial convertido em contrato.",
        renovar: "Licença renovada.", prorrogar: "Trial prorrogado até " + dataBrasileira(fim) + ".",
      };
      aviso(mensagens[acao], true);
      atualizarAposAcao();
    } catch (erro) {
      el("editar").querySelector(".erro-formulario").textContent = erro.message;
      aviso(erro.message, false);
    } finally {
      salvar.disabled = false;
    }
  };
  abrirDialogo("editar");
}
async function alterarStatusLicenca(id, status) {
  if (!confirm("Alterar esta licença para " + status + "?")) return;
  try {
    await chamar("PATCH", "/admin/licencas/" + id, {status});
    aviso("Estado da licença atualizado.", true);
    atualizarAposAcao();
  } catch (erro) { aviso(erro.message, false); }
}

function abrirRecuperacao(aba) {
  abaRec = aba;
  const historico = aba === "historico";
  el("rec-historico").hidden = !historico;
  el("rec-atendimento").hidden = historico;
  marcarAtual(el("rec-aba-atendimento"), !historico);
  marcarAtual(el("rec-aba-historico"), historico);
  if (historico) {
    el("rec-historico-info").textContent = "Até 100 atendimentos, a partir da atualização mais recente.";
    return carregarLista("rec");
  }
}
function carregarRecuperacoes() {
  listas.rec.chave = "";
  if (areaAtual === "recuperacao" && abaRec === "historico") return carregarLista("rec", true);
}
function selecionarRecuperacao(pos) {
  const linha = listas.rec.itens[pos];
  if (!linha) return;
  _recuperacaoAtual = linha;
  el("rec-etapa-preparo").hidden = true;
  el("rec_resumo").innerHTML = "";
  atualizarSelecionada();
  limparTokenRecuperacao();
  abrirRecuperacao("atendimento");
  el("rec_selecionada").scrollIntoView({block: "center"});
}

function invalidarListas() {
  for (const lista of Object.values(listas)) {
    clearTimeout(lista.espera);
    lista.versao++;
    lista.carregando = lista.chave = "";
  }
  consultaResumo = null;
}
function fecharDialogos() {
  [...document.querySelectorAll("dialog[open]")].reverse().forEach(dialogo => dialogo.close());
}
function atualizarAposAcao() {
  fecharDialogos();
  invalidarListas();
  const vista = vistaAtual[areaAtual];
  if (vista) carregarLista(vista, true);
  if (areaAtual === "instalacoes") carregarIndicadores();
}
function reiniciarPainel() {
  sessaoPainel++;
  invalidarListas();
  fecharDialogos();
  for (const [id, lista] of Object.entries(listas)) {
    lista.itens = [];
    lista.pagina = 1;
    el("tab-" + id).innerHTML = "";
    el("tab-" + id).removeAttribute("aria-busy");
    mostrarPaginacao(id, null);
  }
  consultaInfo = null;
  listas.inst.consultaLegado = null;
  _recuperacaoAtual = null;
  abaRec = "atendimento";
  filtroMunicipio = "";
  aplicarFiltroLicenca(null);
  el("amb").textContent = "";
  el("dados-indicadores").innerHTML = "";
  el("indicadores").open = false;
  el("autorizar-legado").hidden = true;
  for (const id of ["rec_resumo", "rec_mensagem", "ficha-detalhe"]) el(id).textContent = "";
  for (const id of ["rec_solicitacao", "rec_confirmacao", "rec_protocolo", "rec_justificativa",
                    "rec_metodo", "busca", "busca-lic", "f_municipio", "f_estado", "v_inst", "v_lic"]) el(id).value = "";
  for (const id of ["rec_canal", "rec_escalonamento", "rec_confirmar_aprovacao"]) el(id).checked = false;
  el("v_rotulo").textContent = "Nenhuma licença selecionada";
  el("rec-etapa-preparo").hidden = true;
  limparTokenRecuperacao();
  atualizarSelecionada();
}
