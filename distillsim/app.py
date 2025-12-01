from flask import Flask, render_template, request, jsonify
import numpy as np
import json
import plotly
import plotly.graph_objs as go
from plotly.utils import PlotlyJSONEncoder

import io
import base64
from datetime import datetime
import pandas as pd
from flask import send_file
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

from models.compound import Compound
from models.thermodynamics import ThermodynamicPackage
from models.shortcut_methods import ShortcutDistillation
from models.mesh_solver import MESHSolver

import logging

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('distillsim.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# --- Routes ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/simulator')
def simulator():
    return render_template('simulator.html')

@app.route('/theory')
def theory():
    return render_template('theory.html')

@app.route('/about')
def about():
    return render_template('about.html')

# --- API ---

@app.route('/api/search_compound', methods=['GET'])
def search_compound():
    query = request.args.get('q', '').lower()
    # In a real app, we would query a database. 
    # Here we can just return a success status and let the frontend try to load it via the Compound class
    # or return a list of common compounds.
    common_compounds = [
        "Benzene", "Toluene", "o-Xylene", "m-Xylene", "p-Xylene",
        "Ethanol", "Water", "Methanol", "Acetone", "Isopropanol",
        "n-Hexane", "n-Heptane", "n-Octane", "Cyclohexane",
        "Ethylbenzene", "Methyl Acetate", "Ethyl Acetate"
    ]
    
    results = [c for c in common_compounds if query in c.lower()]
    return jsonify(results)

@app.route('/api/compound_info', methods=['GET'])
def compound_info():
    name = request.args.get('name')
    try:
        comp = Compound(name)
        return jsonify({
            'name': comp.name,
            'formula': comp.chem.formula,
            'mw': comp.MW,
            'tb': comp.Tb - 273.15, # Celsius
            'tc': comp.Tc - 273.15,
            'pc': comp.Pc / 1e5 # bar
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 404

# --- Helpers ---

def convert_units(value, unit, type_):
    """Convert input value to SI units (kmol/h, Pa, K)."""
    value = float(value)
    if type_ == 'pressure':
        if unit == 'atm': return value * 101325
        if unit == 'bar': return value * 100000
        if unit == 'kPa': return value * 1000
        if unit == 'psi': return value * 6894.76
        if unit == 'mmHg': return value * 133.322
        return value # Pa
    elif type_ == 'flow':
        # Base is kmol/h
        if unit == 'mol/s': return value * 3.6
        if unit == 'kg/h': return value # Needs MW, handled separately or assumed molar for now if not specified
        # For this app, we will strictly use molar flow for simplicity in core logic, 
        # or we would need average MW which depends on composition.
        # Let's stick to molar flow inputs for now or treat kg/h as requiring conversion later.
        # For now, let's assume the user inputs molar flow or we just support kmol/h and mol/s
        return value 
    elif type_ == 'temperature':
        if unit == 'C': return value + 273.15
        if unit == 'F': return (value - 32) * 5/9 + 273.15
        return value # K
    return value

@app.route('/api/simulate', methods=['POST'])
def simulate():
    data = request.json
    logger.info(f"Nouvelle simulation demandée avec {len(data.get('compounds', []))} composés")
    
    try:
        # Validation des entrées
        if not data.get('compounds'):
            logger.error("Aucun composé fourni")
            return jsonify({'success': False, 'error': 'Au moins un composé est requis'}), 400
        
        if len(data['compounds']) < 2:
            logger.error("Nombre insuffisant de composés")
            return jsonify({'success': False, 'error': 'Au moins 2 composés sont requis pour la distillation'}), 400
            
        # Validation feed rate
        feed_rate = float(data.get('feed_rate', 0))
        if feed_rate <= 0:
            logger.error(f"Feed rate invalide: {feed_rate}")
            return jsonify({'success': False, 'error': 'Le débit d\'alimentation doit être positif'}), 400
        
        # Validation recoveries
        recovery_LK = float(data.get('recovery_lk', 0.95))
        recovery_HK = float(data.get('recovery_hk', 0.95))
        if not (0 < recovery_LK < 1) or not (0 < recovery_HK < 1):
            logger.error(f"Récupérations invalides: LK={recovery_LK}, HK={recovery_HK}")
            return jsonify({'success': False, 'error': 'Les récupérations doivent être entre 0 et 1'}), 400
        
        # Validation R/Rmin
        r_factor = float(data.get('r_factor', 1.3))
        if r_factor < 1.01:
            logger.error(f"R/Rmin invalide: {r_factor}")
            return jsonify({'success': False, 'error': 'Le reflux R/Rmin doit être \u003e 1.01'}), 400
        
        # 1. Setup System
        comp_names = [c['name'] for c in data['compounds']]
        logger.info(f"Composés: {', '.join(comp_names)}")
        
        compounds = [Compound(name) for name in comp_names]
        thermo = ThermodynamicPackage(compounds)
        
        # Units
        units = data.get('units', {})
        
        # Feed Rate
        F_val = feed_rate
        if units.get('feed') == 'mol/s':
            F = F_val * 3.6 # to kmol/h
        else:
            F = F_val # kmol/h
            
        z_F = [float(c['composition']) for c in data['compounds']]
        z_F = np.array(z_F) / np.sum(z_F)
        
        # Pressure
        P_val = float(data['pressure'])
        P_unit = units.get('pressure', 'atm')
        P = convert_units(P_val, P_unit, 'pressure')
        
        q = float(data.get('q', 1.0))
        
        # 2. Shortcut Method
        logger.info("Début méthode Short-cut")
        shortcut = ShortcutDistillation(thermo, F, z_F, P)
        
        # Override keys if specified (indices)
        if 'lk_idx' in data:
            shortcut.LK_idx = int(data['lk_idx'])
        if 'hk_idx' in data:
            shortcut.HK_idx = int(data['hk_idx'])
            
        D, B, x_D, x_B = shortcut.material_balance(recovery_LK, recovery_HK)
        N_min, alpha_avg = shortcut.fenske_equation()
        R_min, theta = shortcut.underwood_method(q)
        
        R = r_factor * R_min
        
        N_theo = shortcut.gilliland_correlation(R)
        efficiency = float(data.get('efficiency', 0.7))
        N_real = int(np.ceil(N_theo / efficiency))
        
        N_R, N_S, feed_stage = shortcut.kirkbride_equation(N_real)
        
        logger.info(f"Short-cut: D={D:.2f}, B={B:.2f}, Rmin={R_min:.3f}, Ntheo={N_theo:.1f}, Feed={feed_stage}")
        
        shortcut_results = {
            'D': D, 'B': B,
            'x_D': x_D.tolist(), 'x_B': x_B.tolist(),
            'N_min': N_min, 'R_min': R_min,
            'R': R, 'N_theo': N_theo, 'N_real': N_real,
            'feed_stage': feed_stage
        }
        
        # 3. MESH Simulation (if requested)
        mesh_results = None
        if data.get('run_mesh', False):
            logger.info("Début simulation MESH")
            solver = MESHSolver(
                thermo, F, z_F, P, 
                N_stages=N_real, 
                feed_stage=feed_stage, 
                R=R, 
                D_spec=D
            )
            mesh_results = solver.solve()
            logger.info(f"MESH terminé: {mesh_results['iterations']} itérations, erreur={mesh_results['error']:.2e}")
            
        logger.info("Simulation terminée avec succès")
        return jsonify({
            'success': True,
            'shortcut': shortcut_results,
            'mesh': mesh_results
        })
        
    except ValueError as e:
        logger.error(f"Erreur de validation: {str(e)}")
        return jsonify({'success': False, 'error': f'Erreur de validation: {str(e)}'}), 400
    except Exception as e:
        import traceback
        logger.error(f"Erreur inattendue: {str(e)}\n{traceback.format_exc()}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Erreur serveur: {str(e)}'}), 500

@app.route('/api/export/excel', methods=['POST'])
def export_excel():
    try:
        data = request.json
        results = data.get('results')
        compounds = data.get('compounds')
        
        if not results:
            return jsonify({'error': 'No results provided'}), 400

        # Create Excel writer
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Sheet 1: Summary
            sc = results['shortcut']
            summary_data = {
                'Paramètre': ['Alimentation (F)', 'Distillat (D)', 'Résidu (B)', 'Reflux (R)', 'N théorique', 'Plateau Alim'],
                'Valeur': [
                    float(data.get('feed_rate', 100)), # Fallback if not passed
                    sc['D'], sc['B'], sc['R'], sc['N_theo'], sc['feed_stage']
                ],
                'Unité': ['kmol/h', 'kmol/h', 'kmol/h', '-', 'plateaux', '-']
            }
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='Résumé', index=False)
            
            # Sheet 2: Compositions
            comp_data = []
            for i, comp in enumerate(compounds):
                comp_data.append({
                    'Composé': comp['name'],
                    'Alimentation (z)': comp['composition'],
                    'Distillat (xD)': sc['x_D'][i],
                    'Résidu (xB)': sc['x_B'][i]
                })
            pd.DataFrame(comp_data).to_excel(writer, sheet_name='Compositions', index=False)
            
            # Sheet 3: MESH Profiles (if available)
            if 'mesh' in results and results['mesh']:
                mesh = results['mesh']
                profile_data = {
                    'Plateau': range(1, len(mesh['T']) + 1),
                    'Température (C)': [t - 273.15 for t in mesh['T']],
                    'Liquide (L)': mesh['L'],
                    'Vapeur (V)': mesh['V']
                }
                # Add compositions
                for i, comp in enumerate(compounds):
                    profile_data[f'x_{comp["name"]}'] = [row[i] for row in mesh['x']]
                    profile_data[f'y_{comp["name"]}'] = [row[i] for row in mesh['y']]
                
                pd.DataFrame(profile_data).to_excel(writer, sheet_name='Profils MESH', index=False)

        output.seek(0)
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='simulation_results.xlsx'
        )

    except Exception as e:
        print(f"Excel Export Error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/export/pdf', methods=['POST'])
def export_pdf():
    try:
        data = request.json
        results = data.get('results')
        compounds = data.get('compounds')
        inputs = data.get('inputs', {})
        
        # Support multiple images or single fallback
        graph_images = data.get('graph_images', [])
        if not graph_images and data.get('graph_image'):
            graph_images = [{'title': 'Graphique de Simulation', 'image': data.get('graph_image')}]
        
        if not results:
            return jsonify({'error': 'No results provided'}), 400

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        elements = []
        styles = getSampleStyleSheet()
        
        # --- Title ---
        elements.append(Paragraph("Rapport de Simulation DistillSim", styles['Title']))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(f"Date: {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles['Normal']))
        elements.append(Spacer(1, 20))
        
        # --- Input Parameters ---
        elements.append(Paragraph("1. Paramètres d'Entrée", styles['Heading2']))
        input_data = [
            ['Paramètre', 'Valeur', 'Unité'],
            ['Débit Alimentation (F)', f"{inputs.get('feed_rate', 100)}", inputs.get('unit_feed', 'kmol/h')],
            ['État Thermique (q)', f"{inputs.get('q', 1)}", '-'],
            ['Pression', f"{inputs.get('pressure', 1)}", inputs.get('unit_pressure', 'atm')],
            ['Récupération LK', f"{inputs.get('recovery_lk', 0.95)}", '-'],
            ['Récupération HK', f"{inputs.get('recovery_hk', 0.95)}", '-'],
            ['Reflux (R/Rmin)', f"{inputs.get('r_factor', 1.3)}", '-']
        ]
        t_input = Table(input_data, colWidths=[200, 100, 100])
        t_input.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ]))
        elements.append(t_input)
        elements.append(Spacer(1, 20))

        # --- Shortcut Results ---
        elements.append(Paragraph("2. Résultats Short-cut", styles['Heading2']))
        sc = results['shortcut']
        sc_data = [
            ['Paramètre', 'Valeur', 'Unité'],
            ['Distillat (D)', f"{sc['D']:.2f}", 'kmol/h'],
            ['Résidu (B)', f"{sc['B']:.2f}", 'kmol/h'],
            ['Reflux Min (Rmin)', f"{sc['R_min']:.3f}", '-'],
            ['Reflux Opératoire (R)', f"{sc['R']:.2f}", '-'],
            ['Étages Min (Nmin)', f"{sc['N_min']:.2f}", '-'],
            ['Étages Théoriques', f"{sc['N_theo']:.1f}", '-'],
            ['Plateau Alimentation', f"{sc['feed_stage']}", '-']
        ]
        t_sc = Table(sc_data, colWidths=[200, 100, 100])
        t_sc.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ]))
        elements.append(t_sc)
        elements.append(Spacer(1, 20))

        # --- Energy Analysis (MESH) ---
        if 'mesh' in results and results['mesh']:
            mesh = results['mesh']
            elements.append(Paragraph("3. Bilan Énergétique (MESH)", styles['Heading2']))
            
            Qc_kW = mesh.get('Q_c', 0) / 3600000
            Qr_kW = mesh.get('Q_r', 0) / 3600000
            
            energy_data = [
                ['Équipement', 'Duty (kW)', 'Type'],
                ['Condenseur (Qc)', f"{abs(Qc_kW):.2f}", 'Refroidissement'],
                ['Rebouilleur (Qr)', f"{Qr_kW:.2f}", 'Chauffage'],
                ['Plateau Alim (Optimal)', f"{mesh.get('optimal_feed_stage', '-')}", '-']
            ]
            t_energy = Table(energy_data, colWidths=[200, 100, 100])
            t_energy.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('TEXTCOLOR', (1, 1), (1, 1), colors.red),
                ('TEXTCOLOR', (1, 2), (1, 2), colors.blue),
            ]))
            elements.append(t_energy)
            elements.append(Spacer(1, 20))

        # --- Compositions ---
        elements.append(Paragraph("4. Compositions Finales", styles['Heading2']))
        comp_header = ['Composé', 'Alim (z)', 'Distillat (xD)', 'Résidu (xB)']
        comp_rows = [comp_header]
        for i, comp in enumerate(compounds):
            comp_rows.append([
                comp['name'],
                f"{float(comp['composition']):.4f}",
                f"{sc['x_D'][i]:.4f}",
                f"{sc['x_B'][i]:.4f}"
            ])
            
        t_comp = Table(comp_rows, colWidths=[150, 80, 80, 80])
        t_comp.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ]))
        elements.append(t_comp)
        elements.append(Spacer(1, 20))
        
        # --- Graphs ---
        if graph_images:
            elements.append(PageBreak())
            elements.append(Paragraph("5. Graphiques de Simulation", styles['Heading2']))
            
            for idx, g_item in enumerate(graph_images):
                title = g_item.get('title', f'Graphique {idx+1}')
                b64_img = g_item.get('image', '')
                
                if b64_img:
                    try:
                        if ',' in b64_img:
                            b64_img = b64_img.split(',')[1]
                        
                        img_data = base64.b64decode(b64_img)
                        img_io = io.BytesIO(img_data)
                        img = Image(img_io, width=500, height=350)
                        
                        elements.append(Paragraph(title, styles['Heading3']))
                        elements.append(img)
                        elements.append(Spacer(1, 15))
                    except Exception as e:
                        elements.append(Paragraph(f"Erreur image: {str(e)}", styles['Normal']))

        # --- Detailed MESH Profiles ---
        if 'mesh' in results and results['mesh']:
            elements.append(PageBreak())
            elements.append(Paragraph("6. Profils Détaillés (MESH)", styles['Heading2']))
            mesh = results['mesh']
            
            profile_header = ['Plateau', 'T (°C)', 'L (kmol/h)', 'V (kmol/h)']
            for comp in compounds[:3]: 
                profile_header.append(f"x_{comp['name'][:3]}")
            
            profile_data = [profile_header]
            
            for i in range(len(mesh['T'])):
                row = [
                    f"{i+1}",
                    f"{mesh['T'][i] - 273.15:.1f}",
                    f"{mesh['L'][i]:.1f}",
                    f"{mesh['V'][i]:.1f}"
                ]
                for k in range(min(len(compounds), 3)):
                    row.append(f"{mesh['x'][i][k]:.3f}")
                profile_data.append(row)
            
            t_prof = Table(profile_data, repeatRows=1)
            t_prof.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
            ]))
            elements.append(t_prof)

        doc.build(elements)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=False,
            download_name='rapport_simulation.pdf'
        )

    except Exception as e:
        print(f"PDF Export Error: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)

