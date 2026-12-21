"""Tela interna (Gestor e Compras): gerar, enviar por WhatsApp e revogar o link de cada gerente."""
import hashlib
import secrets
from urllib.parse import quote

import pandas as pd
import streamlit as st
from sqlalchemy import text

import auth
import db
import ui

SQL_GERENTES = """select g.id, g.nome, l.nome as unidade, g.whatsapp, g.ativo,
       (select count(*) from gerente_links k where k.gerente_id = g.id and k.ativo) as links_ativos,
       (select max(k.criado_em) from gerente_links k where k.gerente_id = g.id and k.ativo) as link_criado_em,
       (select max(k.ultimo_acesso) from gerente_links k where k.gerente_id = g.id) as ultimo_acesso
  from gerente_contatos g join locais l on l.id = g.local_id
 order by l.nome, g.nome"""

SQL_REVOGAR = """update gerente_links set ativo = false, revogado_em = now()
 where gerente_id = :g and ativo"""

SQL_NOVO_LINK = """insert into gerente_links (gerente_id, token_hash) values (:g, :h) returning id"""


def _fmt(dt) -> str:
    if dt is None or pd.isna(dt):
        return "—"
    return pd.to_datetime(dt, utc=True).tz_convert("America/Sao_Paulo").strftime("%d/%m/%Y %H:%M")


def render():
    u = auth.usuario_atual()
    if u["perfil"] not in ("gestor", "compras"):
        ui.sem_permissao()
    st.title("Links dos gerentes")
    st.caption("Cada gerente tem um link pessoal para fazer pedidos, sem senha. Gerar um link novo "
               "**cancela o anterior**. O link aparece uma única vez, logo depois de gerado.")

    padrao = st.secrets.get("app_url", "https://gestao-manta.streamlit.app")
    base = st.text_input("Endereço do app (confira antes de enviar)", value=padrao).strip().rstrip("/")

    ger = db.query(SQL_GERENTES)
    if ger.empty:
        st.info("Nenhum gerente cadastrado em gerente_contatos.")
        return
    for _, g in ger.iterrows():
        gid = int(g["id"])
        with st.container(border=True):
            a, b = st.columns([3, 2])
            a.markdown(f"**{g['nome']}** · {g['unidade']}" + ("" if g["ativo"] else " · *inativo*"))
            a.caption(f"Link ativo: {'sim' if g['links_ativos'] else 'não'} · gerado em "
                      f"{_fmt(g['link_criado_em'])} · último acesso {_fmt(g['ultimo_acesso'])}")
            if not g["ativo"]:
                continue
            if b.button("Gerar novo link", key=f"gera_{gid}", type="primary"):
                token = secrets.token_urlsafe(32)
                h = hashlib.sha256(token.encode()).hexdigest()
                with db.transacao() as conn:
                    conn.execute(text(SQL_REVOGAR), {"g": gid})
                    lid = conn.execute(text(SQL_NOVO_LINK), {"g": gid, "h": h}).scalar()
                db.registrar("link_gerado", "gerente_links", int(lid), f"gerente {g['nome']}")
                st.session_state[f"url_{gid}"] = f"{base}/?t={token}"
            if g["links_ativos"] and b.button("Revogar link", key=f"rev_{gid}"):
                db.execute(SQL_REVOGAR, {"g": gid})
                db.registrar("link_revogado", "gerente_contatos", gid, f"gerente {g['nome']}")
                st.session_state.pop(f"url_{gid}", None)
                st.rerun()
            url = st.session_state.get(f"url_{gid}")
            if url:
                st.code(url, language=None)
                msg = (f"Olá {g['nome']}, segue seu link para fazer os pedidos da unidade {g['unidade']}: "
                       f"{url}\nÉ pessoal, não encaminhe.")
                st.link_button("Enviar pelo WhatsApp", f"https://wa.me/{g['whatsapp']}?text={quote(msg)}")
