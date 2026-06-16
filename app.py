import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Monitoramento Logístico",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

PALETTE = {
    "ink": "#0f2850",
    "muted": "#64748b",
    "ok": "#16a34a",
    "warn": "#f59e0b",
    "bad": "#dc2626",
    "neutral": "#94a3b8",
}
SCALE = ["#22c55e", "#f59e0b", "#dc2626"]

RAW = [
    (301, "RotaMax", "Sudeste", 3, 7),
    (302, "ViaCargo", "Sul", 5, 5),
    (303, "FlashLog", "Nordeste", 4, 9),
    (304, "RotaMax", "Norte", 6, 4),
    (305, "ViaCargo", "Centro-Oeste", 2, 6),
    (306, "FlashLog", "Sul", 5, 12),
    (307, "RotaMax", "Sul", 6, 9),
    (308, "ViaCargo", "Sudeste", 3, 4),
    (309, "FlashLog", "Norte", 5, 5),
    (310, "ViaCargo", "Nordeste", 4, 8),
]


def inject_style():
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem; padding-bottom: 3rem;}
        .kpi {
            background:#fff; border:1px solid #e8edf3; border-radius:14px;
            padding:18px 20px; box-shadow:0 2px 10px rgba(15,40,80,.05); height:100%;
        }
        .kpi .lbl {font-size:.76rem; color:#64748b; font-weight:600;
            text-transform:uppercase; letter-spacing:.04em;}
        .kpi .val {font-size:2rem; font-weight:700; color:#0f2850; line-height:1.15;}
        .kpi .sub {font-size:.8rem; color:#94a3b8;}
        .flag {border-radius:12px; padding:13px 18px; margin-bottom:10px;
            font-size:.92rem; border-left:5px solid;}
        .flag.bad {background:#fef2f2; border-color:#dc2626; color:#7f1d1d;}
        .flag.warn {background:#fffbeb; border-color:#f59e0b; color:#78350f;}
        .flag.ok {background:#f0fdf4; border-color:#16a34a; color:#14532d;}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data
def load_data():
    df = pd.DataFrame(RAW, columns=["id_entrega", "transportadora", "regiao", "prazo_dias", "dias_reais"])
    df["atraso_dias"] = df["dias_reais"] - df["prazo_dias"]
    df["atrasada"] = df["atraso_dias"] > 0
    df["dias_atraso"] = df["atraso_dias"].clip(lower=0)
    df["status"] = df["atrasada"].map({True: "Atrasada", False: "No prazo"})
    return df


def aggregate(df, dim):
    out = (
        df.groupby(dim)
        .agg(entregas=("id_entrega", "count"),
             atrasadas=("atrasada", "sum"),
             atraso_total=("dias_atraso", "sum"))
        .reset_index()
    )
    out["taxa"] = out["atrasadas"] / out["entregas"] * 100
    return out


def sidebar_filters(df):
    st.sidebar.header("Filtros")
    transp = st.sidebar.multiselect(
        "Transportadora",
        sorted(df["transportadora"].unique()),
        default=sorted(df["transportadora"].unique()),
    )
    regiao = st.sidebar.multiselect(
        "Região",
        sorted(df["regiao"].unique()),
        default=sorted(df["regiao"].unique()),
    )
    status = st.sidebar.radio(
        "Status", ["Todas", "Apenas atrasadas", "Apenas no prazo"], index=0
    )

    view = df[df["transportadora"].isin(transp) & df["regiao"].isin(regiao)].copy()
    if status == "Apenas atrasadas":
        view = view[view["atrasada"]]
    elif status == "Apenas no prazo":
        view = view[~view["atrasada"]]

    st.sidebar.divider()
    st.sidebar.metric("Entregas no recorte", len(view))
    return view


def kpi(col, label, value, sub=""):
    col.markdown(
        f'<div class="kpi"><div class="lbl">{label}</div>'
        f'<div class="val">{value}</div><div class="sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def render_kpis(df):
    total = len(df)
    atrasadas = int(df["atrasada"].sum())
    no_prazo = total - atrasadas
    taxa = atrasadas / total * 100 if total else 0
    atraso_medio = df.loc[df["atrasada"], "dias_atraso"].mean() if atrasadas else 0
    pior = df.loc[df["dias_atraso"].idxmax()] if atrasadas else None

    cols = st.columns(5)
    kpi(cols[0], "Total de entregas", total)
    kpi(cols[1], "Entregas atrasadas", atrasadas, f"{no_prazo} no prazo")
    kpi(cols[2], "Taxa de atraso", f"{taxa:.0f}%", "do recorte atual")
    kpi(cols[3], "Atraso médio", f"{atraso_medio:.1f} dias", "entre as atrasadas")
    kpi(
        cols[4], "Pior atraso",
        f"+{int(pior['dias_atraso'])} dias" if pior is not None else "—",
        f"{pior['transportadora']} · {pior['regiao']}" if pior is not None else "",
    )


def flag(kind, html):
    st.markdown(f'<div class="flag {kind}">{html}</div>', unsafe_allow_html=True)


def render_alerts(by_transp, by_regiao, has_delays):
    st.subheader("Alertas e destaques automáticos")
    if not has_delays:
        flag("ok", "🟢 Nenhuma entrega atrasada no recorte atual.")
        return

    pior_taxa = by_transp.sort_values("taxa", ascending=False).iloc[0]
    pior_impacto = by_transp.sort_values("atraso_total", ascending=False).iloc[0]
    criticas = by_regiao.loc[by_regiao["taxa"] == 100, "regiao"].tolist()
    saudaveis = by_regiao.loc[by_regiao["taxa"] == 0, "regiao"].tolist()

    flag("bad", f"🔴 <b>Maior índice de atraso:</b> {pior_taxa['transportadora']} "
                f"({pior_taxa['taxa']:.0f}% das entregas atrasadas).")
    flag("warn", f"🟠 <b>Maior impacto acumulado:</b> {pior_impacto['transportadora']} "
                 f"soma {int(pior_impacto['atraso_total'])} dias de atraso.")
    if criticas:
        flag("bad", f"🔴 <b>Regiões críticas (100% de atraso):</b> {', '.join(criticas)}.")
    if saudaveis:
        flag("ok", f"🟢 <b>Regiões saudáveis (0% de atraso):</b> {', '.join(saudaveis)}.")


def rate_bar(data, dim, title):
    ordered = data.sort_values("taxa")
    fig = px.bar(
        ordered, x="taxa", y=dim, orientation="h",
        text=ordered["taxa"].map(lambda v: f"{v:.0f}%"),
        color="taxa", color_continuous_scale=SCALE,
        labels={"taxa": "Taxa de atraso (%)", dim: ""},
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(coloraxis_showscale=False, height=300, xaxis_range=[0, 110],
                      margin=dict(l=10, r=20, t=10, b=10))
    st.subheader(title)
    st.plotly_chart(fig, use_container_width=True)


def render_volume(df):
    st.subheader("Volume por transportadora")
    base = df.groupby(["transportadora", "status"]).size().reset_index(name="qtd")
    fig = px.bar(
        base, x="transportadora", y="qtd", color="status", barmode="stack",
        color_discrete_map={"Atrasada": PALETTE["bad"], "No prazo": PALETTE["ok"]},
        labels={"qtd": "Nº de entregas", "transportadora": "", "status": ""},
    )
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                      legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, use_container_width=True)


def render_prazo_real(df):
    st.subheader("Prazo previsto x dias reais")
    d = df.sort_values("id_entrega")
    fig = go.Figure()
    fig.add_bar(x=d["id_entrega"].astype(str), y=d["prazo_dias"],
                name="Prazo previsto", marker_color=PALETTE["neutral"])
    fig.add_bar(x=d["id_entrega"].astype(str), y=d["dias_reais"], name="Dias reais",
                marker_color=d["atrasada"].map({True: PALETTE["bad"], False: PALETTE["ok"]}))
    fig.update_layout(barmode="group", height=320, xaxis_title="ID da entrega",
                      yaxis_title="Dias", margin=dict(l=10, r=10, t=10, b=10),
                      legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, use_container_width=True)


def render_priority(df):
    st.subheader("Priorização — entregas mais críticas")
    st.caption("Ordenadas pelos dias de atraso. As do topo exigem ação imediata.")
    criticas = df[df["atrasada"]].sort_values("dias_atraso", ascending=False)
    if criticas.empty:
        st.info("Não há entregas atrasadas no recorte atual.")
        return
    fig = px.bar(
        criticas, x="dias_atraso", y=criticas["id_entrega"].astype(str), orientation="h",
        text="dias_atraso", color="dias_atraso",
        color_continuous_scale=["#fca5a5", "#dc2626", "#7f1d1d"],
        hover_data=["transportadora", "regiao"],
        labels={"dias_atraso": "Dias de atraso", "y": "ID da entrega"},
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(coloraxis_showscale=False, height=max(260, 42 * len(criticas)),
                      yaxis=dict(autorange="reversed", title="ID da entrega"),
                      margin=dict(l=10, r=20, t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)


def render_table(df):
    st.subheader("Tabela detalhada")
    cols = ["id_entrega", "transportadora", "regiao", "prazo_dias",
            "dias_reais", "dias_atraso", "status"]
    rename = {"id_entrega": "ID", "transportadora": "Transportadora", "regiao": "Região",
              "prazo_dias": "Prazo (dias)", "dias_reais": "Reais (dias)",
              "dias_atraso": "Atraso (dias)", "status": "Status"}
    table = df[cols].sort_values("dias_atraso", ascending=False).rename(columns=rename)
    styler = table.style.apply(
        lambda r: [f"background-color: {'#fef2f2' if r['Status'] == 'Atrasada' else '#f0fdf4'}"] * len(r),
        axis=1,
    )
    st.dataframe(styler, use_container_width=True, hide_index=True)


def main():
    inject_style()
    df = load_data()

    st.title("🚚 Monitoramento Inteligente de Entregas")
    st.caption("Regra de negócio: a entrega é considerada **atrasada** quando `dias_reais > prazo_dias`.")

    view = sidebar_filters(df)
    if view.empty:
        st.warning("Nenhuma entrega corresponde aos filtros selecionados.")
        return

    render_kpis(view)
    st.write("")

    by_transp = aggregate(view, "transportadora")
    by_regiao = aggregate(view, "regiao")
    render_alerts(by_transp, by_regiao, bool(view["atrasada"].sum()))
    st.divider()

    left, right = st.columns(2)
    with left:
        rate_bar(by_transp, "transportadora", "Comparação entre transportadoras")
    with right:
        rate_bar(by_regiao, "regiao", "Análise por região")

    a, b = st.columns(2)
    with a:
        render_volume(view)
    with b:
        render_prazo_real(view)

    st.divider()
    render_priority(view)
    render_table(view)


if __name__ == "__main__":
    main()
