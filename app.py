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
    "serial", "situacao", "usuario_novo", "usuario_antigo", "funcao",
    "galpao_setor", "modelo", "fabricante", "numero_coletor", "finalidade",
    "fornecedor", "data_compra", "nota_fiscal", "status", "detalhes",
]

COLLECTOR_LABELS = {
    "serial": "SERIAL",
    "situacao": "SITUAÇÃO",
    "usuario_novo": "USUÁRIO NOVO",
    "usuario_antigo": "USUÁRIO ANTIGO",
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

SUGGESTED_MODELS = ["UROVO", "ZEBRA", "HONEYWELL", "HPRT", "MOV FEST"]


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


def collector_form(existing=None, key_prefix="new"):
    # Corrige o ValueError: Series/DataFrame não pode ser avaliado como True/False.
    is_new = existing is None

    if existing is None:
        existing = {}
    elif isinstance(existing, pd.Series):
        existing = existing.to_dict()
    elif isinstance(existing, pd.DataFrame):
        existing = existing.iloc[0].to_dict() if not existing.empty else {}

    with st.form(
        f"{key_prefix}_collector_form",
        clear_on_submit=is_new,
    ):
        cols = st.columns(3)
        values = {}

        for i, field in enumerate(COLLECTOR_FIELDS):
            with cols[i % 3]:
                if field == "data_compra":
                    raw = existing.get(field)
                    try:
                        d = (
                            date.fromisoformat(str(raw)[:10])
                            if raw
                            else date.today()
                        )
                    except Exception:
                        d = date.today()

                    values[field] = st.date_input(
                        COLLECTOR_LABELS[field],
                        value=d,
                        key=f"{key_prefix}_{field}",
                    )

                elif field == "detalhes":
                    values[field] = st.text_area(
                        COLLECTOR_LABELS[field],
                        value=str(existing.get(field) or ""),
                        key=f"{key_prefix}_{field}",
                    )

                else:
                    values[field] = st.text_input(
                        COLLECTOR_LABELS[field],
                        value=str(existing.get(field) or ""),
                        key=f"{key_prefix}_{field}",
                    )

        submitted = st.form_submit_button(
            "Atualizar coletor" if not is_new else "Cadastrar coletor",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        missing = [
            COLLECTOR_LABELS[f]
            for f in COLLECTOR_FIELDS
            if not str(values.get(f, "")).strip()
        ]

        if missing:
            st.error(
                "Preencha todos os campos obrigatórios: "
                + ", ".join(missing)
            )
        else:
            values["data_compra"] = values["data_compra"].isoformat()

            try:
                save_record("coletores", values, existing.get("id"))
                st.success("Coletor salvo com sucesso.")
                st.rerun()
            except Exception as e:
                st.error(
                    "Não foi possível salvar. Verifique se o SERIAL "
                    f"já existe. Detalhe: {e}"
                )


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
        with st.form("novo_avariado", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                serial = st.text_input("NÚMERO DE SÉRIE")
                modelo = st.text_input("MODELO")
                setor = st.text_input("SETOR ONDE ESTAVA")
                usuario = st.text_input("USUÁRIO")
            with c2:
                matricula = st.text_input("MATRÍCULA DO USUÁRIO")
                defeito = st.text_input("ONDE / QUAL DEFEITO")
                conserto = st.selectbox("TEM CONSERTO (ATT)", ["", "SIM", "NÃO"])
                sucata = st.selectbox("SUCATA", ["NÃO", "SIM"])
            observacao = st.text_area("OBSERVAÇÃO (COMO ACONTECEU)")
            salvar = st.form_submit_button("Registrar avaria", type="primary")

        if salvar:
            if not serial.strip():
                st.error("Informe o número de série.")
            else:
                try:
                    payload = {
                        "serial": serial.strip(),
                        "modelo": modelo.strip(),
                        "setor": setor.strip(),
                        "usuario": usuario.strip(),
                        "matricula_usuario": matricula.strip(),
                        "onde_defeito": defeito.strip(),
                        "tem_conserto_att": conserto,
                        "sucata": sucata,
                        "status": "SUCATA" if sucata == "SIM" else "EM MANUTENÇÃO",
                        "observacao": observacao.strip(),
                    }
                    # Localiza o coletor cadastrado e atualiza seu status no cadastro principal.
                    cadastro = (
                        supabase.table("coletores")
                        .select("*")
                        .eq("serial", serial.strip())
                        .execute()
                    )
                    if not cadastro.data:
                        st.error(
                            "Esse SERIAL não foi encontrado na aba Coletores. "
                            "Confira o número antes de registrar a avaria."
                        )
                    else:
                        coletor_original = cadastro.data[0]
                        campos_status = {}
                        if "status" in coletor_original:
                            campos_status["status"] = "AVARIADO"
                        if "situacao" in coletor_original:
                            campos_status["situacao"] = "AVARIADO"

                        if not campos_status:
                            st.error(
                                "O cadastro desse coletor não possui coluna STATUS "
                                "ou SITUAÇÃO para atualizar. Nenhuma avaria foi gravada."
                            )
                        else:
                            save_record("avariados", payload)
                            supabase.table("coletores").update(campos_status).eq(
                                "id", coletor_original["id"]
                            ).execute()
                            st.success(
                                "Avaria registrada. O cadastro principal foi atualizado "
                                "para AVARIADO e o coletor saiu da lista e da contagem de EM USO."
                            )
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
            with st.form(f"retorno_coletor_{registro['id']}"):
                st.text_input("Número de série", value=serial_reparado, disabled=True)
                novo_setor = st.text_input("NOVO SETOR / GALPÃO")
                novo_usuario = st.text_input("NOVO USUÁRIO / RESPONSÁVEL")
                nova_funcao = st.text_input("FUNÇÃO")
                confirmar = st.form_submit_button("Confirmar retorno para uso", type="primary", use_container_width=True)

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


elif page == "Coletores":
    st.title("Coletores")
    st.caption(
        "Cadastro patrimonial dos equipamentos. "
        "Todos os 15 campos são obrigatórios."
    )

    with st.expander("➕ Cadastrar novo coletor", expanded=True):
        collector_form()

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
        suggestions=SUGGESTED_MODELS,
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
