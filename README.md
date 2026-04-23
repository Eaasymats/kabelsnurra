# HVDC Kabeldimensionering

Streamlit-snurra för dimensionering av **AXQJ 0,6/1 kV** aluminiumkabel i högspänt
likströmsnät (900 VDC som default). Kabelns 4 ledare kopplas 2+2 parallellt —
2 ledare för plus och 2 för minus.

## Funktion

- Räknar ut spänningsfall och effektförluster för standardareor 25 / 50 / 95 / 150 / 240 mm²
- Tar hänsyn till drifttemperatur (PEX: 20–90 °C) via aluminiums temperaturkoefficient
- Kontrollerar strömvärde mot både markförläggning (D) och luft/stege (E)
- Justerbar DC-ekvivalensfaktor och säkerhetsmarginal
- Ger 2–3 rekommenderade alternativ: ekonomi / balanserat / låga förluster
- Interaktiv graf för spänningsfall vs kabellängd

## Användning

```bash
pip install -r requirements.txt
streamlit run app.py
```

Appen startar på `http://localhost:8501`.

## Indata

| Parameter | Intervall | Default |
|---|---|---|
| Effekt | 1–200 kW | 50 kW |
| Kabellängd | 1–2000 m | 200 m |
| Systemspänning DC | 100–1500 V | 900 V |
| Max spänningsfall | 0,5–10 % | 3 % |
| Förläggningssätt | Mark (D) / Luft (E) | Mark |
| Drifttemperatur | 20–90 °C | 70 °C |

## Beräkningsmetod

- **Totalström:** `I = P / U`
- **Ström per ledare:** `I / 2` (2 parallella per pol)
- **Slingresistans:** `R_loop = R(T) × L` — halverad per pol × 2 poler = netto ×1
- **Resistans vid drifttemp:** `R(T) = R₂₀ × (1 + α·ΔT)`, α = 0,00403/°C för Al
- **Spänningsfall:** `ΔU = I × R_loop`
- **Förlust:** `P_loss = I² × R_loop`

### DC-ekvivalensfaktor

I en 4-ledarkabel med 2+2 parallell DC-konfiguration är alla fyra ledare lastade
med I/2. Termisk ekvivalens mot 3-fas AC (3 lastade ledare vid I_rated) ger:

```
I_total_DC_max = √3 × I_rated_per_ledare ≈ 1,73 × I_rated
```

Detta är appens defaultvärde (justerbart).

## Viktiga förbehåll

⚠️ Snurran ger en **första uppskattning**. Slutlig dimensionering ska göras av
behörig elprojektör mot:

- Tillverkarens aktuella datablad (AXQJ från NKT / Nexans / Prysmian varierar marginellt)
- **SS 436 40 00** / IEC 60364 för förläggningsspecifika deratingfaktorer
- Samförläggning, förläggningsdjup, jordens termiska resistivitet
- Kortslutningsströmmar och skyddsutrustning
- Gällande elinstallationsregler

## Kabeldata (referensvärden)

| Kabel | Area (mm²) | R₂₀ (Ω/km) | I mark (A) | I luft (A) |
|---|---|---|---|---|
| AXQJ 4x25 | 25 | 1,200 | 91 | 77 |
| AXQJ 4x50 | 50 | 0,641 | 137 | 111 |
| AXQJ 4x95 | 95 | 0,320 | 202 | 168 |
| AXQJ 4x150 | 150 | 0,206 | 260 | 217 |
| AXQJ 4x240 | 240 | 0,125 | 340 | 285 |

Värden gäller per ledare. Verifiera mot aktuellt datablad.
