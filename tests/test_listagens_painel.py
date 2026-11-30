from datetime import datetime, timedelta, timezone
from uuid import UUID

from app import municipios
from tests.conftest import ADMIN


_HEADERS = {"Authorization": f"Bearer {ADMIN}"}
_AGORA = datetime(2026, 9, 18, 12, tzinfo=timezone.utc)
_BASE = "/admin/painel/listas/"


def _id(numero):
    return str(UUID(int=(4 << 76) | (2 << 62) | numero))


def _licenca(repo, numero, ibge, nome, status):
    return repo.criar_licenca({
        "licenca_id": _id(numero), "nome_municipio": nome, "codigo_ibge": ibge,
        "status": status, "inicio_em": _AGORA.isoformat(),
        "expira_em": (_AGORA + timedelta(days=30)).isoformat(),
        "max_auditores": 5, "max_instalacoes_ativas": 1000, "dias_offline": 7,
        "versao_minima": "1.0.0", "criada_em": _AGORA.isoformat(),
        "atualizada_em": _AGORA.isoformat(),
    })


def test_listagens_autenticadas_limitam_o_payload_e_filtram_antes_de_paginar(cliente, monkeypatch):
    c, _, main = cliente
    repo = main.estado.repo
    l1 = _licenca(repo, 1, "2927408", "Salvador", "ativa")
    l2 = _licenca(repo, 2, "3550308", "São Paulo", "suspensa")
    for n in range(100, 225):
        licenca = l1 if n < 200 else l2
        estado = "contingencia" if n % 2 else "ativa"
        repo.associar_instalacao(_id(n), licenca["licenca_id"], estado, _AGORA + timedelta(seconds=n))
    repo.autorizar(_id(300), "2927408", None)

    def carga_integral():
        raise AssertionError("o painel não usa a listagem integral")

    monkeypatch.setattr(repo, "listar_instalacoes", carga_integral)
    monkeypatch.setattr(repo, "listar_licencas", carga_integral)
    assert c.get(_BASE + "instalacoes").status_code == 401
    inicio = c.get(_BASE + "instalacoes", headers=_HEADERS).json()
    assert inicio["total"] == 126 and len(inicio["itens"]) == 10
    ultima = c.get(_BASE + "instalacoes?pagina=900&por_pagina=50", headers=_HEADERS).json()
    assert ultima["pagina"] == 3 and len(ultima["itens"]) == 26
    vinculos = c.get(_BASE + "vinculos", params={
        "ibge": l1["codigo_ibge"], "licenca": l1["licenca_id"], "estado_instalacao": "contingencia",
        "por_pagina": 25, "pagina": 2,
    }, headers=_HEADERS).json()
    assert vinculos["total"] == 50 and len(vinculos["itens"]) == 25
    assert all(i["licenca_id"] == l1["licenca_id"] and i["status_instalacao"] == "contingencia"
               for i in vinculos["itens"])
    assert vinculos["itens"][0]["instalacao_id"] == _id(149)
    assert c.get(_BASE + "instalacoes?por_pagina=51", headers=_HEADERS).status_code == 400


def test_destinos_incluem_trial_sem_instalacao_e_detalhe_identifica_licenca_exata(cliente):
    c, _, main = cliente
    repo = main.estado.repo
    _licenca(repo, 1, "3550308", "São Paulo", "revogada")
    atual = _licenca(repo, 2, "3550308", "São Paulo", "pendente")
    for codigo in ("2927408", "3550308"):
        local = municipios.buscar(codigo, 1)[0]
        repo.configurar_municipio_trial({
            "codigo_ibge": codigo, "nome_municipio": local["nome"], "uf": local["uf"],
            "ativo": True, "max_instalacoes_trial": 1, "atualizado_em": _AGORA,
        })
    destinos = c.get(_BASE + "destinos", headers=_HEADERS).json()
    assert {i["licenca_id"] for i in destinos["itens"]} == {_id(1), _id(2), "trial:2927408"}
    detalhe = c.get(_BASE + "licencas", params={"licenca": atual["licenca_id"]}, headers=_HEADERS)
    assert [i["licenca_id"] for i in detalhe.json()["itens"]] == [atual["licenca_id"]]
    repo.associar_instalacao(_id(3), atual["licenca_id"], "ativa", _AGORA)
    contexto = c.get(f"/admin/painel/instalacao/{_id(3)}", headers=_HEADERS).json()
    assert contexto["licenca"]["licenca_id"] == atual["licenca_id"]


def test_consultas_preservam_janela_de_100_em_paginas(cliente):
    c, _, main = cliente
    repo = main.estado.repo
    for n in range(125):
        repo.registrar_tentativa(_id(n), "2927408", "1.0.12", "ativa", _AGORA + timedelta(seconds=n))
    p = c.get(_BASE + "consultas?pagina=4&por_pagina=25", headers=_HEADERS).json()
    assert p["total"] == 100
    assert len(p["itens"]) == 25
    assert p["itens"][-1]["instalacao_id"] == _id(25)
    legado = c.get("/admin/tentativas?limite=100", headers=_HEADERS).json()
    assert len(legado["tentativas"]) == 100
