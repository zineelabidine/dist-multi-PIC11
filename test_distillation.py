"""
Test de Validation - Distillation BTX
======================================
Ce fichier teste la cohérence des résultats de simulation
et les compare aux valeurs de référence du PDF.

Exécuter: python test_distillation.py
"""

import numpy as np
from distillation_multicomposants import Compound, ThermodynamicPackage, ShortcutDistillation

# Couleurs pour l'affichage
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{text.center(80)}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*80}{Colors.RESET}\n")

def print_test(name, passed, expected=None, actual=None, tolerance=None):
    status = f"{Colors.GREEN}✓ PASS{Colors.RESET}" if passed else f"{Colors.RED}✗ FAIL{Colors.RESET}"
    print(f"{status} - {name}")
    if not passed and expected is not None and actual is not None:
        print(f"  Expected: {expected}, Got: {actual}, Tolerance: {tolerance}")

def test_btx_system():
    """
    Test du système BTX avec les paramètres de référence
    """
    print_header("TEST DE VALIDATION - SYSTÈME BTX")
    
    # Configuration (identique à exemple_btx.py)
    print(f"{Colors.BOLD}Configuration:{Colors.RESET}")
    compound_names = ['benzene', 'toluene', 'o-xylene']
    print(f"  Composés: {', '.join(compound_names)}")
    
    compounds = [Compound(name) for name in compound_names]
    thermo = ThermodynamicPackage(compounds)
    
    F = 100.0  # kmol/h
    z_F = np.array([0.333, 0.333, 0.334])
    P = 101325  # Pa
    
    print(f"  Débit: {F} kmol/h")
    print(f"  Pression: {P/1000:.2f} kPa")
    print(f"  Composition: {z_F}")
    
    # Spécifications
    recovery_LK_D = 0.95
    recovery_HK_B = 0.95
    R_factor = 1.3
    q = 1.0
    efficiency = 0.70
    
    print(f"\n{Colors.BOLD}Spécifications:{Colors.RESET}")
    print(f"  Récupération LK (Benzène): {recovery_LK_D*100:.0f}%")
    print(f"  Récupération HK (Toluène): {recovery_HK_B*100:.0f}%")
    print(f"  Facteur de reflux: {R_factor}")
    print(f"  Efficacité: {efficiency*100:.0f}%")
    
    # IMPORTANT: Spécifier explicitement les clés
    print(f"\n{Colors.BOLD}Clés de séparation:{Colors.RESET}")
    print(f"  Light Key (LK): benzene")
    print(f"  Heavy Key (HK): toluene")
    
    shortcut = ShortcutDistillation(thermo, F, z_F, P, light_key='benzene', heavy_key='toluene')
    
    # Exécution
    print(f"\n{Colors.BOLD}Exécution de la simulation...{Colors.RESET}")
    results = shortcut.complete_shortcut_design(
        recovery_LK_D=recovery_LK_D,
        recovery_HK_B=recovery_HK_B,
        R_factor=R_factor,
        q=q,
        efficiency=efficiency
    )
    
    # Affichage des résultats
    print(f"\n{Colors.BOLD}Résultats obtenus:{Colors.RESET}")
    print(f"  N_min (Fenske):        {results['N_min']:.2f}")
    print(f"  α_avg:                 {results['alpha_avg']:.3f}")
    print(f"  R_min (Underwood):     {results['R_min']:.3f}")
    print(f"  θ (Theta):             {results['theta']:.3f}")
    print(f"  R opératoire:          {results['R']:.3f}")
    print(f"  N théorique:           {results['N_theoretical']:.2f}")
    print(f"  N réel:                {results['N_real']}")
    print(f"  Plateau alimentation:  {results['feed_stage']}")
    print(f"  Débit distillat:       {results['D']:.2f} kmol/h")
    print(f"  Débit résidu:          {results['B']:.2f} kmol/h")
    
    # VALEURS DE RÉFÉRENCE (à ajuster selon votre PDF)
    # Ces valeurs sont des exemples - remplacez-les par vos valeurs de référence
    print(f"\n{Colors.BOLD}{Colors.YELLOW}TESTS DE VALIDATION{Colors.RESET}")
    print(f"{Colors.YELLOW}Note: Ajustez les valeurs de référence selon votre PDF{Colors.RESET}\n")
    
    tolerance_percent = 0.05  # 5% de tolérance
    tolerance_absolute = 0.5  # Pour les nombres de plateaux
    
    all_tests_passed = True
    
    # Test 1: N_min (Fenske)
    # Valeur de référence du PDF: à compléter
    ref_N_min = 3.22  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_N_min = results['N_min']
    tolerance = ref_N_min * tolerance_percent
    passed = abs(actual_N_min - ref_N_min) <= tolerance
    all_tests_passed &= passed
    print_test(f"N_min (Fenske)", passed, ref_N_min, actual_N_min, f"±{tolerance:.2f}")
    
    # Test 2: R_min (Underwood)
    ref_R_min = 0.500  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_R_min = results['R_min']
    tolerance = max(ref_R_min * tolerance_percent, 0.05)
    passed = abs(actual_R_min - ref_R_min) <= tolerance
    all_tests_passed &= passed
    print_test(f"R_min (Underwood)", passed, ref_R_min, actual_R_min, f"±{tolerance:.3f}")
    
    # Test 3: R opératoire
    ref_R = R_factor * ref_R_min
    actual_R = results['R']
    tolerance = ref_R * tolerance_percent
    passed = abs(actual_R - ref_R) <= tolerance
    all_tests_passed &= passed
    print_test(f"R opératoire", passed, ref_R, actual_R, f"±{tolerance:.3f}")
    
    # Test 4: N théorique (Gilliland)
    ref_N_theoretical = 4.51  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_N_theoretical = results['N_theoretical']
    tolerance = ref_N_theoretical * tolerance_percent
    passed = abs(actual_N_theoretical - ref_N_theoretical) <= tolerance
    all_tests_passed &= passed
    print_test(f"N théorique (Gilliland)", passed, ref_N_theoretical, actual_N_theoretical, f"±{tolerance:.2f}")
    
    # Test 5: N réel
    ref_N_real = 7  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_N_real = results['N_real']
    passed = abs(actual_N_real - ref_N_real) <= tolerance_absolute
    all_tests_passed &= passed
    print_test(f"N réel", passed, ref_N_real, actual_N_real, f"±{tolerance_absolute}")
    
    # Test 6: Plateau d'alimentation
    ref_feed_stage = 5  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_feed_stage = results['feed_stage']
    passed = abs(actual_feed_stage - ref_feed_stage) <= tolerance_absolute
    all_tests_passed &= passed
    print_test(f"Plateau alimentation", passed, ref_feed_stage, actual_feed_stage, f"±{tolerance_absolute}")
    
    # Test 7: Débit distillat
    ref_D = 43.91  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_D = results['D']
    tolerance = ref_D * tolerance_percent
    passed = abs(actual_D - ref_D) <= tolerance
    all_tests_passed &= passed
    print_test(f"Débit distillat", passed, ref_D, actual_D, f"±{tolerance:.2f}")
    
    # Test 8: Débit résidu
    ref_B = 56.09  # EXEMPLE - Remplacez par la valeur de votre PDF
    actual_B = results['B']
    tolerance = ref_B * tolerance_percent
    passed = abs(actual_B - ref_B) <= tolerance
    all_tests_passed &= passed
    print_test(f"Débit résidu", passed, ref_B, actual_B, f"±{tolerance:.2f}")
    
    # Test 9: Bilan matière global
    balance_error = abs(F - results['D'] - results['B'])
    passed = balance_error < 1e-6
    all_tests_passed &= passed
    print_test(f"Bilan matière global", passed, 0, balance_error, "< 1e-6")
    
    # Test 10: Cohérence des compositions
    sum_x_D = np.sum(results['x_D'])
    sum_x_B = np.sum(results['x_B'])
    passed = abs(sum_x_D - 1.0) < 1e-6 and abs(sum_x_B - 1.0) < 1e-6
    all_tests_passed &= passed
    print_test(f"Normalisation compositions", passed, 1.0, f"x_D={sum_x_D:.6f}, x_B={sum_x_B:.6f}", "< 1e-6")
    
    # Résumé final
    print(f"\n{Colors.BOLD}{'='*80}{Colors.RESET}")
    if all_tests_passed:
        print(f"{Colors.GREEN}{Colors.BOLD}✓ TOUS LES TESTS SONT PASSÉS{Colors.RESET}")
        print(f"{Colors.GREEN}Les résultats sont cohérents et reproductibles.{Colors.RESET}")
    else:
        print(f"{Colors.RED}{Colors.BOLD}✗ CERTAINS TESTS ONT ÉCHOUÉ{Colors.RESET}")
        print(f"{Colors.RED}Vérifiez les valeurs de référence ou la logique de calcul.{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*80}{Colors.RESET}\n")
    
    return all_tests_passed, results

def test_reproducibility():
    """
    Test de reproductibilité: exécuter la même simulation plusieurs fois
    """
    print_header("TEST DE REPRODUCTIBILITÉ")
    
    print("Exécution de 3 simulations identiques...\n")
    
    results_list = []
    for i in range(3):
        compounds = [Compound(name) for name in ['benzene', 'toluene', 'o-xylene']]
        thermo = ThermodynamicPackage(compounds)
        shortcut = ShortcutDistillation(thermo, 100.0, np.array([0.333, 0.333, 0.334]), 101325,
                                       light_key='benzene', heavy_key='toluene')
        results = shortcut.complete_shortcut_design(
            recovery_LK_D=0.95,
            recovery_HK_B=0.95,
            R_factor=1.3,
            q=1.0,
            efficiency=0.70
        )
        results_list.append(results)
        print(f"  Run {i+1}: N_min={results['N_min']:.4f}, R_min={results['R_min']:.4f}, N_real={results['N_real']}")
    
    # Vérifier que tous les résultats sont identiques
    all_identical = True
    for key in ['N_min', 'R_min', 'N_real', 'feed_stage']:
        values = [r[key] for r in results_list]
        if len(set(values)) > 1:
            all_identical = False
            print(f"\n{Colors.RED}✗ Incohérence détectée pour {key}: {values}{Colors.RESET}")
    
    if all_identical:
        print(f"\n{Colors.GREEN}✓ Les 3 simulations donnent des résultats identiques{Colors.RESET}")
        print(f"{Colors.GREEN}La reproductibilité est garantie.{Colors.RESET}")
    else:
        print(f"\n{Colors.RED}✗ Les simulations donnent des résultats différents{Colors.RESET}")
        print(f"{Colors.RED}Il y a un problème de reproductibilité.{Colors.RESET}")
    
    return all_identical

if __name__ == "__main__":
    print(f"\n{Colors.BOLD}{Colors.BLUE}")
    print("█" * 80)
    print("█" + " " * 78 + "█")
    print("█" + "SUITE DE TESTS - DISTILLATION MULTICOMPOSANTS".center(78) + "█")
    print("█" + " " * 78 + "█")
    print("█" * 80)
    print(f"{Colors.RESET}\n")
    
    try:
        # Test 1: Validation des résultats
        validation_passed, results = test_btx_system()
        
        # Test 2: Reproductibilité
        reproducibility_passed = test_reproducibility()
        
        # Résumé global
        print_header("RÉSUMÉ GLOBAL")
        
        if validation_passed and reproducibility_passed:
            print(f"{Colors.GREEN}{Colors.BOLD}✓ TOUS LES TESTS SONT PASSÉS{Colors.RESET}")
            print(f"{Colors.GREEN}Le système est validé et reproductible.{Colors.RESET}")
            exit(0)
        else:
            print(f"{Colors.RED}{Colors.BOLD}✗ CERTAINS TESTS ONT ÉCHOUÉ{Colors.RESET}")
            if not validation_passed:
                print(f"{Colors.RED}  - Validation: ÉCHEC{Colors.RESET}")
            if not reproducibility_passed:
                print(f"{Colors.RED}  - Reproductibilité: ÉCHEC{Colors.RESET}")
            exit(1)
            
    except Exception as e:
        print(f"\n{Colors.RED}{Colors.BOLD}ERREUR CRITIQUE:{Colors.RESET}")
        print(f"{Colors.RED}{str(e)}{Colors.RESET}")
        import traceback
        traceback.print_exc()
        exit(1)
