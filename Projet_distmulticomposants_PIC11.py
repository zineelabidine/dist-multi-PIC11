"""
Interface Streamlit pour Distillation Multicomposants - Projet 
=================================================================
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
    page_title="Projet Dist ZC",
    page_icon="⚗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CSS PERSONNALISÉ POUR DESIGN PREMIUM ---
st.markdown("""
<style>
    /* Importation de police Google Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }

    /* Titre Principal avec Gradient */
    .main-title {
        background: linear-gradient(90deg, #4b6cb7 0%, #182848 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 700;
        font-size: 3rem;
        padding-bottom: 1rem;
    }

    /* Cartes de métriques */
    div[data-testid="stMetric"] {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 15px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        border: 1px solid #e0e0e0;
    }
    
    /* Mode sombre support pour les cartes */
    @media (prefers-color-scheme: dark) {
        div[data-testid="stMetric"] {
            background-color: #262730;
            border: 1px solid #464b5d;
        }
        .main-title {
            background: linear-gradient(90deg, #6dd5ed 0%, #2193b0 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: #f8f9fa;
    }
    @media (prefers-color-scheme: dark) {
        section[data-testid="stSidebar"] {
            background-color: #1e1e1e;
        }
    }

    /* Bouton personnalisé */
    div.stButton > button {
        background: linear-gradient(90deg, #1CB5E0 0%, #000851 100%);
        color: white;
        border: none;
        border-radius: 25px;
        padding: 0.5rem 2rem;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    div.stButton > button:hover {
        transform: scale(1.05);
        box-shadow: 0 5px 15px rgba(0,0,0,0.2);
    }
</style>
""", unsafe_allow_html=True)

# --- EN-TÊTE ---
st.markdown('<h1 class="main-title">⚗️ Projet Distillation ZC</h1>', unsafe_allow_html=True)
st.markdown("**Simulation et Dimensionnement de Colonnes Multicomposants**")
st.markdown("---")

# --- SIDEBAR ---
with st.sidebar:
    st.header("⚙️ Configuration")
    
    st.subheader("1. Mélange")
    available_compounds = [
        'benzene', 'toluene', 'o-xylene', 'm-xylene', 'p-xylene',
        'ethanol', 'water', 'methanol', 'acetone', 'n-hexane',
        'n-heptane', 'n-octane', 'ethylbenzene'
    ]
    
    selected_compounds = st.multiselect(
        "Composés",
        available_compounds,
        default=['benzene', 'toluene', 'o-xylene']
    )
    
    if len(selected_compounds) < 2:
        st.error("Sélectionnez au moins 2 composés.")
        st.stop()

    st.subheader("2. Alimentation")
    col_f1, col_f2 = st.columns(2)
    F = col_f1.number_input("Débit (kmol/h)", value=100.0, step=10.0)
    P_bar = col_f2.number_input("Pression (bar)", value=1.01325, step=0.1)
    P = P_bar * 1e5
    q = st.slider("Qualité (q)", 0.0, 1.0, 1.0)
    
    st.markdown("**Composition (z_F)**")
    z_F_inputs = []
    for i, comp in enumerate(selected_compounds):
        val = st.number_input(f"{comp}", value=1.0/len(selected_compounds), min_value=0.0, max_value=1.0, key=f"z_{i}", format="%.3f")
        z_F_inputs.append(val)
    
    z_F = np.array(z_F_inputs)
    if np.sum(z_F) == 0:
        st.error("Somme nulle impossible.")
        st.stop()
    z_F = z_F / np.sum(z_F) # Normalisation silencieuse
    
    st.subheader("3. Design")
    recovery_LK = st.slider("Récup. LK (Distillat)", 0.80, 0.999, 0.95)
    recovery_HK = st.slider("Récup. HK (Résidu)", 0.80, 0.999, 0.95)
    R_factor = st.number_input("Facteur Reflux (× R_min)", value=1.3, min_value=1.01)
    efficiency = st.slider("Efficacité", 0.1, 1.0, 0.70)
    
    st.markdown("---")
    run_btn = st.button("Lancer la Simulation", type="primary")

# Chargement des composés
@st.cache_resource
def load_compounds(names):
    compounds = []
    for name in names:
        try:
            compounds.append(Compound(name))
        except Exception as e:
            return None
    return compounds

compounds = load_compounds(selected_compounds)
if not compounds:
    st.error("Erreur de chargement des composés.")
    st.stop()

thermo = ThermodynamicPackage(compounds)

# --- MAIN CONTENT ---

if run_btn:
    try:
        with st.spinner('Calcul en cours...'):
            shortcut = ShortcutDistillation(thermo, F, z_F, P)
            results = shortcut.complete_shortcut_design(
                recovery_LK_D=recovery_LK,
                recovery_HK_B=recovery_HK,
                R_factor=R_factor,
                q=q,
                efficiency=efficiency
            )
            
            # --- RÉSULTATS CLÉS ---
            st.subheader("📊 Résultats du Dimensionnement")
            
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Plateaux Réels", f"{results['N_real']}")
            col2.metric("Plateau Alim.", f"{results['feed_stage']}")
            col3.metric("Reflux (R)", f"{results['R']:.2f}")
            col4.metric("Distillat (D)", f"{results['D']:.1f} kmol/h")
            
            # --- DÉTAILS ---
            col_left, col_right = st.columns([1, 2])
            
            with col_left:
                st.markdown("### 📋 Paramètres")
                st.info(f"""
                **Clés:**
                - LK: {compounds[shortcut.LK_idx].name}
                - HK: {compounds[shortcut.HK_idx].name}
                
                **Design:**
                - N_min: {results['N_min']:.2f}
                - R_min: {results['R_min']:.3f}
                - Efficacité: {efficiency*100:.0f}%
                """)
                
                # Bilans
                st.markdown("### 💧 Bilans")
                bm_df = pd.DataFrame({
                    "Flux": ["Alim", "Dist", "Résidu"],
                    "Débit": [F, results['D'], results['B']]
                })
                st.dataframe(bm_df, hide_index=True, use_container_width=True)

            with col_right:
                st.markdown("### 📈 Profils de Composition")
                
                # Calcul profils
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
                
                # Plotly
                fig = make_subplots()
                colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEEAD']
                
                for i, c in enumerate(compounds):
                    fig.add_trace(go.Scatter(
                        x=x_profiles[:, i],
                        y=stages,
                        mode='lines+markers',
                        name=c.name,
                        line=dict(width=3, color=colors[i % len(colors)]),
                        marker=dict(size=6)
                    ))
                
                fig.add_hline(y=results['feed_stage'], line_dash="dash", line_color="white", annotation_text="Alim")
                fig.update_layout(
                    template="plotly_dark",
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    height=450,
                    margin=dict(l=20, r=20, t=30, b=20),
                    xaxis_title="Fraction Molaire (x)",
                    yaxis_title="Plateau",
                    yaxis=dict(autorange="reversed")
                )
                st.plotly_chart(fig, use_container_width=True)

            # --- GILLILAND & COMPOSITIONS ---
            st.markdown("---")
            tab1, tab2 = st.tabs(["📉 Diagramme de Gilliland", "🧪 Compositions Détaillées"])
            
            with tab1:
                X_val = (results['R'] - results['R_min']) / (results['R'] + 1)
                Y_val = (results['N_theoretical'] - results['N_min']) / (results['N_theoretical'] + 1)
                X_curve = np.linspace(0.01, 0.9, 100)
                Y_curve = 1 - np.exp((1 + 54.4*X_curve) * (X_curve - 1) / ((11 + 117.2*X_curve) * np.sqrt(X_curve)))
                
                fig_g = go.Figure()
                fig_g.add_trace(go.Scatter(x=X_curve, y=Y_curve, mode='lines', name='Gilliland', line=dict(color='#4b6cb7')))
                fig_g.add_trace(go.Scatter(x=[X_val], y=[Y_val], mode='markers', marker=dict(size=15, color='#FF6B6B'), name='Point Opératoire'))
                fig_g.update_layout(
                    template="plotly_dark",
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    xaxis_title="X", yaxis_title="Y",
                    height=400
                )
                st.plotly_chart(fig_g, use_container_width=True)
                
            with tab2:
                comp_df = pd.DataFrame({
                    "Composé": [c.name for c in compounds],
                    "z_F": z_F,
                    "x_D": results['x_D'],
                    "x_B": results['x_B']
                })
                st.dataframe(comp_df.style.background_gradient(cmap='Blues'), use_container_width=True)

    except Exception as e:
        st.error(f"Erreur de simulation: {e}")

else:
    st.info("👈 Configurez les paramètres et cliquez sur 'Lancer la Simulation' pour commencer.")
