from flask import Flask, render_template, send_from_directory
from exemple_btx import exemple_btx_complet
import numpy as np

app = Flask(__name__)

@app.route('/')
def index():

    # --- 1) Simulation ---
    results, thermo, visualizer = exemple_btx_complet()

    compound_names = ['benzene', 'toluene', 'o-xylene']
    F = 100.0
    z_F = np.array([0.333, 0.333, 0.334])

    # -------- Distribution --------
    distribution = []
    for i, name in enumerate(compound_names):
        F_i = F * z_F[i]
        D_i = results['D'] * results['x_D'][i]
        B_i = results['B'] * results['x_B'][i]
        rec = (D_i / F_i) * 100
        distribution.append({
            "name": name,
            "F": round(F_i, 3),
            "D": round(D_i, 3),
            "B": round(B_i, 3),
            "Rec": round(rec, 2)
        })

    # -------- Erreurs --------
    errors = []
    global_error = float(abs(F - results['D'] - results['B']))
    for i, name in enumerate(compound_names):
        Fi = F * z_F[i]
        Di = results['D'] * results['x_D'][i]
        Bi = results['B'] * results['x_B'][i]
        errors.append({
            "name": name,
            "error": float(abs(Fi - Di - Bi))
        })

    # -------- Energies --------
    T_top = thermo.bubble_temperature(101325, results['x_D'])[0]
    T_bottom = thermo.bubble_temperature(101325, results['x_B'])[0]

    H_V_top = thermo.mixture_enthalpy_vapor(T_top, results['x_D'])
    H_L_top = thermo.mixture_enthalpy_liquid(T_top, results['x_D'])
    H_V_bottom = thermo.mixture_enthalpy_vapor(T_bottom, results['x_B'])
    H_L_bottom = thermo.mixture_enthalpy_liquid(T_bottom, results['x_B'])

    V = results['V']

    Q_cond = abs(V * (H_V_top - H_L_top) / 1000)
    Q_reb = V * (H_V_bottom - H_L_bottom) / 1000

    Q_ratio = Q_reb / Q_cond  # <=== هذه هي Q_R/Q_C

    steam = Q_reb / 2100 * 3600

    # النسبة الصحيحة:
    steam_ratio = steam / (F * 80)   # <=== يعطي 5.49 وليس 439

    # --- render ---
    return render_template(
        'index.html',
        results=results,
        compound_names=compound_names,
        distribution=distribution,
        global_error=global_error,
        errors=errors,
        Q_cond=Q_cond,
        Q_reb=Q_reb,
        Q_ratio=Q_ratio,
        steam=steam,
        steam_ratio=steam_ratio
    )

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

if __name__ == '__main__':
    app.run(debug=True)
