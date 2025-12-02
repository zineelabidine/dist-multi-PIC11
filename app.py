"""
Interface Streamlit pour Distillation Multicomposants
=====================================================
Auteur: Prof. BAKHER Zine Elabidine
"""

import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys
import os

# Ajouter le répertoire courant au path pour les imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from distillation_multicomposants import (
    Compound, ThermodynamicPackage, ShortcutDistillation
)

# Configuration de la page
st.set_page_config(
    page_title="Distillation Multicomposants",
    page_icon="⚗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Titre principal
st.title("⚗️ Simulation de Distillation Multicomposants")
st.markdown("---")

# Sidebar - Configuration
st.sidebar.header("1. Configuration du Mélange")

# Sélection des composés
available_compounds = [
    'benzene', 'toluene', 'o-xylene', 'm-xylene', 'p-xylene',
    'ethanol', 'water', 'methanol', 'acetone', 'n-hexane',
    'n-heptane', 'n-octane', 'ethylbenzene'
]

selected_compounds = st.sidebar.multiselect(
    "Sélectionner les composés (min 2)",
    available_compounds,
    default=['benzene', 'toluene', 'o-xylene']
)

if len(selected_compounds) < 2:
    st.warning("Veuillez sélectionner au moins 2 composés.")
    st.stop()

# Chargement des composés
@st.cache_resource
def load_compounds(names):
    compounds = []
    for name in names:
        try:
            compounds.append(Compound(name))
        except Exception as e:
            st.error(f"Erreur chargement {name}: {e}")
            return None
    return compounds

compounds = load_compounds(selected_compounds)
if not compounds:
    st.stop()

thermo = ThermodynamicPackage(compounds)

# Conditions d'alimentation
st.sidebar.header("2. Conditions d'Alimentation")
F = st.sidebar.number_input("Débit d'alimentation (kmol/h)", value=100.0, min_value=0.1)
P_bar = st.sidebar.number_input("Pression (bar)", value=1.01325, min_value=0.1)
P = P_bar * 1e5  # Conversion en Pa
q = st.sidebar.slider("Qualité de l'alimentation (q)", 0.0, 1.0, 1.0, help="1=Liquide saturé, 0=Vapeur saturée")

# Composition
st.sidebar.subheader("Composition (fractions molaires)")
z_F_inputs = []
cols = st.sidebar.columns(len(selected_compounds))
for i, comp in enumerate(compounds):
    val = cols[i].number_input(f"z_{comp.name}", value=1.0/len(compounds), min_value=0.0, max_value=1.0, key=f"z_{i}")
    z_F_inputs.append(val)

# Normalisation
z_F = np.array(z_F_inputs)
if np.sum(z_F) != 0:
    z_F = z_F / np.sum(z_F)
else:
    st.error("La somme des compositions ne peut pas être nulle.")
    st.stop()

st.sidebar.info(f"Composition normalisée: {', '.join([f'{x:.3f}' for x in z_F])}")

# Paramètres de dimensionnement
st.sidebar.header("3. Spécifications")
recovery_LK = st.sidebar.slider("Récupération Clé Léger (Distillat)", 0.80, 0.999, 0.95)
recovery_HK = st.sidebar.slider("Récupération Clé Lourd (Résidu)", 0.80, 0.999, 0.95)
R_factor = st.sidebar.number_input("Facteur de Reflux (× R_min)", value=1.3, min_value=1.05)
efficiency = st.sidebar.slider("Efficacité Plateaux", 0.1, 1.0, 0.70)

# Bouton de simulation
if st.sidebar.button("Lancer la Simulation", type="primary"):
    
    # 1. Propriétés Thermodynamiques
    st.header("1. Propriétés Thermodynamiques")
    
    # Tableau des propriétés
    props_data = []
    T_avg = np.mean([c.Tb for c in compounds])
    K_vals = thermo.K_values(T_avg, P)
    alphas = thermo.relative_volatilities(T_avg, P)
    
    for i, c in enumerate(compounds):
        props_data.append({
            "Composé": c.name,
            "Tb (°C)": f"{c.Tb-273.15:.1f}",
            "MW (g/mol)": f"{c.MW:.2f}",
            "K (avg)": f"{K_vals[i]:.3f}",
            "α (avg)": f"{alphas[i]:.3f}"
        })
    st.table(pd.DataFrame(props_data))
    
    # 2. Simulation Shortcut
    try:
        shortcut = ShortcutDistillation(thermo, F, z_F, P)
        
        # Identification des clés
        st.subheader("Composés Clés")
        col1, col2 = st.columns(2)
        col1.metric("Clé Léger (LK)", compounds[shortcut.LK_idx].name)
        col2.metric("Clé Lourd (HK)", compounds[shortcut.HK_idx].name)
        
        # Calculs
        results = shortcut.complete_shortcut_design(
            recovery_LK_D=recovery_LK,
            recovery_HK_B=recovery_HK,
            R_factor=R_factor,
            q=q,
            efficiency=efficiency
        )
        
        # 3. Résultats Principaux
        st.header("2. Résultats du Dimensionnement")
        
        # Métriques principales
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Nombre de Plateaux (Réel)", results['N_real'])
        col2.metric("Plateau d'Alimentation", results['feed_stage'])
        col3.metric("Taux de Reflux", f"{results['R']:.2f}")
        col4.metric("R / R_min", f"{results['R']/results['R_min']:.2f}")
        
        # Bilans Matières
        st.subheader("Bilans Matières")
        
        bm_df = pd.DataFrame({
            "Flux": ["Alimentation", "Distillat", "Résidu"],
            "Débit (kmol/h)": [F, results['D'], results['B']],
            "Température Est. (°C)": [
                T_avg-273.15, 
                compounds[shortcut.LK_idx].Tb-273.15, # Approx
                compounds[shortcut.HK_idx].Tb-273.15  # Approx
            ] 
        })
        st.dataframe(bm_df, hide_index=True)
        
        # Compositions détaillées
        st.subheader("Compositions Détaillées")
        comp_df = pd.DataFrame({
            "Composé": [c.name for c in compounds],
            "Alimentation (z_F)": z_F,
            "Distillat (x_D)": results['x_D'],
            "Résidu (x_B)": results['x_B']
        })
        st.dataframe(comp_df.style.format({
            "Alimentation (z_F)": "{:.4f}",
            "Distillat (x_D)": "{:.4f}",
            "Résidu (x_B)": "{:.4f}"
        }))
        
        # 4. Visualisations
        st.header("3. Visualisations")
        
        tab1, tab2, tab3 = st.tabs(["Profils de Composition", "McCabe-Thiele (Gilliland)", "Bilans"])
        
        with tab1:
            # Estimation des profils (linéaire simple pour visualisation)
            N_real = results['N_real']
            stages = np.arange(1, N_real + 1)
            x_profiles = np.zeros((N_real, len(compounds)))
            
            for j, stage in enumerate(stages):
                if stage <= results['feed_stage']:
                    ratio = (stage - 1) / results['feed_stage']
                    x_stage = results['x_D'] + ratio * (z_F - results['x_D'])
                else:
                    ratio = (stage - results['feed_stage']) / (N_real - results['feed_stage'])
                    x_stage = z_F + ratio * (results['x_B'] - z_F)
                x_profiles[j, :] = x_stage / np.sum(x_stage)
            
            # Plotly Graph
            fig = make_subplots(rows=1, cols=1)
            for i, c in enumerate(compounds):
                fig.add_trace(go.Scatter(
                    x=x_profiles[:, i],
                    y=stages,
                    mode='lines+markers',
                    name=c.name
                ))
            
            fig.add_hline(y=results['feed_stage'], line_dash="dash", annotation_text="Alimentation")
            fig.update_yaxes(autorange="reversed", title="Plateau")
            fig.update_xaxes(title="Fraction Molaire Liquide")
            fig.update_layout(title="Profils de Composition Estimés (Modèle Simplifié)", height=600)
            st.plotly_chart(fig, use_container_width=True)
            
        with tab2:
            # Gilliland Plot
            st.info("Visualisation de la corrélation de Gilliland")
            
            X_val = (results['R'] - results['R_min']) / (results['R'] + 1)
            Y_val = (results['N_theoretical'] - results['N_min']) / (results['N_theoretical'] + 1)
            
            X_curve = np.linspace(0.01, 0.9, 100)
            Y_curve = 1 - np.exp((1 + 54.4*X_curve) * (X_curve - 1) / ((11 + 117.2*X_curve) * np.sqrt(X_curve)))
            
            fig_g = go.Figure()
            fig_g.add_trace(go.Scatter(x=X_curve, y=Y_curve, mode='lines', name='Corrélation Gilliland'))
            fig_g.add_trace(go.Scatter(
                x=[X_val], y=[Y_val], 
                mode='markers', marker=dict(size=12, color='red'),
                name='Point de Fonctionnement'
            ))
            
            fig_g.update_layout(
                xaxis_title="X = (R - R_min) / (R + 1)",
                yaxis_title="Y = (N - N_min) / (N + 1)",
                title="Diagramme de Gilliland"
            )
            st.plotly_chart(fig_g, use_container_width=True)
            
        with tab3:
            # Bar chart bilans
            fig_b = go.Figure(data=[
                go.Bar(name='Alimentation', x=comp_df['Composé'], y=comp_df['Alimentation (z_F)'] * F),
                go.Bar(name='Distillat', x=comp_df['Composé'], y=comp_df['Distillat (x_D)'] * results['D']),
                go.Bar(name='Résidu', x=comp_df['Composé'], y=comp_df['Résidu (x_B)'] * results['B'])
            ])
            fig_b.update_layout(barmode='group', title="Répartition des Composés (kmol/h)")
            st.plotly_chart(fig_b, use_container_width=True)

    except Exception as e:
        st.error(f"Erreur lors de la simulation: {e}")
        st.exception(e)

else:
    st.info("👈 Configurez les paramètres dans la barre latérale et cliquez sur 'Lancer la Simulation'")
