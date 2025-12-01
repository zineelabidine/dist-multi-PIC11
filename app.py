"""
Application Streamlit de Distillation Multicomposants
=====================================================
Interface graphique pour la simulation et le dimensionnement de colonnes de distillation.
"""

import streamlit as st
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from io import BytesIO

# Import des modules du projet
from distillation_multicomposants import Compound, ThermodynamicPackage, ShortcutDistillation
from visualization import DistillationVisualizer

# Configuration de la page
st.set_page_config(
    page_title="Simulateur de Distillation",
    page_icon="⚗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Styles CSS personnalisés
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #2c3e50;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.5rem;
        color: #34495e;
        margin-top: 1rem;
        border-bottom: 2px solid #3498db;
    }
    .stButton>button {
        width: 100%;
        background-color: #3498db;
        color: white;
        font-weight: bold;
    }
    .metric-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 5px solid #3498db;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

def main():
    # En-tête
    st.markdown('<div class="main-header">⚗️ Simulateur de Distillation Multicomposants</div>', unsafe_allow_html=True)
    st.markdown("---")

    # --- SIDEBAR: Configuration ---
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # 1. Sélection des composés
        st.subheader("1. Composés Chimiques")
        available_compounds = ['benzene', 'toluene', 'o-xylene', 'm-xylene', 'p-xylene', 
                              'ethanol', 'water', 'methanol', 'acetone', 'n-hexane', 'n-heptane']
        
        selected_compounds = st.multiselect(
            "Sélectionner les composés (min 2)",
            options=available_compounds,
            default=['benzene', 'toluene', 'o-xylene']
        )
        
        if len(selected_compounds) < 2:
            st.error("Veuillez sélectionner au moins 2 composés.")
            return

        # 2. Conditions d'alimentation
        st.subheader("2. Alimentation")
        F = st.number_input("Débit d'alimentation F (kmol/h)", min_value=1.0, value=100.0, step=10.0)
        P_bar = st.number_input("Pression P (bar)", min_value=0.1, value=1.013, step=0.1)
        P = P_bar * 1e5 # Conversion en Pa
        q = st.slider("Qualité thermique q (1=Liq. Sat, 0=Vap. Sat)", 0.0, 1.0, 1.0, 0.1)
        
        st.markdown("**Composition de l'alimentation (z_F)**")
        z_F_dict = {}
        cols = st.columns(len(selected_compounds))
        
        # Saisie dynamique des compositions avec normalisation auto
        temp_z = []
        for i, comp in enumerate(selected_compounds):
            val = st.number_input(f"Frac. {comp}", min_value=0.0, max_value=1.0, value=1.0/len(selected_compounds), key=f"z_{i}")
            temp_z.append(val)
        
        # Normalisation
        total_z = sum(temp_z)
        if total_z > 0:
            z_F = np.array([z/total_z for z in temp_z])
        else:
            z_F = np.array([1.0/len(selected_compounds)] * len(selected_compounds))
            
        if abs(total_z - 1.0) > 0.01:
            st.warning(f"Total composition = {total_z:.2f}. Normalisation automatique appliquée.")

        # 3. Spécifications
        st.subheader("3. Spécifications")
        
        # Sélection des clés
        col_keys1, col_keys2 = st.columns(2)
        with col_keys1:
            light_key = st.selectbox("Clé Léger (LK)", options=selected_compounds, index=0)
        with col_keys2:
            # Essayer de sélectionner le composé suivant par défaut
            default_hk_idx = 1 if len(selected_compounds) > 1 else 0
            heavy_key = st.selectbox("Clé Lourd (HK)", options=selected_compounds, index=default_hk_idx)
            
        if light_key == heavy_key:
            st.warning("Attention: LK et HK sont identiques !")

        col1, col2 = st.columns(2)
        with col1:
            rec_LK = st.number_input(f"Récup. {light_key} (D)", 0.5, 0.999, 0.95, 0.01)
        with col2:
            rec_HK = st.number_input(f"Récup. {heavy_key} (B)", 0.5, 0.999, 0.95, 0.01)
            
        R_factor = st.number_input("Facteur de Reflux (R/Rmin)", 1.05, 10.0, 1.3, 0.1)
        efficiency = st.slider("Efficacité Murphree", 0.1, 1.0, 0.7, 0.05)

        # Bouton de simulation
        run_simulation = st.button("Lancer la Simulation", type="primary")

    # --- MAIN AREA ---
    
    # Initialisation de l'état si nécessaire
    if 'simulation_done' not in st.session_state:
        st.session_state.simulation_done = False

    if run_simulation:
        try:
            with st.spinner("Calculs thermodynamiques et dimensionnement en cours..."):
                # 1. Initialisation Thermo
                compounds_objs = [Compound(name) for name in selected_compounds]
                thermo = ThermodynamicPackage(compounds_objs)
                
                # 2. Dimensionnement Shortcut
                shortcut = ShortcutDistillation(thermo, F, z_F, P, light_key=light_key, heavy_key=heavy_key)
                results = shortcut.complete_shortcut_design(
                    recovery_LK_D=rec_LK,
                    recovery_HK_B=rec_HK,
                    R_factor=R_factor,
                    q=q,
                    efficiency=efficiency
                )
                
                # 3. Estimation des profils (Pseudo-rigoureux)
                N_real = results['N_real']
                stages = np.arange(1, N_real + 1)
                x_profiles = np.zeros((N_real, len(selected_compounds)))
                y_profiles = np.zeros((N_real, len(selected_compounds)))
                temperatures = np.zeros(N_real)
                
                for j, stage in enumerate(stages):
                    if stage <= results['feed_stage']:
                        ratio = (stage - 1) / max(1, results['feed_stage'])
                        x_stage = results['x_D'] + ratio * (z_F - results['x_D'])
                    else:
                        ratio = (stage - results['feed_stage']) / max(1, (N_real - results['feed_stage']))
                        x_stage = z_F + ratio * (results['x_B'] - z_F)
                    
                    x_stage = x_stage / np.sum(x_stage)
                    x_profiles[j, :] = x_stage
                    
                    # Température de bulle locale
                    try:
                        T_bub, y_stage = thermo.bubble_temperature(P, x_stage)
                        temperatures[j] = T_bub
                        y_profiles[j, :] = y_stage
                    except:
                        temperatures[j] = compounds_objs[0].Tb # Fallback
                        y_profiles[j, :] = x_stage

                # 4. Visualiseur
                viz = DistillationVisualizer(selected_compounds)
                
                # STOCKAGE DANS SESSION STATE
                st.session_state.simulation_done = True
                st.session_state.results = results
                st.session_state.thermo = thermo
                st.session_state.viz = viz
                st.session_state.stages = stages
                st.session_state.x_profiles = x_profiles
                st.session_state.y_profiles = y_profiles
                st.session_state.temperatures = temperatures
                st.session_state.compounds_objs = compounds_objs
                st.session_state.F = F
                st.session_state.z_F = z_F
                st.session_state.efficiency = efficiency
                st.session_state.rec_LK = rec_LK
                st.session_state.rec_HK = rec_HK
                st.session_state.light_key = light_key
                st.session_state.heavy_key = heavy_key
                st.session_state.selected_compounds = selected_compounds
                
        except Exception as e:
            st.error(f"Une erreur est survenue lors de la simulation : {str(e)}")
            st.exception(e)
            st.session_state.simulation_done = False

    # AFFICHAGE DES RÉSULTATS (Si une simulation a été faite)
    if st.session_state.simulation_done:
        # Récupération depuis session_state
        results = st.session_state.results
        thermo = st.session_state.thermo
        viz = st.session_state.viz
        stages = st.session_state.stages
        x_profiles = st.session_state.x_profiles
        y_profiles = st.session_state.y_profiles
        temperatures = st.session_state.temperatures
        compounds_objs = st.session_state.compounds_objs
        
        # Message de succès
        light_key_display = st.session_state.get('light_key', 'N/A')
        heavy_key_display = st.session_state.get('heavy_key', 'N/A')
        st.success(f"Simulation terminée avec succès ! Clés sélectionnées : LK={light_key_display}, HK={heavy_key_display}")

        # Onglets
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Résumé & Métriques", "📈 Graphiques", "⚡ Énergie", "📄 Rapport & Export"])

        with tab1:
            st.markdown('<div class="sub-header">Résultats Principaux</div>', unsafe_allow_html=True)
            
            # Métriques Clés
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Nombre de Plateaux (Réel)", f"{results['N_real']}", f"Efficacité {st.session_state.efficiency*100:.0f}%")
            c2.metric("Plateau d'Alimentation", f"{results['feed_stage']}", "Depuis le haut")
            c3.metric("Taux de Reflux", f"{results['R']:.2f}", f"Min: {results['R_min']:.2f}")
            c4.metric("Débit Distillat", f"{results['D']:.1f} kmol/h", f"Recup: {st.session_state.rec_LK*100:.0f}%")

            # Tableaux de composition
            st.markdown("### 📋 Compositions Détaillées")
            
            comp_data = {
                "Composé": selected_compounds,
                "Alim (z_F) [%]": st.session_state.z_F * 100,
                "Distillat (x_D) [%]": results['x_D'] * 100,
                "Résidu (x_B) [%]": results['x_B'] * 100,
                "Tb [°C]": [c.Tb - 273.15 for c in compounds_objs]
            }
            df_comp = pd.DataFrame(comp_data)
            st.dataframe(df_comp.style.format({
                "Alim (z_F) [%]": "{:.2f}",
                "Distillat (x_D) [%]": "{:.2f}",
                "Résidu (x_B) [%]": "{:.2f}",
                "Tb [°C]": "{:.1f}"
            }), use_container_width=True)

            # Détails techniques
            with st.expander("Voir les détails techniques (Fenske-Underwood-Gilliland)"):
                # Création d'un DataFrame pour un affichage propre
                tech_data = {
                    "Paramètre": [],
                    "Valeur": [],
                    "Description": []
                }
                
                descriptions = {
                    'N_min': "Nombre minimum de plateaux (Fenske)",
                    'alpha_avg': "Volatilité relative moyenne",
                    'R_min': "Taux de reflux minimum (Underwood)",
                    'theta': "Paramètre Theta (Underwood)",
                    'R': "Taux de reflux opératoire",
                    'N_theoretical': "Nombre de plateaux théoriques (Gilliland)",
                    'N_real': "Nombre de plateaux réels",
                    'efficiency': "Efficacité de plateau",
                    'feed_stage': "Plateau d'alimentation (depuis le haut)",
                    'N_R': "Nombre de plateaux de rectification",
                    'N_S': "Nombre de plateaux d'épuisement",
                    'L': "Débit liquide rectification (kmol/h)",
                    'V': "Débit vapeur rectification (kmol/h)",
                    'L_prime': "Débit liquide épuisement (kmol/h)",
                    'V_prime': "Débit vapeur épuisement (kmol/h)",
                    'q': "Qualité thermique de l'alimentation"
                }
                
                for key, value in results.items():
                    if key in descriptions:
                        tech_data["Paramètre"].append(key)
                        tech_data["Valeur"].append(f"{value:.4f}" if isinstance(value, float) else str(value))
                        tech_data["Description"].append(descriptions[key])
                        
                df_tech = pd.DataFrame(tech_data)
                st.table(df_tech)

        with tab2:
            st.markdown('<div class="sub-header">Visualisations</div>', unsafe_allow_html=True)
            
            plot_type = st.radio("Choisir le graphique :", 
                                ["Bilans Matières", "Méthode de Gilliland", "Profils de Composition (Plotly)", "Profils de Composition (Matplotlib)", "Profil de Température"],
                                horizontal=True)
            
            if plot_type == "Bilans Matières":
                fig = viz.plot_material_balance(st.session_state.F, results['D'], results['B'], st.session_state.z_F, results['x_D'], results['x_B'])
                st.pyplot(fig)
            
            elif plot_type == "Méthode de Gilliland":
                fig = viz.plot_shortcut_results(results)
                st.pyplot(fig)
                
            elif plot_type == "Profils de Composition (Plotly)":
                fig = viz.plot_composition_profiles_plotly(stages, x_profiles, y_profiles, results['feed_stage'])
                if fig:
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.warning("Plotly n'est pas disponible.")
                    
            elif plot_type == "Profils de Composition (Matplotlib)":
                fig = viz.plot_composition_profiles_matplotlib(stages, x_profiles, y_profiles, results['feed_stage'])
                st.pyplot(fig)
                
            elif plot_type == "Profil de Température":
                fig = viz.plot_temperature_profile(stages, temperatures, results['feed_stage'])
                st.pyplot(fig)

        with tab3:
            st.markdown('<div class="sub-header">Analyse Énergétique (Estimée)</div>', unsafe_allow_html=True)
            
            # Calculs énergétiques simplifiés
            T_top = temperatures[0]
            T_bottom = temperatures[-1]
            
            H_V_top = thermo.mixture_enthalpy_vapor(T_top, results['x_D'])
            H_L_top = thermo.mixture_enthalpy_liquid(T_top, results['x_D'])
            H_V_bottom = thermo.mixture_enthalpy_vapor(T_bottom, results['x_B'])
            H_L_bottom = thermo.mixture_enthalpy_liquid(T_bottom, results['x_B'])
            
            Q_cond = abs(results['V'] * (H_V_top - H_L_top) / 1000) # kW
            Q_reb = abs(results['V'] * (H_V_bottom - H_L_bottom) / 1000) # kW
            
            col_e1, col_e2 = st.columns(2)
            with col_e1:
                st.markdown("### ❄️ Condenseur")
                st.metric("Devoir Thermique (Qc)", f"{Q_cond:.1f} kW")
                st.info("Chaleur à évacuer en tête de colonne.")
                
            with col_e2:
                st.markdown("### 🔥 Rebouilleur")
                st.metric("Devoir Thermique (Qr)", f"{Q_reb:.1f} kW")
                st.warning("Chaleur à fournir en pied de colonne.")
            
            st.markdown("---")
            st.markdown("**Note :** Ces valeurs sont des estimations basées sur les enthalpies latentes et l'hypothèse CMO (Constant Molar Overflow).")

        with tab4:
            st.markdown('<div class="sub-header">Exportation des Données</div>', unsafe_allow_html=True)
            
            # Préparation CSV
            csv_data = pd.DataFrame({
                "Plateau": stages,
                "Temperature_K": temperatures,
                "Temperature_C": temperatures - 273.15
            })
            for i, name in enumerate(selected_compounds):
                csv_data[f"x_{name}"] = x_profiles[:, i]
                csv_data[f"y_{name}"] = y_profiles[:, i]
            
            csv = csv_data.to_csv(index=False).encode('utf-8')
            
            st.download_button(
                label="📥 Télécharger les profils (CSV)",
                data=csv,
                file_name='profils_distillation.csv',
                mime='text/csv',
            )
            
            st.markdown("### Résumé Textuel")
            report_text = f"""RAPPORT DE SIMULATION DISTILLATION
Date: {pd.Timestamp.now()}

1. ALIMENTATION
   - Débit: {st.session_state.F} kmol/h
   - Pression: {P_bar} bar
   - Composés: {', '.join(selected_compounds)}

2. RÉSULTATS DIMENSIONNEMENT
   - Nombre de plateaux réels: {results['N_real']}
   - Plateau d'alimentation: {results['feed_stage']}
   - Taux de reflux: {results['R']:.3f}
   - Distillat: {results['D']:.2f} kmol/h
   - Résidu: {results['B']:.2f} kmol/h

3. PERFORMANCES
   - Récupération Clé Léger: {st.session_state.rec_LK*100:.1f}%
   - Récupération Clé Lourd: {st.session_state.rec_HK*100:.1f}%
   - Efficacité: {st.session_state.efficiency*100:.1f}%

4. ÉNERGIE
   - Condenseur: {Q_cond:.1f} kW
   - Rebouilleur: {Q_reb:.1f} kW
"""
            st.text_area("Aperçu du rapport", report_text, height=300)
            st.download_button(
                label="📥 Télécharger le rapport (TXT)",
                data=report_text,
                file_name='rapport_simulation.txt',
                mime='text/plain'
            )

    else:
        st.info("👈 Configurez les paramètres dans la barre latérale et cliquez sur 'Lancer la Simulation'.")
        
        # Page d'accueil / Explication
        st.markdown("""
        ### Bienvenue sur le simulateur !
        Cette application permet de dimensionner une colonne de distillation pour des mélanges multicomposants.
        
        **Fonctionnalités :**
        - Méthodes FUGK (Fenske-Underwood-Gilliland-Kirkbride).
        - Base de données thermodynamique complète (via `thermo`).
        - Visualisations interactives.
        
        **Mode d'emploi :**
        1. Sélectionnez vos composés.
        2. Définissez l'alimentation et la pression.
        3. Spécifiez les objectifs de séparation.
        4. Lancez le calcul !
        """)

if __name__ == "__main__":
    main()
