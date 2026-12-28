"""Tela interna (Gestor e Compras): ver, aprovar, recusar e acompanhar os pedidos dos gerentes
e resolver os itens novos pedidos."""
import pandas as pd
import streamlit as st
from sqlalchemy import text

import auth
import db
import ui

ROTULO = {"pendente": "Pendente", "aprovado": "Aprovado", "pedido_na_central": "Atender pela Central",
          "comprado": "Comprado", "entregue": "Entregue", "recusado": "Recusado", "cancelado": "Cancelado"}
TIPO = {"compra": "Pedido de compra", "retirada": "Retirada da Central"}
# de quais status cada ação pode partir (o banco só muda se o pedido ainda estiver num destes)
DE = {"aprovado": ["pendente"], "recusado": ["pendente", "aprovado"], "comprado": ["aprovado"],
      "entregue": ["aprovado", "comprado", "pedido_na_central"], "pedido_na_central": ["pendente", "aprovado"]}

SQL_PEDIDOS = """select s.id, s.tipo, s.status, s.observacao, s.resposta, s.criado_em, s.decidido_por,
       l.nome as unidade, l.recebe_via_central, coalesce(g.nome, '—') as gerente
  from solicitacoes s join locais l on l.id = s.local_id
  left join gerente_contatos g on g.id = s.gerente_id
 where (:st = 'todos' or s.status = :st)
   and (:tp = 'todos' or s.tipo = :tp)
   and (:loc = 0 or s.local_id = :loc)
 order by (s.status = 'pendente') desc, s.id desc limit 100"""

SQL_ITENS = """select i.id, coalesce(p.nome, n.nome) as item, (n.id is not null) as novo, n.status as status_novo,
       i.quantidade, i.unidade_compra, i.atendimento, i.qtd_atendida,
       case when i.produto_id is null then null else coalesce(v.saldo, 0)::float end as saldo
  from solicitacao_itens i
  join solicitacoes s on s.id = i.solicitacao_id
  left join produtos p on p.id = i.produto_id
  left join solicitacao_itens_novos n on n.id = i.item_novo_id
  left join vw_estoque_unidade v on v.unidade_id = s.local_id and v.produto_id = i.produto_id
 where i.solicitacao_id = :s order by i.id"""

SQL_SALVAR_ITEM = """update solicitacao_itens set atendimento = :a, qtd_atendida = :q
 where id = :i and solicitacao_id = :s"""

SQL_STATUS = """update solicitacoes set status = :st, resposta = coalesce(:r, resposta), decidido_por = :u,
       decidido_em = now(), atualizado_em = now()
 where id = :id and status = any(:de) returning id"""

SQL_ITENS_CENTRAL = "update solicitacao_itens set atendimento = 'central' where solicitacao_id = :s"

# Entrega pela Central: confere o saldo antes (com trava por unidade, para dois pedidos não levarem o mesmo material)
SQL_PEDIDO_LOCAL = "select local_id from solicitacoes where id = :id"
SQL_TRAVA = "select pg_advisory_xact_lock(:k)"
SQL_FALTA = """select coalesce(p.nome, '?') as item,
       (coalesce(i.qtd_atendida, i.quantidade) * case when lower(btrim(coalesce(i.unidade_compra, ''))) = lower(btrim(coalesce(p.unidade_compra, '')))
                                                      then p.fator_conversao else 1 end)::float as qtd,
       coalesce(v.saldo, 0)::float as saldo
  from solicitacao_itens i
  join solicitacoes s on s.id = i.solicitacao_id
  join produtos p on p.id = i.produto_id
  left join vw_estoque_unidade v on v.unidade_id = s.local_id and v.produto_id = i.produto_id
 where i.solicitacao_id = :s and i.atendimento = 'central'
   and coalesce(i.qtd_atendida, i.quantidade) * case when lower(btrim(coalesce(i.unidade_compra, ''))) = lower(btrim(coalesce(p.unidade_compra, '')))
                                                     then p.fator_conversao else 1 end > coalesce(v.saldo, 0)"""

SQL_NOVOS = """select n.id, n.nome, n.unidade, n.observacao, n.solicitacao_id, s.criado_em,
       l.nome as unidade_loc, coalesce(g.nome, '—') as gerente
  from solicitacao_itens_novos n join solicitacoes s on s.id = n.solicitacao_id
  join locais l on l.id = s.local_id left join gerente_contatos g on g.id = s.gerente_id
 where n.status = 'pendente' and s.status not in ('cancelado', 'recusado')
 order by n.id"""

SQL_LIGAR_NOVO = """update solicitacao_itens_novos set status = 'aprovado', produto_id = :p, decidido_em = now()
 where id = :n and status = 'pendente' returning id"""
SQL_LIGAR_ITENS = "update solicitacao_itens set produto_id = :p, item_novo_id = null where item_novo_id = :n"
SQL_RECUSAR_NOVO = """update solicitacao_itens_novos set status = 'recusado', decidido_em = now()
 where id = :n and status = 'pendente' returning id"""
SQL_NOVO_PROD = """insert into produtos (nome, categoria_id, unidade_medida, unidade_compra)
 values (:n, :c, :u, :u) returning id"""
SQL_COD_PROD = "update produtos set codigo = 'P' || lpad(id::text, 5, '0') where id = :id and codigo is null"
SQL_PRODUTOS = "select id, nome from produtos where ativo order by nome"

SQL_CONTAGEM = """select
  (select count(*) from solicitacoes where status = 'pendente') as pedidos,
  (select count(*) from solicitacao_itens_novos n join solicitacoes s on s.id = n.solicitacao_id
    where n.status = 'pendente' and s.status not in ('cancelado', 'recusado')) as novos"""


def contagem() -> int:
    """Para o menu: quantos pedidos pendentes + itens novos esperando decisão."""
    try:
        r = db.query_one(SQL_CONTAGEM)
        return int(r["pedidos"]) + int(r["novos"])
    except Exception:
        return 0


def _fmt(dt) -> str:
    return pd.to_datetime(dt, utc=True).tz_convert("America/Sao_Paulo").strftime("%d/%m/%Y %H:%M")


def _q(q) -> str:
    return f"{float(q):g}".replace(".", ",")


def _mudar_status(pid: int, novo: str, resposta: str | None, usuario: dict, central_itens: bool = False):
    """Devolve ("ok", None), ("mudou", None) ou ("falta", [textos]) quando falta saldo na Central."""
    with db.transacao() as conn:
        if novo == "entregue":
            loc = conn.execute(text(SQL_PEDIDO_LOCAL), {"id": pid}).scalar()
            if loc is not None:
                conn.execute(text(SQL_TRAVA), {"k": 9100000 + int(loc)})
                falta = conn.execute(text(SQL_FALTA), {"s": pid}).mappings().all()
                if falta:
                    return "falta", [f"{f['item']} (pede {_q(f['qtd'])}, saldo {_q(f['saldo'])})" for f in falta]
        ok = conn.execute(text(SQL_STATUS), {"st": novo, "r": resposta or None, "u": usuario["nome"],
                                             "id": pid, "de": DE[novo]}).first()
        if ok and central_itens:
            conn.execute(text(SQL_ITENS_CENTRAL), {"s": pid})
    if ok:
        db.registrar("pedido_" + novo, "solicitacoes", pid, f"por {usuario['nome']}")
        return "ok", None
    return "mudou", None


def _bloco_pedido(p, usuario: dict):
    pid = int(p["id"])
    itens = db.query(SQL_ITENS, {"s": pid})
    central_ok = bool(p["recebe_via_central"])
    aberto = p["status"] in ("pendente", "aprovado", "comprado", "pedido_na_central")

    st.caption(f"Gerente: **{p['gerente']}** · enviado em {_fmt(p['criado_em'])}"
               + (f" · decidido por {p['decidido_por']}" if p["decidido_por"] else ""))
    if p["observacao"]:
        st.write(f"Observação do gerente: {p['observacao']}")

    tab = pd.DataFrame({
        "_id": itens["id"].astype(int),
        "Item": itens["item"] + itens["novo"].map(lambda x: "  (ITEM NOVO)" if x else ""),
        "Pedido": itens["quantidade"].map(_q),
        "Unidade": itens["unidade_compra"],
        "Atendimento": itens["atendimento"].fillna("").map({"central": "Central", "compra": "Compra"}).fillna(""),
        "Qtd atendida": itens["qtd_atendida"],
        "Saldo na Central": itens["saldo"],
    })
    colunas = ["Item", "Pedido", "Unidade", "Atendimento", "Qtd atendida"] + (["Saldo na Central"] if central_ok else [])
    opcoes = ["", "Compra", "Central"] if central_ok else ["", "Compra"]
    ed = st.data_editor(
        tab, key=f"it_{pid}", hide_index=True, width="stretch",
        disabled=True if not aberto else ["Item", "Pedido", "Unidade", "Saldo na Central"],
        column_order=colunas,
        column_config={
            "Saldo na Central": st.column_config.NumberColumn("Saldo na Central", format="%g"),
            "Atendimento": st.column_config.SelectboxColumn("Atendimento", options=opcoes),
            "Qtd atendida": st.column_config.NumberColumn("Qtd atendida", min_value=0.0, step=1.0, format="%g"),
        })
    if aberto and st.button("Salvar itens", key=f"sv_{pid}"):
        n = 0
        for _, r in ed.iterrows():
            at = {"Central": "central", "Compra": "compra"}.get(r["Atendimento"])
            qa = None if pd.isna(r["Qtd atendida"]) else float(r["Qtd atendida"])
            db.execute(SQL_SALVAR_ITEM, {"a": at, "q": qa, "i": int(r["_id"]), "s": pid})
            n += 1
        db.registrar("pedido_itens_salvos", "solicitacoes", pid, f"{n} itens")
        st.success("Itens salvos.")

    if (itens["novo"] & (itens["status_novo"] == "pendente")).any():
        st.warning("Este pedido tem item novo aguardando decisão. Resolva na aba **Itens novos**.")
    if p["resposta"]:
        st.info(f"Resposta registrada: {p['resposta']}")
    if not aberto and p["status"] != "pendente":
        return

    resp = st.text_input("Resposta ao gerente (opcional)", key=f"rp_{pid}", max_chars=300)
    cols = st.columns(4)
    acoes = []
    if p["status"] == "pendente":
        acoes.append(("Aprovar", "aprovado", False, "primary"))
        if central_ok and p["tipo"] == "compra":
            acoes.append(("Atender pela Central", "pedido_na_central", True, "secondary"))
        acoes.append(("Recusar", "recusado", False, "secondary"))
    elif p["status"] == "aprovado":
        if p["tipo"] == "compra":
            acoes.append(("Marcar como comprado", "comprado", False, "primary"))
        acoes.append(("Marcar como entregue" if p["tipo"] == "compra" else "Marcar como retirado",
                      "entregue", False, "primary" if p["tipo"] == "retirada" else "secondary"))
        acoes.append(("Recusar", "recusado", False, "secondary"))
    elif p["status"] in ("comprado", "pedido_na_central"):
        acoes.append(("Marcar como entregue", "entregue", False, "primary"))
    for i, (rot, novo, central, tipo_btn) in enumerate(acoes):
        if cols[i % 4].button(rot, key=f"ac_{pid}_{novo}", type=tipo_btn):
            if novo == "recusado" and not resp.strip():
                st.error("Para recusar, escreva a resposta ao gerente.")
            else:
                res, det = _mudar_status(pid, novo, resp.strip(), usuario, central_itens=central)
                if res == "ok":
                    st.rerun()
                elif res == "falta":
                    st.error("Não há saldo suficiente na Central para entregar: " + "; ".join(det) +
                             ". Ajuste a **Qtd atendida** e salve, corrija o estoque (menu Estoque) ou "
                             "troque o atendimento do item para Compra.")
                else:
                    st.error("O pedido mudou de situação (outro usuário ou cancelado). Atualize a página.")


def _aba_pedidos(usuario: dict):
    locs = db.locais(incluir_central=False)
    c1, c2, c3 = st.columns(3)
    st_f = c1.selectbox("Situação", ["pendente", "aprovado", "pedido_na_central", "comprado", "entregue",
                                     "recusado", "cancelado", "todos"],
                        format_func=lambda x: "Todas" if x == "todos" else ROTULO[x])
    tp_f = c2.selectbox("Tipo", ["todos", "compra", "retirada"],
                        format_func=lambda x: "Todos" if x == "todos" else TIPO[x])
    un_f = c3.selectbox("Unidade", ["Todas"] + locs["nome"].tolist())
    loc_id = 0 if un_f == "Todas" else int(locs.loc[locs["nome"] == un_f, "id"].iloc[0])

    ped = db.query(SQL_PEDIDOS, {"st": st_f, "tp": tp_f, "loc": loc_id})
    if ped.empty:
        st.info("Nenhum pedido com esses filtros.")
        return
    st.caption(f"{len(ped)} pedido(s)")
    for _, p in ped.iterrows():
        titulo = (f"#{p['id']} · {TIPO[p['tipo']]} · {p['unidade']} · {_fmt(p['criado_em'])} · "
                  f"{ROTULO.get(p['status'], p['status'])}")
        with st.expander(titulo, expanded=(p["status"] == "pendente" and len(ped) <= 3)):
            _bloco_pedido(p, usuario)


def _aba_novos(usuario: dict):
    nov = db.query(SQL_NOVOS)
    if nov.empty:
        st.info("Nenhum item novo aguardando decisão.")
        return
    prods = db.query(SQL_PRODUTOS)
    cats = db.categorias()
    for _, n in nov.iterrows():
        nid = int(n["id"])
        with st.container(border=True):
            st.markdown(f"**{n['nome']}** · {n['unidade'] or '—'}")
            st.caption(f"Pedido #{n['solicitacao_id']} · {n['unidade_loc']} · {n['gerente']} · {_fmt(n['criado_em'])}"
                       + (f" · Obs.: {n['observacao']}" if n["observacao"] else ""))
            a, b = st.columns(2)
            with a:
                alvo = st.selectbox("Já existe no catálogo? Ligar a:", ["— escolha —"] + prods["nome"].tolist(),
                                    key=f"lig_{nid}")
                if st.button("Ligar ao produto escolhido", key=f"ligb_{nid}", disabled=alvo == "— escolha —"):
                    pid = int(prods.loc[prods["nome"] == alvo, "id"].iloc[0])
                    with db.transacao() as conn:
                        ok = conn.execute(text(SQL_LIGAR_NOVO), {"p": pid, "n": nid}).first()
                        if ok:
                            conn.execute(text(SQL_LIGAR_ITENS), {"p": pid, "n": nid})
                    db.registrar("item_novo_ligado", "solicitacao_itens_novos", nid, f"produto {pid}")
                    st.rerun()
            with b:
                nome = st.text_input("Ou criar produto novo com o nome", value=str(n["nome"]).upper(),
                                     key=f"nm_{nid}", max_chars=150)
                cat = st.selectbox("Categoria", cats["nome"].tolist(), key=f"ct_{nid}")
                un = st.selectbox("Unidade", ui.UNIDADES_MEDIDA,
                                  index=ui.UNIDADES_MEDIDA.index(n["unidade"]) if n["unidade"] in ui.UNIDADES_MEDIDA else 0,
                                  key=f"un_{nid}")
                if st.button("Criar produto e ligar", key=f"crb_{nid}"):
                    try:
                        with db.transacao() as conn:
                            cid = int(cats.loc[cats["nome"] == cat, "id"].iloc[0])
                            pid = conn.execute(text(SQL_NOVO_PROD), {"n": nome.strip(), "c": cid, "u": un}).scalar()
                            conn.execute(text(SQL_COD_PROD), {"id": pid})
                            ok = conn.execute(text(SQL_LIGAR_NOVO), {"p": pid, "n": nid}).first()
                            if ok:
                                conn.execute(text(SQL_LIGAR_ITENS), {"p": pid, "n": nid})
                        db.registrar("item_novo_criado", "produtos", int(pid), nome.strip())
                        st.rerun()
                    except Exception:
                        st.error("Não foi possível criar (talvez já exista um produto com esse nome). "
                                 "Use 'Ligar ao produto escolhido'.")
            if st.button("Recusar este item novo", key=f"rec_{nid}"):
                db.execute(SQL_RECUSAR_NOVO, {"n": nid})
                db.registrar("item_novo_recusado", "solicitacao_itens_novos", nid, None)
                st.rerun()


def render():
    u = auth.usuario_atual()
    if u["perfil"] not in ("gestor", "compras"):
        ui.sem_permissao()
    st.title("Pedidos dos gerentes")
    try:
        _c = db.query("select status, count(*) as n from solicitacoes group by 1")
        _n = dict(zip(_c["status"], _c["n"]))
        _p, _and = int(_n.get("pendente", 0)), sum(int(_n.get(k, 0)) for k in ("aprovado", "pedido_na_central", "comprado"))
        ui.cartoes([("Pedidos pendentes", _p, "aguardando decisão", "alerta" if _p else "ok"),
                    ("Em andamento", _and, "aprovados, em compra ou na Central"),
                    ("Pedidos entregues", int(_n.get("entregue", 0)), "retirados pelos gerentes", "ok"),
                    ("Pedidos recusados", int(_n.get("recusado", 0)) + int(_n.get("cancelado", 0)), "recusados ou cancelados")])
    except Exception:
        pass
    n_novos = db.query_one(SQL_CONTAGEM)["novos"]
    aba1, aba2 = st.tabs(["Pedidos", f"Itens novos ({int(n_novos)})"])
    with aba1:
        _aba_pedidos(u)
    with aba2:
        _aba_novos(u)
