# -*- coding: utf-8 -*-
"""Prévia do painel de licenças e recuperação de senha (GET /admin_v2).

O HTML, os estilos e o JavaScript são entregues juntos. O shell é público,
e cada consulta administrativa continua protegida pelas credenciais do serviço.
"""

from __future__ import annotations

from pathlib import Path

from app.painel import _LOGO

_MARCA = (
    f'<img src="{_LOGO}" alt="TechFisco" style="height:30px;display:block">'
    if _LOGO else '<span style="font-size:19px;font-weight:600;letter-spacing:.2px">TechFisco</span>'
)


_TEMPLATE = """<!doctype html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TechFisco — Licenças | Prévia</title>
<style>__ESTILOS__</style>
</head>
<body>
<header><span class="marca">__MARCA__</span>
  <span class="titulo">Administração de licenças <span class="rotulo-previa">Prévia</span></span>
  <span class="amb" id="amb"></span>
  <a class="voltar-admin" href="/admin">Voltar ao painel atual</a>
</header>
<main>
  <div id="aviso" role="status" aria-live="polite"></div>
  <details class="cartao acesso" id="box-acesso" open>
    <summary id="acesso-titulo">Acesso administrativo</summary>
    <div id="sessao-info" class="identidade">Informe o operador responsável e o ADMIN_TOKEN. A credencial fica somente nesta aba do navegador.</div>
    <div class="vazio">Modo temporário: a mesma credencial administrativa autoriza licenças e recuperação de senha.</div>
    <label for="operador">Operador responsável</label>
    <input id="operador" placeholder="seu nome ou identificador corporativo" autocomplete="username">
    <label for="token">Token de administração</label>
    <input id="token" type="password" placeholder="cole aqui o ADMIN_TOKEN" autocomplete="off"
           onkeydown="if(event.key==='Enter')entrar()">
    <div class="acoes">
      <div style="flex:0"><button onclick="entrar()">Entrar</button></div>
      <div style="flex:0"><button class="sec" onclick="sair()">Sair</button></div>
      <button class="sec" id="acesso-oidc" hidden onclick="location.assign('/admin/login?painel=v2')">Entrar com conta institucional</button>
    </div>
  </details>

  <div id="painel">
    <nav class="abas" aria-label="Administração">
      <button id="aba-licencas" data-area="licencas" disabled onclick="abrirArea('licencas')">Licenças</button>
      <button id="aba-instalacoes" data-area="instalacoes" disabled onclick="abrirArea('instalacoes')">Instalações</button>
      <button id="aba-municipios" data-area="municipios" disabled onclick="abrirArea('municipios')">Municípios</button>
      <button id="aba-consultas" data-area="consultas" disabled onclick="abrirArea('consultas')">Consultas</button>
      <button id="aba-recuperacao" class="ativa" data-area="recuperacao" onclick="abrirArea('recuperacao')">Recuperação de senha</button>
    </nav>
    <section id="area-licencas" hidden>
<section id="lista-lic" class="cartao lista" aria-labelledby="titulo-lic" hidden>
  <div class="cabecalho"><h1 id="titulo-lic">Licenças</h1><div class="acoes"><button onclick="abrirDialogo('nova-licenca')">Nova licença contratual</button><button class="sec" onclick="carregarLista('lic',true)">Atualizar</button></div></div>
  <div class="ferramentas"><label class="busca">Buscar licença<input id="busca-lic" type="search" maxlength="160" placeholder="Município, IBGE ou identificador" oninput="buscarLista('lic')"></label></div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Município</th><th scope="col">Plano</th><th scope="col">Situação</th><th scope="col">Vigência</th><th scope="col" class="numero">Instalações</th><th scope="col" class="numero">Ações</th></tr></thead><tbody id="tab-lic"></tbody>
</table></div><div data-paginacao="lic"></div>
</section>
    </section>
    <section id="area-instalacoes" hidden>
      <details class="cartao indicadores" id="indicadores" ontoggle="carregarIndicadores()"><summary>Resumo de instalações e municípios</summary><dl id="dados-indicadores"></dl></details>
      <nav class="abas sub" aria-label="Instalações">
        <button id="sub-inst" onclick="abrirSub('instalacoes','inst')">Todas as instalações</button>
        <button id="sub-rel" onclick="abrirSub('instalacoes','rel')">Vínculos com licenças</button>
      </nav>
<section id="lista-inst" class="cartao lista" aria-labelledby="titulo-inst" hidden>
  <div class="cabecalho"><h1 id="titulo-inst">Instalações</h1><div class="acoes"><button onclick="abrirAssociacao()">Associar instalação</button><button id="autorizar-legado" class="sec" hidden onclick="abrirDialogo('box-legado')">Autorizar instalação legada</button><button class="sec" onclick="carregarLista('inst',true)">Atualizar</button></div></div>
  <div class="ferramentas"><label class="busca">Buscar instalação<input id="busca" type="search" maxlength="160" placeholder="UUID ou código IBGE" oninput="buscarLista('inst')"></label></div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Município</th><th scope="col">Instalação</th><th scope="col">Plano</th><th scope="col">Estado</th><th scope="col">Última consulta</th><th scope="col" class="numero">Ações</th></tr></thead><tbody id="tab-inst"></tbody>
</table></div><div data-paginacao="inst"></div>
</section>
<section id="lista-rel" class="cartao lista" aria-labelledby="titulo-rel" hidden>
  <div class="cabecalho"><h1 id="titulo-rel">Consultar instalações de uma licença</h1><div class="acoes"><button onclick="abrirAssociacao()">Associar instalação</button><button class="sec" onclick="carregarLista('rel',true)">Atualizar</button></div></div>
  <div class="ferramentas">
    <label>Município ou IBGE<input id="f_municipio" list="f_municipios_opcoes" autocomplete="off" placeholder="Selecione ou digite o código" oninput="buscarMunicipioFiltro()" onchange="filtrarMunicipio()"><datalist id="f_municipios_opcoes"></datalist></label>
    <label>Estado da instalação<select id="f_estado" onchange="carregarLista('rel',true,1)"><option value="">Todos</option><option value="ativa">ativa</option>
          <option value="contingencia">contingência</option><option value="revogada">revogada</option>
          <option value="substituida">substituída</option>
</select></label>
    <input id="f_licenca" type="hidden">
    <button class="sec" onclick="abrirSeletor('filtro')">Selecionar licença</button>
    <button class="sec" onclick="limparFiltrosRelacionamentos()">Limpar filtros</button>
  </div><div id="filtros-rel" class="ferramentas auxiliar" hidden></div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Município</th><th scope="col">Licença</th><th scope="col">Instalação</th><th scope="col">Versão</th><th scope="col">Estado</th><th scope="col">Associação / última consulta</th><th scope="col" class="numero">Ações</th></tr></thead><tbody id="tab-rel"></tbody>
</table></div><div data-paginacao="rel"></div>
</section>
    </section>
    <section id="area-municipios" hidden>
      <nav class="abas sub" aria-label="Municípios">
        <button id="sub-trial" onclick="abrirSub('municipios','trial')">Avaliação</button>
        <button id="sub-munic" onclick="abrirSub('municipios','munic')">Revogados</button>
      </nav>
<section id="lista-trial" class="cartao lista" aria-labelledby="titulo-trial" hidden>
  <div class="cabecalho"><h1 id="titulo-trial">Municípios habilitados para avaliação</h1><div class="acoes"><button onclick="abrirDialogo('habilitar-trial')">Habilitar município</button><button class="sec" onclick="carregarLista('trial',true)">Atualizar</button></div></div>
  <div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Município</th><th scope="col">UF</th><th scope="col">IBGE</th><th scope="col">Estado</th><th scope="col" class="numero">Limite trial</th><th scope="col" class="numero">Instalações</th><th scope="col" class="numero">Ações</th></tr></thead><tbody id="tab-trial"></tbody>
</table></div><div data-paginacao="trial"></div>
</section>
<section id="lista-munic" class="cartao lista" aria-labelledby="titulo-munic" hidden>
  <div class="cabecalho"><h1 id="titulo-munic">Municípios revogados</h1><div class="acoes"><button class="perigo" onclick="abrirDialogo('revogar-municipio')">Revogar município</button><button class="sec" onclick="carregarLista('munic',true)">Atualizar</button></div></div>
  <div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">IBGE revogado</th><th scope="col" class="numero">Ações</th></tr></thead><tbody id="tab-munic"></tbody>
</table></div><div data-paginacao="munic"></div>
</section>
    </section>
    <section id="area-consultas" hidden>
<section id="lista-tent" class="cartao lista" aria-labelledby="titulo-tent" hidden>
  <div class="cabecalho"><h1 id="titulo-tent">Consultas recentes</h1><div class="acoes"><button class="sec" onclick="carregarLista('tent',true)">Atualizar</button></div></div>
  <div class="ferramentas auxiliar">Últimas 100 consultas, com identificador, município, versão, horário e resposta. O registro é feito sem dados pessoais.</div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Data e hora</th><th scope="col">Instalação</th><th scope="col">IBGE</th><th scope="col">Versão</th><th scope="col">Resposta</th></tr></thead><tbody id="tab-tent"></tbody>
</table></div><div data-paginacao="tent"></div>
</section>
    </section>
    <section id="area-recuperacao" aria-label="Recuperação de senha">
      <nav class="abas" aria-label="Recuperação de senha">
        <button id="rec-aba-atendimento" onclick="abrirRecuperacao('atendimento')">Atendimento</button>
        <button id="rec-aba-historico" onclick="abrirRecuperacao('historico')">Histórico</button>
      </nav>
      <div class="fluxo" id="rec-atendimento">
      <div class="cartao">
        <h2>Recuperação de senha administrativa</h2>
        <div id="rec_disponibilidade" class="mensagem-fluxo" role="status">
          Verificando a disponibilidade do módulo…
        </div>
        <p class="auxiliar">Valide a solicitação do SICOF, registre o atendimento, aprove e emita. O token é exibido uma vez e vale por 15 minutos.</p>
        <div class="mensagem-fluxo">O suporte nunca deve pedir a senha atual ou a nova senha do usuário.</div>
        <label for="rec_solicitacao">Solicitação gerada no SICOF</label>
        <textarea id="rec_solicitacao" disabled placeholder="Cole o texto iniciado por TFRQ1."></textarea>
        <button id="rec_btn_validar" disabled style="margin-top:10px" onclick="validarRecuperacao()">Validar solicitação</button>
        <div id="rec_mensagem" class="mensagem-fluxo" style="display:none" role="status"></div>
        <div id="rec_resumo" class="consulta-resumo"></div>
      </div>

      <div class="cartao" id="rec-etapa-preparo" hidden>
        <h2>Registrar atendimento</h2>
        <fieldset id="rec_preparo" disabled>
          <div class="linha">
            <div><label for="rec_protocolo">Protocolo</label><input id="rec_protocolo" maxlength="120" placeholder="ex.: CHAMADO-2026-001"></div>
            <div><label for="rec_metodo">Método de verificação</label><select id="rec_metodo">
              <option value="">selecione</option>
              <option value="contato_oficial_cadastrado">Contato oficial cadastrado</option>
              <option value="videochamada_documentada">Videochamada documentada</option>
              <option value="presencial">Atendimento presencial</option>
              <option value="outro_escalonado">Outro — escalonado</option>
            </select></div>
          </div>
          <label for="rec_justificativa">Justificativa da recuperação</label>
          <textarea id="rec_justificativa" maxlength="1000" placeholder="Descreva como a identidade foi conferida e por que a recuperação é necessária."></textarea>
          <div class="checks">
            <label><input id="rec_canal" type="checkbox"> O retorno será enviado somente pelo canal oficial confirmado.</label>
            <label><input id="rec_escalonamento" type="checkbox"> A exceção para instalação desconhecida foi escalonada e documentada.</label>
          </div>
          <button id="rec_btn_preparar" style="margin-top:10px" onclick="prepararRecuperacao()">Preparar para emissão</button>
        </fieldset>
      </div>

      <div class="cartao" id="rec-etapa-aprovacao" hidden>
        <h2>Aprovação e emissão</h2>
        <div id="rec_selecionada" class="mensagem-fluxo">Nenhuma solicitação preparada selecionada.</div>
        <div class="checks"><label><input id="rec_confirmar_aprovacao" type="checkbox" disabled> Revisei o protocolo, a identidade e o contexto da instalação.</label></div>
        <div class="linha" style="margin-top:10px">
          <div style="flex:0"><button id="rec_btn_aprovar" disabled onclick="aprovarRecuperacao()">Aprovar</button></div>
        <div><input id="rec_confirmacao" aria-label="Digite EMITIR para confirmar" disabled placeholder="Para emitir, digite EMITIR" autocomplete="off"></div>
          <div style="flex:0"><button id="rec_btn_emitir" disabled onclick="emitirRecuperacao()">Emitir token</button></div>
        </div>
        <div id="rec_token_box" style="display:none;margin-top:14px">
          <label for="rec_token">Token — copie agora; ele não será exibido novamente</label>
          <textarea id="rec_token" class="token-saida" readonly></textarea>
          <div class="linha" style="margin-top:8px">
            <div style="flex:0"><button onclick="copiarTokenRecuperacao()">Copiar token</button></div>
            <div id="rec_contagem" class="identidade"></div>
          </div>
        </div>
      </div>

      </div>
      <section id="rec-historico" class="cartao lista" hidden aria-labelledby="titulo-rec">
        <div class="cabecalho"><h1 id="titulo-rec">Histórico de recuperações</h1>
          <button id="rec_btn_historico" class="sec" disabled onclick="carregarRecuperacoes()">Atualizar</button>
        </div>
        <div id="rec-historico-info" class="ferramentas auxiliar"></div>
        <div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Atualização</th><th scope="col">Protocolo</th><th scope="col">Instalação</th><th scope="col">Estado</th><th scope="col">Responsáveis</th><th scope="col">Ações</th></tr></thead><tbody id="tab-rec"></tbody>
</table></div><div data-paginacao="rec"></div>
      </section>
    </section>

  </div>
  <p class="rodape">As ações valem na próxima consulta do app. Revogação não volta a valer off-line.</p>
</main>
<dialog id="nova-licenca" aria-labelledby="nova-licenca-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="nova-licenca-titulo">Nova licença contratual</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div>      <fieldset class="grupo"><legend>Município</legend><div class="linha">
        <div><label for="l_municipio">Município ou código IBGE</label><input id="l_municipio" list="l_municipios_opcoes" autocomplete="off" placeholder="digite ao menos 2 caracteres" oninput="buscarMunicipioCadastro()" onchange="selecionarMunicipioCadastro()"><datalist id="l_municipios_opcoes"></datalist></div>
        <div><label for="l_ibge">Código IBGE</label><input id="l_ibge" readonly></div>
        <div><label for="l_nome">Nome oficial selecionado</label><input id="l_nome" readonly></div>
        </div></fieldset><fieldset class="grupo"><legend>Vigência e estado inicial</legend><div class="linha"><div><label for="l_inicio">Início</label><input id="l_inicio" type="date"></div>
        <div><label for="l_fim">Expiração</label><input id="l_fim" type="date"></div>
        <div><label for="l_status">Estado inicial</label><select id="l_status"><option value="pendente">pendente</option><option value="ativa">ativa</option></select></div>
      </div></fieldset>
      <fieldset class="grupo"><legend>Limites e compatibilidade</legend><div class="linha">
        <div><label for="l_aud">Máx. auditores</label><input id="l_aud" type="number" min="1" value="5"></div>
        <div><label for="l_inst">Máx. instalações ativas</label><input id="l_inst" type="number" min="1" value="1"></div>
        <div><label for="l_off">Dias sem internet</label><input id="l_off" type="number" min="1" value="7"></div>
        <div><label for="l_ver">Versão mínima</label><input id="l_ver" value="1.0.0"></div>
      </div>
      </fieldset><button style="margin-top:12px" onclick="criarLicenca()">Criar licença</button></div>
</dialog>
<dialog id="habilitar-trial" aria-labelledby="habilitar-trial-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="habilitar-trial-titulo">Habilitar município para avaliação</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div>      <p class="rodape" style="text-align:left">A habilitação afeta somente novas instalações compatíveis. Instalações já conhecidas nunca são convertidas automaticamente.</p>
      <div class="linha">
        <div><label for="t_municipio">Município ou código IBGE</label><input id="t_municipio" list="t_municipios_opcoes" autocomplete="off" placeholder="digite ao menos 2 caracteres" oninput="buscarMunicipioTrial()" onchange="selecionarMunicipioTrial()"><datalist id="t_municipios_opcoes"></datalist></div>
        <div><label for="t_ibge">Código IBGE selecionado</label><input id="t_ibge" readonly></div>
        <div style="flex:0;min-width:180px"><label for="t_max">Máx. instalações trial</label><input id="t_max" type="number" min="1" value="1"></div>
        <div style="flex:0;align-self:flex-end"><button onclick="habilitarMunicipioTrial()">Habilitar</button></div>
      </div>
</div>
</dialog>
<dialog id="box-legado" aria-labelledby="box-legado-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="box-legado-titulo">Autorizar instalação legada</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div>      <div class="linha">
        <div><label for="a_inst">Identificador da instalação (UUID)</label><input id="a_inst" placeholder="UUID exibido pelo TechFisco"></div>
        <div><label for="a_ibge">Código IBGE</label><input id="a_ibge" placeholder="ex.: 2927408"></div>
        <div style="flex:0;min-width:130px"><label for="a_max">Limite de usuários (opcional)</label><input id="a_max" type="number" min="1"></div>
      </div>
      <button style="margin-top:12px" onclick="autorizar()">Autorizar</button></div>
</dialog>
<dialog id="revogar-municipio" aria-labelledby="revogar-municipio-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="revogar-municipio-titulo">Revogar município</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div>      <div class="linha">
        <div><label for="m_ibge">Código IBGE</label><input id="m_ibge" placeholder="ex.: 2927408"></div>
        <div style="flex:0;align-self:flex-end"><button class="perigo" onclick="revogarMunicipio()">Revogar município</button></div>
      </div>
</div>
</dialog>
<dialog id="associacao" aria-labelledby="associacao-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="associacao-titulo">Associar instalação à licença</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div><div class="linha">
  <div><label>Identificador da instalação<input id="v_inst" placeholder="UUID exibido pelo TechFisco"></label></div>
  <div><label>Estado<select id="v_status"><option value="ativa">ativa</option><option value="contingencia">contingência</option><option value="revogada">revogada</option><option value="substituida">substituída</option></select></label></div>
</div><div class="acoes">
  <input id="v_lic" type="hidden"><span id="v_rotulo">Nenhuma licença selecionada</span>
  <button class="sec" onclick="abrirSeletor('associacao')">Selecionar licença</button>
</div><div class="acoes"><button onclick="associarInstalacao()">Associar instalação</button></div></div>
</dialog>
<dialog id="seletor-licenca" aria-labelledby="seletor-licenca-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="seletor-licenca-titulo">Selecionar licença</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div><div class="ferramentas"><label class="busca">Município, código IBGE ou licença<input id="busca-destinos" type="search" maxlength="160" oninput="buscarLista('destinos')"></label></div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Município e IBGE</th><th scope="col">Plano / situação</th><th scope="col">Ações</th></tr></thead><tbody id="tab-destinos"></tbody>
</table></div><div data-paginacao="destinos"></div></div>
</dialog>
<dialog id="detalhe" aria-labelledby="detalhe-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="detalhe-titulo">Detalhes</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div><div id="ficha-detalhe"></div></div>
</dialog>
<dialog id="historico" aria-labelledby="historico-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="historico-titulo">Histórico da licença</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div><div class="tabela-scroll" tabindex="0" aria-label="Resultados"><table>
  <thead><tr><th scope="col">Data e hora</th><th scope="col">Ação</th><th scope="col">Detalhes</th></tr></thead><tbody id="tab-hist"></tbody>
</table></div><div data-paginacao="hist"></div></div>
</dialog>
<dialog id="editar" aria-labelledby="editar-titulo">
  <div class="cabecalho dialogo-topo"><h2 id="editar-titulo">Editar licença</h2><button class="sec peq" onclick="fecharDialogo(this)">Fechar</button></div>
  <div class="dialogo-corpo"><div class="erro-formulario" role="alert"></div><form id="editar-form" class="dialogo-form"><div id="editar-campos"></div><div class="acoes"><button id="editar-confirmar" type="submit">Salvar</button></div></form></div>
</dialog>
<script>
let _sugestoesLicenca = [];
let _sugestoesTrial = [];
let _sessao = {autenticado:false,papeis:[]};
let _csrf = '';
let _recuperacaoAtual = null;
let _intervaloToken = null;
function tok(){ return sessionStorage.getItem('admtok') || ''; }
function operador(){ return sessionStorage.getItem('admoperador') || ''; }
function aviso(msg, ok){ const a=document.getElementById('aviso'); a.textContent=msg; a.className= ok?'ok':'erro';
  clearTimeout(window._av);
  if(ok)window._av=setTimeout(()=>{a.textContent='';a.className='';}, 5500);
  const caixa=document.querySelector('dialog:modal:focus-within .erro-formulario');
  if(!ok&&caixa)caixa.textContent=msg;
}
function esc(s){ return String(s==null?'':s).replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function arg(s){ return encodeURIComponent(String(s==null?'':s)).replace(/'/g,'%27'); }
function tagStatus(s){
  const m={ativa:'t-ativa',revogada:'t-revogada',suspensa:'t-suspensa',pendente:'t-pendente',
    expirada:'t-expirada',contingencia:'t-contingencia',substituida:'t-substituida',
    habilitado:'t-ativa',desabilitado:'t-expirada',preparada:'t-pendente',aprovada:'t-ativa',
    emitida:'t-ativa',recusada:'t-revogada',instalacao_nao_autorizada:'t-naoautorizada'};
  const rotulos={contingencia:'contingência',substituida:'substituída',
    instalacao_nao_autorizada:'instalação não autorizada'};
  return '<span class="tag '+(Object.hasOwn(m,s)?m[s]:'t-outro')+'">'+esc(Object.hasOwn(rotulos,s)?rotulos[s]:String(s||'').replaceAll('_',' '))+'</span>';
}
function quando(iso){
  if(!iso)return '—';
  const data=new Date(iso);
  return Number.isNaN(data.getTime()) ? '—' : data.toLocaleString('pt-BR');
}
function nomeMunicipio(licenca){
  return licenca&&licenca.nome_municipio ? licenca.nome_municipio : 'Nome não informado';
}
function rotuloLicenca(licenca){
  return nomeMunicipio(licenca)+' · '+licenca.codigo_ibge+' · '+(licenca.plano||'contratado')+(licenca.status?' · '+licenca.status:' (criar ao associar)');
}

async function chamar(metodo, url, corpo, mostrarErro=true){
  const headers={'Content-Type':'application/json'};
  if(tok())headers['Authorization']='Bearer '+tok();
  if(operador())headers['X-Admin-Operador']=operador();
  if(_csrf)headers['X-CSRF-Token']=_csrf;
  let r;
  try {
    r = await fetch(url, {
      method: metodo, credentials:'same-origin', headers,
      body: corpo ? JSON.stringify(corpo) : undefined
    });
  } catch (erro) {
    const detalhe='A conexão com o serviço falhou.';
    if(mostrarErro)aviso(detalhe,false);
    throw new Error(detalhe);
  }
  let dados={}; try{ dados=await r.json(); }catch(e){}
  if (!r.ok){
    const detalhe=typeof dados.detail==='string'?dados.detail:(r.status===401?'ADMIN_TOKEN inválido ou ausente.':'Falha HTTP '+r.status);
    if(mostrarErro)aviso(detalhe,false);
    throw Object.assign(new Error(detalhe),{status:r.status});
  }
  return dados;
}

async function entrar(){
  const t = document.getElementById('token').value.trim();
  const op = document.getElementById('operador').value.trim();
  if (!t){ aviso('Cole o token primeiro.', false); return; }
  if (!op){ aviso('Informe quem está realizando a operação.', false); return; }
  sessionStorage.setItem('admtok', t);
  sessionStorage.setItem('admoperador', op);
  document.getElementById('token').value='';
  reiniciarPainel();
  await inicializarSessao();
}
async function sair(){
  if(_sessao.autenticado){ try{ await chamar('POST','/admin/logout',{}); }catch(e){} }
  sessionStorage.removeItem('admtok'); sessionStorage.removeItem('admoperador');
  limparTokenRecuperacao(); reiniciarPainel(); _csrf=''; _sessao={autenticado:false,papeis:[]};
  document.getElementById('token').value=''; document.getElementById('operador').value='';
  document.getElementById('sessao-info').textContent='Credencial removida desta aba.';
  await inicializarSessao();
}

function temPapel(papel){ return (_sessao.papeis||[]).includes(papel); }
function podeRecuperacao(){ return !!tok()&&!!operador(); }
function podeLicencas(){ return !!tok()||(_sessao.autenticado&&temPapel('licencas_operador')); }
function recuperacaoDisponivel(){ return _sessao.recuperacao_habilitada===true&&podeRecuperacao(); }
function atualizarDisponibilidadeRecuperacao(){
  const alvo=document.getElementById('rec_disponibilidade');
  const autorizado=recuperacaoDisponivel();
  let texto=''; let ok=false;
  if(_sessao.recuperacao_habilitada!==true){
    texto='Módulo instalado, mas a emissão está desabilitada neste ambiente. Configure a chave de recuperação antes de habilitá-la.';
  }else if(!tok()){
    texto='Informe o ADMIN_TOKEN para validar ou acompanhar uma recuperação.';
  }else if(!operador()){
    texto='Informe o operador responsável para manter o registro de auditoria.';
  }else{
    texto=_sessao.recuperacao_dupla_aprovacao===true
      ? 'Módulo habilitado com ADMIN_TOKEN. Outro identificador de operador deverá aprovar o atendimento.'
      : 'Módulo habilitado no modo temporário com ADMIN_TOKEN. Revise cuidadosamente antes de emitir.';
    ok=true;
  }
  alvo.textContent=texto; alvo.className='mensagem-fluxo '+(ok?'ok':'');
  document.getElementById('rec_solicitacao').disabled=!autorizado;
  document.getElementById('rec_btn_validar').disabled=!autorizado;
  document.getElementById('rec_preparo').disabled=!autorizado||_recuperacaoAtual?.estado!=='validada';
  document.getElementById('rec_confirmar_aprovacao').disabled=!autorizado;
  document.getElementById('rec_confirmacao').disabled=!autorizado;
  document.getElementById('rec_btn_historico').disabled=!recuperacaoDisponivel();
  if(!autorizado){
    document.getElementById('rec_btn_aprovar').disabled=true;
    document.getElementById('rec_btn_emitir').disabled=true;
  }
}
async function inicializarSessao(){
  try{
    const r=await fetch('/admin/sessao',{credentials:'same-origin',headers:{'Accept':'application/json'}});
    _sessao=await r.json(); _csrf=_sessao.csrf||'';
  }catch(e){ _sessao={autenticado:false,papeis:[]}; _csrf=''; }
  document.getElementById('acesso-oidc').hidden=!_sessao.oidc_habilitado||_sessao.autenticado;
  const conectado=_sessao.autenticado||podeRecuperacao();
  const identidade=_sessao.autenticado?(_sessao.nome||'operador'):operador();
  document.getElementById('acesso-titulo').textContent=conectado?'Acesso · '+identidade:'Acesso administrativo';
  document.getElementById('box-acesso').open=!conectado;
  document.getElementById('sessao-info').textContent=_sessao.autenticado
    ? 'Conectado como '+identidade+(_sessao.mfa?' · MFA confirmado':'')
    : 'Informe o operador responsável e o ADMIN_TOKEN. A credencial fica somente nesta aba do navegador.';
  document.querySelectorAll('[data-area]:not([data-area="recuperacao"])').forEach(b=>{b.disabled=!podeLicencas();});
  atualizarDisponibilidadeRecuperacao();
  await abrirArea(podeLicencas()?'licencas':'recuperacao');
}

function dataCurta(iso){ return iso ? String(iso).slice(0,10) : '—'; }
function dataBrasileira(iso){
  const partes=String(iso||'').slice(0,10).split('-');
  return partes.length===3 ? partes[2]+'/'+partes[1]+'/'+partes[0] : 'data não informada';
}
async function buscarMunicipios(entradaId,listaId){
  const termo=document.getElementById(entradaId).value.trim();
  if(termo.length<2){document.getElementById(listaId).innerHTML='';return [];}
  try{
    const r=await chamar('GET','/admin/municipios/busca?termo='+encodeURIComponent(termo)+'&limite=20');
    // Uma resposta de uma digitação anterior não pode substituir a lista da
    // entrada atual nem apagar um município que o operador acabou de escolher.
    if(document.getElementById(entradaId).value.trim()!==termo)return null;
    const sugestoes=r.municipios||[];
    document.getElementById(listaId).innerHTML=sugestoes.map(m=>'<option value="'+esc(m.rotulo)+'"></option>').join('');
    return sugestoes;
  }catch(e){return [];}
}
function textoMunicipio(valor){return String(valor||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase();}
function selecionarMunicipio(entradaId,ibgeId,nomeId,sugestoes){
  const valor=document.getElementById(entradaId).value.trim();
  let item=sugestoes.find(m=>m.rotulo===valor||m.codigo_ibge===valor);
  if(!item){
    const exatos=sugestoes.filter(m=>textoMunicipio(m.nome)===textoMunicipio(valor));
    if(exatos.length===1)item=exatos[0];
  }
  document.getElementById(ibgeId).value=item?item.codigo_ibge:'';
  if(nomeId)document.getElementById(nomeId).value=item?item.nome:'';
  return item||null;
}
function selecionarMunicipioCadastro(){selecionarMunicipio('l_municipio','l_ibge','l_nome',_sugestoesLicenca);}
function selecionarMunicipioTrial(){selecionarMunicipio('t_municipio','t_ibge',null,_sugestoesTrial);}
async function buscarMunicipioCadastro(){
  selecionarMunicipioCadastro();
  const sugestoes=await buscarMunicipios('l_municipio','l_municipios_opcoes');
  if(sugestoes===null)return;
  _sugestoesLicenca=sugestoes;
  selecionarMunicipioCadastro();
}
async function buscarMunicipioTrial(){
  selecionarMunicipioTrial();
  const sugestoes=await buscarMunicipios('t_municipio','t_municipios_opcoes');
  if(sugestoes===null)return;
  _sugestoesTrial=sugestoes;
  selecionarMunicipioTrial();
}

async function habilitarMunicipioTrial(){
  selecionarMunicipioTrial();
  const codigo=document.getElementById('t_ibge').value;
  if(!codigo){aviso('Selecione um município da lista oficial.',false);return;}
  const maximo=parseInt(document.getElementById('t_max').value,10);
  try{await chamar('POST','/admin/municipios-trial',{codigo_ibge:codigo,ativo:true,max_instalacoes_trial:maximo});aviso('Município habilitado para avaliação.',true);atualizarAposAcao();}catch(e){}
}
async function alterarMunicipioTrial(codigoCod,ativo,maximo){
  const codigo=decodeURIComponent(codigoCod);
  if(!confirm((ativo?'Habilitar':'Desabilitar')+' a emissão de novos trials para este município?'))return;
  try{await chamar('POST','/admin/municipios-trial',{codigo_ibge:codigo,ativo,max_instalacoes_trial:maximo});atualizarAposAcao();}catch(e){}
}
async function criarLicenca(){
  selecionarMunicipioCadastro();
  const ibge=document.getElementById('l_ibge').value.trim();
  const nome=document.getElementById('l_nome').value.trim();
  const ini=document.getElementById('l_inicio').value; const fim=document.getElementById('l_fim').value;
  if(!ibge||!nome||!ini||!fim){ aviso('Informe município, IBGE, início e expiração.', false); return; }
  const corpo={codigo_ibge:ibge,nome_municipio:nome,status:document.getElementById('l_status').value,
    inicio_em:ini+'T00:00:00+00:00',expira_em:fim+'T23:59:59+00:00',
    max_auditores:parseInt(document.getElementById('l_aud').value,10),
    max_instalacoes_ativas:parseInt(document.getElementById('l_inst').value,10),
    dias_offline:parseInt(document.getElementById('l_off').value,10),
    versao_minima:document.getElementById('l_ver').value.trim()};
  if(!confirm('Criar a licença de '+nome+' ('+ibge+') com término em '+fim+'?'))return;
  try{ await chamar('POST','/admin/licencas',corpo); aviso('Licença criada.',true); atualizarAposAcao(); }catch(e){}
}
async function autorizar(){
  const inst=document.getElementById('a_inst').value.trim();
  const ibge=document.getElementById('a_ibge').value.trim();
  const maxv=document.getElementById('a_max').value.trim();
  if(!inst||!ibge){ aviso('instalacao_id e codigo_ibge são obrigatórios.', false); return; }
  const corpo={instalacao_id:inst, codigo_ibge:ibge};
  if(maxv) corpo.max_usuarios=parseInt(maxv,10);
  try{ await chamar('POST','/admin/autorizar',corpo); aviso('Instalação autorizada.', true);
    document.getElementById('a_inst').value=''; document.getElementById('a_ibge').value=''; document.getElementById('a_max').value='';
    atualizarAposAcao(); }catch(e){}
}
async function revogar(instCod){ const inst=decodeURIComponent(instCod); if(!confirm('Revogar a instalação '+inst+'?'))return;
  try{ await chamar('POST','/admin/revogar',{instalacao_id:inst}); aviso('Instalação revogada.', true); atualizarAposAcao(); }catch(e){} }
async function mudarStatusInstalacao(licencaCod,instCod,status){
  const licenca=decodeURIComponent(licencaCod); const inst=decodeURIComponent(instCod);
  if(!confirm('Alterar esta instalação para '+status+'?'))return;
  try{ await chamar('POST','/admin/licencas/'+encodeURIComponent(licenca)+'/instalacoes',
      {instalacao_id:inst,status}); aviso('Estado da instalação atualizado.',true); atualizarAposAcao(); }catch(e){} }
async function reativar(instCod,ibgeCod,maxu){ const inst=decodeURIComponent(instCod); const ibge=decodeURIComponent(ibgeCod); const corpo={instalacao_id:inst,codigo_ibge:ibge}; if(maxu!==null)corpo.max_usuarios=maxu;
  try{ await chamar('POST','/admin/autorizar',corpo); aviso('Instalação reativada.', true); atualizarAposAcao(); }catch(e){} }
async function revogarMunicipio(){ const ibge=document.getElementById('m_ibge').value.trim();
  if(!ibge){ aviso('Informe o codigo_ibge.', false); return; }
  if(!confirm('Revogar TODAS as instalações do município '+ibge+'?'))return;
  try{ await chamar('POST','/admin/revogar-municipio',{codigo_ibge:ibge}); aviso('Município revogado.', true);
    document.getElementById('m_ibge').value=''; atualizarAposAcao(); }catch(e){} }
async function reativarMunicipio(ibgeCod){ const ibge=decodeURIComponent(ibgeCod);
  try{ await chamar('POST','/admin/reativar-municipio',{codigo_ibge:ibge}); aviso('Município reativado.', true); atualizarAposAcao(); }catch(e){} }

function mensagemRecuperacao(texto,ok){
  const alvo=document.getElementById('rec_mensagem'); alvo.textContent=texto;
  alvo.className='mensagem-fluxo '+(ok?'ok':'erro'); alvo.style.display='block';
}
function erroRecuperacao(erro,textoPadrao){
  const texto=erro&&erro.message ? erro.message : textoPadrao;
  mensagemRecuperacao(texto||'Não foi possível concluir a operação.',false);
  document.getElementById('rec_mensagem').scrollIntoView({behavior:'smooth',block:'center'});
}
function dataEpoch(valor){
  const n=Number(valor); return n?new Date(n*1000).toLocaleString('pt-BR'):'—';
}
function resumoRecuperacao(d){
  const alerta=d.instalacao_conhecida?'Instalação localizada.':'Instalação não localizada — escalonamento obrigatório.';
  document.getElementById('rec_resumo').innerHTML=
    '<div class="consulta-item"><b>Validade</b><span>Solicitada em '+esc(dataEpoch(d.solicitado_em))+'</span><span>Expira em '+esc(dataEpoch(d.expira_em))+'</span></div>'+
    '<div class="consulta-item"><b>Instalação</b><span class="cod">'+esc(d.installation_id)+'</span><span>'+esc(alerta)+'</span></div>'+
    '<div class="consulta-item"><b>Conta</b><span>'+esc(d.usuario_mascarado)+'</span><span>Versão '+esc(d.versao_app)+'</span></div>'+
    '<div class="consulta-item"><b>Licença</b><span>'+esc(d.nome_municipio||'Não vinculada')+'</span><span>'+esc(d.status_licenca||d.status_instalacao||'sem contexto')+'</span></div>';
}
async function validarRecuperacao(){
  limparTokenRecuperacao();
  const solicitacao=document.getElementById('rec_solicitacao').value.trim();
  if(!solicitacao.startsWith('TFRQ1.')){ mensagemRecuperacao('Cole uma solicitação TFRQ1 válida.',false); return; }
  const botao=document.getElementById('rec_btn_validar'); botao.disabled=true;
  try{
    const r=await chamar('POST','/admin/recuperacoes/validar',{solicitacao});
    _recuperacaoAtual=Object.assign({},r.solicitacao,{estado:'validada'});
    resumoRecuperacao(r.solicitacao); document.getElementById('rec_preparo').disabled=false;
    document.getElementById('rec-etapa-preparo').hidden=false;
    document.getElementById('rec-etapa-aprovacao').hidden=true;
    mensagemRecuperacao('Solicitação válida. Confira o contexto antes de registrar o atendimento.',true);
  }catch(e){ document.getElementById('rec_preparo').disabled=true; erroRecuperacao(e,'Não foi possível validar a solicitação.'); }
  finally{ botao.disabled=!recuperacaoDisponivel(); }
}
async function prepararRecuperacao(){
  const solicitacao=document.getElementById('rec_solicitacao').value.trim();
  const corpo={solicitacao,
    protocolo:document.getElementById('rec_protocolo').value.trim(),
    justificativa:document.getElementById('rec_justificativa').value.trim(),
    metodo_verificacao:document.getElementById('rec_metodo').value,
    canal_oficial_confirmado:document.getElementById('rec_canal').checked,
    escalonamento_confirmado:document.getElementById('rec_escalonamento').checked};
  if(corpo.protocolo.length<3){ erroRecuperacao(null,'Informe um protocolo com pelo menos 3 caracteres.'); return; }
  if(corpo.justificativa.length<20){ erroRecuperacao(null,'A justificativa deve ter pelo menos 20 caracteres.'); return; }
  if(!corpo.metodo_verificacao){ erroRecuperacao(null,'Selecione o método de verificação da identidade.'); return; }
  if(!corpo.canal_oficial_confirmado){ erroRecuperacao(null,'Confirme que o retorno será enviado pelo canal oficial.'); return; }
  if(_recuperacaoAtual&&_recuperacaoAtual.instalacao_conhecida===false&&
      (corpo.metodo_verificacao!=='outro_escalonado'||!corpo.escalonamento_confirmado)){
    erroRecuperacao(null,'Instalação desconhecida exige o método Outro — escalonado e a confirmação da exceção.'); return;
  }
  const botao=document.getElementById('rec_btn_preparar'); botao.disabled=true;
  try{
    const r=await chamar('POST','/admin/recuperacoes/preparar',corpo);
    _recuperacaoAtual=r.recuperacao; atualizarSelecionada();
    mensagemRecuperacao('Atendimento preparado. Revise os dados antes de aprovar.',true);
    await carregarRecuperacoes();
    document.getElementById('rec_selecionada').scrollIntoView({behavior:'smooth',block:'center'});
  }catch(e){ erroRecuperacao(e,'Não foi possível preparar o atendimento.'); }
  finally{ botao.disabled=!recuperacaoDisponivel(); }
}
function atualizarSelecionada(){
  const alvo=document.getElementById('rec_selecionada');
  document.getElementById('rec-etapa-aprovacao').hidden=!_recuperacaoAtual||_recuperacaoAtual.estado==='validada';
  if(!_recuperacaoAtual){ alvo.textContent='Nenhuma solicitação preparada selecionada.'; return; }
  alvo.textContent='Solicitação '+_recuperacaoAtual.request_id+' · estado: '+_recuperacaoAtual.estado+
    (_recuperacaoAtual.protocolo?' · protocolo: '+_recuperacaoAtual.protocolo:'');
  const aprovar=_recuperacaoAtual.estado==='preparada'&&recuperacaoDisponivel();
  const emitir=_recuperacaoAtual.estado==='aprovada'&&recuperacaoDisponivel();
  document.getElementById('rec_btn_aprovar').disabled=!aprovar;
  document.getElementById('rec_btn_emitir').disabled=!emitir;
}
async function aprovarRecuperacao(){
  if(!_recuperacaoAtual)return;
  if(!document.getElementById('rec_confirmar_aprovacao').checked){ mensagemRecuperacao('Confirme que realizou a revisão antes de aprovar.',false); return; }
  const botao=document.getElementById('rec_btn_aprovar'); botao.disabled=true;
  try{
    const r=await chamar('POST','/admin/recuperacoes/'+encodeURIComponent(_recuperacaoAtual.request_id)+'/aprovar',{confirmar:true});
    _recuperacaoAtual=r.recuperacao; atualizarSelecionada();
    mensagemRecuperacao('Solicitação aprovada. Apresente novamente o TFRQ1 e digite EMITIR.',true);
    await carregarRecuperacoes();
  }catch(e){ atualizarSelecionada(); erroRecuperacao(e,'Não foi possível aprovar o atendimento.'); }
}
async function emitirRecuperacao(){
  if(!_recuperacaoAtual)return;
  const solicitacao=document.getElementById('rec_solicitacao').value.trim();
  const confirmacao=document.getElementById('rec_confirmacao').value.trim();
  if(!solicitacao.startsWith('TFRQ1.')){ mensagemRecuperacao('Cole novamente a solicitação TFRQ1 aprovada.',false); return; }
  if(confirmacao!=='EMITIR'){ mensagemRecuperacao('Digite EMITIR para confirmar a emissão.',false); return; }
  const botao=document.getElementById('rec_btn_emitir'); botao.disabled=true;
  try{
    const r=await chamar('POST','/admin/recuperacoes/'+encodeURIComponent(_recuperacaoAtual.request_id)+'/emitir',{solicitacao,confirmacao});
    document.getElementById('rec_token').value=r.token;
    document.getElementById('rec_token_box').style.display='block';
    _recuperacaoAtual.estado='emitida'; atualizarSelecionada(); iniciarContagemToken(r.expira_em);
    mensagemRecuperacao('Token emitido. Copie-o agora e envie somente pelo canal oficial.',true);
    document.getElementById('rec_confirmacao').value=''; await carregarRecuperacoes();
  }catch(e){ atualizarSelecionada(); erroRecuperacao(e,'Não foi possível emitir o token.'); }
}
function iniciarContagemToken(expiraEm){
  if(_intervaloToken)clearInterval(_intervaloToken);
  const atualizar=()=>{ const restante=Math.max(0,Number(expiraEm)-Math.floor(Date.now()/1000));
    document.getElementById('rec_contagem').textContent=restante?'Expira em '+Math.floor(restante/60)+'m '+(restante%60)+'s':'Token expirado.';
    if(!restante&&_intervaloToken){clearInterval(_intervaloToken);_intervaloToken=null;}};
  atualizar(); _intervaloToken=setInterval(atualizar,1000);
}
async function copiarTokenRecuperacao(){
  const campo=document.getElementById('rec_token'); if(!campo.value)return;
  try{ await navigator.clipboard.writeText(campo.value); mensagemRecuperacao('Token copiado.',true); }
  catch(e){ campo.select(); document.execCommand('copy'); mensagemRecuperacao('Token copiado.',true); }
}
function limparTokenRecuperacao(){
  const campo=document.getElementById('rec_token'); if(campo)campo.value='';
  const caixa=document.getElementById('rec_token_box'); if(caixa)caixa.style.display='none';
  if(_intervaloToken){clearInterval(_intervaloToken);_intervaloToken=null;}
}

if (operador()) document.getElementById('operador').value=operador();
window.addEventListener('pagehide',limparTokenRecuperacao);
__LISTAS__
inicializarSessao();
</script>
</body>
</html>
"""

_ARQUIVOS = Path(__file__).parent
PAGINA_ADMIN_V2 = (
    _TEMPLATE.replace("__MARCA__", _MARCA)
    .replace("__ESTILOS__", (_ARQUIVOS / "painel.css").read_text(encoding="utf-8"))
    .replace("__LISTAS__", (_ARQUIVOS / "painel_listas.js").read_text(encoding="utf-8"))
)
