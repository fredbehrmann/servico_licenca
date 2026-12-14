# Serviço de Licença — TechFisco

Serviço que emite a **licença assinada** consultada pelo app SICOF e hospeda o
emissor administrativo de tokens de recuperação de senha. Projeto
**separado** do app: recebe os quatro campos da requisição, decide o status contra a allowlist,
assina com a chave privada de produção e devolve a resposta. É o **único componente exposto à
internet** — merece tratamento de serviço público (limite de requisições, registro de tentativas,
plano de indisponibilidade).

O contrato de dados e a assinatura são **byte-compatíveis** com o cliente do SICOF — verificado de
ponta a ponta (o serviço assina, o `licenca_cliente` do SICOF valida).

Autorizações antigas são convertidas pela ferramenta segura e idempotente descrita em
[`MIGRACAO_LEGADO.md`](MIGRACAO_LEGADO.md). A migração de dados nunca roda automaticamente durante
o startup; somente as alterações aditivas e versionadas do esquema são aplicadas na inicialização.

## Como funciona

- `POST /v1/consulta` — o app manda `{instalacao_id, codigo_ibge, versao_app, nonce}`; o serviço
  responde a licença assinada. Estados: `ativa`, `revogada`, `expirada` ou
  `instalacao_nao_autorizada`.
- `POST /admin/licencas` — cria a licença contratual, com vigência e limites reais.
- `PATCH /admin/licencas/{id}` — renova ou altera o estado e os limites da licença.
- `POST /admin/licencas/{id}/instalacoes` — associa ou altera uma instalação (`ativa`,
  `contingencia`, `revogada` ou `substituida`). Uma instalação já vinculada pode ser transferida
  para qualquer outra licença, inclusive de outro município e independentemente do estado do
  contrato anterior, mediante `confirmar_transferencia: true`.
- `GET /admin/licencas` e `GET /admin/licencas/{id}/historico` — consulta contratos e auditoria.
- `GET /admin/municipios/busca` — autocomplete oficial por nome ou código IBGE.
- `POST /admin/municipios-trial` — habilita ou desabilita novas avaliações por município.
- `POST /admin/licencas/{id}/converter-contrato` — converte o trial no mesmo registro e preserva
  instalações e histórico.
- `POST /admin/autorizar` `{instalacao_id, codigo_ibge, max_usuarios?}` — compatibilidade com a
  allowlist antiga até sua migração na Etapa 4; não deve ser usado em novos contratos.
- `POST /admin/revogar` `{instalacao_id}` — revoga uma instalação.
- `POST /admin/revogar-municipio` `{codigo_ibge}` — revoga um município inteiro.
- `GET /admin/instalacoes` — lista as autorizadas.
- `POST /admin/recuperacoes/validar` e `/preparar` — valida o `TFRQ1` e registra
  o atendimento sem persistir o desafio aberto.
- `POST /admin/recuperacoes/{request_id}/aprovar` e `/emitir` — exige confirmação
  explícita e emite o `TFR1` uma única vez.
- `GET /admin/recuperacoes` — histórico saneado, sem pedido ou token completos.
- `GET /health` — informa apenas que o processo está vivo, sem revelar ambiente ou chave.
- `GET /ready` — prontidão real: configuração, chave/par esperado, banco e migrações.

- `GET /admin` — **painel web único** para licenças e recuperação. Temporariamente,
  ambas as áreas usam o `ADMIN_TOKEN` compartilhado e a identificação declarada
  no cabeçalho `X-Admin-Operador`.

Os endpoints administrativos aceitam temporariamente
`Authorization: Bearer <ADMIN_TOKEN>`. Em produção, também é obrigatório informar
`X-Admin-Operador`, usado na auditoria, mas esse identificador não constitui um
segundo fator de autenticação. A página `/admin` é um shell público e não carrega
dados sem a credencial correta. Acesse o painel atual em `https://licenca.techfisco.com.br/admin`
ou a prévia em `https://licenca.techfisco.com.br/admin_v2`. Ambos usam as credenciais e os dados
do ambiente acessado. Ações administrativas na prévia também são aplicadas nesse ambiente.

## Validação das entradas

A consulta pública aceita um objeto JSON de até 2 KiB e **exatamente** quatro campos. O
`instalacao_id` deve ser UUID canônico, `codigo_ibge` deve ser texto com sete dígitos,
`versao_app` deve usar formato como `1.2.3` e o `nonce` aceita no máximo 128 caracteres seguros.
Campos extras — inclusive dados pessoais ou fiscais enviados por engano — são recusados.

Corpos administrativos possuem limite de 16 KiB e também recusam campos desconhecidos. Datas
devem ser ISO 8601 com fuso horário. Limites devem ser números inteiros JSON: `max_auditores` e
`max_usuarios` ficam entre 1 e 10.000, `max_instalacoes_ativas` entre 1 e 100 e `dias_offline`
entre 1 e 30. Texto como `"5"`, zero, valores negativos e booleanos não são convertidos.
O nome do município é um dado administrativo opcional na API, aceita até 160 caracteres e pode
ser atualizado sem alterar o código IBGE da licença.

Reduzir `expira_em` exige confirmação explícita no mesmo PATCH:

```json
{
  "expira_em": "2027-01-31T23:59:59-03:00",
  "confirmar_encurtamento_vigencia": true
}
```

Erros de entrada respondem 400/422 sem rastreamento. Uma falha interna imprevista responde apenas
`{"detail":"erro interno"}`, sem devolver SQL, credencial ou detalhes do servidor.

## Variáveis de ambiente

| Variável | Obrigatória | Padrão | Papel |
|---|---|---|---|
| `LICENCA_PRIVADA_PEM` | **sim** | — | PEM da chave privada Ed25519 (segredo). Sem ela, o serviço não fica pronto. |
| `LICENCA_KEY_ID` | **sim** | — | `key_id` que vai na resposta; o app resolve a pública por ele. |
| `LICENCA_PUBLICA_B64_ESPERADA` | **sim** | — | Pública Ed25519 em base64 usada para conferir se a privada é o par correto. |
| `LICENCA_AMBIENTE` | **sim** | — | `producao` ou `homologacao`; não há produção implícita. |
| `ADMIN_TOKEN` | **sim em produção** | — | Segredo aleatório com pelo menos 32 caracteres para `/admin/*`. |
| `DATABASE_URL` | **sim** em produção | — | Postgres da Railway. Sem ela, usa repositório **em memória** (efêmero — só para teste local). |
| `LICENCA_VERSAO_MINIMA` | não | `1.0.0` | Padrão usado apenas pela allowlist antiga; contratos novos gravam a própria versão mínima. |
| `LICENCA_DIAS_VALIDADE` | não | `365` | Compatibilidade temporária da allowlist antiga. Contratos novos usam `expira_em` fixo. |
| `LICENCA_DIAS_OFFLINE` | não | `7` | Padrão legado. Cada contrato novo grava sua tolerância, que nunca ultrapassa `expira_em`. |
| `LICENCA_TRIAL_ATIVO` | não | `false` | Chave geral de emissão. Desligar interrompe somente novos trials; os já emitidos preservam a vigência. |
| `LICENCA_VERSAO_TRIAL_MINIMA` | não | `1.0.12` | Menor versão do SICOF que entende o campo assinado `plano` e a faixa de avaliação. |
| `LICENCA_TRIAL_DIAS` | não | `30` | Vigência fixa de uma nova avaliação municipal. |
| `LICENCA_TRIAL_DIAS_OFFLINE` | não | `2` | Tolerância off-line das licenças trial. |
| `LICENCA_RATE_MAX` | não | `12` | Teto de consultas por instalação na janela. |
| `LICENCA_RATE_JANELA_S` | não | `3600` | Janela do teto, em segundos. |
| `LICENCA_REPLICAS` | **sim em produção** | — | Deve ser `1` enquanto o limitador for local ao processo. |
| `LICENCA_RETENCAO_TENTATIVAS_DIAS` | não | `90` | Retenção das consultas registradas. |
| `LICENCA_RETENCAO_AUDITORIA_DIAS` | não | `730` | Retenção de eventos de licença e ações administrativas. |
| `RECUPERACAO_HABILITADA` | não | `false` | Só habilite depois que o cliente com a pública v2 estiver distribuído. |
| `RECUPERACAO_PRIVADA_PEM` | sim quando habilitada | — | PEM Ed25519 exclusivo da recuperação; nunca reutilize `LICENCA_PRIVADA_PEM`. |
| `RECUPERACAO_KEY_ID` | sim quando habilitada | — | Em produção: `recuperacao-prod-v2`. |
| `RECUPERACAO_PUBLICA_B64_ESPERADA` | sim quando habilitada | — | Confere o par antes de deixar `/ready` saudável. |
| `RECUPERACAO_TOKEN_TTL_SEGUNDOS` | não | `900` | Validade máxima do token; valores acima de 900 são recusados. |
| `RECUPERACAO_RATE_MAX` | não | `5` | Preparações por operador ou instalação na janela. |
| `RECUPERACAO_RATE_JANELA_S` | não | `3600` | Janela persistente do limite. |
| `RECUPERACAO_DUPLA_APROVACAO` | não | `false` | Compatibilidade opcional; com token compartilhado não comprova identidades distintas. |
| `OIDC_HABILITADO` | não | `false` | Autenticação individual futura; não é exigida no modo temporário. |
| `OIDC_ISSUER`, `OIDC_AUTHORIZATION_ENDPOINT`, `OIDC_TOKEN_ENDPOINT`, `OIDC_JWKS_URI` | não | — | Metadados do provedor OIDC quando essa integração for reativada. |
| `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `OIDC_REDIRECT_URI` | não | — | Cliente web confidencial e callback `/admin/callback`. |
| `OIDC_SESSION_SECRET` | não | — | Segredo aleatório de ao menos 32 caracteres para assinar a sessão OIDC. |
| `OIDC_GRUPO_LICENCAS_OPERADOR` | não | — | IDs de grupos autorizados a manter licenças, separados por vírgula. |
| `OIDC_GRUPO_RECUPERACAO_OPERADOR` | sim para recuperação | — | Grupos que preparam atendimentos. |
| `OIDC_GRUPO_RECUPERACAO_APROVADOR` | sim para recuperação | — | Grupos que aprovam e emitem. |
| `OIDC_GRUPO_AUDITORIA_LEITURA` | não | — | Grupos com consulta do histórico. |

## Deploy na Railway

1. **Repositório.** Suba este diretório (`servico_licenca/`) como o projeto. Se ele viver dentro
   do repo do SICOF, aponte o *Root Directory* do serviço Railway para `servico_licenca`.
2. **Postgres.** Adicione o plugin PostgreSQL ao projeto — a Railway injeta `DATABASE_URL`
   automaticamente. O esquema é criado sozinho no primeiro start.
3. **Segredos.** Em *Variables*, defina `LICENCA_PRIVADA_PEM` (cole o PEM inteiro, multilinha — a
   Railway aceita), `LICENCA_KEY_ID`, `LICENCA_PUBLICA_B64_ESPERADA`,
   `LICENCA_AMBIENTE=producao`, `LICENCA_REPLICAS=1` e `ADMIN_TOKEN` (segredo aleatório forte).
   Configure os segredos `RECUPERACAO_*` descritos em
   [`RECUPERACAO_SENHA.md`](RECUPERACAO_SENHA.md), inicialmente com
   `RECUPERACAO_HABILITADA=false`.
4. **Start.** O `Procfile`/`railway.json` já sobem `uvicorn app.main:app`. O healthcheck de deploy
   usa `/ready`; `/health` sozinho não autoriza tráfego.
5. **Domínio.** Em *Settings → Networking*, adicione o domínio custom
   `licenca.techfisco.com.br` (produção) — a Railway te dá um alvo CNAME. No painel de DNS do
   `techfisco.com.br`, crie o CNAME do subdomínio apontando para esse alvo. A Railway emite o
   HTTPS. Repita com `licenca-homolog.techfisco.com.br` num serviço/ambiente de homologação.

> **Produção vs. homologação.** Use **chaves diferentes** por ambiente: `LICENCA_PRIVADA_PEM` de
> produção só no serviço de produção; para homologação, gere um par separado (nunca a chave de
> produção) e `LICENCA_AMBIENTE=homologacao`.

O procedimento completo de DNS/TLS, backup e restauração, rotação de credenciais, retenção e
operação com uma réplica está em [`OPERACAO_PRODUCAO.md`](OPERACAO_PRODUCAO.md).

## Chave de assinatura

A **pública** de produção já foi gerada e entregue ao app (`key_id: prod-ed25519-v1`,
registrada em `documentos/ENTRADAS_EXTERNAS_ETAPA_11.md`). A **privada** correspondente é o
`LICENCA_PRIVADA_PEM` — o PEM que ficou em custódia local na geração. Coloque-a **só** como
secret da Railway e mantenha um backup offline; nunca a comite.

Para gerar um par de **homologação** (separado do de produção):

```bash
python3 - <<'PY'
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import base64
priv = Ed25519PrivateKey.generate()
print(priv.private_bytes(serialization.Encoding.PEM,
      serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode())
pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
print("public_b64 (para o app, em homologacao):", base64.b64encode(pub).decode())
PY
```

## Onboarding de uma prefeitura

1. A prefeitura instala o app, cria o primeiro administrador e confirma o código IBGE na tela de
   ativação restrita. Os módulos fiscais continuam bloqueados.
2. Ela informa à equipe TechFisco o `instalacao_id` exibido nessa tela.
3. No painel `/admin`, a equipe cria a licença contratual com a vigência e os limites acordados.
4. A equipe associa o `instalacao_id` à licença como instalação `ativa`.
5. O administrador municipal consulta novamente; uma resposta assinada válida libera os módulos.

Ao transferir uma instalação já associada, o painel mostra a data final da licença anterior e pede
confirmação explícita. A transferência altera somente o vínculo da instalação: a licença anterior
continua cadastrada e válida até o término de sua própria vigência. A API recusa a transferência
sem `confirmar_transferencia: true`, evitando alterações silenciosas fora do painel.

O painel apresenta os relacionamentos entre licenças e instalações, com filtros por licença,
município e estado. A listagem mostra até dez vínculos por página e usa a data da associação ou da
alteração mais recente do vínculo. Em municípios habilitados para avaliação, **Ver instalações**
abre diretamente os vínculos daquele município. Cada consulta preserva também a versão do SICOF;
o painel exibe a última versão observada, a data do cadastro e a última consulta da instalação.
O `nonce` não é persistido, pois existe somente para impedir a reutilização de respostas.

## Versão de avaliação

O trial é opt-in em duas camadas: `LICENCA_TRIAL_ATIVO=true` no serviço e município habilitado no
painel. A licença de 30 dias pode ser criada pela primeira consulta de uma **instalação
desconhecida**, com SICOF compatível, ou pela associação manual no painel. Na associação manual,
o município habilitado aparece no seletor mesmo antes de existir uma licença ou usuário vinculado;
a vigência começa no momento dessa primeira associação. A criação da licença, o consumo do limite
municipal e a associação da instalação acontecem na mesma transação.

Instalações já conhecidas continuam exatamente no modelo atual, inclusive registros legados e
licenças contratadas. Elas nunca são migradas para trial durante uma consulta, mas o operador pode
associá-las explicitamente pelo painel, com confirmação quando houver troca de licença. Um trial já
emitido também aceita novas associações manuais até o limite configurado. Clientes anteriores à
versão mínima não recebem o novo campo `plano` e não podem iniciar avaliação. Código IBGE vazio ou
inválido continua sendo erro 400. Desabilitar um município ou a chave geral não revoga trials já
emitidos; cada um continua válido até `expira_em`, embora novas associações fiquem bloqueadas pela
chave geral.

O cadastro contratual e a habilitação trial usam o mesmo catálogo embarcado de 5.571 municípios.
O operador pode digitar nome ou código, e o autocomplete mostra nome, UF e código IBGE. Converter
um trial exige informar vigência e limites comerciais e atualiza a mesma licença para
`plano=contratado`, sem trocar o `licenca_id` nem a instalação associada.

Para corrigir um cadastro feito indevidamente como contratado, use **Licenças → Detalhes →
Retificar para trial** em `/admin_v2`. Habilite o município para avaliação e informe a data de
início e o motivo da correção. O serviço mantém o identificador, o estado e os vínculos. Aplica
a duração, a versão mínima e os limites de avaliação. Para uma licença ativa, a nova vigência deve
incluir o instante da retificação. O limite deve comportar todas as instalações ativas. O Histórico registra
o operador, o motivo e os valores anteriores e posteriores na mesma transação da retificação.

Em `/admin_v2`, use **Licenças → Detalhes → Prorrogar trial** para estender uma avaliação existente.
A nova data precisa ser posterior ao vencimento atual. O plano, o início e os vínculos são preservados.
Uma licença expirada volta ao estado ativo se não houver outra licença em aberto para o município.
O Histórico registra o operador e os vencimentos anterior e novo.

Exemplo equivalente pela API:

```bash
curl -X POST https://licenca.techfisco.com.br/admin/licencas \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "X-Admin-Operador: fred" \
  -H "Content-Type: application/json" \
  -d '{"codigo_ibge":"2927408","status":"ativa","inicio_em":"2026-09-01T00:00:00-03:00","expira_em":"2027-08-31T23:59:59-03:00","max_auditores":5,"max_instalacoes_ativas":1,"dias_offline":7,"versao_minima":"1.0.0"}'
```

Use o `licenca_id` devolvido para chamar
`POST /admin/licencas/{licenca_id}/instalacoes` com
`{"instalacao_id":"<uuid-da-prefeitura>","status":"ativa"}`. Revogar, suspender ou renovar deve
ser feito no mesmo contrato, preservando seu histórico. A data final nunca é prolongada apenas
porque o aplicativo consultou novamente.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes cobrem contrato/canonização, validação estrita de entradas, decisão de status, consulta assinada, rate limit,
produção incompleta, prontidão, retenção, auditoria administrativa, vigência, instalações e
migração idempotente. A suíte comum roda com repositório em memória e, quando
`TEST_DATABASE_URL` está ausente, os cenários PostgreSQL são marcados como ignorados.

Para executar também a integração real, aponte `TEST_DATABASE_URL` para um banco em que o
usuário de teste possa criar e remover bancos descartáveis. Nenhum banco informado nessa URL é
apagado: a suíte cria bancos com prefixo `techfisco_teste_`, usa-os e remove somente esses bancos.

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres \
python -m pytest -q
```

O teste de contrato local procura o SICOF no diretório irmão `../sicof`. Outra localização pode
ser informada em `SICOF_REPO_DIR`. No GitHub Actions, o workflow baixa o cliente real, inicia
PostgreSQL 16 e executa a suíte inteira; por isso o banco em memória não é a única barreira de CI.

### Homologação ponta a ponta local

O roteiro completo da Etapa 12 pode ser repetido sem usar banco, chave, token ou endereço de
produção. O executor cria um banco temporário com prefixo `techfisco_homolog_`, gera credenciais
exclusivas da execução, inicia o serviço e o SICOF em `127.0.0.1`, percorre os dez cenários e
remove o banco ao final:

```bash
export TEST_DATABASE_URL='postgresql://usuario:senha@127.0.0.1:5432/postgres'
python scripts/homologar_fluxo_local.py \
  --evidencias /tmp/techfisco-etapa12 \
  --responsavel 'nome de quem executou'
```

O usuário PostgreSQL precisa poder criar e excluir bancos descartáveis. O programa nunca exclui
o banco informado em `TEST_DATABASE_URL`: ele cria outro, com nome aleatório e prefixo fechado, e
remove somente esse banco. A saída preservada contém `resultado.json` e logs sanitizados.

O teste cobre primeira ativação, vínculo municipal, assentos, papéis, redução contratual,
expiração, renovação, suspensão, revogação, modo off-line, reinício e retorno de versão. Os refs de
retorno são declarados no início do script e devem ser revisados antes de cada nova versão
candidata. Essa homologação local não substitui a conferência do DNS, HTTPS, backup e alertas na
infraestrutura externa.

### Monitoramento do piloto

Depois que todos os portões externos estiverem aprovados, o piloto pode ser acompanhado sem
copiar identificadores, códigos municipais, nomes, e-mails ou dados fiscais:

```bash
export ADMIN_TOKEN='segredo obtido no cofre'
export PILOTO_OPERADOR='nome do responsável'
python scripts/monitorar_piloto.py \
  --servico-url https://licenca.techfisco.com.br \
  --sicof-url https://endereco-do-sicof-piloto \
  --saida /diretorio-protegido/piloto \
  --duracao-horas 168 --intervalo-segundos 300
```

O token só é lido do ambiente, nunca da linha de comando. O diretório recebe permissões restritas,
amostras agregadas e um `resumo.json`. Indisponibilidade, prontidão falsa, ambiente do SICOF que
não seja produção e falhas administrativas 5xx geram recomendação de interrupção. Faça primeiro
uma leitura única com `--uma-vez`; só inicie o ciclo completo quando o resumo não tiver alerta
crítico.

## Compatibilidade — NÃO DIVERGIR

`app/contrato.py` (canonização + `payload_para_assinar`) é **cópia verbatim** de
`SICOF_NEXT/app/licenca_modelos.py`. Se o contrato mudar no SICOF, mude aqui junto e revalide: o
serviço assina uma resposta e o `licenca_cliente.verificar_assinatura` do SICOF tem de aceitá-la.
