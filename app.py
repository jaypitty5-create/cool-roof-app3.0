
import math
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Kalkulator Dachu Chlodnego", layout="wide")

# ---------- CONSTANTS (COOL ROOF PARAMETERS) ----------
TSR = 0.88
EMISSIVITY = 0.904  # emisyjnosc
SRI = 111

st.title("Kalkulator Dachu Chlodnego — przyjazny dla klienta (PL)")
st.caption(f"Parametry powloki: TSR = {TSR*100:.0f}%, emisyjnosc = {EMISSIVITY:.3f}, SRI = {SRI}")

with st.expander("O aplikacji"):
    st.markdown(
        """
        Ten kalkulator pokazuje roczne i 20-letnie oszczednosci energii elektrycznej, kosztow i emisji CO2
        dzieki zastosowaniu chlodnego dachu (TSR 88%, emisyjnosc 0.904, SRI 111) w porownaniu do ciemnego dachu.

        Zalozenie bazowe oszczednosci chlodu: 5833 Btu/ft2/rok dla zadanych parametrow powloki. 
        Wynik jest skalowany przez powierzchnie dachu, efektywnosc klimatyzacji (EER) oraz izolacyjnosc dachu i scian.
        Gdy izolacja jest wieksza, zyski ciepla przez dach sa mniejsze, wiec dodatkowy efekt chlodnego dachu maleje.
        """
    )

# ---------- SIDEBAR: INPUTS ----------
st.sidebar.header("Wejscie")

# Defaults (Poland-friendly)
default_price = 0.85   # PLN/kWh
default_ef = 0.77      # kg CO2/kWh

area_m2 = st.sidebar.number_input("Powierzchnia dachu (m2)", min_value=10.0, value=1000.0, step=10.0)
roof_type = st.sidebar.selectbox(
    "Rodzaj dachu",
    ["Blacha (metal)", "Beton", "Papa/bitum"],
    index=0,
    help="Typ przegrody wplywa na dynamike nagrzewania. W kalkulatorze dziala jako delikatny wspolczynnik korygujacy."
)

# --- Insulation selections ---
st.sidebar.subheader("Izolacja")
roof_ins_choice = st.sidebar.selectbox(
    "Izolacja dachu (mm)",
    ["Brak", "XPS-50", "XPS-80", "XPS-100", "XPS-150"],
    index=0
)
wall_ins_choice = st.sidebar.selectbox(
    "Izolacja scian (mm)",
    ["Brak", "XPS-50"],
    index=0
)

# AC performance
ac_band = st.sidebar.selectbox("Efektywnosc klimatyzacji (przedzial)", ["Stary", "Standard", "Wysoka sprawnosc"], index=1)
custom_eer_on = st.sidebar.checkbox("Podaj wlasny EER", value=False)
if custom_eer_on:
    eer = st.sidebar.number_input("EER (Energy Efficiency Ratio)", min_value=5.0, value=11.0, step=0.5, help="EER = Btu/h na 1 Watt. COP ~ EER / 3.412")
else:
    eer = 9.0 if ac_band == "Stary" else (11.0 if ac_band == "Standard" else 13.0)

price_pln = st.sidebar.number_input("Cena energii (zl/kWh)", min_value=0.0, value=default_price, step=0.05)
ef_kg_per_kwh = st.sidebar.number_input("Wspolczynnik emisji CO2 (kg/kWh)", min_value=0.0, value=default_ef, step=0.01,
                                        help="Srednio w PL ok. 0.77 kg/kWh. Mozesz wpisac wlasna wartosc.")

st.sidebar.markdown("---")
st.sidebar.subheader("Zalozenia techniczne")
st.sidebar.markdown(
    f"""
- TSR = {TSR*100:.0f}%
- Emisyjnosc = {EMISSIVITY:.3f}
- SRI = {SRI}
- Redukcja chlodu (bazowa): 5833 Btu/ft2/rok
"""
)

# ---------- HEURISTICS & PHYSICS-LITE MODEL ----------
# Roof type multipliers (relative annual effect)
roof_multipliers = {
    "Blacha (metal)": 1.00,
    "Beton": 0.95,
    "Papa/bitum": 1.05
}
roof_mult = roof_multipliers[roof_type]

# Insulation -> thickness (m) and XPS conductivity
XPS_LAMBDA = 0.034  # W/mK (typical for XPS)
def thickness_from_choice(choice: str) -> float:
    if choice.startswith("XPS-"):
        mm = float(choice.split("-")[1])
        return mm / 1000.0
    return 0.0

t_roof = thickness_from_choice(roof_ins_choice)
t_wall = thickness_from_choice(wall_ins_choice)

# R-values (m2K/W)
R_roof_xps = (t_roof / XPS_LAMBDA) if t_roof > 0 else 0.0
R_wall_xps = (t_wall / XPS_LAMBDA) if t_wall > 0 else 0.0

# Base R-values for assemblies (very simplified placeholders)
R_base_roof = {"Blacha (metal)": 0.17, "Beton": 0.50, "Papa/bitum": 0.25}[roof_type]
R_si, R_se = 0.10, 0.04  # surface resistances

R_total_roof = R_si + R_base_roof + R_roof_xps + R_se
U_roof = 1.0 / R_total_roof  # W/m2K

# Wall only shown for info
R_base_wall = 0.45
R_total_wall = R_si + R_base_wall + R_wall_xps + R_se
U_wall = 1.0 / R_total_wall

# Savings attenuation with insulation
beta = 0.12
insul_factor = 1.0 / (1.0 + beta * (R_roof_xps))

# Minor wall interaction
wall_factor = 0.98 if R_wall_xps > 0 else 1.00

# ---------- CORE CALCULATIONS ----------
FT2_PER_M2 = 10.7639
BTU_TO_J = 1055.06

area_ft2 = area_m2 * FT2_PER_M2
reduction_btu_per_ft2_base = 5833.0

reduction_btu_per_ft2 = reduction_btu_per_ft2_base * roof_mult * insul_factor * wall_factor
total_reduction_btu = area_ft2 * reduction_btu_per_ft2

# kWh = (Btu / (EER * 1000))
kwh_saved = total_reduction_btu / (eer * 1000.0)

# Money and carbon
pln_saved = kwh_saved * price_pln
kg_co2_saved = kwh_saved * ef_kg_per_kwh
t_co2_saved = kg_co2_saved / 1000.0

# GJ (thermal) for info
gj_saved = (total_reduction_btu * BTU_TO_J) / 1e9

# Friendly equivalents
KG_PER_TREE_PER_YEAR = 22.0
KG_PER_CAR_KM = 0.2
trees_eq = kg_co2_saved / KG_PER_TREE_PER_YEAR if KG_PER_TREE_PER_YEAR > 0 else 0
km_eq = kg_co2_saved / KG_PER_CAR_KM if KG_PER_CAR_KM > 0 else 0

# 20-year projections
years = np.arange(1, 21)
kwh_yearly = np.full_like(years, kwh_saved, dtype=float)
pln_yearly = np.full_like(years, pln_saved, dtype=float)
tco2_yearly = np.full_like(years, t_co2_saved, dtype=float)
kwh_cum = np.cumsum(kwh_yearly)
pln_cum = np.cumsum(pln_yearly)
tco2_cum = np.cumsum(tco2_yearly)

# ---------- TOP KPIs ----------
col1, col2, col3, col4 = st.columns(4)
col1.metric("Roczna oszczednosc energii", f"{kwh_saved:.0f} kWh")
col2.metric("Roczna oszczednosc kosztow", f"{pln_saved:.0f} zl")
col3.metric("Roczna redukcja CO2", f"{kg_co2_saved:.0f} kg")
col4.metric("Redukcja chlodu", f"{gj_saved:.2f} GJ/rok")

# ---------- DETAILS ----------
st.subheader("Szczegoly konfiguracji")
c1, c2 = st.columns(2)

with c1:
    st.markdown("Parametry budynku")
    info_df = pd.DataFrame({
        "Parametr": [
            "Rodzaj dachu", "Izolacja dachu", "Izolacja scian",
            "U-value dachu (W/m2K)", "U-value scian (W/m2K)",
            "EER (efektywnosc)",
        ],
        "Wartosc": [
            roof_type, roof_ins_choice, wall_ins_choice,
            f"{U_roof:.2f}", f"{U_wall:.2f}",
            f"{eer:.1f}",
        ],
    })
    st.dataframe(info_df, use_container_width=True, hide_index=True)

with c2:
    st.markdown("Energia i ekwiwalenty")
    info2_df = pd.DataFrame({
        "Wskaznik": [
            "Redukcja chlodu (Btu/ft2/rok)",
            "Redukcja chlodu (GJ/rok)",
            "Oszczednosc energii (kWh/rok)",
            "Oszczednosc kosztow (zl/rok)",
            "Redukcja CO2 (kg/rok)",
            "Redukcja CO2 (t/rok)",
        ],
        "Wartosc": [
            f"{reduction_btu_per_ft2:.0f}",
            f"{gj_saved:.2f}",
            f"{kwh_saved:.0f}",
            f"{pln_saved:.0f}",
            f"{kg_co2_saved:.0f}",
            f"{t_co2_saved:.2f}",
        ],
    })
    st.dataframe(info2_df, use_container_width=True, hide_index=True)

# ---------- CHARTS ----------
st.markdown("20-letnie oszczednosci - kumulacja")
df_cum = pd.DataFrame({
    "Rok": years,
    "Energia (kWh)": kwh_cum,
    "Koszty (zl)": pln_cum,
    "CO2 (t)": tco2_cum
})
fig1 = px.line(df_cum, x="Rok", y=["Energia (kWh)", "Koszty (zl)", "CO2 (t)"],
               markers=True, title="Kumulatywne oszczednosci w czasie")
st.plotly_chart(fig1, use_container_width=True)

st.markdown("Ekwiwalenty srodowiskowe (roczne)")
df_eq = pd.DataFrame({
    "Ekwiwalent": ["Posadzone drzewa (szt./rok)", "Unikniete km samochodem (km/rok)"],
    "Wartosc": [trees_eq, km_eq]
})
fig2 = px.bar(df_eq, x="Ekwiwalent", y="Wartosc", text="Wartosc", title="Latwe porownanie dla klienta")
fig2.update_traces(texttemplate="%{text:.0f}", textposition="outside")
st.plotly_chart(fig2, use_container_width=True)

# ---------- PAYBACK (OPTIONAL) ----------
st.markdown("Opcjonalnie: czas zwrotu (payback)")
cost_on = st.checkbox("Wlacz obliczanie czasu zwrotu (podaj koszt powloki)")
if cost_on:
    unit_cost = st.number_input("Koszt powloki (zl/m2)", min_value=0.0, value=50.0, step=5.0)
    capex = unit_cost * area_m2
    if pln_saved > 0:
        payback_years = capex / pln_saved
        st.info(f"Szacowany prosty czas zwrotu: {payback_years:.1f} lat (CAPEX {capex:.0f} zl / {pln_saved:.0f} zl/rok)")
    else:
        st.warning("Brak oszczednosci kosztowych - nie mozna policzyc zwrotu.")

# ---------- DOWNLOADS ----------
st.markdown("---")
st.subheader("Pobierz wyniki")
summary = pd.DataFrame([{
    "Powierzchnia_m2": area_m2,
    "Rodzaj_dachu": roof_type,
    "Izolacja_dachu": roof_ins_choice,
    "Izolacja_scian": wall_ins_choice,
    "U_roof_Wm2K": U_roof,
    "U_wall_Wm2K": U_wall,
    "EER": eer,
    "Cena_energii_PLN_kWh": price_pln,
    "EF_kgCO2_kWh": ef_kg_per_kwh,
    "kWh_rok": kwh_saved,
    "PLN_rok": pln_saved,
    "tCO2_rok": t_co2_saved,
    "kWh_20lat": kwh_cum[-1],
    "PLN_20lat": pln_cum[-1],
    "tCO2_20lat": tco2_cum[-1],
}])
st.download_button("Pobierz podsumowanie (CSV)", summary.to_csv(index=False).encode("utf-8"), "kalkulator_dachu_podsumowanie.csv", "text/csv")

with st.expander("Slowniczek pojec"):
    st.markdown(
        """
        - TSR (Total Solar Reflectance) - procent promieniowania slonecznego odbijanego przez powierzchnie. Im wyzszy, tym chlodniejszy dach.
        - Emisyjnosc - zdolnosc powierzchni do oddawania ciepla w podczerwieni.
        - SRI (Solar Reflectance Index) - indeks laczacy TSR i emisyjnosc.
        - EER (Energy Efficiency Ratio) - stosunek chlodu (Btu/h) do mocy (W). Wyzszy EER = nizszy pobor energii. (COP ~ EER/3.412)
        - U-value - wspolczynnik przenikania ciepla (W/m2K). Nizszy = lepsza izolacyjnosc.
        """
    )
