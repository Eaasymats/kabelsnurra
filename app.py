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
# Kabeldata: AXQJ 0,6/1 kV aluminium, 4-ledare, PEX-isolerad
# ---------------------------------------------------------------------------
# R20    = DC-resistans vid 20 °C per ledare (Ω/km)
# I_mark = Strömvärde per ledare, förläggning i mark (A), jord 15 °C, ρ = 1 K·m/W
# I_luft = Strömvärde per ledare, förläggning i luft (A), 25 °C
#
# OBS: Värdena är typvärden från svenska kabeltillverkare (NKT / Nexans / Prysmian).
# Verifiera alltid mot aktuellt datablad för den kabel ni köper.
CABLES = {
    "AXQJ 4x25":  {"area": 25,  "R20": 1.200, "I_mark": 91,  "I_luft": 77},
    "AXQJ 4x50":  {"area": 50,  "R20": 0.641, "I_mark": 137, "I_luft": 111},
    "AXQJ 4x95":  {"area": 95,  "R20": 0.320, "I_mark": 202, "I_luft": 168},
    "AXQJ 4x150": {"area": 150, "R20": 0.206, "I_mark": 260, "I_luft": 217},
    "AXQJ 4x240": {"area": 240, "R20": 0.125, "I_mark": 340, "I_luft": 285},
}

ALPHA_AL = 0.00403  # Temperaturkoefficient aluminium, per °C

# ---------------------------------------------------------------------------
# Streamlit-UI
# ---------------------------------------------------------------------------
st.set_page_config(page_title="HVDC Kabeldimensionering", page_icon="⚡", layout="wide")

st.title("⚡ Kabeldimensionering HVDC")
st.markdown(
    "Dimensionering av **AXQJ 0,6/1 kV** aluminiumkabel för högspänt DC-nät. "
    "Kabelns 4 ledare kopplas 2+2 parallellt (2 för plus, 2 för minus)."
)

# --- Sidomeny: indata ------------------------------------------------------
with st.sidebar:
    st.header("Indata")
    power_kw = st.number_input(
        "Effekt (kW)", min_value=1.0, max_value=200.0, value=50.0, step=5.0
    )
    distance_m = st.number_input(
        "Kabellängd (m)", min_value=1, max_value=2000, value=200, step=10
    )
    voltage = st.number_input(
        "Systemspänning DC (V)", min_value=100, max_value=1500, value=900, step=10
    )
    max_drop_pct = st.number_input(
        "Max spänningsfall (%)", min_value=0.5, max_value=10.0, value=3.0, step=0.5
    )
    installation = st.selectbox(
        "Förläggningssätt",
        ["I mark (D)", "I luft / kabelstege (E)"],
    )
    temp_op_c = st.slider(
        "Driftstemperatur ledare (°C)", 20, 90, 70, 5,
        help="PEX klarar 90 °C kontinuerligt. Vid normal drift ligger ledaren oftast 50–70 °C."
    )

    with st.expander("Avancerade inställningar"):
        safety_margin = st.slider(
            "Säkerhetsmarginal ström (%)", 0, 30, 15, 5,
            help="Avdrag från teoretisk strömkapacitet. 15 % är en rimlig utgångspunkt."
        ) / 100
        dc_equiv = st.slider(
            "DC-ekvivalensfaktor", 1.0, 2.0, 1.73, 0.01,
            help=(
                "Förhållande mellan DC-totalström i 2+2-konfiguration och per-ledarvärde i tabell. "
                "1,73 = √3, termisk ekvivalens mot 3-fas AC-last. "
                "Sänk för mer konservativ dimensionering."
            ),
        )

# ---------------------------------------------------------------------------
# Beräkningar
# ---------------------------------------------------------------------------
I_total = power_kw * 1000 / voltage       # A, total systemström
I_per_conductor = I_total / 2              # A, per parallell ledare

# Resistansjustering för drifttemperatur
temp_factor = 1 + ALPHA_AL * (temp_op_c - 20)

rows = []
for name, d in CABLES.items():
    R_at_T = d["R20"] * temp_factor                      # Ω/km per ledare vid drifttemp
    # Slingresistans: 2 parallella per pol (÷2), båda polerna i serie (×2) => netto ×1
    R_loop = R_at_T * (distance_m / 1000)                # Ω
    U_drop = I_total * R_loop                            # V
    U_drop_pct = U_drop / voltage * 100                  # %
    P_loss_w = I_total ** 2 * R_loop                     # W
    P_loss_pct = P_loss_w / (power_kw * 1000) * 100      # % av överförd effekt

    I_rated_per_cond = d["I_mark"] if "mark" in installation.lower() else d["I_luft"]
    I_capacity_total = I_rated_per_cond * dc_equiv * (1 - safety_margin)
    utilization_pct = (I_total / I_capacity_total * 100) if I_capacity_total > 0 else float("inf")

    ampacity_ok = I_total <= I_capacity_total
    voltage_ok = U_drop_pct <= max_drop_pct

    rows.append({
        "Kabel": name,
        "Area (mm²)": d["area"],
        "I per ledare (A)": round(I_per_conductor, 1),
        "Kapacitet DC (A)": round(I_capacity_total, 0),
        "Utnyttjande (%)": round(utilization_pct, 0),
        "U-fall (V)": round(U_drop, 1),
        "U-fall (%)": round(U_drop_pct, 2),
        "Förlust (W)": round(P_loss_w, 0),
        "Förlust (%)": round(P_loss_pct, 2),
        "Ström OK": "✅" if ampacity_ok else "❌",
        "U-fall OK": "✅" if voltage_ok else "❌",
        "_pass": ampacity_ok and voltage_ok,
        "_area": d["area"],
    })

df = pd.DataFrame(rows)

# ---------------------------------------------------------------------------
# Nyckeltal
# ---------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Effekt", f"{power_kw:.0f} kW")
c2.metric("Längd", f"{distance_m} m")
c3.metric("Total DC-ström", f"{I_total:.1f} A")
c4.metric("Per parallell ledare", f"{I_per_conductor:.1f} A")

# ---------------------------------------------------------------------------
# Rekommendationer
# ---------------------------------------------------------------------------
st.subheader("🎯 Rekommenderade alternativ")

passing = df[df["_pass"]].sort_values("_area").reset_index(drop=True)

if len(passing) == 0:
    st.error(
        "**Inget standardalternativ uppfyller båda kraven.** "
        "Överväg att förkorta sträckan, höja DC-spänningen eller dela lasten på flera kablar."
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

# ---------------------------------------------------------------------------
# Full tabell
# ---------------------------------------------------------------------------
st.subheader("📊 Samtliga kabelalternativ")
st.dataframe(df.drop(columns=["_pass", "_area"]), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# Graf: förlust vs sträcka
# ---------------------------------------------------------------------------
st.subheader("📈 Spänningsfall som funktion av kabellängd")
max_x = max(800, distance_m) * 1.05
distances = np.linspace(1, max_x, 100)
fig = go.Figure()
for name, d in CABLES.items():
    R_at_T = d["R20"] * temp_factor
    drops_pct = [(I_total * R_at_T * (L / 1000) / voltage * 100) for L in distances]
    fig.add_trace(go.Scatter(x=distances, y=drops_pct, name=name, mode="lines"))

fig.add_hline(
    y=max_drop_pct, line_dash="dash", line_color="red",
    annotation_text=f"Gräns {max_drop_pct} %", annotation_position="top right"
)
fig.add_vline(
    x=distance_m, line_dash="dot", line_color="gray",
    annotation_text=f"Vald längd: {distance_m} m", annotation_position="top"
)
fig.update_layout(
    xaxis_title="Kabellängd (m)",
    yaxis_title="Spänningsfall (%)",
    height=450,
    hovermode="x unified",
    legend_title_text="Kabeldimension",
)
st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Antaganden och metod
# ---------------------------------------------------------------------------
with st.expander("ℹ️ Antaganden och beräkningsmetod"):
    st.markdown(f"""
**Kabel:** AXQJ 0,6/1 kV, 4-ledare aluminium, PEX-isolerad.
900 VDC ligger väl inom 1 kV AC-klassning (topp ≈ 1,41 kV).

**Elektrisk konfiguration:** 2 ledare parallellkopplade per pol → halverad resistans per pol.
Alla 4 ledare belastas, vilket påverkar termisk kapacitet (se DC-ekvivalensfaktor).

**Formler:**
- Totalström: `I = P / U = {power_kw} kW / {voltage} V = {I_total:.1f} A`
- Ström per ledare: `I / 2 = {I_per_conductor:.1f} A`
- Resistans vid drifttemp: `R(T) = R₂₀ × (1 + α·ΔT)`, α = {ALPHA_AL}/°C
- Slingresistans: `R_loop = R(T) × L` (halverad per pol × 2 poler = netto ×1)
- Spänningsfall: `ΔU = I × R_loop`
- Effektförlust: `P_loss = I² × R_loop`

**Strömvärden:** Typvärden från tillverkardatablad. För DC i 4-ledarkabel med 2+2 parallell
skalas per-ledarvärdet med **DC-ekvivalensfaktor** {dc_equiv}, motsvarande termisk
ekvivalens mot 3-fas AC-last (4 lastade ledare vid I/2 ger samma I²R som 3 lastade vid I_rated).

**Säkerhetsmarginal:** {safety_margin*100:.0f} % avdrag från teoretisk kapacitet.

---

⚠️ **Verifiera alltid mot:**
- Tillverkardatablad för exakt AXQJ-variant (resistans och strömvärden varierar något)
- **SS 436 40 00 / IEC 60364** för installationsspecifika deratingfaktorer
- Samförläggning, förläggningsdjup, jordens termiska resistivitet
- Kortslutningsströmmar och skyddsutrustningens brytförmåga
- Gällande elinstallationsregler och anläggningens specifika förutsättningar
""")

st.caption(
    "Denna snurra ger en första uppskattning. Slutlig dimensionering "
    "ska göras av behörig elprojektör med verifiering mot datablad och standard."
)
