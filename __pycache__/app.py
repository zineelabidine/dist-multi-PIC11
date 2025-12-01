# -*- coding: utf-8 -*-
"""
Application Flask - Distillation Multicomposants
================================================
Interface web interactive pour les calculs de distillation

Prof. BAKHER Zine Elabidine
"""

from flask import Flask, render_template, request, jsonify
import numpy as np
import json
from distillation_multicomposants import (
    Compound, ThermodynamicPackage, ShortcutDistillation
)
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# INITIALISATION FLASK
# ============================================================

app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# ============================================================
# ROUTES
# ============================================================

@app.route('/')
def index():
    """Page d'accueil"""
    return render_template('index.html')


@app.route('/calculator')
def calculator():
    """Page de la calculatrice"""
    return render_template('calculator.html')


@app.route('/api/calculate', methods=['POST'])
def api_calculate():
    """
    API pour faire les calculs
    Reçoit les paramètres du formulaire et retourne les résultats
    """
    try:
        # ====================================================
        # 1. RÉCUPÉRER LES DONNÉES DU FORMULAIRE
        # ====================================================
        
        data = request.get_json()
        
        # Composés sélectionnés
        compound_names = data.get('compounds', ['benzene', 'toluene', 'o-xylene'])
        
        # Paramètres d'entrée
        F = float(data.get('feed_rate', 100))  # Débit alimentation
        z_F = np.array([
            float(data.get(f'compound_0_composition', 0.333)),
            float(data.get(f'compound_1_composition', 0.333)),
            float(data.get(f'compound_2_composition', 0.334)),
        ])
        
        # Normaliser les compositions
        z_F = z_F / np.sum(z_F)
        
        P = float(data.get('pressure', 101325))  # Pression
        
        # Récupérations
        recovery_LK_D = float(data.get('recovery_LK_D', 0.95))
        recovery_HK_B = float(data.get('recovery_HK_B', 0.95))
        
        # Paramètres de design
        R_factor = float(data.get('R_factor', 1.3))
        q = float(data.get('q', 1.0))
        efficiency = float(data.get('efficiency', 0.70))
        
        # ====================================================
        # 2. CRÉER LES COMPOSÉS
        # ====================================================
        
        compounds = []
        for name in compound_names:
            try:
                comp = Compound(name)
                compounds.append(comp)
            except Exception as e:
                return jsonify({
                    'error': f'Erreur lors du chargement du composé {name}: {str(e)}'
                }), 400
        
        # ====================================================
        # 3. CRÉER LE PACKAGE THERMODYNAMIQUE
        # ====================================================
        
        thermo = ThermodynamicPackage(compounds)
        
        # ====================================================
        # 4. CRÉER L'OBJET SHORTCUT
        # ====================================================
        
        shortcut = ShortcutDistillation(thermo, F, z_F, P)
        
        # ====================================================
        # 5. FAIRE LES CALCULS
        # ====================================================
        
        # Bilans matières
        D, B, x_D, x_B = shortcut.material_balance(
            recovery_LK_D=recovery_LK_D,
            recovery_HK_B=recovery_HK_B
        )
        
        # Fenske
        N_min, alpha_avg = shortcut.fenske_equation()
        
        # Underwood
        R_min, theta = shortcut.underwood_method(q=q)
        
        # Gilliland
        R = R_factor * R_min
        N_theoretical = shortcut.gilliland_correlation(R)
        
        # Plateaux réels
        N_real = int(np.ceil(N_theoretical / efficiency))
        
        # Kirkbride
        N_R, N_S, feed_stage = shortcut.kirkbride_equation(N_real)
        
        # Débits internes
        L = R * D
        V = L + D
        L_prime = L + F * q
        V_prime = V
        
        # ====================================================
        # 6. CRÉER LES PROFILS
        # ====================================================
        
        stages = np.arange(1, N_real + 1)
        x_profiles = np.zeros((N_real, len(compounds)))
        y_profiles = np.zeros((N_real, len(compounds)))
        temperatures = np.zeros(N_real)
        
        for j, stage in enumerate(stages):
            if stage <= feed_stage:
                ratio = (stage - 1) / feed_stage if feed_stage > 1 else 0
                x_stage = x_D + ratio * (z_F - x_D)
            else:
                ratio = (stage - feed_stage) / (N_real - feed_stage) if (N_real - feed_stage) > 0 else 0
                x_stage = z_F + ratio * (x_B - z_F)
            
            x_stage = x_stage / np.sum(x_stage)
            x_profiles[j, :] = x_stage
            
            try:
                T_bubble, y_stage = thermo.bubble_temperature(P, x_stage)
                temperatures[j] = T_bubble
                y_profiles[j, :] = y_stage
            except:
                temperatures[j] = compounds[0].Tb + (compounds[-1].Tb - compounds[0].Tb) * (j / N_real)
                y_profiles[j, :] = x_stage
        
        # ====================================================
        # 7. RETOURNER LES RÉSULTATS
        # ====================================================
        
        results = {
            'success': True,
            'compound_names': compound_names,
            
            # Bilans matières
            'material_balance': {
                'F': float(F),
                'D': float(D),
                'B': float(B),
                'z_F': [float(x) for x in z_F],
                'x_D': [float(x) for x in x_D],
                'x_B': [float(x) for x in x_B],
            },
            
            # Méthodes simplifiées
            'shortcut_methods': {
                'N_min': float(N_min),
                'alpha_avg': float(alpha_avg),
                'R_min': float(R_min),
                'theta': float(theta),
                'R': float(R),
                'N_theoretical': float(N_theoretical),
                'N_real': int(N_real),
                'efficiency': float(efficiency),
            },
            
            # Localisation
            'localization': {
                'N_R': int(N_R),
                'N_S': int(N_S),
                'feed_stage': int(feed_stage),
            },
            
            # Débits internes
            'internal_flows': {
                'L': float(L),
                'V': float(V),
                'L_prime': float(L_prime),
                'V_prime': float(V_prime),
            },
            
            # Profils
            'profiles': {
                'stages': [int(s) for s in stages],
                'x_profiles': x_profiles.tolist(),
                'y_profiles': y_profiles.tolist(),
                'temperatures': [float(t - 273.15) for t in temperatures],  # En Celsius
            }
        }
        
        return jsonify(results)
    
    except Exception as e:
        return jsonify({
            'error': f'Erreur lors des calculs: {str(e)}'
        }), 500


@app.route('/api/get-compounds', methods=['GET'])
def api_get_compounds():
    """
    Retourne la liste des composés disponibles
    """
    available_compounds = [
        'benzene',
        'toluene',
        'o-xylene',
        'ethane',
        'propane',
        'butane',
        'pentane',
        'hexane',
        'methanol',
        'ethanol',
        'water',
        'acetone',
        'chloroform',
    ]
    
    return jsonify({'compounds': available_compounds})


@app.route('/api/get-properties', methods=['POST'])
def api_get_properties():
    """
    Retourne les propriétés d'un composé
    """
    try:
        data = request.get_json()
        compound_name = data.get('compound')
        
        comp = Compound(compound_name)
        
        properties = {
            'name': comp.name,
            'Tb': float(comp.Tb - 273.15),  # En Celsius
            'Tc': float(comp.Tc - 273.15),  # En Celsius
            'Pc': float(comp.Pc / 1e5),  # En bar
            'MW': float(comp.MW),
            'omega': float(comp.omega),
        }
        
        return jsonify(properties)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 400


# ============================================================
# GESTION DES ERREURS
# ============================================================

@app.errorhandler(404)
def not_found(error):
    """Erreur 404"""
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    """Erreur 500"""
    return render_template('500.html'), 500


# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("\n" + "=" * 80)
    print("APPLICATION FLASK - DISTILLATION MULTICOMPOSANTS".center(80))
    print("=" * 80)
    print("\n🚀 L'application démarre à: http://localhost:5000")
    print("\nAppuie sur Ctrl+C pour arrêter le serveur\n")
    print("=" * 80 + "\n")
    
    app.run(debug=True, host='localhost', port=5000)