"""
Distillation de Mélanges Multicomposants
==========================================
Modélisation et simulation complète avec méthodes simplifiées et rigoureuses

Auteur: Prof. BAKHER Zine Elabidine
Cours: Modélisation et Simulation des Procédés - PIC
Université uh1
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import fsolve, brentq
from scipy.linalg import solve_banded
import warnings
warnings.filterwarnings('ignore')

# Tentative d'import des bibliothèques thermo (facultatif)
try:
    from thermo.chemical import Chemical
    from thermo import ChemicalConstantsPackage, PRMIX, CEOSLiquid, CEOSGas
    THERMO_AVAILABLE = True
except Exception:
    # Si thermo n'est pas disponible, on définit une classe minimale de secours
    THERMO_AVAILABLE = False


class Compound:
    """
    Représente un composé chimique avec ses propriétés thermodynamiques
    """
    
    def __init__(self, name):
        """
        Initialise le composé depuis la base de données thermo si disponible.
        Sinon, initialise avec des valeurs approchées/placeholder.
        """
        self.name = name
        if THERMO_AVAILABLE:
            try:
                self.chem = Chemical(name)
                # Propriétés critiques
                self.Tc = self.chem.Tc  # K
                self.Pc = self.chem.Pc  # Pa
                self.omega = self.chem.omega
                # Propriétés normales
                self.Tb = self.chem.Tb  # K
                self.MW = self.chem.MW  # g/mol
                # Enthalpie de fusion si disponible
                self.Hfus = self.chem.Hfusm if hasattr(self.chem, 'Hfusm') and self.chem.Hfusm else 0
            except Exception as e:
                raise ValueError(f"Impossible de charger le composé '{name}': {e}")
        else:
            # Valeurs approximatives pour des composés courants (exemples)
            presets = {
                'benzene': {'Tb': 80.1 + 273.15, 'MW': 78.11},
                'toluene': {'Tb': 110.6 + 273.15, 'MW': 92.14},
                'p-xylene': {'Tb': 138.4 + 273.15, 'MW': 106.16},
                'xylene': {'Tb': 138.4 + 273.15, 'MW': 106.16},
                'ethanol': {'Tb': 78.37 + 273.15, 'MW': 46.07},
                'water': {'Tb': 100 + 273.15, 'MW': 18.015}
            }
            p = presets.get(name.lower(), {'Tb': 350.0, 'MW': 100.0})
            self.Tb = p['Tb']
            self.MW = p['MW']
            self.Tc = None
            self.Pc = None
            self.omega = None
            self.Hfus = 0

    def vapor_pressure(self, T):
        """
        Calcule la pression de vapeur saturante à la température T (Pa).
        Si thermo est disponible, utilise Psat ; sinon, applique une loi d'Antoine 
        très simple (approximation) ou retourne une petite valeur.
        """
        if THERMO_AVAILABLE:
            self.chem.T = T
            Psat = self.chem.Psat
            return Psat if Psat else 1e-10
        else:
            # Loi d'Antoine simplifiée (coefficients universels approximatifs)
            # log10(Psat_mmHg) = A - B / (T_C + C)
            # Ici on utilise une approximation grossière pour démonstration
            T_C = T - 273.15
            A, B, C = 8.0, 1500.0, 230.0
            Psat_mmHg = 10 ** (A - B / (T_C + C)) if T_C + C != 0 else 1e-6
            Psat_Pa = Psat_mmHg * 133.322
            return max(Psat_Pa, 1e-10)

    def K_value(self, T, P):
        """
        Coefficient de partage K = y/x (mélange idéal)
        """
        Psat = self.vapor_pressure(T)
        return Psat / P

    def enthalpy_liquid(self, T, T_ref=298.15):
        """
        Enthalpie molaire liquide approximée par Cp * (T - T_ref).
        """
        # Valeur approximative de Cp (J/mol.K) si non disponible
        Cp = 100.0  # J/(mol.K) valeur générique
        if THERMO_AVAILABLE:
            try:
                self.chem.T = T
                Cp = self.chem.Cplm if hasattr(self.chem, 'Cplm') and self.chem.Cplm else Cp
            except Exception:
                pass
        return Cp * (T - T_ref)

    def enthalpy_vapor(self, T, T_ref=298.15):
        """
        Enthalpie vapeur approximée: enthalpie liquide + Hvap
        """
        H_L = self.enthalpy_liquid(T, T_ref)
        Hvap = 40000.0  # J/mol, valeur typique arbitraire
        if THERMO_AVAILABLE:
            try:
                Hvap = self.chem.Hvap if hasattr(self.chem, 'Hvap') and self.chem.Hvap else Hvap
            except Exception:
                pass
        return H_L + Hvap

    def __repr__(self):
        try:
            tb_c = self.Tb - 273.15
        except Exception:
            tb_c = float('nan')
        return f"Compound(name='{self.name}', Tb={tb_c:.1f}°C, MW={self.MW:.2f})"


class ThermodynamicPackage:
    """
    Package thermodynamique pour calculs d'équilibre et propriétés de mélanges
    """
    
    def __init__(self, compounds):
        self.compounds = compounds
        self.n_comp = len(compounds)
        self.compound_names = [c.name for c in compounds]
        
    def K_values(self, T, P, x=None):
        K = np.array([comp.K_value(T, P) for comp in self.compounds])
        return K
    
    def relative_volatilities(self, T, P, ref_index=-1):
        K = self.K_values(T, P)
        K_ref = K[ref_index]
        # Éviter division par zéro
        K_ref = K_ref if K_ref != 0 else 1e-12
        alpha = K / K_ref
        return alpha
    
    def bubble_temperature(self, P, x, T_guess=None, tol=1e-6, max_iter=100):
        x = np.array(x)
        if T_guess is None:
            T_guess = np.sum([x[i] * self.compounds[i].Tb for i in range(self.n_comp)])
        def equation(T):
            K = self.K_values(T, P)
            return np.sum(K * x) - 1.0
        try:
            T_bubble = fsolve(equation, T_guess, full_output=False)[0]
            K = self.K_values(T_bubble, P)
            y = K * x
            y = y / np.sum(y)
            return T_bubble, y
        except Exception:
            print(f"⚠ Convergence difficile pour bubble T avec x={x}")
            return T_guess, x.copy()
    
    def dew_temperature(self, P, y, T_guess=None, tol=1e-6, max_iter=100):
        y = np.array(y)
        if T_guess is None:
            T_guess = np.sum([y[i] * self.compounds[i].Tb for i in range(self.n_comp)])
        def equation(T):
            K = self.K_values(T, P)
            return np.sum(y / K) - 1.0
        try:
            T_dew = fsolve(equation, T_guess, full_output=False)[0]
            K = self.K_values(T_dew, P)
            x = y / K
            x = x / np.sum(x)
            return T_dew, x
        except Exception:
            print(f"⚠ Convergence difficile pour dew T avec y={y}")
            return T_guess, y.copy()
    
    def mixture_enthalpy_liquid(self, T, x, T_ref=298.15):
        x = np.array(x)
        H_L = np.sum([x[i] * self.compounds[i].enthalpy_liquid(T, T_ref)
                      for i in range(self.n_comp)])
        return H_L
    
    def mixture_enthalpy_vapor(self, T, y, T_ref=298.15):
        y = np.array(y)
        H_V = np.sum([y[i] * self.compounds[i].enthalpy_vapor(T, T_ref)
                      for i in range(self.n_comp)])
        return H_V
    
    def print_properties(self, T, P):
        print(f"\n{'PROPRIÉTÉS À T={T-273.15:.1f}°C, P={P/1e5:.3f} bar':-^80}")
        print(f"{'Composé':<15} {'Tb (°C)':<12} {'Psat (kPa)':<15} {'K':<12} {'α':<12}")
        print("-" * 80)
        K = self.K_values(T, P)
        alpha = self.relative_volatilities(T, P)
        for i, comp in enumerate(self.compounds):
            Psat = comp.vapor_pressure(T)
            tb_c = comp.Tb - 273.15 if comp.Tb is not None else float('nan')
            print(f"{comp.name:<15} {tb_c:<12.2f} {Psat/1000:<15.2f} "
                  f"{K[i]:<12.4f} {alpha[i]:<12.4f}")
        print("-" * 80)


class ShortcutDistillation:
    """
    Méthodes simplifiées de dimensionnement (Fenske, Underwood, Gilliland, Kirkbride)
    """
    
    def __init__(self, thermo_package, F, z_F, P=101325):
        self.thermo = thermo_package
        self.F = F
        self.z_F = np.array(z_F)
        self.P = P
        self.n_comp = len(z_F)
        self._identify_key_components()

    def _identify_key_components(self):
        T_avg = np.mean([comp.Tb for comp in self.thermo.compounds if comp.Tb is not None])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        sorted_indices = np.argsort(alpha)[::-1]
        threshold = 0.01
        self.LK_idx = sorted_indices[0]
        self.HK_idx = sorted_indices[-1]
        # S'assurer que les indices ont une fraction significative dans la charge
        for idx in sorted_indices:
            if self.z_F[idx] > threshold:
                self.LK_idx = idx
                break
        for idx in sorted_indices[::-1]:
            if self.z_F[idx] > threshold:
                self.HK_idx = idx
                break
        print(f"\n✓ Composés clés identifiés:")
        print(f"  Clé léger (LK): {self.thermo.compound_names[self.LK_idx]}")
        print(f"  Clé lourd (HK): {self.thermo.compound_names[self.HK_idx]}")

    def material_balance(self, recovery_LK_D=0.95, recovery_HK_B=0.95):
        LK_in_feed = self.F * self.z_F[self.LK_idx]
        HK_in_feed = self.F * self.z_F[self.HK_idx]
        LK_in_D = recovery_LK_D * LK_in_feed
        LK_in_B = LK_in_feed - LK_in_D
        HK_in_B = recovery_HK_B * HK_in_feed
        HK_in_D = HK_in_feed - HK_in_B
        d = np.zeros(self.n_comp)
        b = np.zeros(self.n_comp)
        d[self.LK_idx] = LK_in_D
        d[self.HK_idx] = HK_in_D
        b[self.LK_idx] = LK_in_B
        b[self.HK_idx] = HK_in_B
        for i in range(self.n_comp):
            if i != self.LK_idx and i != self.HK_idx:
                T_avg = np.mean([comp.Tb for comp in self.thermo.compounds if comp.Tb is not None])
                alpha = self.thermo.relative_volatilities(T_avg, self.P)
                if alpha[i] > alpha[self.LK_idx]:
                    d[i] = self.F * self.z_F[i]
                    b[i] = 0
                elif alpha[i] < alpha[self.HK_idx]:
                    d[i] = 0
                    b[i] = self.F * self.z_F[i]
                else:
                    ratio = (alpha[i] - alpha[self.HK_idx]) / (alpha[self.LK_idx] - alpha[self.HK_idx] + 1e-12)
                    d[i] = ratio * self.F * self.z_F[i]
                    b[i] = (1 - ratio) * self.F * self.z_F[i]
        D = np.sum(d)
        B = np.sum(b)
        x_D = d / D if D != 0 else d
        x_B = b / B if B != 0 else b
        self.D = D
        self.B = B
        self.x_D = x_D
        self.x_B = x_B
        return D, B, x_D, x_B

    def fenske_equation(self):
        T_top = self.thermo.compounds[self.LK_idx].Tb
        T_bottom = self.thermo.compounds[self.HK_idx].Tb
        T_avg = (T_top + T_bottom) / 2 if T_top and T_bottom else np.mean([c.Tb for c in self.thermo.compounds if c.Tb is not None])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        alpha_LK_HK = alpha[self.LK_idx] / (alpha[self.HK_idx] + 1e-12)
        ratio_D = (self.x_D[self.LK_idx] + 1e-12) / (self.x_D[self.HK_idx] + 1e-12)
        ratio_B = (self.x_B[self.LK_idx] + 1e-12) / (self.x_B[self.HK_idx] + 1e-12)
        N_min = np.log(ratio_D / ratio_B + 1e-12) / np.log(alpha_LK_HK + 1e-12)
        self.N_min = N_min
        self.alpha_avg = alpha_LK_HK
        return N_min, alpha_LK_HK

    def underwood_method(self, q=1.0):
        T_avg = np.mean([comp.Tb for comp in self.thermo.compounds if comp.Tb is not None])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        def equation1(theta):
            return np.sum(alpha * self.z_F / (alpha - theta + 1e-12)) - (1 - q)
        alpha_HK = alpha[self.HK_idx]
        alpha_LK = alpha[self.LK_idx]
        try:
            theta = brentq(equation1, alpha_HK + 1e-6, alpha_LK - 1e-6)
        except Exception:
            theta = (alpha_HK + alpha_LK) / 2
            print(f"⚠ Convergence difficile pour theta, utilisation de {theta:.3f}")
        R_min_plus_1 = np.sum(alpha * self.x_D / (alpha - theta + 1e-12))
        R_min = max(R_min_plus_1 - 1, 0.0)
        self.R_min = R_min
        self.theta = theta
        return R_min, theta

    def gilliland_correlation(self, R):
        X = (R - self.R_min) / (R + 1 + 1e-12)
        X = np.clip(X, 1e-12, 1 - 1e-12)
        exponent = (1 + 54.4 * X) * (X - 1) / ((11 + 117.2 * X) * np.sqrt(X + 1e-12))
        Y = 1 - np.exp(exponent)
        N = self.N_min + Y / (1 - Y + 1e-12)
        return N

    def kirkbride_equation(self, N_total):
        ratio_term = (self.B / (self.D + 1e-12)) * \
                     (self.z_F[self.HK_idx] / (self.z_F[self.LK_idx] + 1e-12)) * \
                     ( (self.x_B[self.LK_idx] / (self.x_D[self.HK_idx] + 1e-12)) ** 2 )
        log_ratio = 0.206 * np.log(ratio_term + 1e-12)
        N_R_over_N_S = np.exp(log_ratio)
        N_S = N_total / (1 + N_R_over_N_S + 1e-12)
        N_R = N_total - N_S
        feed_stage = int(np.ceil(N_R)) + 1
        return int(np.ceil(N_R)), int(np.floor(N_S)), feed_stage

    def complete_shortcut_design(self, recovery_LK_D=0.95, recovery_HK_B=0.95,
                                 R_factor=1.3, q=1.0, efficiency=0.70):
        print("\n" + "=" * 80)
        print("DIMENSIONNEMENT PAR MÉTHODES SIMPLIFIÉES")
        print("=" * 80)
        print("\n1. BILANS MATIÈRES GLOBAUX")
        D, B, x_D, x_B = self.material_balance(recovery_LK_D, recovery_HK_B)
        print(f"   Débit distillat: D = {D:.2f} kmol/h")
        print(f"   Débit résidu: B = {B:.2f} kmol/h")
        print("\n2. ÉQUATION DE FENSKE (reflux total)")
        N_min, alpha_avg = self.fenske_equation()
        print(f"   N_min = {N_min:.2f} plateaux théoriques")
        print(f"   α_avg(LK/HK) = {alpha_avg:.3f}")
        print("\n3. MÉTHODE D'UNDERWOOD (reflux minimum)")
        R_min, theta = self.underwood_method(q)
        print(f"   R_min = {R_min:.3f}")
        print(f"   θ = {theta:.3f}")
        print("\n4. CORRÉLATION DE GILLILAND")
        R = R_factor * R_min
        N_theoretical = self.gilliland_correlation(R)
        print(f"   R opératoire = {R:.3f} ({R_factor}× R_min)")
        print(f"   N théorique = {N_theoretical:.2f} plateaux")
        N_real = int(np.ceil(N_theoretical / (efficiency + 1e-12)))
        print(f"   Efficacité = {efficiency*100:.1f}%")
        print(f"   N réel = {N_real} plateaux")
        print("\n5. ÉQUATION DE KIRKBRIDE (position alimentation)")
        N_R, N_S, feed_stage = self.kirkbride_equation(N_real)
        print(f"   Plateaux rectification: {N_R}")
        print(f"   Plateaux épuisement: {N_S}")
        print(f"   Plateau d'alimentation: {feed_stage}")
        print("\n6. DÉBITS INTERNES")
        L = R * D
        V = L + D
        L_prime = L + self.F * q
        V_prime = V
        print(f"   Liquide rectification: L = {L:.2f} kmol/h")
        print(f"   Vapeur rectification: V = {V:.2f} kmol/h")
        print(f"   Liquide épuisement: L' = {L_prime:.2f} kmol/h")
        print(f"   Vapeur épuisement: V' = {V_prime:.2f} kmol/h")
        print("\n" + "=" * 80)
        results = {
            'D': D,
            'B': B,
            'x_D': x_D,
            'x_B': x_B,
            'N_min': N_min,
            'alpha_avg': alpha_avg,
            'R_min': R_min,
            'theta': theta,
            'R': R,
            'N_theoretical': N_theoretical,
            'N_real': N_real,
            'efficiency': efficiency,
            'N_R': N_R,
            'N_S': N_S,
            'feed_stage': feed_stage,
            'L': L,
            'V': V,
            'L_prime': L_prime,
            'V_prime': V_prime,
            'recovery_LK_D': recovery_LK_D,
            'recovery_HK_B': recovery_HK_B
        }
        print("\n" + "=" * 80)
        print("         🎯 FIN DU DIMENSIONNEMENT PAR MÉTHODES SIMPLIFIÉES")
        print("=" * 80)
        return results


if __name__ == '__main__':
    # Exemple d'utilisation: mélange Benzène - Toluène - Xylène
    compounds = [Compound('benzene'), Compound('toluene'), Compound('xylene')]
    thermo = ThermodynamicPackage(compounds)

    # Débit et composition de l'alimentation (kmol/h et fractions molaires)
    F = 100.0
    z_F = [0.4, 0.4, 0.2]

    shortcut = ShortcutDistillation(thermo, F, z_F, P=101325)
    results = shortcut.complete_shortcut_design(recovery_LK_D=0.95, recovery_HK_B=0.95,
                                                R_factor=1.3, q=1.0, efficiency=0.70)

    # Affichage des propriétés à la température moyenne d'ébullition
    T_avg = np.mean([c.Tb for c in compounds])
    thermo.print_properties(T_avg, 101325)

    # Option: tracer un diagramme T-x-y simple pour la paire LK/HK (approximation)
    try:
        LK = shortcut.LK_idx
        HK = shortcut.HK_idx
        x_vals = np.linspace(0.001, 0.999, 50)
        T_bubble_vals = []
        y_vals = []
        for x in x_vals:
            x_vec = np.zeros(len(compounds))
            x_vec[LK] = x
            # répartir le reste proportionnellement entre les autres
            others = [i for i in range(len(compounds)) if i != LK]
            rem = 1 - x
            for i in others:
                x_vec[i] = rem / len(others)
            T_bub, y = thermo.bubble_temperature(101325, x_vec)
            T_bubble_vals.append(T_bub - 273.15)
            y_vals.append(y[LK])
        plt.figure()
        plt.plot(x_vals, T_bubble_vals, label='T_bubble (°C)')
        plt.xlabel('x_LK')
        plt.ylabel('T (°C)')
        plt.title('Diagramme T vs x_LK (approximation)')
        plt.grid(True)
        plt.legend()
        plt.show()
    except Exception as e:
        print('Trace T-x non réalisée:', e)

