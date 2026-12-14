# -*- coding: utf-8 -*-
"""Integração real do repositório com um PostgreSQL descartável.

Defina ``TEST_DATABASE_URL`` para executar. A integração contínua fornece um
servidor exclusivo e esta suíte cria um banco temporário por cenário.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app import migracoes_schema
from app.migracoes_schema import MigracaoSchema
from app.repositorio import RecuperacaoEstadoInvalido, RepositorioPostgres


_AGORA = datetime(2026, 9, 17, 12, tzinfo=timezone.utc)
_IBGE = "2927408"


def _url_sqlalchemy(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@pytest.fixture
def banco_postgres():
    base = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not base:
        pytest.skip("TEST_DATABASE_URL não configurada")
    admin_url = _url_sqlalchemy(base)
    admin = create_engine(admin_url, pool_pre_ping=True)
    criados: list[str] = []

    def criar() -> str:
        nome = "techfisco_teste_" + uuid.uuid4().hex
        assert re.fullmatch(r"[a-z0-9_]+", nome)
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
            con.execute(text(f'CREATE DATABASE "{nome}"'))
        criados.append(nome)
        return make_url(admin_url).set(database=nome).render_as_string(hide_password=False)

    yield criar

    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
        for nome in criados:
            con.execute(text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname=:banco AND pid <> pg_backend_pid()"
            ), {"banco": nome})
            con.execute(text(f'DROP DATABASE IF EXISTS "{nome}"'))
    admin.dispose()


def _licenca(
    licenca_id: str | None = None,
    limite_instalacoes: int = 1,
    codigo_ibge: str = _IBGE,
    nome_municipio: str = "Salvador",
) -> dict:
    return {
        "licenca_id": licenca_id or str(uuid.uuid4()),
        "codigo_ibge": codigo_ibge,
        "nome_municipio": nome_municipio,
        "status": "ativa",
        "inicio_em": _AGORA - timedelta(days=1),
        "expira_em": _AGORA + timedelta(days=365),
        "max_auditores": 5,
        "max_instalacoes_ativas": limite_instalacoes,
        "dias_offline": 7,
        "versao_minima": "1.0.0",
        "criada_em": _AGORA,
        "atualizada_em": _AGORA,
    }


def test_postgres_cria_esquema_completo_em_banco_vazio(banco_postgres):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    try:
        with repo._engine.connect() as con:
            versoes = list(con.execute(text(
                "SELECT versao FROM migracoes_schema ORDER BY versao"
            )).scalars())
            tabelas = set(con.execute(text(
                "SELECT tablename FROM pg_tables WHERE schemaname='public'"
            )).scalars())
            colunas_licencas = set(con.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name='licencas'"
            )).scalars())
            colunas_instalacoes = set(con.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name='instalacoes'"
            )).scalars())
        assert versoes == [m.versao for m in migracoes_schema.MIGRACOES]
        assert {
            "licencas", "instalacoes", "tentativas", "eventos_licenca",
            "auditoria_admin", "migracoes_dados", "migracoes_schema",
            "recuperacoes_senha",
            "municipios_trial",
        } <= tabelas
        assert "nome_municipio" in colunas_licencas
        assert "plano" in colunas_licencas
        assert "associada_em" in colunas_instalacoes
        assert repo.pronto() is True
    finally:
        repo._engine.dispose()


def test_postgres_migra_esquema_legado_sem_perder_instalacao(banco_postgres):
    url = banco_postgres()
    engine = create_engine(url)
    instalacao_id = str(uuid.uuid4())
    with engine.begin() as con:
        for comando in migracoes_schema.MIGRACOES[0].comandos:
            con.execute(text(comando))
        con.execute(text(
            "INSERT INTO instalacoes (instalacao_id, codigo_ibge, max_usuarios) "
            "VALUES (:i, :c, 4)"
        ), {"i": instalacao_id, "c": _IBGE})
    engine.dispose()

    repo = RepositorioPostgres(url)
    try:
        registro = repo.obter_instalacao(instalacao_id)
        assert registro is not None
        assert registro["codigo_ibge"] == _IBGE
        assert registro["max_usuarios"] == 4
        assert registro["licenca_id"] is None
        assert registro["associada_em"] is not None
        assert repo.pronto() is True
    finally:
        repo._engine.dispose()


def test_postgres_persiste_licenca_apos_reabrir_repositorio(banco_postgres):
    url = banco_postgres()
    licenca = _licenca()
    instalacao_id = str(uuid.uuid4())
    primeiro = RepositorioPostgres(url)
    primeiro.criar_licenca(licenca)
    primeiro.associar_instalacao(instalacao_id, licenca["licenca_id"], "ativa", _AGORA)
    primeiro._engine.dispose()

    segundo = RepositorioPostgres(url)
    try:
        assert segundo.obter_licenca(licenca["licenca_id"])["max_auditores"] == 5
        assert segundo.obter_licenca(licenca["licenca_id"])["nome_municipio"] == "Salvador"
        assert segundo.obter_instalacao(instalacao_id)["status_instalacao"] == "ativa"
        assert segundo.obter_instalacao(instalacao_id)["associada_em"] == _AGORA
        assert segundo.contar_instalacoes_ativas(licenca["licenca_id"]) == 1
    finally:
        segundo._engine.dispose()


def test_postgres_prorrogacao_trial_preserva_registro_e_rejeita_edicao_desatualizada(banco_postgres):
    repo = RepositorioPostgres(banco_postgres())
    try:
        repo.configurar_municipio_trial({
            "codigo_ibge": _IBGE, "nome_municipio": "Salvador", "uf": "BA",
            "ativo": True, "max_instalacoes_trial": 1, "atualizado_em": _AGORA,
        })
        instalacao_id = str(uuid.uuid4())
        emitida = repo.emitir_trial_se_elegivel(instalacao_id, _IBGE, _AGORA, 30, 2, "1.0.12")
        anterior = emitida["licenca"]
        licenca_id = anterior["licenca_id"]
        fim = _AGORA + timedelta(days=61)
        agora = _AGORA + timedelta(days=31)
        atual = repo.prorrogar_trial(licenca_id, fim, "Operador", agora)
        assert atual["plano"] == "trial"
        assert datetime.fromisoformat(atual["expira_em"]) == fim
        assert repo.obter_instalacao(instalacao_id) == emitida["instalacao"]
        evento = repo.listar_eventos_licenca(licenca_id)[0]
        assert evento["acao"] == "trial_prorrogado"
        assert datetime.fromisoformat(json.loads(evento["detalhes"])["expira_em"]) == fim
        with pytest.raises(ValueError, match="outra operação"):
            repo.atualizar_licenca(licenca_id, anterior, revisao=anterior["atualizada_em"])
        assert repo.obter_licenca(licenca_id) == atual
        repo.atualizar_licenca(licenca_id, {**atual, "status": "expirada"})
        repo.criar_licenca(_licenca())
        with pytest.raises(ValueError, match="outra licença em aberto"):
            repo.prorrogar_trial(licenca_id, fim + timedelta(days=30), "Operador", agora)
        assert repo.obter_licenca(licenca_id)["status"] == "expirada"
        assert [e["acao"] for e in repo.listar_eventos_licenca(licenca_id)] == [
            "trial_prorrogado", "trial_emitido",
        ]
    finally:
        repo._engine.dispose()


def test_postgres_retificacao_e_historico_sao_atomicos(banco_postgres):
    repo = RepositorioPostgres(banco_postgres())
    try:
        licenca = repo.criar_licenca(_licenca())
        licenca_id = licenca["licenca_id"]
        instalacao_id = str(uuid.uuid4())
        vinculo = repo.associar_instalacao(instalacao_id, licenca_id, "ativa", _AGORA)
        repo.configurar_municipio_trial({
            "codigo_ibge": _IBGE, "nome_municipio": "Salvador", "uf": "BA",
            "ativo": True, "max_instalacoes_trial": 1, "atualizado_em": _AGORA,
        })
        dados = {
            "inicio_em": _AGORA, "expira_em": _AGORA + timedelta(days=30),
            "dias_offline": 2, "versao_minima": "1.0.12",
        }
        with repo._engine.begin() as con:
            con.execute(text("""ALTER TABLE eventos_licenca ADD CONSTRAINT teste_auditoria
                CHECK (acao <> 'plano_retificado')"""))
        with pytest.raises(IntegrityError):
            repo.retificar_para_trial(licenca_id, dados, "Erro de cadastro", "operador", _AGORA)
        assert repo.obter_licenca(licenca_id) == licenca
        assert repo.listar_eventos_licenca(licenca_id) == []
        with repo._engine.begin() as con:
            con.execute(text("ALTER TABLE eventos_licenca DROP CONSTRAINT teste_auditoria"))
        retificada = repo.retificar_para_trial(licenca_id, dados, "Erro de cadastro", "operador", _AGORA)
        assert retificada == repo.obter_licenca(licenca_id)
        assert retificada["plano"] == "trial" and retificada["status"] == "ativa"
        assert repo.obter_instalacao(instalacao_id) == vinculo
        assert len(repo.listar_eventos_licenca(licenca_id)) == 1
        with pytest.raises(ValueError, match="o plano da licença foi alterado"):
            repo.atualizar_licenca(licenca_id, licenca)
        assert repo.obter_licenca(licenca_id) == retificada
    finally:
        repo._engine.dispose()


def test_postgres_emite_e_converte_trial_atomicamente(banco_postgres):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    instalacao_id = str(uuid.uuid4())
    try:
        repo.configurar_municipio_trial({
            "codigo_ibge": _IBGE,
            "nome_municipio": "Salvador",
            "uf": "BA",
            "ativo": True,
            "max_instalacoes_trial": 1,
            "atualizado_em": _AGORA,
        })
        emitida = repo.emitir_trial_se_elegivel(
            instalacao_id, _IBGE, _AGORA, 30, 2, "1.0.12",
        )
        assert emitida is not None
        licenca_id = emitida["licenca"]["licenca_id"]
        assert emitida["licenca"]["plano"] == "trial"
        assert emitida["instalacao"]["licenca_id"] == licenca_id
        assert repo.emitir_trial_se_elegivel(
            str(uuid.uuid4()), _IBGE, _AGORA, 30, 2, "1.0.12",
        ) is None

        convertida = repo.converter_trial(licenca_id, {
            "status": "ativa",
            "inicio_em": _AGORA,
            "expira_em": _AGORA + timedelta(days=365),
            "max_auditores": 5,
            "max_instalacoes_ativas": 1,
            "dias_offline": 7,
            "versao_minima": "1.0.0",
            "atualizada_em": _AGORA,
        })
        assert convertida is not None and convertida["plano"] == "contratado"
        assert repo.listar_municipios_trial()[0]["ativo"] is False
    finally:
        repo._engine.dispose()


def test_postgres_cria_trial_na_primeira_associacao_administrativa(banco_postgres):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    instalacao_id = str(uuid.uuid4())
    try:
        repo.configurar_municipio_trial({
            "codigo_ibge": _IBGE,
            "nome_municipio": "Salvador",
            "uf": "BA",
            "ativo": True,
            "max_instalacoes_trial": 1,
            "atualizado_em": _AGORA,
        })

        associada = repo.associar_trial_admin(
            instalacao_id, _IBGE, _AGORA, 30, 2, "1.0.12",
        )

        assert associada["licenca_criada"] is True
        assert associada["licenca"]["plano"] == "trial"
        assert associada["instalacao"]["licenca_id"] == associada["licenca"]["licenca_id"]
        inicio = datetime.fromisoformat(associada["licenca"]["inicio_em"])
        fim = datetime.fromisoformat(associada["licenca"]["expira_em"])
        assert fim - inicio == timedelta(days=30)
        with pytest.raises(ValueError, match="limite de instalações"):
            repo.associar_trial_admin(
                str(uuid.uuid4()), _IBGE, _AGORA, 30, 2, "1.0.12",
            )
    finally:
        repo._engine.dispose()


def test_postgres_paginas_do_painel_filtram_no_banco(banco_postgres):
    repo = RepositorioPostgres(banco_postgres())
    filtros = dict.fromkeys(("termo", "ibge", "licenca", "estado"), "")
    try:
        licenca = repo.criar_licenca(_licenca(limite_instalacoes=21))
        licenca_id = licenca["licenca_id"]
        repo.registrar_evento_licenca(licenca_id, "criada", "", _AGORA)
        repo.configurar_municipio_trial({
            "codigo_ibge": "3550308", "nome_municipio": "São Paulo", "uf": "SP",
            "ativo": True, "max_instalacoes_trial": 1, "atualizado_em": _AGORA,
        })
        repo.revogar_municipio("1302603")
        for n in range(21):
            instalacao_id = str(uuid.uuid4())
            quando = _AGORA + timedelta(seconds=n)
            repo.associar_instalacao(instalacao_id, licenca_id, "ativa", quando)
            repo.registrar_tentativa(instalacao_id, _IBGE, "1.0.12", "ativa", quando)
        vinculos = repo.pagina_painel("vinculos", 2, 10, {
            **filtros, "ibge": _IBGE, "licenca": licenca_id, "estado": "ativa",
        })
        assert vinculos["total"] == 21 and len(vinculos["itens"]) == 10
        assert datetime.fromisoformat(vinculos["itens"][0]["associada_em"]) == _AGORA + timedelta(seconds=10)
        assert vinculos["itens"][0]["nome_municipio"] == "Salvador"
        for secao, total in {
            "licencas": 1, "destinos": 2, "instalacoes": 21, "trial": 1,
            "revogados": 1, "consultas": 21, "historico": 1, "recuperacoes": 0,
        }.items():
            pagina = repo.pagina_painel(secao, 1, 10, {
                **filtros, "licenca": licenca_id if secao == "historico" else "",
            })
            assert pagina["total"] == total and len(pagina["itens"]) == min(10, total), secao
        assert repo.totais_painel() == {"instalacoes": 21, "ativas": 21, "municipios_revogados": 1}
        assert repo.pagina_painel("licencas", 1, 10, {**filtros, "termo": "%"})["total"] == 0
    finally:
        repo._engine.dispose()


def test_postgres_transfere_instalacao_ativa_para_licenca_de_outro_municipio(
    banco_postgres,
):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    anterior = repo.criar_licenca(_licenca())
    nova = repo.criar_licenca(_licenca(codigo_ibge="3550308", nome_municipio="São Paulo"))
    instalacao_id = str(uuid.uuid4())
    try:
        repo.associar_instalacao(instalacao_id, anterior["licenca_id"], "ativa", _AGORA)
        transferida = repo.associar_instalacao(
            instalacao_id, nova["licenca_id"], "ativa", _AGORA,
        )

        assert transferida["licenca_id"] == nova["licenca_id"]
        assert transferida["codigo_ibge"] == "3550308"
        assert repo.contar_instalacoes_ativas(anterior["licenca_id"]) == 0
        assert repo.contar_instalacoes_ativas(nova["licenca_id"]) == 1
    finally:
        repo._engine.dispose()


def test_postgres_concorrencia_nunca_ultrapassa_limite_de_instalacoes(banco_postgres):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    licenca = repo.criar_licenca(_licenca(limite_instalacoes=1))
    ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    barreira = threading.Barrier(2)

    def ativar(instalacao_id: str) -> str:
        barreira.wait(timeout=5)
        try:
            repo.associar_instalacao(instalacao_id, licenca["licenca_id"], "ativa", _AGORA)
            return "ativa"
        except ValueError as exc:
            assert "limite" in str(exc)
            return "recusada"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(ativar, ids))
        assert sorted(resultados) == ["ativa", "recusada"]
        assert repo.contar_instalacoes_ativas(licenca["licenca_id"]) == 1

        ativa = next(i for i in ids if repo.obter_instalacao(i))
        outra = next(i for i in ids if i != ativa)
        barreira = threading.Barrier(2)

        def trocar(instalacao_id: str, status: str) -> str:
            barreira.wait(timeout=5)
            try:
                repo.associar_instalacao(
                    instalacao_id, licenca["licenca_id"], status, _AGORA,
                )
                return status
            except ValueError:
                return "recusada"

        with ThreadPoolExecutor(max_workers=2) as executor:
            futuros = [
                executor.submit(trocar, ativa, "revogada"),
                executor.submit(trocar, outra, "ativa"),
            ]
            [f.result(timeout=10) for f in futuros]
        assert repo.contar_instalacoes_ativas(licenca["licenca_id"]) <= 1
    finally:
        repo._engine.dispose()


def test_postgres_consultas_e_relatorios_administrativos(banco_postgres):
    url = banco_postgres()
    repo = RepositorioPostgres(url)
    licenca = repo.criar_licenca(_licenca())
    instalacao_id = str(uuid.uuid4())
    repo.associar_instalacao(instalacao_id, licenca["licenca_id"], "ativa", _AGORA)
    repo.registrar_tentativa(instalacao_id, _IBGE, "1.0.12", "ativa", _AGORA)
    repo.registrar_evento_licenca(
        licenca["licenca_id"], "licenca_criada", json.dumps({"origem": "teste"}), _AGORA,
    )
    repo.registrar_auditoria_admin(
        "fred", "POST", "/admin/licencas", "200", "", _AGORA,
    )
    try:
        assert repo.listar_licencas()[0]["instalacoes_ativas"] == 1
        assert repo.listar_instalacoes()[0]["instalacao_id"] == instalacao_id
        assert repo.listar_instalacoes()[0]["ultima_versao_app"] == "1.0.12"
        assert repo.listar_tentativas()[0]["status"] == "ativa"
        assert repo.listar_tentativas()[0]["versao_app"] == "1.0.12"
        assert repo.listar_eventos_licenca(licenca["licenca_id"])[0]["acao"] == "licenca_criada"
        assert repo.listar_auditoria_admin()[0]["operador"] == "fred"
    finally:
        repo._engine.dispose()


def test_postgres_impede_emissao_recuperacao_concorrente(banco_postgres):
    repo = RepositorioPostgres(banco_postgres())
    agora = int(_AGORA.timestamp())
    registro = {
        "request_id": "pedido-postgres-concorrente",
        "request_digest": "a" * 64,
        "installation_id": str(uuid.uuid4()),
        "usuario_referencia": "usuario-opaco",
        "desafio_digest": "b" * 64,
        "versao_app": "1.0.6",
        "solicitado_em": agora,
        "solicitacao_expira_em": agora + 7200,
        "estado": "preparada",
        "operador_preparou": "oidc:operador",
        "aprovador": None,
        "emitido_por": None,
        "protocolo": "CHAMADO-PG-1",
        "justificativa": "Identidade confirmada por contato oficial cadastrado.",
        "metodo_verificacao": "contato_oficial_cadastrado",
        "canal_oficial_confirmado": True,
        "escalonamento_confirmado": False,
        "kid": None,
        "jti_digest": None,
        "token_digest": None,
        "emitido_em": None,
        "token_expira_em": None,
        "criado_em": agora,
        "atualizado_em": agora,
    }
    try:
        repo.preparar_recuperacao(registro)
        repo.aprovar_recuperacao(
            registro["request_id"], "oidc:aprovador", agora + 1, True,
        )

        def emitir(sufixo: str) -> str:
            try:
                repo.confirmar_emissao_recuperacao(
                    registro["request_id"], registro["request_digest"],
                    "oidc:aprovador", "recuperacao-teste-v2", (sufixo * 64)[:64],
                    (("f" + sufixo) * 32)[:64], agora + 2, agora + 902,
                )
                return "emitida"
            except RecuperacaoEstadoInvalido:
                return "recusada"

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(emitir, ["1", "2"]))
        assert sorted(resultados) == ["emitida", "recusada"]
        assert repo.obter_recuperacao(registro["request_id"])["estado"] == "emitida"
    finally:
        repo._engine.dispose()


def test_postgres_faz_rollback_da_migracao_que_falha(banco_postgres, monkeypatch):
    url = banco_postgres()
    engine = create_engine(url)
    falha = MigracaoSchema(999, "falha_controlada", (
        "CREATE TABLE tabela_que_deve_sumir (id INTEGER PRIMARY KEY)",
        "INSERT INTO tabela_inexistente (id) VALUES (1)",
    ))
    monkeypatch.setattr(
        migracoes_schema,
        "MIGRACOES",
        (*migracoes_schema.MIGRACOES, falha),
    )

    with pytest.raises(Exception):
        migracoes_schema.executar_migracoes(engine)

    with engine.connect() as con:
        tabela = con.execute(text(
            "SELECT to_regclass('public.tabela_que_deve_sumir')"
        )).scalar_one()
        versao = con.execute(text(
            "SELECT 1 FROM migracoes_schema WHERE versao=999"
        )).scalar_one_or_none()
    engine.dispose()
    assert tabela is None
    assert versao is None
