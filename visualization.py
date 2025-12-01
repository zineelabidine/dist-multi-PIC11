"""
Visualisation Interactive pour Distillation Multicomposants
=============================================================
Utilise Matplotlib et Plotly pour créer des graphiques interactifs.
Adapté pour l'intégration dans Streamlit.
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.figure import Figure
from typing import List, Optional, Any, Dict

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    import plotly.express as px
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

class DistillationVisualizer:
    """
    Classe pour visualiser les résultats de distillation multicomposants.
    Génère des figures Matplotlib et Plotly.
    """
    
    def __init__(self, compound_names: List[str]):
        """
        Initialise le visualiseur.
        
        Args:
            compound_names (List[str]): Noms des composés.
        """
        self.compound_names = compound_names
        self.n_comp = len(compound_names)
        self.colors = plt.cm.Set3(np.linspace(0, 1, self.n_comp))
        
        if PLOTLY_AVAILABLE:
            self.plotly_colors = px.colors.qualitative.Set3
            if len(self.plotly_colors) < self.n_comp:
                self.plotly_colors = px.colors.qualitative.Alphabet # Fallback pour plus de couleurs

    def plot_material_balance(self, F: float, D: float, B: float, z_F: np.ndarray, x_D: np.ndarray, x_B: np.ndarray) -> Figure:
        """
        Génère une figure Matplotlib des bilans matières.
        
        Returns:
            Figure: Objet figure Matplotlib.
        """
        fig = Figure(figsize=(12, 6))
        (ax1, ax2) = fig.subplots(1, 2)
        fig.suptitle('Bilans Matières de la Colonne de Distillation', fontsize=14, fontweight='bold')
        
        # Graphique 1: Débits
        streams = ['Alimentation', 'Distillat', 'Résidu']
        flows = [F, D, B]
        colors_streams = ['#3498db', '#2ecc71', '#e74c3c'] # Blue, Green, Red flat colors
        
        bars = ax1.bar(streams, flows, color=colors_streams, alpha=0.8, edgecolor='black', linewidth=1)
        
        for bar, flow in zip(bars, flows):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height,
                    f'{flow:.1f}\nkmol/h',
                    ha='center', va='bottom', fontweight='bold', fontsize=10)
        
        ax1.set_ylabel('Débit (kmol/h)', fontsize=11, fontweight='bold')
        ax1.set_title('Débits des flux', fontsize=12, fontweight='bold')
        ax1.grid(True, alpha=0.3, axis='y')
        ax1.set_ylim([0, max(flows) * 1.2])
        
        # Graphique 2: Compositions
        x = np.arange(self.n_comp)
        width = 0.25
        
        ax2.bar(x - width, z_F, width, label='Alimentation', color='#3498db', alpha=0.8, edgecolor='black')
        ax2.bar(x, x_D, width, label='Distillat', color='#2ecc71', alpha=0.8, edgecolor='black')
        ax2.bar(x + width, x_B, width, label='Résidu', color='#e74c3c', alpha=0.8, edgecolor='black')
        
        ax2.set_xlabel('Composé', fontsize=11, fontweight='bold')
        ax2.set_ylabel('Fraction molaire', fontsize=11, fontweight='bold')
        ax2.set_title('Compositions des flux', fontsize=12, fontweight='bold')
        ax2.set_xticks(x)
        ax2.set_xticklabels(self.compound_names, rotation=15, ha='right')
        ax2.legend()
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.set_ylim([0, 1.05])
        
        fig.tight_layout()
        return fig
    
    def plot_shortcut_results(self, results: Dict[str, Any]) -> Figure:
        """
        Visualise les résultats des méthodes simplifiées (FUGK).
        
        Returns:
            Figure: Objet figure Matplotlib.
        """
        fig = Figure(figsize=(16, 10))
        gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.3)
        fig.suptitle('Résultats du Dimensionnement (Méthodes Simplifiées)', fontsize=16, fontweight='bold')
        
        # 1. Schéma de la colonne
        ax1 = fig.add_subplot(gs[:, 0])
        self._draw_column_schematic(ax1, results)
        
        # 2. Fenske - N_min
        ax2 = fig.add_subplot(gs[0, 1])
        ax2.text(0.5, 0.6, f"N_min = {results['N_min']:.2f}", ha='center', va='center', fontsize=20, fontweight='bold', transform=ax2.transAxes)
        ax2.text(0.5, 0.4, f"α_avg = {results['alpha_avg']:.3f}", ha='center', va='center', fontsize=14, transform=ax2.transAxes)
        ax2.text(0.5, 0.9, 'Équation de Fenske', ha='center', va='top', fontsize=12, fontweight='bold', transform=ax2.transAxes, bbox=dict(boxstyle='round', facecolor='#d6eaf8', alpha=0.8))
        ax2.axis('off')
        
        # 3. Underwood - R_min
        ax3 = fig.add_subplot(gs[0, 2])
        ax3.text(0.5, 0.6, f"R_min = {results['R_min']:.3f}", ha='center', va='center', fontsize=20, fontweight='bold', transform=ax3.transAxes)
        ax3.text(0.5, 0.4, f"θ = {results['theta']:.3f}", ha='center', va='center', fontsize=14, transform=ax3.transAxes)
        ax3.text(0.5, 0.9, 'Méthode d\'Underwood', ha='center', va='top', fontsize=12, fontweight='bold', transform=ax3.transAxes, bbox=dict(boxstyle='round', facecolor='#d5f5e3', alpha=0.8))
        ax3.axis('off')
        
        # 4. Gilliland
        ax4 = fig.add_subplot(gs[1, 1])
        # Génération de la courbe
        N_min = results['N_min']
        R_min = results['R_min']
        
        # Points pour la courbe
        X_vals = np.linspace(0.01, 0.9, 50)
        # Y = 1 - exp(...)
        exponent = (1 + 54.4*X_vals) * (X_vals - 1) / ((11 + 117.2*X_vals) * np.sqrt(X_vals))
        Y_vals = 1 - np.exp(exponent)
        
        # Conversion en R et N
        # X = (R - Rmin)/(R+1) => R(1-X) = Rmin + X => R = (Rmin + X)/(1-X)
        R_curve = (R_min + X_vals) / (1 - X_vals)
        # Y = (N - Nmin)/(N+1) => N = (Nmin + Y)/(1-Y)
        N_curve = (N_min + Y_vals) / (1 - Y_vals)
        
        ax4.plot(R_curve, N_curve, 'b-', linewidth=2.5, label='Gilliland')
        ax4.plot(results['R'], results['N_theoretical'], 'ro', markersize=10, label='Point Opératoire', zorder=5)
        
        ax4.set_xlabel('Reflux (R)', fontsize=10)
        ax4.set_ylabel('Plateaux (N)', fontsize=10)
        ax4.set_title('Corrélation de Gilliland', fontsize=11, fontweight='bold')
        ax4.grid(True, alpha=0.3)
        ax4.legend(fontsize=8)
        
        # Limites intelligentes pour le zoom
        ax4.set_xlim([R_min, max(results['R']*1.5, R_min*2)])
        ax4.set_ylim([N_min, max(results['N_theoretical']*1.5, N_min*2)])
        
        # 5. Kirkbride
        ax5 = fig.add_subplot(gs[1, 2])
        stages = list(range(1, results['N_real'] + 1))
        colors_stages = ['#e6b0aa' if i < results['feed_stage'] else '#a9cce3' if i == results['feed_stage'] else '#a9dfbf' for i in stages]
        
        ax5.barh(stages, [1]*len(stages), color=colors_stages, edgecolor='black', height=0.8)
        ax5.axhline(y=results['feed_stage'], color='blue', linewidth=2, label='Alimentation')
        ax5.set_title('Position Alimentation', fontsize=11, fontweight='bold')
        ax5.set_yticks(stages[::2]) # Un plateau sur deux pour lisibilité
        ax5.invert_yaxis()
        ax5.set_xticks([])
        
        # 6. Tableau
        ax6 = fig.add_subplot(gs[2, 1:])
        ax6.axis('off')
        
        table_data = [
            ['Paramètre', 'Valeur', 'Unité'],
            ['N théorique', f'{results["N_theoretical"]:.2f}', 'plateaux'],
            ['Efficacité', f'{results["efficiency"]*100:.1f}', '%'],
            ['N réel', f'{results["N_real"]}', 'plateaux'],
            ['Plateau Alim', f'{results["feed_stage"]}', '-'],
            ['Reflux Op.', f'{results["R"]:.2f}', '-']
        ]
        
        table = ax6.table(cellText=table_data, cellLoc='center', loc='center', colWidths=[0.4, 0.3, 0.3])
        table.auto_set_font_size(False)
        table.set_fontsize(11)
        table.scale(1, 2)
        
        return fig

    def _draw_column_schematic(self, ax, results):
        """Dessine le schéma de la colonne."""
        ax.set_xlim([0, 1])
        ax.set_ylim([0, 1])
        ax.axis('off')
        
        # Styles
        col_color = '#d6eaf8'
        border_color = '#2c3e50'
        
        # Colonne
        rect = FancyBboxPatch((0.3, 0.15), 0.4, 0.7, boxstyle="round,pad=0.02", fc=col_color, ec=border_color, lw=2)
        ax.add_patch(rect)
        
        # Condenseur
        ax.add_patch(Rectangle((0.25, 0.85), 0.5, 0.08, fc='#d5f5e3', ec=border_color, lw=2))
        ax.text(0.5, 0.89, 'Condenseur', ha='center', va='center', fontsize=9)
        
        # Rebouilleur
        ax.add_patch(Rectangle((0.25, 0.07), 0.5, 0.08, fc='#fadbd8', ec=border_color, lw=2))
        ax.text(0.5, 0.11, 'Rebouilleur', ha='center', va='center', fontsize=9)
        
        # Flux
        # Feed
        feed_y = 0.85 - (results['feed_stage'] / results['N_real']) * 0.7
        ax.arrow(0.1, feed_y, 0.2, 0, head_width=0.03, fc='blue', ec='blue', lw=2)
        ax.text(0.05, feed_y, 'F', ha='right', va='center', fontsize=12, fontweight='bold', color='blue')
        
        # Distillat
        ax.arrow(0.5, 0.93, 0, 0.05, head_width=0.03, fc='green', ec='green', lw=2)
        ax.text(0.5, 1.0, 'D', ha='center', va='bottom', fontsize=12, fontweight='bold', color='green')
        
        # Résidu
        ax.arrow(0.5, 0.07, 0, -0.05, head_width=0.03, fc='red', ec='red', lw=2)
        ax.text(0.5, 0.0, 'B', ha='center', va='top', fontsize=12, fontweight='bold', color='red')

    def plot_composition_profiles_matplotlib(self, stages: np.ndarray, x_profiles: np.ndarray, y_profiles: np.ndarray, feed_stage: int) -> Figure:
        """
        Trace les profils de composition avec matplotlib.
        """
        fig = Figure(figsize=(14, 8))
        (ax1, ax2) = fig.subplots(1, 2)
        fig.suptitle('Profils de Composition dans la Colonne', fontsize=14, fontweight='bold')
        
        # Liquide
        for i in range(self.n_comp):
            ax1.plot(x_profiles[:, i], stages, 'o-', linewidth=2, markersize=4, label=self.compound_names[i])
        
        ax1.axhline(y=feed_stage, color='black', linestyle='--', alpha=0.5, label='Alimentation')
        ax1.set_xlabel('Fraction molaire liquide (x)')
        ax1.set_ylabel('Plateau')
        ax1.set_title('Phase Liquide')
        ax1.invert_yaxis()
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        # Vapeur
        for i in range(self.n_comp):
            ax2.plot(y_profiles[:, i], stages, 's-', linewidth=2, markersize=4, label=self.compound_names[i])
            
        ax2.axhline(y=feed_stage, color='black', linestyle='--', alpha=0.5, label='Alimentation')
        ax2.set_xlabel('Fraction molaire vapeur (y)')
        ax2.set_ylabel('Plateau')
        ax2.set_title('Phase Vapeur')
        ax2.invert_yaxis()
        ax2.grid(True, alpha=0.3)
        
        return fig

    def plot_composition_profiles_plotly(self, stages: np.ndarray, x_profiles: np.ndarray, y_profiles: np.ndarray, feed_stage: int) -> Optional[Any]:
        """
        Trace les profils de composition avec Plotly (interactif).
        """
        if not PLOTLY_AVAILABLE:
            return None
        
        fig = make_subplots(rows=1, cols=2, subplot_titles=('Phase Liquide', 'Phase Vapeur'))
        
        for i in range(self.n_comp):
            color = self.plotly_colors[i % len(self.plotly_colors)]
            # Liquide
            fig.add_trace(go.Scatter(x=x_profiles[:, i], y=stages, mode='lines+markers', name=f'{self.compound_names[i]} (L)',
                                    line=dict(color=color), legendgroup=self.compound_names[i]), row=1, col=1)
            # Vapeur
            fig.add_trace(go.Scatter(x=y_profiles[:, i], y=stages, mode='lines+markers', name=f'{self.compound_names[i]} (V)',
                                    line=dict(color=color, dash='dot'), legendgroup=self.compound_names[i], showlegend=False), row=1, col=2)
            
        # Ligne d'alimentation
        for col in [1, 2]:
            fig.add_hline(y=feed_stage, line_dash="dash", line_color="black", annotation_text="Alim", row=1, col=col)
            
        fig.update_yaxes(autorange="reversed", title_text="Plateau")
        fig.update_xaxes(title_text="Fraction Molaire", range=[0, 1])
        fig.update_layout(height=600, title_text="Profils de Composition Interactifs", hovermode="y unified")
        
        return fig

    def plot_temperature_profile(self, stages: np.ndarray, temperatures: np.ndarray, feed_stage: int) -> Figure:
        """
        Trace le profil de température.
        """
        fig = Figure(figsize=(8, 10))
        ax = fig.subplots()
        
        ax.plot(temperatures - 273.15, stages, 'o-', linewidth=3, color='#e67e22', label='Température')
        ax.axhline(y=feed_stage, color='blue', linestyle='--', label='Alimentation')
        
        ax.set_xlabel('Température (°C)', fontsize=12)
        ax.set_ylabel('Plateau', fontsize=12)
        ax.set_title('Profil de Température', fontsize=14, fontweight='bold')
        ax.invert_yaxis()
        ax.grid(True, alpha=0.3)
        ax.legend()
        
        return fig

def print_design_summary(shortcut_results: Dict[str, Any], compound_names: List[str]):
    """
    Affiche un résumé formaté du dimensionnement (pour la console).
    """
    print("\n" + "╔" + "═" * 78 + "╗")
    print("║" + "  RÉSUMÉ DU DIMENSIONNEMENT DE LA COLONNE".center(78) + "║")
    print("╚" + "═" * 78 + "╝")
    
    print(f"\n{'BILANS MATIÈRES':-^80}")
    print(f"  • Débit alimentation:      {shortcut_results['D'] + shortcut_results['B']:.2f} kmol/h")
    print(f"  • Débit distillat:         {shortcut_results['D']:.2f} kmol/h")
    print(f"  • Débit résidu:            {shortcut_results['B']:.2f} kmol/h")
    
    print(f"\n{'COMPOSITION DISTILLAT':-^80}")
    for i, name in enumerate(compound_names):
        print(f"  • {name:15s}: {shortcut_results['x_D'][i]*100:6.2f}%")
    
    print(f"\n{'COMPOSITION RÉSIDU':-^80}")
    for i, name in enumerate(compound_names):
        print(f"  • {name:15s}: {shortcut_results['x_B'][i]*100:6.2f}%")
    
    print(f"\n{'PARAMÈTRES DE CONCEPTION':-^80}")
    print(f"  • N minimum (Fenske):      {shortcut_results['N_min']:.2f} plateaux")
    print(f"  • R minimum (Underwood):   {shortcut_results['R_min']:.3f}")
    print(f"  • R opératoire:            {shortcut_results['R']:.3f}")
    print(f"  • N théorique (Gilliland): {shortcut_results['N_theoretical']:.2f} plateaux")
    print(f"  • Efficacité:              {shortcut_results['efficiency']*100:.1f}%")
    print(f"  • N réel:                  {shortcut_results['N_real']} plateaux")
    
    print(f"\n{'LOCALISATION':-^80}")
    print(f"  • Plateaux rectification:  {shortcut_results['N_R']}")
    print(f"  • Plateaux épuisement:     {shortcut_results['N_S']}")
    print(f"  • Plateau alimentation:    {shortcut_results['feed_stage']}")
    
    print(f"\n{'DÉBITS INTERNES':-^80}")
    print(f"  • Liquide rectification:   {shortcut_results['L']:.2f} kmol/h")
    print(f"  • Vapeur rectification:    {shortcut_results['V']:.2f} kmol/h")
    print(f"  • Liquide épuisement:      {shortcut_results['L_prime']:.2f} kmol/h")
    
    print("\n" + "=" * 80)