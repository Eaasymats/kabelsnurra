"""
HVDC Kabeldimensionering
------------------------
Streamlit-snurra för dimensionering av AXQJ 0,6/1 kV aluminiumkabel
i högspänt likströmsnät (900 VDC som default).

Kabeln har 4 ledare där 2 parallellkopplas för plus och 2 för minus.

Kör lokalt:
    pip install -r requirements.txt
    streamlit run app.py
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Default kabelbibliotek
# ---------------------------------------------------------------------------
# Full IEC 60228 standardserie för AXQJ 0,6/1 kV aluminium, 4-ledare, PEX
# R20    = DC-resistans vid 20 °C per ledare (Ω/km)
# I_mark = Strömvärde per ledare, förläggning i mark (A), jord 15 °C, ρ = 1 K·m/W
# I_luft = Strömvärde per ledare, förläggning i luft (A), 25 °C
#
# OBS: Typvärden från svenska kabeltillverkare — verifiera mot aktuellt datablad.
DEFAULT_CABLES = [
    {"Kabel": "AXQJ 4x25",  "Area": 25,  "R20": 1.200, "I_mark": 91,  "I_luft": 77,  "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x35",  "Area": 35,  "R20": 0.868, "I_mark": 113, "I_luft": 95,  "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x50",  "Area": 50,  "R20": 0.641, "I_mark": 137, "I_luft": 111, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x70",  "Area": 70,  "R20": 0.443, "I_mark": 170, "I_luft": 140, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x95",  "Area": 95,  "R20": 0.320, "I_mark": 202, "I_luft": 168, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x120", "Area": 120, "R20": 0.253, "I_mark": 230, "I_luft": 190, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x150", "Area": 150, "R20": 0.206, "I_mark": 260, "I_luft": 217, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x185", "Area": 185, "R20": 0.164, "I_mark": 295, "I_luft": 245, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x240", "Area": 240, "R20": 0.125, "I_mark": 340, "I_luft": 285, "Inkludera": True, "Pris": 0.0},
    {"Kabel": "AXQJ 4x300", "Area": 300, "R20": 0.100, "I_mark": 385, "I_luft": 325, "Inkludera": True, "Pris": 0.0},
]

ALPHA_AL = 0.00403  # Temperaturkoefficient aluminium, per °C

# ---------------------------------------------------------------------------
# Streamlit-konfiguration
# ---------------------------------------------------------------------------
st.set_page_config(page_title="HVDC Kabeldimensionering", page_icon="⚡", layout="wide")

# Session state: kabelbiblioteket persisteras mellan rerenderings
if "cable_db" not in st.session_state:
    st.session_state.cable_db = pd.DataFrame(DEFAULT_CABLES)

st.title("⚡ Kabeldimensionering HVDC")
st.caption("AXQJ 0,6/1 kV aluminiumkabel, 4-ledare, 2+2 parallellkoppling")

# ---------------------------------------------------------------------------
# Sidomeny: indata
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Indata")
    power_kw = st.number_input("Effekt (kW)", min_value=1.0, max_value=200.0, value=50.0, step=5.0)
    distance_m = st.number_input("Kabellängd (m)", min_value=1, max_value=2000, value=200, step=10)
    voltage = st.number_input("Systemspänning DC (V)", min_value=100, max_value=1500, value=900, step=10)
    max_drop_pct = st.number_input("Max spänningsfall (%)", min_value=0.5, max_value=10.0, value=3.0, step=0.5)
    installation = st.selectbox("Förläggningssätt", ["I mark (D)", "I luft / kabelstege (E)"])
    temp_op_c = st.slider("Driftstemperatur ledare (°C)", 20, 90, 70, 5,
                          help="PEX klarar 90 °C. Vid normal drift typiskt 50–70 °C.")

    with st.expander("Avancerade inställningar"):
        safety_margin = st.slider(
            "Säkerhetsmarginal ström (%)", 0, 30, 15, 5,
            help="Avdrag från teoretisk strömkapacitet."
        ) / 100
        dc_equiv = st.slider(
            "DC-ekvivalensfaktor", 1.0, 2.0, 1.73, 0.01,
            help="1,73 = √3, termisk ekvivalens mot 3-fas AC. Sänk för mer konservativ dimensionering."
        )

# ---------------------------------------------------------------------------
# Flikar
# ---------------------------------------------------------------------------
tab_dim, tab_lib, tab_info = st.tabs(["⚡ Dimensionering", "📚 Kabelbibliotek", "ℹ️ Om & metod"])

# ===========================================================================
# FLIK 2: Kabelbibliotek
# ===========================================================================
with tab_lib:
    st.subheader("Kabelbibliotek")
    st.markdown(
        "Välj vilka kablar som ska ingå i dimensioneringen genom att kryssa i **Använd**. "
        "Fyll i **Pris (kr/m)** för att få materialkostnad i dimensioneringsfliken. "
        "Resistans och strömvärden kan justeras om ni har exakta uppgifter från leverantör."
    )

    col_reset, _ = st.columns([1, 4])
    with col_reset:
        if st.button("🔄 Återställ till defaultvärden"):
            st.session_state.cable_db = pd.DataFrame(DEFAULT_CABLES)
            st.rerun()

    edited_db = st.data_editor(
        st.session_state.cable_db,
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        column_config={
            "Kabel":     st.column_config.TextColumn("Kabel", disabled=True, width="medium"),
            "Area":      st.column_config.NumberColumn("Area (mm²)", disabled=True, format="%d"),
            "R20":       st.column_config.NumberColumn("R₂₀ (Ω/km)", format="%.3f", min_value=0.01),
            "I_mark":    st.column_config.NumberColumn("I mark (A)", format="%d", min_value=0),
            "I_luft":    st.column_config.NumberColumn("I luft (A)", format="%d", min_value=0),
            "Inkludera": st.column_config.CheckboxColumn("Använd", help="Inkludera i dimensioneringen"),
            "Pris":      st.column_config.NumberColumn("Pris (kr/m)", format="%.2f", min_value=0.0,
                                                       help="Lämna 0 om pris saknas"),
        },
        key="cable_editor",
    )
    st.session_state.cable_db = edited_db

    n_active = int(edited_db["Inkludera"].sum())
    n_priced = int((edited_db["Pris"] > 0).sum())
    c1, c2 = st.columns(2)
    c1.metric("Aktiva kablar", f"{n_active} av {len(edited_db)}")
    c2.metric("Prissatta kablar", f"{n_priced} av {len(edited_db)}")

# ===========================================================================
# FLIK 1: Dimensionering
# ===========================================================================
with tab_dim:
    I_total = power_kw * 1000 / voltage
    I_per_conductor = I_total / 2
    temp_factor = 1 + ALPHA_AL * (temp_op_c - 20)

    # Filtrera till aktiva kablar, sortera på area
    active = st.session_state.cable_db[st.session_state.cable_db["Inkludera"]].copy()
    active = active.sort_values("Area").reset_index(drop=True)

    if len(active) == 0:
        st.warning(
            "🚫 **Inga kablar är aktiverade.** Gå till fliken **Kabelbibliotek** "
            "och kryssa i minst en kabel för att köra dimensioneringen."
        )
    else:
        # Nyckeltal
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Effekt", f"{power_kw:.0f} kW")
        c2.metric("Längd", f"{distance_m} m")
        c3.metric("Total DC-ström", f"{I_total:.1f} A")
        c4.metric("Per parallell ledare", f"{I_per_conductor:.1f} A")

        # Beräkningar per kabel
        rows = []
        for _, cable in active.iterrows():
            R_at_T = cable["R20"] * temp_factor
            R_loop = R_at_T * (distance_m / 1000)
            U_drop = I_total * R_loop
            U_drop_pct = U_drop / voltage * 100
            P_loss_w = I_total ** 2 * R_loop
            P_loss_pct = P_loss_w / (power_kw * 1000) * 100

            I_rated = cable["I_mark"] if "mark" in installation.lower() else cable["I_luft"]
            I_cap = I_rated * dc_equiv * (1 - safety_margin)
            util = (I_total / I_cap * 100) if I_cap > 0 else float("inf")

            material_cost = cable["Pris"] * distance_m if cable["Pris"] > 0 else None

            rows.append({
                "Kabel": cable["Kabel"],
                "Area (mm²)": int(cable["Area"]),
                "I per ledare (A)": round(I_per_conductor, 1),
                "Kapacitet DC (A)": round(I_cap, 0),
                "Utnyttjande (%)": round(util, 0),
                "U-fall (V)": round(U_drop, 1),
                "U-fall (%)": round(U_drop_pct, 2),
                "Förlust (W)": round(P_loss_w, 0),
                "Förlust (%)": round(P_loss_pct, 2),
                "Ström OK": "✅" if I_total <= I_cap else "❌",
                "U-fall OK": "✅" if U_drop_pct <= max_drop_pct else "❌",
                "Materialkostnad (kr)": f"{material_cost:,.0f}".replace(",", " ") if material_cost is not None else "—",
                "_pass": (I_total <= I_cap) and (U_drop_pct <= max_drop_pct),
                "_area": cable["Area"],
                "_cost": material_cost,
            })

        df = pd.DataFrame(rows)

        # --- Rekommendationer -------------------------------------------------
        st.subheader("🎯 Rekommenderade alternativ")
        passing = df[df["_pass"]].sort_values("_area").reset_index(drop=True)

        if len(passing) == 0:
            st.error(
                "**Inget aktivt alternativ uppfyller båda kraven.** "
                "Aktivera större areor i Kabelbibliotek, förkorta sträckan eller höj DC-spänningen."
            )
        else:
            n_recs = min(3, len(passing))
            labels = ["💰 Minsta (ekonomi)", "⚖️ Balanserat val", "🌿 Låga förluster"]
            cols = st.columns(n_recs)
            for i, (_, row) in enumerate(passing.head(n_recs).iterrows()):
                with cols[i]:
                    st.markdown(f"**{labels[i]}**")
                    st.markdown(f"### {row['Kabel']}")
                    st.write(f"**Spänningsfall:** {row['U-fall (%)']} % ({row['U-fall (V)']} V)")
                    st.write(f"**Effektförlust:** {row['Förlust (W)']:.0f} W ({row['Förlust (%)']} %)")
                    st.write(f"**Strömutnyttjande:** {row['Utnyttjande (%)']:.0f} %")
                    if row["_cost"] is not None:
                        st.write(f"**Materialkostnad:** {row['Materialkostnad (kr)']} kr")

        # --- Full tabell ------------------------------------------------------
        st.subheader("📊 Samtliga aktiva alternativ")
        display_cols = [c for c in df.columns if not c.startswith("_")]
        st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

        # --- Graf -------------------------------------------------------------
        st.subheader("📈 Spänningsfall som funktion av kabellängd")
        max_x = max(800, distance_m) * 1.05
        distances = np.linspace(1, max_x, 100)
        fig = go.Figure()
        for _, cable in active.iterrows():
            R_at_T = cable["R20"] * temp_factor
            drops = [(I_total * R_at_T * (L / 1000) / voltage * 100) for L in distances]
            fig.add_trace(go.Scatter(x=distances, y=drops, name=cable["Kabel"], mode="lines"))
        fig.add_hline(
            y=max_drop_pct, line_dash="dash", line_color="red",
            annotation_text=f"Gräns {max_drop_pct} %", annotation_position="top right",
        )
        fig.add_vline(
            x=distance_m, line_dash="dot", line_color="gray",
            annotation_text=f"Vald längd: {distance_m} m", annotation_position="top",
        )
        fig.update_layout(
            xaxis_title="Kabellängd (m)",
            yaxis_title="Spänningsfall (%)",
            height=450,
            hovermode="x unified",
            legend_title_text="Kabel",
        )
        st.plotly_chart(fig, use_container_width=True)

# ===========================================================================
# FLIK 3: Om & metod
# ===========================================================================
with tab_info:
    st.markdown(f"""
## Om snurran

Dimensionerar **AXQJ 0,6/1 kV** aluminiumkabel för högspänt DC-nät där
4 ledare kopplas 2+2 parallellt (2 för plus, 2 för minus).
900 VDC ligger väl inom 1 kV AC-klassning (topp ≈ 1,41 kV).

## Formler

- Totalström: `I = P / U = {power_kw} kW / {voltage} V = {power_kw*1000/voltage:.1f} A`
- Ström per ledare: `I / 2 = {power_kw*1000/voltage/2:.1f} A`
- Resistans vid drifttemp: `R(T) = R₂₀ × (1 + α·ΔT)`, α = {ALPHA_AL}/°C (Al)
- Slingresistans: `R_loop = R(T) × L` — halverad per pol × 2 poler = netto ×1
- Spänningsfall: `ΔU = I × R_loop`
- Effektförlust: `P_loss = I² × R_loop`

## DC-ekvivalensfaktor

I en 4-ledarkabel med 2+2 parallell DC-konfiguration är alla fyra ledare lastade
med I/2. Termisk ekvivalens mot 3-fas AC (3 lastade ledare vid I_rated) ger:

```
I_total_DC_max = √3 × I_rated ≈ 1,73 × I_rated
```

Justera faktorn i sidomenyn om ni har specifik rekommendation från leverantör.

## Att verifiera innan skarp användning

- Tillverkarens aktuella datablad (AXQJ från NKT / Nexans / Prysmian varierar marginellt)
- **SS 436 40 00 / IEC 60364** för förläggningsspecifika deratingfaktorer
- Samförläggning, förläggningsdjup, jordens termiska resistivitet
- Kortslutningsströmmar och skyddsutrustningens brytförmåga
- Gällande elinstallationsregler

---

⚠️ Snurran ger en **första uppskattning**. Slutlig dimensionering ska göras av
behörig elprojektör mot datablad och standard.
""")
