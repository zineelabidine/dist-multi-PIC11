"""
Distillation de Mélanges Multicomposants
==========================================
Modélisation et simulation complète avec méthodes simplifiées et rigoureuses.
Ce module fournit les classes nécessaires pour simuler une colonne de distillation
pour des mélanges multicomposants idéaux et non-idéaux.
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import fsolve, brentq
from thermo.chemical import Chemical
import warnings
from typing import List, Tuple, Dict, Optional, Union, Any

# Suppression des avertissements non critiques
warnings.filterwarnings('ignore')

class Compound:
    """
    Représente un composé chimique avec ses propriétés thermodynamiques.
    Utilise la librairie 'thermo' pour récupérer les données physiques.
    """
    
    def __init__(self, name: str):
        """
        Initialise le composé depuis la base de données thermo.
        
        Args:
            name (str): Nom du composé (ex: 'benzene', 'toluene', 'xylene').
            
        Raises:
            ValueError: Si le composé n'est pas trouvé dans la base de données.
        """
        self.name = name
        try:
            self.chem = Chemical(name)
            
            # Propriétés critiques
            self.Tc: float = self.chem.Tc  # Température critique (K)
            self.Pc: float = self.chem.Pc  # Pression critique (Pa)
            self.omega: float = self.chem.omega  # Facteur acentrique
            
            # Propriétés normales
            self.Tb: float = self.chem.Tb  # Température d'ébullition normale (K)
            self.MW: float = self.chem.MW  # Masse molaire (g/mol)
            
            # Pour l'enthalpie
            self.Hfus: float = self.chem.Hfusm if self.chem.Hfusm else 0.0  # Enthalpie de fusion
            
        except Exception as e:
            raise ValueError(f"Impossible de charger le composé '{name}': {e}")
    
    def vapor_pressure(self, T: float) -> float:
        """
        Calcule la pression de vapeur saturante à la température T.
        
        Args:
            T (float): Température (K).
        
        Returns:
            float: Pression de vapeur saturante (Pa). Retourne 1e-10 si non disponible pour éviter div/0.
        """
        self.chem.T = T
        Psat = self.chem.Psat
        return Psat if Psat else 1e-10
    
    def K_value(self, T: float, P: float) -> float:
        """
        Calcule le coefficient de partage K = y/x.
        Pour un mélange idéal (Loi de Raoult): K = Psat(T) / P.
        
        Args:
            T (float): Température (K).
            P (float): Pression (Pa).
        
        Returns:
            float: Coefficient de partage K.
        """
        Psat = self.vapor_pressure(T)
        return Psat / P
    
    def enthalpy_liquid(self, T: float, T_ref: float = 298.15) -> float:
        """
        Calcule l'enthalpie du liquide à T par rapport à T_ref.
        
        Args:
            T (float): Température (K).
            T_ref (float): Température de référence (K).
        
        Returns:
            float: Enthalpie molaire liquide (J/mol).
        """
        self.chem.T = T
        try:
            # Utiliser la capacité calorifique pour l'intégration
            Cp_liquid = self.chem.Cplm  # J/(mol·K)
            if Cp_liquid is None:
                 raise ValueError("Cp liquide non disponible")
            H_L = Cp_liquid * (T - T_ref)
            return H_L
        except:
            # Approximation simple si Cp n'est pas disponible (Cp eau approx corrigé par MW relative)
            # Une meilleure approx serait 200 J/mol/K pour des organiques génériques
            return 200.0 * (T - T_ref) 
    
    def enthalpy_vapor(self, T: float, T_ref: float = 298.15) -> float:
        """
        Calcule l'enthalpie de la vapeur à T par rapport à T_ref.
        H_V = H_L + H_vap
        
        Args:
            T (float): Température (K).
            T_ref (float): Température de référence (K).
        
        Returns:
            float: Enthalpie molaire vapeur (J/mol).
        """
        H_L = self.enthalpy_liquid(T, T_ref)
        self.chem.T = T
        Hvap = self.chem.Hvap if self.chem.Hvap else 40000.0  # J/mol (valeur typique par défaut)
        return H_L + Hvap
    
    def __repr__(self) -> str:
        return f"Compound(name='{self.name}', Tb={self.Tb-273.15:.1f}°C, MW={self.MW:.2f})"


class ThermodynamicPackage:
    """
    Package thermodynamique pour calculs d'équilibre et propriétés de mélanges.
    Gère un ensemble de composés.
    """
    
    def __init__(self, compounds: List[Compound]):
        """
        Initialise le package thermodynamique.
        
        Args:
            compounds (List[Compound]): Liste des objets Compound du mélange.
        """
        self.compounds = compounds
        self.n_comp = len(compounds)
        self.compound_names = [c.name for c in compounds]
        
    def K_values(self, T: float, P: float, x: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Calcule tous les coefficients K à T et P.
        
        Args:
            T (float): Température (K).
            P (float): Pression (Pa).
            x (np.ndarray, optional): Compositions liquides (pour modèles non-idéaux futurs).
        
        Returns:
            np.ndarray: Coefficients K pour tous les composés.
        """
        K = np.array([comp.K_value(T, P) for comp in self.compounds])
        return K
    
    def relative_volatilities(self, T: float, P: float, ref_index: int = -1) -> np.ndarray:
        """
        Calcule les volatilités relatives par rapport au composé de référence.
        alpha_i = K_i / K_ref
        
        Args:
            T (float): Température (K).
            P (float): Pression (Pa).
            ref_index (int): Index du composé de référence (par défaut: le plus lourd/dernier).
        
        Returns:
            np.ndarray: Volatilités relatives.
        """
        K = self.K_values(T, P)
        K_ref = K[ref_index]
        alpha = K / K_ref
        return alpha
    
    def bubble_temperature(self, P: float, x: np.ndarray, T_guess: Optional[float] = None) -> Tuple[float, np.ndarray]:
        """
        Calcule la température de bulle pour une composition liquide donnée.
        Résout l'équation: sum(K_i * x_i) = 1.0
        
        Args:
            P (float): Pression (Pa).
            x (np.ndarray): Composition liquide (fractions molaires).
            T_guess (float, optional): Estimation initiale de température (K).
        
        Returns:
            Tuple[float, np.ndarray]: (Température de bulle K, Composition vapeur y à l'équilibre).
        """
        x = np.array(x)
        
        if T_guess is None:
            # Estimation: moyenne pondérée des Tb
            T_guess = np.sum([x[i] * self.compounds[i].Tb for i in range(self.n_comp)])
        
        def equation(T):
            K = self.K_values(T, P)
            return np.sum(K * x) - 1.0
        
        try:
            T_bubble = fsolve(equation, T_guess, full_output=False)[0]
            K = self.K_values(T_bubble, P)
            y = K * x
            y = y / np.sum(y)  # Normalisation
            return T_bubble, y
        except Exception as e:
            print(f"⚠ Convergence difficile pour bubble T avec x={x}: {e}")
            return T_guess, x.copy()
    
    def dew_temperature(self, P: float, y: np.ndarray, T_guess: Optional[float] = None) -> Tuple[float, np.ndarray]:
        """
        Calcule la température de rosée pour une composition vapeur donnée.
        Résout l'équation: sum(y_i / K_i) = 1.0
        
        Args:
            P (float): Pression (Pa).
            y (np.ndarray): Composition vapeur (fractions molaires).
            T_guess (float, optional): Estimation initiale de température (K).
        
        Returns:
            Tuple[float, np.ndarray]: (Température de rosée K, Composition liquide x à l'équilibre).
        """
        y = np.array(y)
        
        if T_guess is None:
            # Estimation: moyenne pondérée des Tb
            T_guess = np.sum([y[i] * self.compounds[i].Tb for i in range(self.n_comp)])
        
        def equation(T):
            K = self.K_values(T, P)
            # Eviter division par zéro si K est très petit
            return np.sum(y / (K + 1e-20)) - 1.0
        
        try:
            T_dew = fsolve(equation, T_guess, full_output=False)[0]
            K = self.K_values(T_dew, P)
            x = y / K
            x = x / np.sum(x)  # Normalisation
            return T_dew, x
        except Exception as e:
            print(f"⚠ Convergence difficile pour dew T avec y={y}: {e}")
            return T_guess, y.copy()
    
    def mixture_enthalpy_liquid(self, T: float, x: np.ndarray, T_ref: float = 298.15) -> float:
        """
        Calcule l'enthalpie du mélange liquide.
        Hypothèse: mélange idéal (pas d'enthalpie d'excès).
        
        Args:
            T (float): Température (K).
            x (np.ndarray): Composition molaire liquide.
            T_ref (float): Température de référence (K).
        
        Returns:
            float: Enthalpie molaire du mélange liquide (J/mol).
        """
        H_L = np.sum([x[i] * self.compounds[i].enthalpy_liquid(T, T_ref) 
                     for i in range(self.n_comp)])
        return H_L
    
    def mixture_enthalpy_vapor(self, T: float, y: np.ndarray, T_ref: float = 298.15) -> float:
        """
        Calcule l'enthalpie du mélange vapeur.
        
        Args:
            T (float): Température (K).
            y (np.ndarray): Composition molaire vapeur.
            T_ref (float): Température de référence (K).
        
        Returns:
            float: Enthalpie molaire du mélange vapeur (J/mol).
        """
        H_V = np.sum([y[i] * self.compounds[i].enthalpy_vapor(T, T_ref) 
                     for i in range(self.n_comp)])
        return H_V
    
    def print_properties(self, T: float, P: float):
        """
        Affiche les propriétés thermodynamiques du mélange à T et P.
        """
        print(f"\n{'PROPRIÉTÉS À T={T-273.15:.1f}°C, P={P/1e5:.3f} bar':-^80}")
        print(f"{'Composé':<15} {'Tb (°C)':<12} {'Psat (kPa)':<15} {'K':<12} {'α':<12}")
        print("-" * 80)
        
        K = self.K_values(T, P)
        alpha = self.relative_volatilities(T, P)
        
        for i, comp in enumerate(self.compounds):
            Psat = comp.vapor_pressure(T)
            print(f"{comp.name:<15} {comp.Tb-273.15:<12.2f} {Psat/1000:<15.2f} "
                  f"{K[i]:<12.4f} {alpha[i]:<12.4f}")
        print("-" * 80)


class ShortcutDistillation:
    """
    Méthodes simplifiées de dimensionnement de colonne de distillation.
    Implémente les méthodes Fenske, Underwood, Gilliland, et Kirkbride (FUGK).
    """
    
    def __init__(self, thermo_package: ThermodynamicPackage, F: float, z_F: Union[List[float], np.ndarray], P: float = 101325,
                 light_key: Optional[str] = None, heavy_key: Optional[str] = None):
        """
        Initialise le calculateur shortcut.
        
        Args:
            thermo_package (ThermodynamicPackage): Package thermodynamique.
            F (float): Débit d'alimentation (kmol/h).
            z_F (array-like): Composition de l'alimentation (fractions molaires).
            P (float): Pression de la colonne (Pa).
            light_key (str, optional): Nom du composé clé léger.
            heavy_key (str, optional): Nom du composé clé lourd.
        """
        self.thermo = thermo_package
        self.F = F
        self.z_F = np.array(z_F)
        self.P = P
        self.n_comp = len(z_F)
        
        # Initialisation des variables de résultats
        self.LK_idx: int = 0
        self.HK_idx: int = 0
        self.D: float = 0.0
        self.B: float = 0.0
        self.x_D: np.ndarray = np.zeros(self.n_comp)
        self.x_B: np.ndarray = np.zeros(self.n_comp)
        self.N_min: float = 0.0
        self.R_min: float = 0.0
        self.R: float = 0.0
        self.N_theoretical: float = 0.0
        self.N_real: int = 0
        self.feed_stage: int = 0
        
        # Identifier les composés clés
        self._identify_key_components(light_key, heavy_key)
        
    def _identify_key_components(self, light_key: Optional[str] = None, heavy_key: Optional[str] = None):
        """
        Identifie les composés clés (léger LK et lourd HK).
        """
        # Si fournis explicitement
        if light_key and heavy_key:
            try:
                self.LK_idx = self.thermo.compound_names.index(light_key)
                self.HK_idx = self.thermo.compound_names.index(heavy_key)
                print(f"\n✓ Composés clés définis par l'utilisateur:")
                print(f"  Clé léger (LK): {light_key}")
                print(f"  Clé lourd (HK): {heavy_key}")
                return
            except ValueError:
                print("⚠ Composés clés spécifiés introuvables, basculement sur identification auto.")

        # Identification automatique (par défaut: les plus volatils/lourds significatifs)
        # On utilise la température de bulle de l'alimentation pour le tri
        T_feed, _ = self.thermo.bubble_temperature(self.P, self.z_F)
        alpha = self.thermo.relative_volatilities(T_feed, self.P)
        
        # Trier par volatilité décroissante
        sorted_indices = np.argsort(alpha)[::-1]
        
        threshold = 0.01  # Seuil de composition significative (1%)
        
        self.LK_idx = -1
        self.HK_idx = -1
        
        # Recherche du LK (le plus volatil significatif)
        for idx in sorted_indices:
            if self.z_F[idx] > threshold:
                self.LK_idx = idx
                break
        
        # Recherche du HK (le moins volatil significatif)
        for idx in sorted_indices[::-1]:
            if self.z_F[idx] > threshold:
                self.HK_idx = idx
                break
                
        # Fallback
        if self.LK_idx == -1: self.LK_idx = sorted_indices[0]
        if self.HK_idx == -1: self.HK_idx = sorted_indices[-1]
        
        # S'assurer qu'ils sont différents et adjacents si possible pour une coupe nette
        # Si LK et HK sont éloignés, cela signifie qu'il y a des composés intermédiaires (Distributed keys)
        # Pour une coupe simple, on préfère souvent définir la coupe entre deux adjacents.
        # Mais ici on garde la logique "lightest/heaviest" par défaut si non spécifié.
        
        if self.LK_idx == self.HK_idx and self.n_comp > 1:
            if self.LK_idx == sorted_indices[0]:
                self.HK_idx = sorted_indices[1]
            else:
                self.LK_idx = sorted_indices[-2]

        print(f"\n✓ Composés clés identifiés (Auto):")
        print(f"  Clé léger (LK): {self.thermo.compound_names[self.LK_idx]}")
        print(f"  Clé lourd (HK): {self.thermo.compound_names[self.HK_idx]}")
    
    def material_balance(self, recovery_LK_D: float = 0.95, recovery_HK_B: float = 0.95) -> Tuple[float, float, np.ndarray, np.ndarray]:
        """
        Calcule les bilans matières globaux.
        """
        # Débits des clés
        LK_in_feed = self.F * self.z_F[self.LK_idx]
        HK_in_feed = self.F * self.z_F[self.HK_idx]
        
        # Distribution selon les récupérations
        LK_in_D = recovery_LK_D * LK_in_feed
        LK_in_B = LK_in_feed - LK_in_D
        
        HK_in_B = recovery_HK_B * HK_in_feed
        HK_in_D = HK_in_feed - HK_in_B
        
        # Initialisation des compositions
        d = np.zeros(self.n_comp)
        b = np.zeros(self.n_comp)
        
        d[self.LK_idx] = LK_in_D
        d[self.HK_idx] = HK_in_D
        b[self.LK_idx] = LK_in_B
        b[self.HK_idx] = HK_in_B
        
        # Distribution des composés non-clés
        # On utilise la volatilité à la température d'alimentation pour la distribution préliminaire
        T_feed, _ = self.thermo.bubble_temperature(self.P, self.z_F)
        alpha = self.thermo.relative_volatilities(T_feed, self.P)
        
        alpha_LK = alpha[self.LK_idx]
        alpha_HK = alpha[self.HK_idx]
        
        for i in range(self.n_comp):
            if i != self.LK_idx and i != self.HK_idx:
                if alpha[i] > alpha_LK:
                    # Plus léger que LK: tout dans distillat
                    d[i] = self.F * self.z_F[i]
                    b[i] = 0.0
                elif alpha[i] < alpha_HK:
                    # Plus lourd que HK: tout dans résidu
                    d[i] = 0.0
                    b[i] = self.F * self.z_F[i]
                else:
                    # Composé intermédiaire (sandwich): distribution
                    # Approximation de Geddes-Fenske simplifiée
                    ratio = (alpha[i] - alpha_HK) / (alpha_LK - alpha_HK)
                    d[i] = ratio * self.F * self.z_F[i]
                    b[i] = (1.0 - ratio) * self.F * self.z_F[i]
        
        D = np.sum(d)
        B = np.sum(b)
        
        # Eviter division par zéro
        x_D = d / D if D > 0 else np.zeros(self.n_comp)
        x_B = b / B if B > 0 else np.zeros(self.n_comp)
        
        self.D = D
        self.B = B
        self.x_D = x_D
        self.x_B = x_B
        
        return D, B, x_D, x_B
    
    def fenske_equation(self) -> Tuple[float, float]:
        """
        Calcule le nombre minimum de plateaux (N_min) à reflux total.
        Utilise la moyenne géométrique des volatilités en tête et en fond.
        """
        # Estimation des températures de bulle en tête et fond
        # Ces températures sont plus précises que les Tb des corps purs
        T_top, _ = self.thermo.bubble_temperature(self.P, self.x_D)
        T_bottom, _ = self.thermo.bubble_temperature(self.P, self.x_B)
        
        # Volatilités relatives
        alpha_top = self.thermo.relative_volatilities(T_top, self.P)
        alpha_bottom = self.thermo.relative_volatilities(T_bottom, self.P)
        
        alpha_LK_HK_top = alpha_top[self.LK_idx] / alpha_top[self.HK_idx]
        alpha_LK_HK_bottom = alpha_bottom[self.LK_idx] / alpha_bottom[self.HK_idx]
        
        # Moyenne géométrique (Standard Fenske)
        alpha_avg = np.sqrt(alpha_LK_HK_top * alpha_LK_HK_bottom)
        
        # Rapports des clés
        xD_LK = max(self.x_D[self.LK_idx], 1e-10)
        xD_HK = max(self.x_D[self.HK_idx], 1e-10)
        xB_LK = max(self.x_B[self.LK_idx], 1e-10)
        xB_HK = max(self.x_B[self.HK_idx], 1e-10)
        
        ratio_D = xD_LK / xD_HK
        ratio_B = xB_LK / xB_HK
        
        # Nombre minimum de plateaux
        N_min = np.log(ratio_D / ratio_B) / np.log(alpha_avg)
        
        self.N_min = N_min
        self.alpha_avg = alpha_avg
        
        return N_min, alpha_avg
    
    def underwood_method(self, q: float = 1.0) -> Tuple[float, float]:
        """
        Calcule le reflux minimum (R_min) par la méthode d'Underwood.
        """
        # Température de référence pour Underwood: Température d'alimentation (approximée)
        # Si q=1 (liquide bouillant), c'est T_bubble(z_F).
        # Si q=0 (vapeur saturée), c'est T_dew(z_F).
        # Pour simplifier, on utilise T_bubble(z_F) comme base, ou une moyenne pondérée.
        T_feed, _ = self.thermo.bubble_temperature(self.P, self.z_F)
        
        alpha = self.thermo.relative_volatilities(T_feed, self.P)
        
        # Équation 1: Trouver theta
        def equation1(theta_val):
            denom = alpha - theta_val
            denom[np.abs(denom) < 1e-9] = 1e-9
            return np.sum(alpha * self.z_F / denom) - (1 - q)
        
        alpha_HK = alpha[self.HK_idx]
        alpha_LK = alpha[self.LK_idx]
        
        try:
            theta = brentq(equation1, alpha_HK + 0.001, alpha_LK - 0.001)
        except:
            theta = (alpha_HK + alpha_LK) / 2
            print(f"⚠ Convergence difficile pour theta, utilisation de {theta:.3f}")
        
        # Équation 2: Calculer R_min
        denom = alpha - theta
        denom[np.abs(denom) < 1e-9] = 1e-9
        R_min_plus_1 = np.sum(alpha * self.x_D / denom)
        R_min = max(R_min_plus_1 - 1, 0.1)
        
        self.R_min = R_min
        self.theta = theta
        
        return R_min, theta
    
    def gilliland_correlation(self, R: float) -> float:
        """
        Calcule le nombre de plateaux théoriques (N) avec la corrélation de Gilliland.
        """
        if R <= self.R_min:
            return float('inf')
            
        X = (R - self.R_min) / (R + 1)
        
        # Corrélation de Gilliland (Eduljee 1975)
        exponent = (1 + 54.4*X) * (X - 1) / ((11 + 117.2*X) * np.sqrt(X + 1e-10))
        Y = 1 - np.exp(exponent)
        
        N = (self.N_min + Y) / (1 - Y + 1e-10)
        
        return N
    
    def kirkbride_equation(self, N_total: float) -> Tuple[int, int, int]:
        """
        Détermine la position du plateau d'alimentation optimale.
        """
        z_HK = self.z_F[self.HK_idx]
        z_LK = self.z_F[self.LK_idx]
        xB_LK = self.x_B[self.LK_idx]
        xD_HK = self.x_D[self.HK_idx]
        
        term1 = self.B / self.D if self.D > 0 else 1.0
        term2 = z_HK / z_LK if z_LK > 0 else 1.0
        term3 = (xB_LK / xD_HK)**2 if xD_HK > 0 else 1.0
        
        ratio_term = term1 * term2 * term3
        
        log_ratio = 0.206 * np.log(ratio_term + 1e-10)
        N_R_over_N_S = np.exp(log_ratio)
        
        N_S = N_total / (1 + N_R_over_N_S)
        N_R = N_total - N_S
        
        feed_stage = int(np.ceil(N_R)) + 1
        
        return int(np.ceil(N_R)), int(np.floor(N_S)), feed_stage
    
    def complete_shortcut_design(self, recovery_LK_D: float = 0.95, recovery_HK_B: float = 0.95,
                                 R_factor: float = 1.3, q: float = 1.0, efficiency: float = 0.70) -> Dict[str, Any]:
        """
        Exécute le dimensionnement complet par méthodes simplifiées.
        """
        # 1. Bilans matières
        D, B, x_D, x_B = self.material_balance(recovery_LK_D, recovery_HK_B)
        
        # 2. Fenske
        N_min, alpha_avg = self.fenske_equation()
        
        # 3. Underwood
        R_min, theta = self.underwood_method(q)
        
        # 4. Gilliland
        R = R_factor * R_min
        N_theoretical = self.gilliland_correlation(R)
        
        # 5. Plateaux réels
        N_real = int(np.ceil(N_theoretical / efficiency))
        
        # 6. Kirkbride
        N_R, N_S, feed_stage = self.kirkbride_equation(N_real)
        
        # 7. Débits internes
        L = R * D
        V = L + D
        L_prime = L + self.F * q
        V_prime = V + self.F * (q - 1)
        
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
            'recovery_HK_B': recovery_HK_B,
            'q': q,
            'LK_idx': self.LK_idx,
            'HK_idx': self.HK_idx
        }
        
        self.results = results
        return results