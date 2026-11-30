"""Consultas paginadas exclusivas do painel administrativo."""

from datetime import datetime, timezone


def _posicao(total, pagina, tamanho):
    pagina = min(pagina, max(1, (total + tamanho - 1) // tamanho))
    return pagina, (pagina - 1) * tamanho


def _resposta(itens, total, pagina, tamanho):
    return {"ok": True, "itens": itens, "total": total,
            "pagina": pagina, "por_pagina": tamanho}


def _data(valor):
    return datetime.fromisoformat(str(valor)) if valor else datetime.min.replace(tzinfo=timezone.utc)


def pagina_memoria(repo, secao, pagina, tamanho, filtros):
    termo, ibge, licenca, estado = (filtros[k] for k in ("termo", "ibge", "licenca", "estado"))
    with repo._lock:
        if secao in {"licencas", "destinos"}:
            licencas = repo._licencas.values()
            itens = [dict(l) for l in licencas]
            if secao == "destinos":
                abertos = {l["codigo_ibge"] for l in itens
                           if l["status"] in ("ativa", "pendente", "suspensa")}
                itens.extend({
                    "licenca_id": "trial:" + m["codigo_ibge"], "codigo_ibge": m["codigo_ibge"],
                    "nome_municipio": m["nome_municipio"], "plano": "trial",
                    "status": None,
                } for m in repo._municipios_trial.values()
                    if m["ativo"] and m["codigo_ibge"] not in abertos)
            itens = [l for l in itens if (not ibge or l["codigo_ibge"] == ibge)
                     and (not licenca or l["licenca_id"] == licenca)]
            if termo:
                itens = [l for l in itens if any(termo in str(l.get(k) or "").lower()
                        for k in ("licenca_id", "nome_municipio", "codigo_ibge"))]
            itens.sort(key=lambda l: (l.get("nome_municipio") or "", l["licenca_id"]))
        elif secao in {"instalacoes", "vinculos"}:
            itens = [i for i in repo._inst.values()
                     if (secao != "vinculos" or i.get("licenca_id"))
                     and (not ibge or i["codigo_ibge"] == ibge)
                     and (not licenca or i.get("licenca_id") == licenca)
                     and (not estado or estado == (i.get("status_instalacao") or
                          ("revogada" if i["revogada"] else "ativa")))
                     and (not termo or termo in i["instalacao_id"].lower()
                          or termo in i["codigo_ibge"])]
            campo = "associada_em" if secao == "vinculos" else "criada_em"
            itens.sort(key=lambda i: (_data(i.get(campo)), i["instalacao_id"]),
                       reverse=secao == "vinculos")
        elif secao == "trial":
            itens = repo.listar_municipios_trial()
        elif secao == "revogados":
            itens = [{"codigo_ibge": codigo} for codigo in repo.listar_municipios_revogados()]
        elif secao == "consultas":
            itens = repo.listar_tentativas(100)
        elif secao == "historico":
            itens = repo.listar_eventos_licenca(licenca, 100)
        elif secao == "recuperacoes":
            itens = repo.listar_recuperacoes(100, estado)
        else:
            raise ValueError("listagem desconhecida")
        total = len(itens)
        pagina, inicio = _posicao(total, pagina, tamanho)
        itens = [dict(i) for i in itens[inicio:inicio + tamanho]]
        for item in itens:
            if secao == "licencas":
                item["instalacoes_ativas"] = repo.contar_instalacoes_ativas(item["licenca_id"])
            elif secao in {"instalacoes", "vinculos"}:
                l = repo._licencas.get(item.get("licenca_id"), {})
                item.update(nome_municipio=l.get("nome_municipio"), plano=l.get("plano"))
            elif secao == "trial":
                item["instalacoes"] = sum(i["codigo_ibge"] == item["codigo_ibge"]
                                          for i in repo._inst.values())
        return _resposta(itens, total, pagina, tamanho)


def pagina_postgres(repo, secao, pagina, tamanho, filtros):
    from sqlalchemy import text

    filtros = dict(filtros)
    # As buscas são por substring literal. '%' e '_' não são curingas.
    filtros["termo"] = "%" + filtros["termo"].replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
    fonte, ordem, campos = _consulta(secao)
    extra = ""
    if secao == "trial":
        # Conta instalações por município em uma única passagem, mesmo com 50 municípios na página.
        extra = """LEFT JOIN (SELECT codigo_ibge, count(*) AS instalacoes
            FROM instalacoes GROUP BY codigo_ibge) totais USING (codigo_ibge)"""
    with repo._engine.connect() as con:
        total = con.execute(text(f"SELECT count(*) FROM ({fonte}) dados"), filtros).scalar_one()
        pagina, inicio = _posicao(total, pagina, tamanho)
        rows = con.execute(text(
            f"SELECT {campos} FROM ({fonte} ORDER BY {ordem} "
            f"LIMIT :tamanho OFFSET :inicio) p {extra} ORDER BY {ordem}"
        ), {**filtros, "tamanho": tamanho, "inicio": inicio}).mappings()
        itens = [repo._datas_iso(dict(r)) for r in rows]
    return _resposta(itens, total, pagina, tamanho)


def _consulta(secao):
    if secao in {"licencas", "destinos"}:
        fonte = "licencas"
        campos = """p.*, (SELECT count(*) FROM instalacoes i
            WHERE i.licenca_id=p.licenca_id AND i.status_instalacao='ativa') AS instalacoes_ativas"""
        if secao == "destinos":
            fonte = """(SELECT licenca_id, codigo_ibge, nome_municipio, plano, status FROM licencas
                UNION ALL
                SELECT 'trial:' || m.codigo_ibge, m.codigo_ibge, m.nome_municipio, 'trial', NULL
                FROM municipios_trial m WHERE m.ativo AND NOT EXISTS (
                    SELECT 1 FROM licencas l WHERE l.codigo_ibge=m.codigo_ibge
                    AND l.status IN ('ativa','pendente','suspensa'))) destinos"""
            campos = "p.*"
        sql = f"""SELECT * FROM {fonte} WHERE (:ibge='' OR codigo_ibge=:ibge)
            AND (:licenca='' OR licenca_id=:licenca)
            AND (lower(COALESCE(nome_municipio, '')) LIKE :termo ESCAPE '!' OR
                 codigo_ibge LIKE :termo ESCAPE '!' OR licenca_id LIKE :termo ESCAPE '!')"""
        return sql, "nome_municipio, licenca_id", campos
    if secao in {"instalacoes", "vinculos"}:
        sql = """SELECT i.* FROM instalacoes i
            WHERE (:ibge='' OR i.codigo_ibge=:ibge)
            AND (:licenca='' OR i.licenca_id=:licenca)
            AND (:estado='' OR COALESCE(i.status_instalacao,
                CASE WHEN i.revogada THEN 'revogada' ELSE 'ativa' END)=:estado)
            AND (lower(i.instalacao_id) LIKE :termo ESCAPE '!' OR i.codigo_ibge LIKE :termo ESCAPE '!')"""
        ordem = "criada_em, instalacao_id"
        if secao == "vinculos":
            sql += " AND i.licenca_id IS NOT NULL"
            ordem = "associada_em DESC NULLS LAST, instalacao_id DESC"
        campos = """p.*, (SELECT nome_municipio FROM licencas l WHERE l.licenca_id=p.licenca_id)
            AS nome_municipio, (SELECT plano FROM licencas l WHERE l.licenca_id=p.licenca_id) AS plano"""
        return sql, ordem, campos
    if secao == "trial":
        return ("SELECT * FROM municipios_trial", "nome_municipio, codigo_ibge",
                "p.*, COALESCE(totais.instalacoes, 0) AS instalacoes")
    if secao == "revogados":
        return "SELECT codigo_ibge FROM municipios_revogados", "codigo_ibge", "p.*"
    if secao == "consultas":
        return ("SELECT * FROM (SELECT id, instalacao_id, codigo_ibge, versao_app, status, quando "
                "FROM tentativas ORDER BY quando DESC, id DESC LIMIT 100) recentes",
                "quando DESC, id DESC", "p.instalacao_id, p.codigo_ibge, p.versao_app, p.status, p.quando")
    if secao == "historico":
        return ("SELECT * FROM (SELECT * FROM eventos_licenca WHERE licenca_id=:licenca "
                "ORDER BY quando DESC, id DESC LIMIT 100) recentes",
                "quando DESC, id DESC", "p.licenca_id, p.acao, p.detalhes, p.quando")
    if secao == "recuperacoes":
        return ("SELECT * FROM (SELECT * FROM recuperacoes_senha WHERE (:estado='' OR estado=:estado) "
                "ORDER BY atualizado_em DESC, request_id LIMIT 100) recentes",
                "atualizado_em DESC, request_id", "p.*")
    raise ValueError("listagem desconhecida")
