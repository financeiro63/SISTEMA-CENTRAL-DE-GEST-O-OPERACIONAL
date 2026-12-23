"""Login, senhas e permissões."""
import hashlib
import hmac
import secrets
import time

import streamlit as st

import db

ITERACOES = 240_000
PERFIS = {"gestor": "Gestor", "compras": "Compras / Administrativo", "gerente": "Gerente de unidade"}


# ---------------------------------------------------------------------
# Senhas (PBKDF2-SHA256 com sal; nunca guardamos a senha em texto)
# ---------------------------------------------------------------------
def gerar_hash(senha: str) -> str:
    sal = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), ITERACOES).hex()
    return f"pbkdf2${ITERACOES}${sal}${h}"


def conferir_senha(senha: str, armazenado: str) -> bool:
    try:
        _, it, sal, h = armazenado.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), int(it)).hex()
        return hmac.compare_digest(calc, h)
    except Exception:
        return False


def senha_valida(senha: str) -> str | None:
    """Devolve a mensagem de erro, ou None se a senha for aceitável."""
    if len(senha) < 8:
        return "A senha precisa ter pelo menos 8 caracteres."
    if senha.isdigit() or senha.isalpha():
        return "Use letras e números na senha."
    return None


# ---------------------------------------------------------------------
# Sessão
# ---------------------------------------------------------------------
def usuario_atual() -> dict | None:
    return st.session_state.get("usuario")


def tem_perfil(*perfis: str) -> bool:
    u = usuario_atual()
    return bool(u) and u["perfil"] in perfis


def sair():
    st.session_state.clear()
    st.rerun()


def _carregar_usuario(login: str):
    return db.query_one(
        """select u.id, u.nome, u.login, u.senha_hash, u.perfil, u.local_id,
                  u.trocar_senha, u.ativo, l.nome as local_nome
           from usuarios u left join locais l on l.id = u.local_id
           where lower(u.login) = lower(:login)""",
        {"login": login.strip()},
    )


# ---------------------------------------------------------------------
# Telas
# ---------------------------------------------------------------------
def tela_primeiro_acesso():
    """Aparece só enquanto não existe nenhum usuário: cria o 1º gestor."""
    st.title("Configuração inicial")
    st.info("Nenhum usuário cadastrado ainda. Crie o primeiro **Gestor** do sistema.")
    with st.form("primeiro_gestor"):
        nome = st.text_input("Nome completo")
        login = st.text_input("Login (ex.: gleysson)")
        s1 = st.text_input("Senha", type="password")
        s2 = st.text_input("Repita a senha", type="password")
        ok = st.form_submit_button("Criar gestor", type="primary")
    if ok:
        erro = senha_valida(s1)
        if not nome.strip() or not login.strip():
            st.error("Preencha nome e login.")
        elif s1 != s2:
            st.error("As senhas não conferem.")
        elif erro:
            st.error(erro)
        else:
            # confere de novo para evitar dois cadastros simultâneos
            if db.query_one("select 1 from usuarios limit 1"):
                st.error("Já existe usuário cadastrado. Recarregue a página.")
                return
            db.execute(
                """insert into usuarios (nome, login, senha_hash, perfil, trocar_senha)
                   values (:n, :l, :h, 'gestor', false)""",
                {"n": nome.strip(), "l": login.strip().lower(), "h": gerar_hash(s1)},
            )
            st.success("Gestor criado. Faça o login.")
            time.sleep(1.5)
            st.rerun()


_CSS_LOGIN = """
<style>
.stApp { background:#EEF4FE; }
[data-testid="stHeader"] { background:transparent !important; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display:none !important; }
.block-container { max-width:none !important; padding:0 !important; }
[data-testid="stForm"] { background:transparent; border:0; box-shadow:none; padding:0; }
[data-testid="stTextInput"] input { background:#FFFFFF; border:1px solid #D3E0F2; border-radius:10px; height:2.7rem; }
[data-testid="stFormSubmitButton"] button { background:#005BDB; border:0; color:#FFFFFF; height:2.7rem;
    border-radius:10px; font-weight:700; }
[data-testid="stFormSubmitButton"] button:hover { background:#0049B3; color:#FFFFFF; }
.lg-painel { position:fixed; top:0; left:0; bottom:0; width:50vw; box-sizing:border-box; z-index:1; color:#FFFFFF;
    background:linear-gradient(135deg,#0041A1 0%,#005DB2 50%,#0078C3 100%);
    padding:2.4rem 2.8rem; display:flex; flex-direction:column; justify-content:space-between; }
.lg-marca { display:flex; align-items:center; gap:.8rem; font-weight:800; font-size:1.3rem; }
.lg-marca img { height:40px; width:auto; display:block; }
.lg-h1 { font-size:clamp(2.2rem, 3vw, 3.3rem); font-weight:700; line-height:1.15; max-width:34rem; letter-spacing:-.02em; }
.lg-h1 span { color:#FFD90A; }
.lg-sub { margin-top:1rem; font-size:1.02rem; color:#D6E6F8; max-width:28rem; line-height:1.5; }
.lg-rodape { font-size:.85rem; color:#BCD3EE; }
.lg-espaco { height:max(2rem, calc(50vh - 215px)); }
.lg-titulo { font-size:1.75rem; font-weight:800; color:#0A2540; margin-bottom:.15rem; }
.lg-subtitulo { font-size:.92rem; color:#6B7A90; margin-bottom:1.4rem; }
.lg-mobile { display:none; }
@media (max-width: 640px) {
    .lg-painel { display:none; }
    .lg-mobile { display:block; margin:1rem .8rem 0 .8rem; }
    .lg-espaco { height:.5rem; }
    .block-container { padding:0 .8rem 2rem .8rem !important; }
}
</style>
"""


def tela_login():
    import ui  # import local: ui importa auth

    marca = ui.logo_base64("logo_marca_amarela.png")
    quadrado = ui.logo_base64("logo_quadrado.png")
    img_marca = f"<img src='data:image/png;base64,{marca}' alt='Manta'>" if marca else ""
    img_quad = (f"<div class='login-marca'><img src='data:image/png;base64,{quadrado}' alt='Manta'></div>"
                if quadrado else "")
    st.markdown(
        _CSS_LOGIN
        + "<div class='lg-painel'>"
          f"<div class='lg-marca'>{img_marca}<span>Manta Gestão</span></div>"
          "<div><div class='lg-h1'>Compras, Estoque e Operações<span>.</span></div>"
          "<div class='lg-sub'>Uma única base de dados no lugar de planilhas e mensagens soltas.</div></div>"
          "<div class='lg-rodape'>Manta Escola de Natação</div></div>"
          # versão para celular (o painel azul some)
          f"<div class='lg-mobile'><div class='login-topo'>{img_quad}"
          "<div class='login-titulo'>Compras, Estoque e Operações</div>"
          "<div class='login-sub'>Manta Gestão</div></div></div>",
        unsafe_allow_html=True)

    _, direita = st.columns([1, 1])
    with direita:
        st.markdown("<div class='lg-espaco'></div>", unsafe_allow_html=True)
        _, meio, _ = st.columns([1, 3, 1])
        with meio:
            st.markdown("<div class='lg-titulo'>Entrar</div>"
                        "<div class='lg-subtitulo'>Acesse o painel de gestão.</div>", unsafe_allow_html=True)
            with st.form("login"):
                login = st.text_input("Login")
                senha = st.text_input("Senha", type="password")
                ok = st.form_submit_button("Entrar", type="primary", width="stretch")
            if ok:
                u = _carregar_usuario(login) if login else None
                if u and u["ativo"] and conferir_senha(senha, u["senha_hash"]):
                    dados = dict(u)
                    dados.pop("senha_hash", None)
                    st.session_state["usuario"] = dados
                    db.registrar("login", "usuarios", u["id"])
                    st.rerun()
                else:
                    time.sleep(1.5)  # dificulta tentativa e erro
                    st.error("Login ou senha incorretos.")


def tela_trocar_senha(obrigatoria: bool = False):
    u = usuario_atual()
    if obrigatoria:
        st.warning("Primeiro acesso: defina uma nova senha para continuar.")
    with st.form("trocar_senha"):
        atual = st.text_input("Senha atual", type="password")
        s1 = st.text_input("Nova senha", type="password")
        s2 = st.text_input("Repita a nova senha", type="password")
        ok = st.form_submit_button("Salvar nova senha", type="primary")
    if ok:
        reg = _carregar_usuario(u["login"])
        erro = senha_valida(s1)
        if not reg or not conferir_senha(atual, reg["senha_hash"]):
            st.error("Senha atual incorreta.")
        elif s1 != s2:
            st.error("As senhas novas não conferem.")
        elif erro:
            st.error(erro)
        else:
            db.execute(
                "update usuarios set senha_hash = :h, trocar_senha = false where id = :id",
                {"h": gerar_hash(s1), "id": u["id"]},
            )
            db.registrar("troca de senha", "usuarios", u["id"])
            st.session_state["usuario"]["trocar_senha"] = False
            st.success("Senha alterada.")
            time.sleep(1)
            st.rerun()
