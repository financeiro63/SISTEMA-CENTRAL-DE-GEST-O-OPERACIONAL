"""Tela interna (Gestor e Compras): estoque das unidades que retiram material da Central
(712 Norte, 702 Sul, 610 Sul).

Saldo = contagem inicial + entradas pelas NFs da unidade - retiradas entregues +/- ajustes.
O cálculo fica na visão vw_estoque_unidade (banco); aqui só se mostra e se registram contagem e ajuste.
"""
import hashlib

import pandas as pd
import streamlit as st
from sqlalchemy import text

import auth
import db
import ui

SQL_UNIDADES = """select id, nome from locais
 where ativo and tipo = 'unidade' and recebe_via_central order by nome"""

SQL_INICIO = """select min(data_contagem) as d0, count(distinct produto_id) as itens
  from estoque_contagens where unidade_id = :u"""

SQL_SALDO = """select p.id, coalesce(p.codigo, '') as codigo, p.nome,
       coalesce(c.nome, 'Sem categoria') as categoria, p.unidade_medida as unidade,
       v.contagem::float as contagem, v.entradas::float as entradas, v.retiradas::float as retiradas,
       v.ajustes::float as ajustes, v.saldo::float as saldo, v.reservado::float as reservado,
       (v.saldo - v.reservado)::float as disponivel, p.estoque_minimo::float as minimo
  from vw_estoque_unidade v
  join produtos p on p.id = v.produto_id
  left join categorias c on c.id = p.categoria_id
 where v.unidade_id = :u order by p.nome"""

SQL_SEM_PRODUTO = """select count(*) as n from nfe_itens i join nfe n on n.id = i.nfe_id
 where n.unidade_id = :u and n.tipo = 'produto' and i.produto_id is null
   and n.data_emissao > (select min(data_contagem) from estoque_contagens where unidade_id = :u)"""

SQL_PRODS_CONTAGEM = """select p.id, coalesce(p.codigo, '') as codigo, p.nome,
       coalesce(c.nome, 'Sem categoria') as categoria, p.unidade_medida as unidade,
       v.saldo::float as saldo_atual
  from produtos p
  left join categorias c on c.id = p.categoria_id
  left join vw_estoque_unidade v on v.produto_id = p.id and v.unidade_id = :u
 where p.ativo order by p.nome"""

SQL_INS_CONTAGEM = """insert into estoque_contagens (unidade_id, produto_id, data_contagem, quantidade, criado_por)
 values (:u, :p, :d, :q, :por)
 on conflict (unidade_id, produto_id, data_contagem)
 do update set quantidade = excluded.quantidade, criado_por = excluded.criado_por, criado_em = now()"""

SQL_REF = """select coalesce(
         (select max(data_contagem) from estoque_contagens where unidade_id = :u and produto_id = :p),
         (select min(data_contagem) from estoque_contagens where unidade_id = :u)) as ref"""

SQL_INS_AJUSTE = """insert into estoque_ajustes (unidade_id, produto_id, data_ajuste, quantidade, motivo, criado_por)
 values (:u, :p, :d, :q, :m, :por) returning id"""

SQL_HIST = """select * from (
    select c.data_contagem as data, 'Contagem' as tipo, p.nome as produto, c.quantidade::float as quantidade,
           'Contagem física' as origem
      from estoque_contagens c join produtos p on p.id = c.produto_id where c.unidade_id = :u
    union all
    select n.data_emissao, 'Entrada (NF)', coalesce(p.nome, i.descricao), i.quantidade::float,
           'NF ' || n.numero || ' · em ' || coalesce(i.unidade_nf, '')
      from nfe_itens i join nfe n on n.id = i.nfe_id left join produtos p on p.id = i.produto_id
     where n.unidade_id = :u and n.tipo = 'produto'
       and n.data_emissao > (select min(data_contagem) from estoque_contagens where unidade_id = :u)
    union all
    select (s.atualizado_em at time zone 'America/Sao_Paulo')::date, 'Retirada', p.nome,
           -coalesce(i.qtd_atendida, i.quantidade)::float, 'Pedido nº ' || s.id
      from solicitacao_itens i join solicitacoes s on s.id = i.solicitacao_id
      join produtos p on p.id = i.produto_id
     where s.local_id = :u and s.status = 'entregue' and i.atendimento = 'central'
    union all
    select a.data_ajuste, 'Ajuste', p.nome, a.quantidade::float,
           a.motivo || ' (' || coalesce(a.criado_por, '—') || ')'
      from estoque_ajustes a join produtos p on p.id = a.produto_id where a.unidade_id = :u
) h
 where (:b = '' or lower(h.produto) like '%' || lower(:b) || '%')
 order by h.data desc, h.tipo limit 500"""


def _hoje():
    return pd.Timestamp.now(tz="America/Sao_Paulo").date()


def _q(v) -> str:
    return f"{float(v):g}".replace(".", ",")


def _situacao(r) -> str:
    if r["saldo"] < 0:
        return "Conferir (negativo)"
    if r["saldo"] == 0:
        return "Zerado"
    if r["minimo"] > 0 and r["saldo"] <= r["minimo"]:
        return "Baixo"
    return "OK"


def _aba_saldo(uid: int, nome: str):
    ini = db.query_one(SQL_INICIO, {"u": uid})
    if not ini or ini["d0"] is None:
        st.info("O estoque desta unidade ainda não foi iniciado. Faça a **contagem inicial** na aba Contagem.")
        return
    st.caption(f"Controle iniciado em **{ini['d0']:%d/%m/%Y}**. Saldo = contagem + entradas pelas NFs "
               "− retiradas entregues ± ajustes. Entradas e retiradas só contam depois da data da contagem do item.")
    df = db.query(SQL_SALDO, {"u": uid})
    if df.empty:
        st.info("Nenhum item no estoque ainda.")
        return
    df["situacao"] = df.apply(_situacao, axis=1)

    sem = db.query_one(SQL_SEM_PRODUTO, {"u": uid})["n"]
    if sem:
        st.warning(f"{int(sem)} item(ns) de NF desta unidade estão **sem produto vinculado** e não entram no saldo. "
                   "Vincule o produto em Notas Fiscais.")

    a, b, c, d = st.columns(4)
    with a:
        ui.card("Itens com saldo", int((df["saldo"] > 0).sum()))
    with b:
        n_b = int((df["situacao"] == "Baixo").sum())
        ui.card("Estoque baixo", n_b, "no mínimo ou abaixo", "alerta" if n_b else "")
    with c:
        n_z = int((df["situacao"] == "Zerado").sum())
        ui.card("Zerados", n_z)
    with d:
        n_n = int((df["situacao"] == "Conferir (negativo)").sum())
        ui.card("Saldo negativo", n_n, "conferir contagem ou NF", "alerta" if n_n else "")

    f1, f2, f3 = st.columns([3, 2, 2])
    busca = f1.text_input("Buscar produto", key=f"sd_busca_{uid}", placeholder="Ex.: cloro, papel, saco...")
    cats = ["Todas as categorias"] + sorted(df["categoria"].unique().tolist())
    cat = f2.selectbox("Categoria", cats, key=f"sd_cat_{uid}")
    mostrar = f3.selectbox("Mostrar", ["Com saldo", "Todos", "Baixo ou zerado", "Conferir (negativo)"],
                           key=f"sd_mostrar_{uid}")
    vis = df
    if busca.strip():
        vis = vis[vis["nome"].str.contains(busca.strip(), case=False, regex=False)]
    if cat != "Todas as categorias":
        vis = vis[vis["categoria"] == cat]
    if mostrar == "Com saldo":
        vis = vis[vis["saldo"] > 0]
    elif mostrar == "Baixo ou zerado":
        vis = vis[vis["situacao"].isin(["Baixo", "Zerado"])]
    elif mostrar == "Conferir (negativo)":
        vis = vis[vis["situacao"] == "Conferir (negativo)"]

    st.write(f"{len(vis)} item(ns)")
    mostra = vis.rename(columns={
        "codigo": "Código", "nome": "Produto", "categoria": "Categoria", "unidade": "Un.",
        "contagem": "Contagem", "entradas": "Entradas (NF)", "retiradas": "Retiradas",
        "ajustes": "Ajustes", "saldo": "Saldo", "reservado": "Reservado", "disponivel": "Disponível",
        "minimo": "Mínimo", "situacao": "Situação"})
    cols = ["Código", "Produto", "Categoria", "Un.", "Contagem", "Entradas (NF)", "Retiradas", "Ajustes",
            "Saldo", "Reservado", "Disponível", "Mínimo", "Situação"]
    nums = {k: st.column_config.NumberColumn(k, format="%g") for k in
            ["Contagem", "Entradas (NF)", "Retiradas", "Ajustes", "Saldo", "Reservado", "Disponível", "Mínimo"]}
    st.dataframe(mostra[cols], hide_index=True, width="stretch", height=480, column_config=nums)
    st.caption("**Reservado** = pedidos de retirada ainda não entregues. **Disponível** = saldo − reservado. "
               "Quantidades na unidade de medida do produto.")
    csv = mostra[cols].to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig")
    st.download_button("Baixar esta lista (CSV)", csv, file_name=f"estoque_{nome.replace(' ', '_')}.csv",
                       mime="text/csv", key=f"sd_csv_{uid}")


def _aba_contagem(uid: int, nome: str, usuario: dict):
    ss = st.session_state
    kc, kv = f"_cont_{uid}", f"_cver_{uid}"
    ss.setdefault(kc, {})
    cont: dict = ss[kc]
    msg = ss.pop(f"_cmsg_{uid}", None)
    if msg:
        st.success(msg)

    ini = db.query_one(SQL_INICIO, {"u": uid})
    d0 = ini["d0"] if ini else None
    if d0 is None:
        st.info("**Contagem inicial.** Conte o material da unidade que está guardado na Central e informe a "
                "quantidade de cada item. Itens deixados em branco começam com saldo zero. Faça a contagem "
                "com o estoque parado: NFs e retiradas do **mesmo dia** são consideradas já contadas.")
    else:
        st.warning(f"A unidade já tem contagem (início em {d0:%d/%m/%Y}). Os itens que você preencher aqui "
                   "**substituem o saldo calculado** a partir da data informada. Itens em branco não mudam.")

    hoje = _hoje()
    data = st.date_input("Data da contagem", value=hoje, max_value=hoje, key=f"cdata_{uid}", format="DD/MM/YYYY")

    prods = db.query(SQL_PRODS_CONTAGEM, {"u": uid})
    c1, c2 = st.columns([3, 2])
    busca = c1.text_input("Buscar produto", key=f"cbusca_{uid}", placeholder="Ex.: cloro, papel, saco...")
    cats = ["Todas as categorias"] + sorted(prods["categoria"].unique().tolist())
    cat = c2.selectbox("Categoria", cats, key=f"ccat_{uid}")
    vis = prods
    if busca.strip():
        vis = vis[vis["nome"].str.contains(busca.strip(), case=False, regex=False)]
    if cat != "Todas as categorias":
        vis = vis[vis["categoria"] == cat]

    lista = prods.rename(columns={"codigo": "codigo", "nome": "produto"})[["codigo", "produto", "categoria", "unidade"]]
    lista["contado"] = ""
    st.download_button("Baixar lista para imprimir e contar (CSV)",
                       lista.to_csv(sep=";", index=False).encode("utf-8-sig"),
                       file_name=f"lista_contagem_{nome.replace(' ', '_')}.csv", mime="text/csv",
                       key=f"clista_{uid}")

    st.write(f"{len(vis)} produto(s) listado(s) · {len(cont)} item(ns) já preenchido(s)")
    ed = pd.DataFrame({
        "_id": vis["id"].astype(int),
        "Produto": vis["nome"],
        "Categoria": vis["categoria"],
        "Un.": vis["unidade"],
        "Saldo atual": vis["saldo_atual"],
        "Quantidade contada": [cont.get(int(i)) for i in vis["id"]],
    }).reset_index(drop=True)
    chave = f"ced_{uid}_" + hashlib.md5(f"{busca}|{cat}|{ss.get(kv, 0)}".encode()).hexdigest()[:10]
    res = st.data_editor(
        ed, key=chave, hide_index=True, height=430, width="stretch",
        disabled=["Produto", "Categoria", "Un.", "Saldo atual"],
        column_order=["Produto", "Categoria", "Un.", "Saldo atual", "Quantidade contada"],
        column_config={
            "Saldo atual": st.column_config.NumberColumn("Saldo atual", format="%g"),
            "Quantidade contada": st.column_config.NumberColumn("Quantidade contada", min_value=0.0,
                                                                max_value=1000000.0, step=1.0, format="%g"),
        },
    )
    for _, r in res.iterrows():
        pid, q = int(r["_id"]), r["Quantidade contada"]
        if pd.notna(q) and q >= 0:
            cont[pid] = float(q)
        else:
            cont.pop(pid, None)

    ok = st.checkbox("Confirmo que são quantidades contadas fisicamente e conferidas", key=f"cok_{uid}")
    if st.button("Salvar contagem", type="primary", disabled=not (cont and ok), key=f"csv_{uid}"):
        if d0 is not None and data < d0:
            st.error(f"A data não pode ser anterior ao início do controle ({d0:%d/%m/%Y}).")
            return
        try:
            with db.transacao() as conn:
                for pid, q in cont.items():
                    conn.execute(text(SQL_INS_CONTAGEM), {"u": uid, "p": int(pid), "d": data, "q": float(q),
                                                          "por": usuario["nome"]})
        except Exception:
            st.error("Não foi possível salvar a contagem. Nada foi gravado. Tente de novo.")
            return
        db.registrar("estoque_contagem", "estoque_contagens", uid,
                     f"{nome} · {len(cont)} itens · data {data:%d/%m/%Y}")
        ss[f"_cmsg_{uid}"] = f"Contagem salva: {len(cont)} item(ns) em {data:%d/%m/%Y}."
        ss[kc] = {}
        ss[kv] = ss.get(kv, 0) + 1   # novo identificador da tabela: limpa o que foi digitado
        st.rerun()


def _aba_ajuste(uid: int, nome: str, usuario: dict):
    ini = db.query_one(SQL_INICIO, {"u": uid})
    if not ini or ini["d0"] is None:
        st.info("Faça a contagem inicial antes de lançar ajustes.")
        return
    st.caption("Use para registrar o que não passou pelas NFs nem pelos pedidos: perda ou avaria, entrega direta "
               "na unidade, devolução, correção de lançamento.")
    prods = db.query(SQL_PRODS_CONTAGEM, {"u": uid})
    rotulos = {int(r["id"]): f"{r['nome']} ({r['unidade']})" for _, r in prods.iterrows()}
    saldos = {int(r["id"]): r["saldo_atual"] for _, r in prods.iterrows()}
    pid = st.selectbox("Produto", list(rotulos.keys()), format_func=lambda i: rotulos[i], key=f"aj_p_{uid}")
    atual = saldos.get(pid)
    st.write(f"Saldo atual: **{_q(atual) if pd.notna(atual) else '0'}**")
    c1, c2 = st.columns(2)
    sentido = c1.radio("Movimento", ["Baixa (sai do estoque)", "Entrada (entra no estoque)"], key=f"aj_s_{uid}")
    qtd = c2.number_input("Quantidade", min_value=0.0, max_value=1000000.0, step=1.0, value=0.0, key=f"aj_q_{uid}")
    motivo = st.text_input("Motivo (obrigatório)", max_chars=200, key=f"aj_m_{uid}",
                           placeholder="Ex.: entrega direta na unidade; avaria; devolução")
    if st.button("Lançar ajuste", type="primary", key=f"aj_b_{uid}"):
        if qtd <= 0:
            st.error("Informe a quantidade.")
            return
        if len((motivo or "").strip()) < 3:
            st.error("Escreva o motivo.")
            return
        hoje = _hoje()
        ref = db.query_one(SQL_REF, {"u": uid, "p": int(pid)})["ref"]
        if ref is not None and hoje <= ref:
            st.error(f"Este item foi contado em {ref:%d/%m/%Y}. Ajustes só valem depois da contagem do item. "
                     "Para corrigir hoje, faça uma nova contagem do item.")
            return
        valor = -float(qtd) if sentido.startswith("Baixa") else float(qtd)
        r = db.execute(SQL_INS_AJUSTE, {"u": uid, "p": int(pid), "d": hoje, "q": valor,
                                        "m": motivo.strip(), "por": usuario["nome"]})
        db.registrar("estoque_ajuste", "estoque_ajustes", int(r["id"]),
                     f"{nome} · {rotulos[pid]} · {_q(valor)} · {motivo.strip()}")
        st.success("Ajuste lançado.")


def _aba_historico(uid: int):
    ini = db.query_one(SQL_INICIO, {"u": uid})
    if not ini or ini["d0"] is None:
        st.info("Ainda não há movimentos: faça a contagem inicial.")
        return
    busca = st.text_input("Buscar produto", key=f"h_busca_{uid}", placeholder="Deixe vazio para ver tudo")
    h = db.query(SQL_HIST, {"u": uid, "b": (busca or "").strip()})
    if h.empty:
        st.info("Nenhum movimento encontrado.")
        return
    h["data"] = pd.to_datetime(h["data"]).dt.strftime("%d/%m/%Y")
    h = h.rename(columns={"data": "Data", "tipo": "Tipo", "produto": "Produto", "quantidade": "Quantidade",
                          "origem": "Origem"})
    st.dataframe(h, hide_index=True, width="stretch", height=480,
                 column_config={"Quantidade": st.column_config.NumberColumn("Quantidade", format="%g")})
    st.caption("Mostra até 500 movimentos mais recentes. Entradas de NF aparecem na unidade da NF "
               "(o saldo converte para a unidade de medida do produto).")


def render():
    usuario = auth.usuario_atual()
    if usuario["perfil"] not in ("gestor", "compras"):
        ui.sem_permissao()
    st.title("Estoque das unidades")
    st.caption("Material de cada unidade que está guardado na Central. Entra pelas NFs e sai pelas retiradas.")
    unids = db.query(SQL_UNIDADES)
    if unids.empty:
        st.info("Nenhuma unidade com retirada na Central.")
        return
    nome = st.selectbox("Unidade", unids["nome"].tolist(), key="est_unidade")
    uid = int(unids.loc[unids["nome"] == nome, "id"].iloc[0])
    t1, t2, t3, t4 = st.tabs(["Saldo", "Contagem", "Ajuste", "Histórico"])
    with t1:
        _aba_saldo(uid, nome)
    with t2:
        _aba_contagem(uid, nome, usuario)
    with t3:
        _aba_ajuste(uid, nome, usuario)
    with t4:
        _aba_historico(uid)
