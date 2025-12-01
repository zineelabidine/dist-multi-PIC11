"""
Exemple Complet: Distillation du système BTX
==============================================
Séparation d'un mélange Benzène-Toluène-Xylène

Auteur: Prof. BAKHER Zine Elabidine
Cours: Modélisation et Simulation des Procédés - PIC
"""

import numpy as np
import sys
sys.path.append('.')

# Importer nos modules
from distillation_multicomposants import (
    Compound, ThermodynamicPackage, ShortcutDistillation
)
from visualization import DistillationVisualizer, print_design_summary


def exemple_btx_complet():
    """
    Exemple complet: Séparation BTX
    """
    print("\n" + "╔" + "═" * 78 + "╗")
    print("║" + "DISTILLATION MULTICOMPOSANTS - SYSTÈME BTX".center(78) + "║")
    print("║" + "Benzène - Toluène - Xylène".center(78) + "║")
    print("╚" + "═" * 78 + "╝\n")

    # ========================================================================
    # 1. DÉFINITION DU SYSTÈME
    # ========================================================================
    print("1. DÉFINITION DU SYSTÈME")
    print("-" * 80)

    compound_names = ['benzene', 'toluene', 'o-xylene']
    print(f"   Composés: {', '.join(compound_names)}")

    compounds = []
    for name in compound_names:
        try:
            comp = Compound(name)
            compounds.append(comp)
            print(f"   ✓ {comp}")
        except Exception as e:
            print(f"   ✗ Erreur lors du chargement de {name}: {e}")
            return

    thermo = ThermodynamicPackage(compounds)

    P = 101325  # Pa
    print(f"\n   Pression: {P/1000:.2f} kPa")

    F = 100.0  # kmol/h
    z_F = np.array([0.333, 0.333, 0.334])
    print(f"   Débit alimentation: {F:.1f} kmol/h")

    print("   Composition alimentation :")
    for i, n in enumerate(compound_names):
        print(f"      • {n:10s}: {z_F[i]*100:.1f}%")

    T_avg = np.mean([c.Tb for c in compounds])
    thermo.print_properties(T_avg, P)

    # ========================================================================
    # 2. DIMENSIONNEMENT PAR MÉTHODES SIMPLIFIÉES
    # ========================================================================
    print("\n2. DIMENSIONNEMENT PAR MÉTHODES SIMPLIFIÉES")
    print("=" * 80)

    shortcut = ShortcutDistillation(thermo, F, z_F, P)

    recovery_LK_D = 0.95
    recovery_HK_B = 0.95
    R_factor = 1.3
    q = 1.0
    efficiency = 0.70

    print(f"\nSpécifications:")
    print(f"   • Récupération benzène (distillat): {recovery_LK_D*100:.0f}%")
    print(f"   • Récupération toluène (résidu):    {recovery_HK_B*100:.0f}%")
    print(f"   • Facteur de reflux:                 {R_factor}")
    print(f"   • Qualité alimentation:              q = {q}")
    print(f"   • Efficacité plateaux:               {efficiency*100:.0f}%")

    results = shortcut.complete_shortcut_design(
        recovery_LK_D=recovery_LK_D,
        recovery_HK_B=recovery_HK_B,
        R_factor=R_factor,
        q=q,
        efficiency=efficiency
    )

    # ========================================================================
    # 3. RÉSUMÉ
    # ========================================================================
    print("\n3. RÉSUMÉ DES RÉSULTATS")
    print_design_summary(results, compound_names)

    # ========================================================================
    # 4. PROFILS COLONNE
    # ========================================================================
    print("\n4. ESTIMATION DES PROFILS")
    print("-" * 80)

    N_real = results["N_real"]
    stages = np.arange(1, N_real + 1)

    x_profiles = np.zeros((N_real, len(compounds)))
    y_profiles = np.zeros_like(x_profiles)
    temperatures = np.zeros(N_real)

    for j, stage in enumerate(stages):
        if stage <= results["feed_stage"]:
            ratio = (stage - 1) / results["feed_stage"]
            x_stage = results["x_D"] + ratio * (z_F - results["x_D"])
        else:
            ratio = (stage - results["feed_stage"]) / (N_real - results["feed_stage"])
            x_stage = z_F + ratio * (results["x_B"] - z_F)

        x_stage = x_stage / np.sum(x_stage)
        x_profiles[j] = x_stage

        try:
            Tb, y = thermo.bubble_temperature(P, x_stage)
            temperatures[j] = Tb
            y_profiles[j] = y
        except:
            temperatures[j] = compounds[0].Tb + (compounds[-1].Tb - compounds[0].Tb) * (j / N_real)
            y_profiles[j] = x_stage

    print(f"   ✓ Profils estimés")
    print(f"   • Temp tête : {temperatures[0]-273.15:.1f}°C")
    print(f"   • Temp fond : {temperatures[-1]-273.15:.1f}°C")

    # ========================================================================
    # 5. VISUALISATIONS
    # ========================================================================
    print("\n5. GÉNÉRATION DES VISUALISATIONS")
    print("-" * 80)

    viz = DistillationVisualizer(compound_names)

    viz.plot_material_balance(
        F, results["D"], results["B"],
        z_F, results["x_D"], results["x_B"],
        save_path="btx_bilan_matiere.png"
    )

    viz.plot_shortcut_results(results, save_path="btx_shortcut_results.png")

    viz.plot_composition_profiles_matplotlib(
        stages, x_profiles, y_profiles,
        results["feed_stage"],
        save_path="btx_composition_profiles.png"
    )

    try:
        viz.plot_composition_profiles_plotly(
            stages, x_profiles, y_profiles,
            results["feed_stage"]
        )
    except Exception as e:
        print(f"   ⚠ Plotly non disponible : {e}")

    viz.plot_temperature_profile(
        stages, temperatures,
        results["feed_stage"],
        save_path="btx_temperature_profile.png"
    )

    # ========================================================================
    # 6. RAPPORT FINAL
    # ========================================================================
    print("\n6. ANALYSE")
    print("=" * 80)

    print("\nDistribution des composés:")
    print(f"{'Composé':<15} {'F':<10} {'D':<10} {'B':<10} {'Récup D (%)':<12}")
    print("-" * 60)

    for i, name in enumerate(compound_names):
        Fi = F * z_F[i]
        Di = results["D"] * results["x_D"][i]
        Bi = results["B"] * results["x_B"][i]
        rec = Di / Fi * 100
        print(f"{name:<15} {Fi:<10.2f} {Di:<10.2f} {Bi:<10.2f} {rec:<12.1f}")

    # ========================================================================
    # 7. ÉNERGIE
    # ========================================================================
    print("\n7. ÉNERGIE")
    print("=" * 80)

    T_top = temperatures[0]
    T_bottom = temperatures[-1]

    H_V_top = thermo.mixture_enthalpy_vapor(T_top, results["x_D"])
    H_L_top = thermo.mixture_enthalpy_liquid(T_top, results["x_D"])
    H_V_bottom = thermo.mixture_enthalpy_vapor(T_bottom, results["x_B"])
    H_L_bottom = thermo.mixture_enthalpy_liquid(T_bottom, results["x_B"])

    V = results["V"]
    Qc = V * (H_V_top - H_L_top) / 1000
    Qr = V * (H_V_bottom - H_L_bottom) / 1000

    print(f"   Condenseur : {abs(Qc):.1f} kW")
    print(f"   Rebouilleur : {Qr:.1f} kW")

    latent_heat = 2100
    steam = Qr / latent_heat * 3600

    print(f"   Consommation vapeur : {steam:.1f} kg/h")

    print("\n" + "╔" + "═" * 78 + "╗")
    print("║" + "DIMENSIONNEMENT TERMINÉ AVEC SUCCÈS".center(78) + "║")
    print("╚" + "═" * 78 + "╝")

    print("\nFichiers générés :")
    print("   ✓ btx_bilan_matiere.png")
    print("   ✓ btx_shortcut_results.png")
    print("   ✓ btx_composition_profiles.png")
    print("   ✓ btx_temperature_profile.png")
    print("   ✓ composition_profiles_interactive.html (si Plotly dispo)")


if __name__ == "__main__":
    exemple_btx_complet()
