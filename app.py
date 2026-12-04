import io
import re
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
from supabase import create_client, Client


st.set_page_config(
    page_title="Controle de Coletores | TDC",
    page_icon="📟",
    layout="wide",
)

st.markdown("""
<style>
.stApp { background: #0B1220; color: #E8EEF8; }
[data-testid="stSidebar"] { background: #111A2E; }
[data-testid="stSidebar"] * { color: #E8EEF8 !important; }
.block-container { padding-top: 1.4rem; }
div[data-testid="stMetric"] {
    background:#111A2E; border:1px solid #263650;
    padding:16px; border-radius:14px;
}
div[data-testid="stForm"] {
    background:#111A2E; padding:18px;
    border:1px solid #263650; border-radius:14px;
}
.stButton>button, .stDownloadButton>button { border-radius:9px; }
h1,h2,h3 { color:#F4F7FC; }
.small-note { color:#AAB8CC; font-size:0.9rem; }
</style>
""", unsafe_allow_html=True)

st.sidebar.title("📟 CONTROLE DE COLETORES")
st.sidebar.caption("TDC • Gestão de equipamentos")
page = st.sidebar.radio(
    "NAVEGAÇÃO",
    [
        "Dashboard",
        "Coletores",
        "Cadastro de Coletores",
        "Quantidade por PDV",
        "Quantidade por Modelo",
        "Avariados",
        "Exportações",
    ],
    index=0,
)


def get_client():
    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["key"]
        return create_client(url, key)
    except Exception:
        st.error(
            "Configure a conexão do Supabase em "
            ".streamlit/secrets.toml. Consulte o README."
        )
        st.stop()


supabase: Client = get_client()

TABLES = {
    "Coletores": "coletores",
    "Quantidade por PDV": "quantidade_pdv",
    "Quantidade por Modelo": "quantidade_modelo",
    "Avariados": "avariados",
}

COLLECTOR_FIELDS = [
    "serial", "situacao", "usuario_novo", "matricula", "usuario_antigo", "funcao",
    "galpao_setor", "pdv", "modelo", "fabricante", "numero_coletor", "finalidade",
    "fornecedor", "data_compra", "nota_fiscal", "status", "detalhes",
]

COLLECTOR_LABELS = {
    "serial": "SERIAL",
    "situacao": "SITUAÇÃO",
    "usuario_novo": "USUÁRIO NOVO",
    "matricula": "MATRÍCULA",
    "usuario_antigo": "USUÁRIO ANTIGO / RESPONSÁVEL",
    "pdv": "PDV",
    "funcao": "FUNÇÃO",
    "galpao_setor": "GALPÃO / SETOR",
    "modelo": "MODELO",
    "fabricante": "FABRICANTE",
    "numero_coletor": "NÚMERO DO COLETOR",
    "finalidade": "FINALIDADE",
    "fornecedor": "FORNECEDOR",
    "data_compra": "DATA DA COMPRA",
    "nota_fiscal": "NOTA FISCAL",
    "status": "STATUS",
    "detalhes": "DETALHES",
}

AVARIADO_FIELDS = [
    "serial", "modelo", "setor", "usuario", "matricula_usuario",
    "onde_defeito", "tem_conserto_att", "sucata", "status", "observacao",
]

AVARIADO_LABELS = {
    "serial": "NÚMERO DE SÉRIE",
    "modelo": "MODELO",
    "setor": "SETOR",
    "usuario": "USUÁRIO",
    "matricula_usuario": "MATRÍCULA DO USUÁRIO",
    "onde_defeito": "ONDE / QUAL DEFEITO",
    "tem_conserto_att": "TEM CONSERTO (ATT)",
    "sucata": "SUCATA",
    "status": "SITUAÇÃO DO REPARO",
    "observacao": "OBSERVAÇÃO (COMO ACONTECEU)",
}

# As opções e seus vínculos são carregados da tabela public.listas_opcoes no Supabase.



def fetch(table):
    try:
        result = (
            supabase.table(table)
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )
        return pd.DataFrame(result.data or [])
    except Exception as e:
        st.error(f"Erro ao consultar {table}: {e}")
        return pd.DataFrame()


def save_record(table, payload, record_id=None):
    if record_id:
        supabase.table(table).update(payload).eq("id", record_id).execute()
    else:
        supabase.table(table).insert(payload).execute()


def delete_record(table, record_id):
    supabase.table(table).delete().eq("id", record_id).execute()


def excel_bytes(sheets):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, df in sheets.items():
            safe = name[:31]
            if df.empty:
                pd.DataFrame({"INFORMAÇÃO": ["Sem registros"]}).to_excel(
                    writer, sheet_name=safe, index=False
                )
            else:
                export = df.drop(
                    columns=["id", "created_at", "updated_at"],
                    errors="ignore",
                )
                export.to_excel(writer, sheet_name=safe, index=False)
    output.seek(0)
    return output.getvalue()


def show_table(df, labels=None):
    if df.empty:
        st.info("Nenhum registro cadastrado.")
        return

    view = df.drop(
        columns=["id", "created_at", "updated_at"],
        errors="ignore",
    ).copy()

    if labels:
        view = view.rename(columns=labels)

    st.dataframe(view, use_container_width=True, hide_index=True)


def required_text(label, key, default=""):
    return st.text_input(label, value=str(default or ""), key=key)


def opcoes_registros(categoria):
    """Consulta opções ativas no Supabase, mantendo os vínculos em uma única tabela."""
    try:
        resp = (supabase.table("listas_opcoes").select("*")
                .eq("categoria", categoria).eq("ativo", True)
                .order("valor").execute())
        return resp.data or []
    except Exception as e:
        st.error(f"Erro ao carregar a lista '{categoria}'. Execute o SQL de listas_opcoes. Detalhe: {e}")
        return []


def valores_opcao(categoria, incluir=""):
    valores = [str(r.get("valor") or "") for r in opcoes_registros(categoria)]
    if incluir and incluir not in valores:
        valores.append(incluir)
    return [""] + sorted(set(v for v in valores if v))


def obter_serial(serial):
    serial = str(serial or "").strip().upper()
    if not serial:
        return {}
    try:
        resp = (supabase.table("listas_opcoes").select("*")
                .eq("categoria", "serial").eq("valor", serial)
                .eq("ativo", True).limit(1).execute())
        return (resp.data or [{}])[0]
    except Exception:
        return {}


def obter_matricula(usuario):
    if not usuario:
        return ""
    try:
        resp = (supabase.table("listas_opcoes").select("matricula")
                .eq("categoria", "usuario").eq("valor", usuario)
                .eq("ativo", True).limit(1).execute())
        return str((resp.data or [{}])[0].get("matricula") or "")
    except Exception:
        return ""


def salvar_opcao(categoria, valor, **dados):
    payload = {"categoria": categoria, "valor": str(valor).strip()}
    payload.update({k: v for k, v in dados.items() if v is not None})
    supabase.table("listas_opcoes").upsert(payload, on_conflict="categoria,valor").execute()


def excluir_opcao(categoria, valor):
    # Exclusão lógica preserva a referência histórica e não interfere nos coletores já cadastrados.
    supabase.table("listas_opcoes").update({"ativo": False}).eq("categoria", categoria).eq("valor", valor).execute()


def sincronizar_matricula(usuario_key, matricula_key):
    st.session_state[matricula_key] = obter_matricula(st.session_state.get(usuario_key, ""))


def atualizar_dados_pelo_serial(serial_key, modelo_key, fabricante_key, numero_key=None):
    dados = obter_serial(st.session_state.get(serial_key, ""))
    st.session_state[modelo_key] = dados.get("modelo") or ""
    st.session_state[fabricante_key] = dados.get("fabricante") or ""
    if numero_key:
        st.session_state[numero_key] = dados.get("numero_coletor") or ""


def atualizar_modelo_pelo_serial(serial_key, modelo_key):
    dados = obter_serial(st.session_state.get(serial_key, ""))
    st.session_state[modelo_key] = dados.get("modelo") or ""


def campo_serial(label, key_prefix, coluna=None, atual="", dentro_formulario=False,
                 modelo_key=None, fabricante_key=None, numero_key=None):
    local = coluna if coluna is not None else st
    serial_key = f"{key_prefix}_serial"
    opcoes = valores_opcao("serial", str(atual or "").strip().upper())
    kwargs = {}
    if not dentro_formulario:
        if fabricante_key:
            kwargs = {"on_change": atualizar_dados_pelo_serial,
                      "args": (serial_key, modelo_key or f"{key_prefix}_modelo_select", fabricante_key, numero_key)}
        else:
            kwargs = {"on_change": atualizar_modelo_pelo_serial,
                      "args": (serial_key, modelo_key or f"{key_prefix}_modelo_select")}
    escolhido = local.selectbox(label, opcoes, key=serial_key, **kwargs)

    # Cadastro do serial e dos atributos que ficam amarrados a ele.
    with local.expander("➕ Cadastrar serial e seus vínculos"):
        novo_serial = local.text_input("NOVO SERIAL", key=f"{key_prefix}_novo_serial").strip().upper()
        c1, c2 = local.columns(2)
        modelos = valores_opcao("modelo")
        fabricantes = valores_opcao("fabricante")
        with c1:
            novo_modelo = local.selectbox("MODELO DO SERIAL", modelos, key=f"{key_prefix}_novo_serial_modelo")
            novo_fabricante = local.selectbox("FABRICANTE DO SERIAL", fabricantes, key=f"{key_prefix}_novo_serial_fabricante")
        with c2:
            novo_numero = local.text_input("NÚMERO DO COLETOR VINCULADO", key=f"{key_prefix}_novo_serial_numero")
        if local.button("SALVAR SERIAL E VÍNCULOS", key=f"{key_prefix}_salvar_serial"):
            if not novo_serial or not novo_modelo or not novo_fabricante:
                local.error("Informe serial, modelo e fabricante.")
            else:
                try:
                    salvar_opcao("serial", novo_serial, modelo=novo_modelo,
                                 fabricante=novo_fabricante, numero_coletor=novo_numero.strip())
                    local.success("Serial cadastrado com seus vínculos.")
                    st.rerun()
                except Exception as e:
                    local.error(f"Erro ao cadastrar serial: {e}")
    return escolhido


def campo_usuario(label, key_prefix, coluna=None, atual="", dentro_formulario=False, matricula_key=None):
    local = coluna if coluna is not None else st
    usuario_key = f"{key_prefix}_usuario_sel"
    opcoes = valores_opcao("usuario", atual)
    escolhido = local.selectbox(
        label, opcoes, key=usuario_key,
        on_change=sincronizar_matricula if matricula_key and not dentro_formulario else None,
        args=(usuario_key, matricula_key) if matricula_key and not dentro_formulario else None,
    )
    with local.expander("➕ Cadastrar usuário e matrícula"):
        novo_usuario = local.text_input("NOVO USUÁRIO", key=f"{key_prefix}_novo_usuario").strip()
        nova_matricula = local.text_input("MATRÍCULA DO USUÁRIO", key=f"{key_prefix}_nova_matricula").strip()
        if local.button("SALVAR USUÁRIO", key=f"{key_prefix}_salvar_usuario"):
            if not novo_usuario:
                local.error("Informe o nome do usuário.")
            else:
                try:
                    salvar_opcao("usuario", novo_usuario, matricula=nova_matricula)
                    local.success("Usuário cadastrado.")
                    st.rerun()
                except Exception as e:
                    local.error(f"Erro ao cadastrar usuário: {e}")
    return escolhido


def select_add(label, categoria, key_prefix, col, current=""):
    opcoes = valores_opcao(categoria, current)
    chosen = col.selectbox(label, opcoes + ["ADICIONAR", "EXCLUIR"],
                           key=f"{key_prefix}_{categoria}_select")
    if chosen == "ADICIONAR":
        custom = col.text_input(f"Novo {label.lower()}", key=f"{key_prefix}_{categoria}_custom").strip().upper()
        if col.button(f"SALVAR {label}", key=f"{key_prefix}_{categoria}_add"):
            if custom:
                try:
                    salvar_opcao(categoria, custom)
                    st.rerun()
                except Exception as e:
                    col.error(f"Erro ao adicionar opção: {e}")
        return current
    if chosen == "EXCLUIR":
        removiveis = [v for v in opcoes if v]
        if removiveis:
            excluir = col.selectbox(f"Selecione {label.lower()} para excluir",
                                    removiveis, key=f"{key_prefix}_{categoria}_delete_select")
            if col.button(f"EXCLUIR {label}", key=f"{key_prefix}_{categoria}_delete"):
                try:
                    excluir_opcao(categoria, excluir)
                    st.rerun()
                except Exception as e:
                    col.error(f"Erro ao excluir opção: {e}")
        return current
    return chosen


def collector_form(existing=None, key_prefix="new"):
    is_new = existing is None
    if existing is None:
        existing = {}
    elif isinstance(existing, pd.Series):
        existing = existing.to_dict()
    elif isinstance(existing, pd.DataFrame):
        existing = existing.iloc[0].to_dict() if not existing.empty else {}

    st.caption("Selecione o serial. Modelo, fabricante e número do coletor são preenchidos pelos vínculos cadastrados no banco.")
    c1, c2, c3 = st.columns(3)
    serial_default = str(existing.get("serial") or "").strip().upper()
    serial = campo_serial("SERIAL", key_prefix, c1, serial_default,
                          modelo_key=f"{key_prefix}_modelo_select",
                          fabricante_key=f"{key_prefix}_fabricante_select",
                          numero_key=f"{key_prefix}_numero_coletor")
    serial_info = obter_serial(serial)

    situacao_opcoes = ["EM USO", "AVARIADO", "BAIXADO"]
    situacao_default = str(existing.get("situacao") or "EM USO").upper()
    situacao = c2.selectbox("SITUAÇÃO", situacao_opcoes,
        index=situacao_opcoes.index(situacao_default) if situacao_default in situacao_opcoes else 0,
        key=f"{key_prefix}_situacao")

    current_user = str(existing.get("usuario_novo") or "")
    usuario = campo_usuario("USUÁRIO / RESPONSÁVEL", key_prefix, c3, current_user,
                            matricula_key=f"{key_prefix}_matricula")
    matricula_auto = obter_matricula(usuario)
    matricula = c3.text_input("MATRÍCULA", value=matricula_auto or str(existing.get("matricula") or ""),
                              key=f"{key_prefix}_matricula", disabled=bool(matricula_auto))
    usuario_antigo = campo_usuario("USUÁRIO ANTIGO / RESPONSÁVEL (OPCIONAL)",
                                   f"{key_prefix}_antigo", c3,
                                   str(existing.get("usuario_antigo") or ""))

    c1, c2, c3 = st.columns(3)
    funcao = select_add("FUNÇÃO", "funcao", key_prefix, c1, str(existing.get("funcao") or ""))
    setor = select_add("GALPÃO / SETOR", "galpao_setor", key_prefix, c2,
                       str(existing.get("galpao_setor") or ""))
    pdv = c3.text_input("PDV", value=str(existing.get("pdv") or ""), key=f"{key_prefix}_pdv")

    c1, c2, c3 = st.columns(3)
    modelo_vinculado = str(serial_info.get("modelo") or "")
    fabricante_vinculado = str(serial_info.get("fabricante") or "")
    numero_vinculado = str(serial_info.get("numero_coletor") or "")
    modelo = c1.text_input("MODELO", value=modelo_vinculado or str(existing.get("modelo") or ""),
                           key=f"{key_prefix}_modelo_display", disabled=bool(modelo_vinculado))
    finalidade = select_add("FINALIDADE", "finalidade", key_prefix, c2,
                            str(existing.get("finalidade") or ""))
    fabricante = c3.text_input("FABRICANTE", value=fabricante_vinculado or str(existing.get("fabricante") or ""),
                                key=f"{key_prefix}_fabricante_display", disabled=bool(fabricante_vinculado))

    c1, c2, c3 = st.columns(3)
    numero = c1.text_input("NÚMERO DO COLETOR", value=numero_vinculado or str(existing.get("numero_coletor") or ""),
                           key=f"{key_prefix}_numero_display", disabled=bool(numero_vinculado))
    fornecedor = c2.text_input("FORNECEDOR", value=str(existing.get("fornecedor") or ""), key=f"{key_prefix}_fornecedor")
    raw_date = existing.get("data_compra")
    try:
        compra_default = date.fromisoformat(str(raw_date)[:10]) if raw_date else date.today()
    except Exception:
        compra_default = date.today()
    compra = c3.date_input("DATA DA COMPRA", value=compra_default, key=f"{key_prefix}_data_compra")

    c1, c2 = st.columns(2)
    nota = c1.text_input("NOTA FISCAL", value=str(existing.get("nota_fiscal") or ""), key=f"{key_prefix}_nota_fiscal")
    detalhes = c2.text_area("DETALHES", value=str(existing.get("detalhes") or ""), key=f"{key_prefix}_detalhes")

    submitted = st.button("ATUALIZAR COLETOR" if not is_new else "CADASTRAR COLETOR",
                          type="primary", use_container_width=True, key=f"{key_prefix}_save")
    if submitted:
        values = {
            "serial": serial.strip().upper(), "situacao": situacao, "usuario_novo": usuario,
            "matricula": matricula.strip(), "usuario_antigo": usuario_antigo.strip() or None,
            "funcao": funcao, "galpao_setor": setor.strip(), "pdv": pdv.strip().upper(),
            "modelo": modelo.strip(), "fabricante": fabricante.strip(),
            "numero_coletor": numero.strip(), "finalidade": finalidade,
            "fornecedor": fornecedor.strip(), "data_compra": compra.isoformat(),
            "nota_fiscal": nota.strip(), "status": situacao, "detalhes": detalhes.strip(),
        }
        required = ["serial", "situacao", "usuario_novo", "matricula", "funcao", "galpao_setor", "pdv", "modelo", "fabricante", "finalidade"]
        missing = [COLLECTOR_LABELS.get(f, f) for f in required if not str(values.get(f, "")).strip()]
        if missing:
            st.error("Preencha os campos obrigatórios: " + ", ".join(missing))
        elif not serial_info:
            st.error("Cadastre primeiro o serial e seus vínculos na opção 'Cadastrar serial e seus vínculos'.")
        else:
            try:
                registros = (supabase.table("coletores").select("id, serial, numero_coletor").execute()).data or []
                id_atual = existing.get("id")
                for reg in registros:
                    if id_atual is not None and str(reg.get("id")) == str(id_atual):
                        continue
                    if str(reg.get("serial") or "").strip().upper() == values["serial"]:
                        st.error("Esse serial já está cadastrado em outro coletor.")
                        return
                    if values["numero_coletor"] and str(reg.get("numero_coletor") or "").strip() == values["numero_coletor"]:
                        st.error("Esse número de coletor já está vinculado a outro equipamento.")
                        return
                save_record("coletores", values, existing.get("id"))
                st.success("Coletor salvo com sucesso.")
                st.rerun()
            except Exception as e:
                st.error(f"Não foi possível salvar. Confira as colunas da tabela coletores. Detalhe: {e}")


def generic_crud(
    table,
    title,
    fields,
    labels,
    suggestions=None,
    pdv=False,
):
    st.title(title)
    df = fetch(table)

    with st.expander("➕ Novo registro", expanded=df.empty):
        with st.form(f"new_{table}", clear_on_submit=True):
            cols = st.columns(2)
            vals = {}

            for i, field in enumerate(fields):
                with cols[i % 2]:
                    if suggestions and field == "modelo":
                        selected_model = st.selectbox(
                            labels[field],
                            [""] + suggestions + ["Outro / digitar"],
                        )
                        if selected_model == "Outro / digitar":
                            vals[field] = st.text_input("Digite o modelo")
                        else:
                            vals[field] = selected_model

                    elif field == "quantidade":
                        vals[field] = st.number_input(
                            labels[field],
                            min_value=0,
                            step=1,
                            value=0,
                        )

                    elif field == "sucata":
                        vals[field] = st.selectbox(
                            labels[field],
                            ["", "SIM", "NÃO"],
                        )

                    elif field == "status":
                        vals[field] = st.selectbox(
                            labels[field],
                            ["EM MANUTENÇÃO", "REPARADO", "SUCATA"],
                        )

                    else:
                        vals[field] = st.text_input(labels[field])

            submitted = st.form_submit_button("Salvar", type="primary")

        if submitted:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()

            missing = [
                labels[f]
                for f in fields
                if str(vals.get(f, "")).strip() == ""
            ]

            if missing:
                st.error(
                    "Preencha os campos obrigatórios: "
                    + ", ".join(missing)
                )
            elif pdv and not re.fullmatch(
                r"[A-Z]{3}", vals.get("pdv", "")
            ):
                st.error(
                    "O PDV deve conter exatamente três letras "
                    "maiúsculas. Exemplo: TDC."
                )
            else:
                try:
                    save_record(table, vals)
                    st.success("Registro salvo.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao salvar: {e}")

    st.subheader("Registros cadastrados")

    if not df.empty:
        show_table(df, labels)
        st.markdown("**Editar ou excluir registro**")

        options = {
            f"{row.get(fields[0], 'Registro')} • {row.get('id')}": row
            for _, row in df.iterrows()
        }

        selected_key = st.selectbox(
            "Selecione um registro",
            list(options.keys()),
            key=f"edit_select_{table}",
        )
        row = options[selected_key]

        with st.form(f"edit_{table}"):
            vals = {}
            cols = st.columns(2)

            for i, field in enumerate(fields):
                with cols[i % 2]:
                    if field == "quantidade":
                        vals[field] = st.number_input(
                            labels[field],
                            min_value=0,
                            step=1,
                            value=int(row.get(field) or 0),
                            key=f"edit_{table}_{field}",
                        )

                    elif field == "sucata":
                        current = str(row.get(field) or "NÃO").upper()
                        vals[field] = st.selectbox(
                            labels[field],
                            ["SIM", "NÃO"],
                            index=0 if current == "SIM" else 1,
                            key=f"edit_{table}_{field}",
                        )

                    elif field == "status":
                        choices_status = ["EM MANUTENÇÃO", "REPARADO", "SUCATA", "REINTEGRADO"]
                        current_status = str(row.get(field) or "EM MANUTENÇÃO").upper()
                        vals[field] = st.selectbox(
                            labels[field],
                            choices_status,
                            index=choices_status.index(current_status)
                            if current_status in choices_status else 0,
                            key=f"edit_{table}_{field}",
                        )

                    else:
                        vals[field] = st.text_input(
                            labels[field],
                            value=str(row.get(field) or ""),
                            key=f"edit_{table}_{field}",
                        )

            c1, c2 = st.columns(2)
            update = c1.form_submit_button("Atualizar", type="primary")
            delete = c2.form_submit_button("Excluir")

        if update:
            if pdv:
                vals["pdv"] = str(vals.get("pdv", "")).strip().upper()

            missing = [
                labels[f]
                for f in fields
                if str(vals.get(f, "")).strip() == ""
            ]

            if missing:
                st.error(
                    "Preencha todos os campos: " + ", ".join(missing)
                )
            elif pdv and not re.fullmatch(
                r"[A-Z]{3}", vals.get("pdv", "")
            ):
                st.error(
                    "O PDV deve conter exatamente três letras maiúsculas."
                )
            else:
                try:
                    save_record(table, vals, row["id"])
                    st.success("Registro atualizado.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao atualizar: {e}")

        if delete:
            try:
                delete_record(table, row["id"])
                st.success("Registro excluído.")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao excluir: {e}")

    else:
        st.info("Nenhum registro cadastrado.")


def filter_em_uso(df, avariados_df=None):
    """Filtra coletores em uso e exclui seriais com avaria ainda não reintegrada."""
    if df.empty:
        return df

    status_columns = [col for col in ["status", "situacao"] if col in df.columns]
    if not status_columns:
        return df.iloc[0:0].copy()

    mask = pd.Series(False, index=df.index)
    for col in status_columns:
        valores = (
            df[col]
            .fillna("")
            .astype(str)
            .str.upper()
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )
        mask |= valores.eq("EM USO")
    result = df[mask].copy()

    if avariados_df is not None and not avariados_df.empty:
        if "serial" in result.columns and "serial" in avariados_df.columns:
            status = avariados_df.get(
                "status", pd.Series("EM MANUTENÇÃO", index=avariados_df.index)
            ).fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip()
            bloqueados = avariados_df.loc[
                status.isin(["EM MANUTENÇÃO", "REPARADO", "SUCATA"]),
                "serial",
            ].fillna("").astype(str).str.strip()
            bloqueados = set(x for x in bloqueados if x)
            result = result[
                ~result["serial"].fillna("").astype(str).str.strip().isin(bloqueados)
            ]

    return result.copy()


def render_bar_chart(df, x, y, horizontal=False, labels=None):
    fig = px.bar(
        df,
        x=x,
        y=y,
        orientation="h" if horizontal else "v",
        text="Quantidade" if "Quantidade" in df.columns else None,
        labels=labels or {},
    )

    if horizontal:
        fig.update_layout(
            yaxis={"categoryorder": "total ascending"},
            margin=dict(l=10, r=20, t=10, b=10),
        )
    else:
        fig.update_traces(textposition="outside")
        fig.update_layout(
            showlegend=False,
            margin=dict(l=10, r=20, t=20, b=10),
        )

    st.plotly_chart(fig, use_container_width=True)


def pagina_avariados():
    st.title("Avariados")
    st.caption("Acompanhe manutenção, reparo e baixa dos coletores pelo número de série.")

    with st.expander("➕ Registrar coletor avariado", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            serial = campo_serial("NÚMERO DE SÉRIE", "avaria", c1, modelo_key="avaria_modelo")
            modelo_sugerido_avaria = str(obter_serial(serial).get("modelo") or "")
            modelo_key = "avaria_modelo"
            if modelo_key not in st.session_state:
                st.session_state[modelo_key] = modelo_sugerido_avaria
            modelo = c1.text_input("MODELO", key=modelo_key)
            if modelo_sugerido_avaria:
                c1.caption(f"Modelo identificado pelo serial: {modelo_sugerido_avaria}")
            setor = c1.text_input("SETOR ONDE ESTAVA", key="avaria_setor")
            usuario = campo_usuario("USUÁRIO", "avaria", c1, matricula_key="avaria_matricula")
        with c2:
            matricula_auto = obter_matricula(usuario)
            if matricula_auto and st.session_state.get("avaria_matricula") != matricula_auto:
                st.session_state["avaria_matricula"] = matricula_auto
            matricula = c2.text_input("MATRÍCULA DO USUÁRIO", key="avaria_matricula", disabled=bool(matricula_auto))
            defeito = c2.text_input("ONDE / QUAL DEFEITO", key="avaria_defeito")
            conserto = c2.selectbox("TEM CONSERTO (ATT)", ["", "SIM", "NÃO"], key="avaria_conserto")
            sucata = c2.selectbox("SUCATA", ["NÃO", "SIM"], key="avaria_sucata")
        observacao = st.text_area("OBSERVAÇÃO (COMO ACONTECEU)", key="avaria_observacao")
        salvar = st.button("Registrar avaria", type="primary", key="salvar_avaria")

        if salvar:
            if not serial.strip():
                st.error("Informe o número de série.")
            else:
                try:
                    modelo_final = str(obter_serial(serial).get("modelo") or modelo.strip().upper())
                    payload = {
                        "serial": serial.strip().upper(),
                        "modelo": modelo_final,
                        "setor": setor.strip(),
                        "usuario": usuario.strip(),
                        "matricula_usuario": matricula.strip(),
                        "onde_defeito": defeito.strip(),
                        "tem_conserto_att": conserto,
                        "sucata": sucata,
                        "status": "SUCATA" if sucata == "SIM" else "EM MANUTENÇÃO",
                        "observacao": observacao.strip(),
                    }
                    cadastro = (
                        supabase.table("coletores")
                        .select("*")
                        .eq("serial", serial.strip())
                        .execute()
                    )
                    if not cadastro.data:
                        st.error("Esse SERIAL não foi encontrado na aba Coletores. Confira o número antes de registrar a avaria.")
                    else:
                        coletor_original = cadastro.data[0]
                        campos_status = {}
                        if "status" in coletor_original:
                            campos_status["status"] = "AVARIADO"
                        if "situacao" in coletor_original:
                            campos_status["situacao"] = "AVARIADO"
                        if not campos_status:
                            st.error("O cadastro desse coletor não possui coluna STATUS ou SITUAÇÃO para atualizar.")
                        else:
                            save_record("avariados", payload)
                            supabase.table("coletores").update(campos_status).eq("id", coletor_original["id"]).execute()
                            st.success("Avaria registrada. O coletor foi marcado como AVARIADO.")
                            st.rerun()
                except Exception as e:
                    st.error(f"Erro ao registrar avaria: {e}")

    avarias = fetch("avariados")
    if avarias.empty:
        st.info("Nenhum coletor avariado cadastrado.")
        return

    if "status" not in avarias.columns:
        st.error("A tabela avariados ainda precisa da coluna status. Execute o SQL informado antes de usar esta tela.")
        return

    status_series = avarias["status"].fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip()
    # A lista principal mostra apenas equipamentos ainda em manutenção ou sucata.
    ativos = avarias[status_series.isin(["EM MANUTENÇÃO", "SUCATA"])].copy()
    reparados = avarias[status_series.eq("REPARADO")].copy()

    st.subheader("Coletores avariados")
    if ativos.empty:
        st.info("Não há coletores aguardando manutenção nem registros de sucata.")
    else:
        show_table(ativos, AVARIADO_LABELS)
        st.markdown("**Atualizar situação do reparo**")
        opcoes = {
            f"{r.get('serial', 'SEM SERIAL')} — {r.get('modelo', '')} — {r.get('status', '')} (ID {r.get('id')})": r
            for _, r in ativos.iterrows()
        }
        selecionado = st.selectbox("Selecione a ocorrência", list(opcoes.keys()), key="seleciona_avaria")
        registro = opcoes[selecionado]
        status_atual = str(registro.get("status") or "EM MANUTENÇÃO").upper().strip()
        status_opcoes = ["EM MANUTENÇÃO", "REPARADO", "SUCATA"]
        with st.form(f"status_avaria_{registro['id']}"):
            novo_status = st.selectbox(
                "Status",
                status_opcoes,
                index=status_opcoes.index(status_atual) if status_atual in status_opcoes else 0,
            )
            salvar_status = st.form_submit_button("Salvar status")
        if salvar_status:
            try:
                save_record("avariados", {"status": novo_status}, registro["id"])
                if novo_status == "REPARADO":
                    st.success("Coletor marcado como REPARADO. Ele saiu da lista de avariados; o histórico foi mantido.")
                else:
                    st.success("Status atualizado. O histórico da avaria foi preservado.")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao atualizar status: {e}")

    # Reparados ficam fora da lista de avariados, mas aguardam reintegração manual.
    st.divider()
    st.subheader("Coletores reparados — aguardando retorno ao uso")
    if reparados.empty:
        st.info("Não há coletores reparados aguardando reintegração.")
    else:
        show_table(reparados, AVARIADO_LABELS)
        opcoes_reparados = {
            f"{r.get('serial', 'SEM SERIAL')} — {r.get('modelo', '')} (ID {r.get('id')})": r
            for _, r in reparados.iterrows()
        }
        escolhido_reparado = st.selectbox(
            "Selecione o coletor reparado para reintegrar",
            list(opcoes_reparados.keys()),
            key="seleciona_reparado_reintegracao",
        )
        registro = opcoes_reparados[escolhido_reparado]
        serial_reparado = str(registro.get("serial") or "").strip()
        try:
            resultado = supabase.table("coletores").select("*").eq("serial", serial_reparado).execute()
            coletores_encontrados = resultado.data or []
        except Exception as e:
            st.error(f"Erro ao localizar o coletor original: {e}")
            coletores_encontrados = []

        if not coletores_encontrados:
            st.warning("Não encontrei esse serial na tabela Coletores. Confira o número de série e cadastre o equipamento original antes do retorno.")
        else:
            coletor = coletores_encontrados[0]
            st.text_input("Número de série", value=serial_reparado, disabled=True)
            novo_setor = st.text_input("NOVO SETOR / GALPÃO", key=f"retorno_setor_{registro['id']}")
            novo_usuario = campo_usuario(
                "NOVO USUÁRIO / RESPONSÁVEL",
                f"retorno_{registro['id']}",
                matricula_key=f"retorno_matricula_{registro['id']}",
            )
            matricula_auto_retorno = obter_matricula(novo_usuario)
            matricula_retorno = st.text_input(
                "MATRÍCULA DO NOVO USUÁRIO",
                key=f"retorno_matricula_{registro['id']}",
                disabled=bool(matricula_auto_retorno),
            )
            nova_funcao = st.selectbox("FUNÇÃO", valores_opcao("funcao"), key=f"retorno_funcao_{registro['id']}")
            confirmar = st.button("Confirmar retorno para uso", type="primary", use_container_width=True, key=f"confirmar_retorno_{registro['id']}")

            if confirmar:
                if not novo_setor.strip() or not novo_usuario.strip():
                    st.error("Informe manualmente o novo setor e o novo responsável.")
                else:
                    try:
                        alteracoes = {}
                        if "status" in coletor:
                            alteracoes["status"] = "EM USO"
                        if "situacao" in coletor:
                            alteracoes["situacao"] = "EM USO"
                        if "galpao_setor" in coletor:
                            alteracoes["galpao_setor"] = novo_setor.strip()
                        if "usuario_novo" in coletor:
                            alteracoes["usuario_novo"] = novo_usuario.strip()
                        if "matricula" in coletor:
                            alteracoes["matricula"] = matricula_retorno.strip()
                        if "funcao" in coletor:
                            alteracoes["funcao"] = nova_funcao.strip()
                        if not alteracoes:
                            st.error("Não encontrei no cadastro do coletor os campos de status/situação para reativá-lo.")
                        elif not any(campo in alteracoes for campo in ["status", "situacao"]):
                            st.error("O cadastro original não possui campo status/situação. Não foi possível reativar o coletor.")
                        else:
                            supabase.table("coletores").update(alteracoes).eq("id", coletor["id"]).execute()
                            save_record("avariados", {"status": "REINTEGRADO"}, registro["id"])
                            st.success("Coletor retornou para uso. O registro da avaria foi mantido no histórico.")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao reintegrar coletor: {e}")


if page == "Dashboard":
    st.title("Dashboard • Controle de Coletores")

    coletores = fetch("coletores")
    pdvs = fetch("quantidade_pdv")
    modelos = fetch("quantidade_modelo")
    avariados = fetch("avariados")

    em_uso_df = filter_em_uso(coletores, avariados)
    total_em_uso = len(em_uso_df)
    if not avariados.empty and "status" in avariados.columns:
        total_avariados = int(avariados["status"].fillna("EM MANUTENÇÃO").astype(str).str.upper().str.strip().isin(["EM MANUTENÇÃO", "SUCATA"]).sum())
    else:
        total_avariados = len(avariados)

    total_modelos = 0
    if not modelos.empty and "quantidade" in modelos.columns:
        total_modelos = int(
            pd.to_numeric(
                modelos["quantidade"], errors="coerce"
            ).fillna(0).sum()
        )

    # Indicadores principais: removido o indicador "SUBSTITUIR".
    m1, m2, m3 = st.columns(3)
    m1.metric("COLETORES EM USO", total_em_uso)
    m2.metric("COLETORES AVARIADOS", total_avariados)
    m3.metric("QUANTIDADE TOTAL POR MODELO", total_modelos)

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("COLETORES EM USO POR FUNÇÃO")

        if not em_uso_df.empty and "funcao" in em_uso_df.columns:
            funcoes = (
                em_uso_df["funcao"]
                .fillna("")
                .astype(str)
                .str.strip()
            )
            funcoes = funcoes[funcoes != ""]

            if not funcoes.empty:
                chart_funcao = (
                    funcoes.value_counts()
                    .rename_axis("Função")
                    .reset_index(name="Quantidade")
                )
                fig_funcao = px.bar(
                    chart_funcao,
                    x="Quantidade",
                    y="Função",
                    orientation="h",
                    text="Quantidade",
                    labels={
                        "Função": "Função",
                        "Quantidade": "Coletores",
                    },
                )
                fig_funcao.update_layout(
                    yaxis={"categoryorder": "total ascending"},
                    margin=dict(l=10, r=20, t=10, b=10),
                )
                st.plotly_chart(
                    fig_funcao,
                    use_container_width=True,
                )
            else:
                st.info("Ainda não há funções cadastradas para coletores em uso.")
        else:
            st.info(
                "Não há coletores identificados como EM USO. "
                "Confira o campo SITUAÇÃO ou STATUS no cadastro."
            )

    with right:
        st.subheader("QUANTIDADE DE COLETORES POR PDV")

        if not pdvs.empty and {"pdv", "quantidade"}.issubset(pdvs.columns):
            pdv_chart = pdvs[["pdv", "quantidade"]].copy()
            pdv_chart["quantidade"] = pd.to_numeric(
                pdv_chart["quantidade"],
                errors="coerce",
            ).fillna(0)
            pdv_chart = (
                pdv_chart.groupby("pdv", as_index=False)["quantidade"]
                .sum()
                .rename(columns={"quantidade": "Quantidade"})
            )

            fig_pdv = px.bar(
                pdv_chart,
                x="Quantidade",
                y="pdv",
                orientation="h",
                text="Quantidade",
                labels={
                    "pdv": "PDV",
                    "Quantidade": "Coletores",
                },
            )
            fig_pdv.update_layout(
                yaxis={"categoryorder": "total ascending"},
                margin=dict(l=10, r=20, t=10, b=10),
            )
            st.plotly_chart(fig_pdv, use_container_width=True)
        else:
            st.info("Cadastre as quantidades por PDV para visualizar o gráfico.")

    st.subheader("QUANTIDADE DE COLETORES POR MODELO")

    if not modelos.empty and {"modelo", "quantidade"}.issubset(modelos.columns):
        modelo_chart = modelos[["modelo", "quantidade"]].copy()
        modelo_chart["quantidade"] = pd.to_numeric(
            modelo_chart["quantidade"],
            errors="coerce",
        ).fillna(0)
        modelo_chart = (
            modelo_chart.groupby("modelo", as_index=False)["quantidade"]
            .sum()
            .rename(columns={"quantidade": "Quantidade"})
        )

        fig_modelo = px.bar(
            modelo_chart,
            x="modelo",
            y="Quantidade",
            text="Quantidade",
            labels={
                "modelo": "Modelo",
                "Quantidade": "Coletores",
            },
        )
        fig_modelo.update_traces(textposition="outside")
        fig_modelo.update_layout(
            showlegend=False,
            margin=dict(l=10, r=20, t=20, b=10),
        )
        st.plotly_chart(fig_modelo, use_container_width=True)
    else:
        st.info("Cadastre as quantidades por modelo para visualizar o gráfico.")

    st.subheader("ÚLTIMOS COLETORES EM USO")
    show_table(em_uso_df.head(8), COLLECTOR_LABELS)


elif page == "Cadastro de Coletores":
    st.title("Cadastro de Coletores")
    st.caption("Cadastre o equipamento. O serial precisa estar cadastrado com seus vínculos; ao selecioná-lo, os dados relacionados são preenchidos automaticamente.")
    with st.container():
        collector_form()


elif page == "Coletores":
    st.title("Coletores")
    st.caption("Lista patrimonial dos equipamentos cadastrados. Novos registros aparecem aqui automaticamente após salvar na aba Cadastro de Coletores.")
    df = fetch("coletores")
    st.subheader("Coletores cadastrados")

    if not df.empty:
        q = st.text_input(
            "Pesquisar por serial, usuário, modelo, setor ou status"
        )
        filtered = df

        if q:
            mask = filtered.astype(str).apply(
                lambda col: col.str.contains(
                    q,
                    case=False,
                    na=False,
                )
            ).any(axis=1)
            filtered = filtered[mask]

        show_table(filtered, COLLECTOR_LABELS)
        st.markdown("**Editar ou excluir coletor**")

        choices = {
            f"{row.get('serial')} — {row.get('modelo')} ({row.get('id')})": row
            for _, row in df.iterrows()
        }

        chosen = st.selectbox(
            "Selecione o coletor",
            list(choices.keys()),
        )
        selected = choices[chosen]

        with st.expander("Editar coletor selecionado"):
            collector_form(
                selected,
                key_prefix=f"edit_{selected['id']}",
            )

            if st.button(
                "Excluir coletor selecionado",
                key=f"delete_col_{selected['id']}",
            ):
                try:
                    delete_record("coletores", selected["id"])
                    st.success("Coletor excluído.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao excluir: {e}")
    else:
        st.info("Nenhum coletor cadastrado.")


elif page == "Quantidade por PDV":
    generic_crud(
        "quantidade_pdv",
        "Quantidade usada em cada PDV",
        ["pdv", "quantidade"],
        {
            "pdv": "PDV (3 letras maiúsculas)",
            "quantidade": "QUANTIDADE",
        },
        pdv=True,
    )
    st.caption(
        "Exemplos válidos: TDC, PDC. "
        "O sistema converte a sigla para maiúsculas."
    )


elif page == "Quantidade por Modelo":
    generic_crud(
        "quantidade_modelo",
        "Quantidade geral por modelo",
        ["modelo", "quantidade"],
        {
            "modelo": "MODELO",
            "quantidade": "QUANTIDADE",
        },
        suggestions=[r for r in valores_opcao("modelo") if r],
    )


elif page == "Avariados":
    pagina_avariados()


elif page == "Exportações":
    st.title("Exportações para Excel")
    st.write("Escolha um módulo ou gere um relatório geral.")

    datasets = {
        "COLETORES": fetch("coletores"),
        "QUANTIDADE POR PDV": fetch("quantidade_pdv"),
        "QUANTIDADE POR MODELO": fetch("quantidade_modelo"),
        "AVARIADOS": fetch("avariados"),
    }

    module = st.selectbox(
        "Exportar módulo",
        list(datasets.keys()),
    )

    st.download_button(
        "📥 Baixar módulo selecionado (.xlsx)",
        data=excel_bytes({module: datasets[module]}),
        file_name=f"{module.lower().replace(' ', '_')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    st.divider()
    st.subheader("Relatório geral")

    st.download_button(
        "📊 Baixar todos os módulos em abas separadas",
        data=excel_bytes(datasets),
        file_name="relatorio_geral_coletores_tdc.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    combined = []
    for module_name, frame in datasets.items():
        if not frame.empty:
            temp = frame.drop(
                columns=["id", "created_at", "updated_at"],
                errors="ignore",
            ).copy()
            temp.insert(0, "MODULO", module_name)
            combined.append(temp)

    combined_df = (
        pd.concat(combined, ignore_index=True, sort=False)
        if combined
        else pd.DataFrame({"MODULO": ["Sem registros"]})
    )

    st.download_button(
        "📄 Baixar todos os módulos em uma única planilha",
        data=excel_bytes({"GERAL": combined_df}),
        file_name="todos_modulos_coletores_tdc.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


st.sidebar.divider()
st.sidebar.caption("Controle de Coletores • TDC")
