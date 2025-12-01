    """"
    Distillation de Mélanges Multicomposants - Version améliorée
    Auteur: Prof. BAKHER Zine Elabidine (base)

    """

    from __future__ import annotations
    from dataclasses import dataclass, field
    from typing import List, Tuple, Optional, Dict
    import numpy as np
    import logging
    from scipy.optimize import brentq
    from thermo.chemical import Chemical
    import warnings
    warnings.filterwarnings("ignore")

    # Configure logging
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logger = logging.getLogger(__name__)


    @dataclass
    class Compound:
        """Représente un composé chimique avec ses propriétés thermodynamiques."""
        name: str
        chem: Chemical = field(init=False)
        Tc: float = field(init=False)
        Pc: float = field(init=False)
        omega: float = field(init=False)
        Tb: float = field(init=False)
        MW: float = field(init=False)
        Hfus: float = field(init=False)
        _psat_cache: Dict[int, float] = field(default_factory=dict, init=False, repr=False)

        def __post_init__(self):
            try:
                self.chem = Chemical(self.name)
                self.Tc = float(self.chem.Tc)
                self.Pc = float(self.chem.Pc)
                self.omega = float(self.chem.omega)
                self.Tb = float(self.chem.Tb)
                self.MW = float(self.chem.MW)
                self.Hfus = float(self.chem.Hfusm) if getattr(self.chem, "Hfusm", None) else 0.0
            except Exception as e:
                raise ValueError(f"Impossible de charger le composé '{self.name}': {e}")

        def vapor_pressure(self, T: float) -> float:
            """
            Pression de vapeur saturante (Pa) avec cache simple.
            T en Kelvin.
            """
            # quantize temperature to avoid too many cache keys
            key = int(round(T, 2) * 100)
            if key in self._psat_cache:
                return self._psat_cache[key]
            # la librairie thermo peut nécessiter de fixer self.chem.T
            try:
                self.chem.T = float(T)
                Psat = float(self.chem.Psat)
                Psat = max(Psat, 1e-12)
            except Exception:
                Psat = 1e-12
            self._psat_cache[key] = Psat
            return Psat

        def K_value(self, T: float, P: float) -> float:
            """Coefficient K = y/x pour mélange idéal (Psat / P)."""
            Psat = self.vapor_pressure(T)
            K = Psat / max(P, 1e-12)
            # protéger contre valeurs extrêmes
            if K <= 0 or not np.isfinite(K):
                K = 1e-12
            return K

        def enthalpy_liquid(self, T: float, T_ref: float = 298.15) -> float:
            """Approximation enthalpie liquide J/mol."""
            try:
                self.chem.T = float(T)
                Cp_liq = float(self.chem.Cplm)  # J/mol-K
                return Cp_liq * (T - T_ref)
            except Exception:
                # approximation grossière: Cp ~ 75 J/mol-K * deltaT
                return 75.0 * (T - T_ref)

        def enthalpy_vapor(self, T: float, T_ref: float = 298.15) -> float:
            """Approximation enthalpie vapeur J/mol."""
            H_L = self.enthalpy_liquid(T, T_ref)
            try:
                self.chem.T = float(T)
                Hvap = float(self.chem.Hvap) if getattr(self.chem, "Hvap", None) else 4e4
            except Exception:
                Hvap = 4e4
            return H_L + Hvap

        def __repr__(self) -> str:
            return f"Compound('{self.name}', Tb={self.Tb-273.15:.2f}°C, MW={self.MW:.2f})"


    class ThermodynamicPackage:
        """Package thermodynamique pour calculs d'équilibre et propriétés de mélanges."""

        def __init__(self, compounds: List[Compound]):
            self.compounds = list(compounds)
            self.n_comp = len(self.compounds)
            self.compound_names = [c.name for c in self.compounds]

        def K_values(self, T: float, P: float, x: Optional[np.ndarray] = None) -> np.ndarray:
            """Calculer K_i pour chaque composé, protéger et renvoyer un tableau numpy."""
            K = np.array([c.K_value(T, P) for c in self.compounds], dtype=float)
            # éviter valeurs nulles ou inf
            K = np.where(~np.isfinite(K) | (K <= 0), 1e-12, K)
            return K

        def relative_volatilities(self, T: float, P: float, ref_index: int = -1) -> np.ndarray:
            K = self.K_values(T, P)
            K_ref = K[ref_index]
            if K_ref <= 0:
                K_ref = max(K_ref, 1e-12)
            return K / K_ref

        def _T_bounds_estimate(self) -> Tuple[float, float]:
            """Retourne des bornes raisonnables (K) pour rechercher T: [minTb-50, maxTb+50]."""
            tbs = np.array([c.Tb for c in self.compounds])
            return float(np.min(tbs) - 50.0), float(np.max(tbs) + 50.0)

        def bubble_temperature(self, P: float, x: np.ndarray,
                            T_guess: Optional[float] = None,
                            tol: float = 1e-6, max_iter: int = 100) -> Tuple[float, np.ndarray]:
            """
            Résout sum(K_i(x,T) * x_i) = 1 pour T via brentq.
            Retourne (T_bubble, y).
            """
            x = np.asarray(x, dtype=float)
            if np.any(x < 0) or abs(np.sum(x) - 1.0) > 1e-6:
                # normaliser si nécessaire
                s = np.sum(x)
                if s <= 0:
                    raise ValueError("Composition liquide invalide (somme <= 0).")
                x = x / s

            Tmin, Tmax = self._T_bounds_estimate()

            def f(T):
                K = self.K_values(T, P)
                return float(np.sum(K * x) - 1.0)

            # choisir bornes valides pour brentq (f(a) and f(b) doivent avoir signes opposés)
            fa, fb = f(Tmin), f(Tmax)
            if fa * fb > 0:
                # essayer élargir progressivement
                logger.debug("Borne initiale brentq non sign-change pour bubble: fa=%s fb=%s", fa, fb)
                for expand in [100, 200, 500]:
                    a, b = Tmin - expand, Tmax + expand
                    fa, fb = f(a), f(b)
                    if fa * fb <= 0:
                        Tmin, Tmax = a, b
                        break
                else:
                    # fallback: retourner approximation par moyenne pondérée des Tb
                    logger.warning("brentq échoue pour bubble. Retour d'une estimation initiale.")
                    T_est = np.sum(x * np.array([c.Tb for c in self.compounds]))
                    K = self.K_values(T_est, P)
                    y = K * x
                    y = y / max(np.sum(y), 1e-12)
                    return T_est, y

            # résoudre
            try:
                T_bubble = brentq(f, Tmin, Tmax, xtol=tol, maxiter=max_iter)
                K = self.K_values(T_bubble, P)
                y = K * x
                y = y / max(np.sum(y), 1e-12)
                return float(T_bubble), y
            except Exception as e:
                logger.warning("Erreur brentq bubble: %s. Retour estimation.", e)
                T_est = np.sum(x * np.array([c.Tb for c in self.compounds]))
                K = self.K_values(T_est, P)
                y = K * x
                y = y / max(np.sum(y), 1e-12)
                return T_est, y

        def dew_temperature(self, P: float, y: np.ndarray,
                            T_guess: Optional[float] = None,
                            tol: float = 1e-6, max_iter: int = 100) -> Tuple[float, np.ndarray]:
            """
            Résout sum(y_i / K_i(T)) = 1 via brentq.
            Retourne (T_dew, x).
            """
            y = np.asarray(y, dtype=float)
            if np.any(y < 0) or abs(np.sum(y) - 1.0) > 1e-6:
                s = np.sum(y)
                if s <= 0:
                    raise ValueError("Composition vapeur invalide (somme <= 0).")
                y = y / s

            Tmin, Tmax = self._T_bounds_estimate()

            def f(T):
                K = self.K_values(T, P)
                return float(np.sum(y / K) - 1.0)

            fa, fb = f(Tmin), f(Tmax)
            if fa * fb > 0:
                logger.debug("Borne initiale brentq non sign-change pour dew: fa=%s fb=%s", fa, fb)
                for expand in [100, 200, 500]:
                    a, b = Tmin - expand, Tmax + expand
                    fa, fb = f(a), f(b)
                    if fa * fb <= 0:
                        Tmin, Tmax = a, b
                        break
                else:
                    logger.warning("brentq échoue pour dew. Retour d'une estimation initiale.")
                    T_est = np.sum(y * np.array([c.Tb for c in self.compounds]))
                    K = self.K_values(T_est, P)
                    x = y / K
                    x = x / max(np.sum(x), 1e-12)
                    return T_est, x

            try:
                T_dew = brentq(f, Tmin, Tmax, xtol=tol, maxiter=max_iter)
                K = self.K_values(T_dew, P)
                x = y / K
                x = x / max(np.sum(x), 1e-12)
                return float(T_dew), x
            except Exception as e:
                logger.warning("Erreur brentq dew: %s. Retour estimation.", e)
                T_est = np.sum(y * np.array([c.Tb for c in self.compounds]))
                K = self.K_values(T_est, P)
                x = y / K
                x = x / max(np.sum(x), 1e-12)
                return T_est, x

        def mixture_enthalpy_liquid(self, T: float, x: np.ndarray, T_ref: float = 298.15) -> float:
            x = np.asarray(x, dtype=float)
            return float(np.sum(x * np.array([c.enthalpy_liquid(T, T_ref) for c in self.compounds])))

        def mixture_enthalpy_vapor(self, T: float, y: np.ndarray, T_ref: float = 298.15) -> float:
            y = np.asarray(y, dtype=float)
            return float(np.sum(y * np.array([c.enthalpy_vapor(T, T_ref) for c in self.compounds])))

        def print_properties(self, T: float, P: float) -> None:
            logger.info("PROPRIÉTÉS À T=%g K (%.2f °C), P=%.3f bar", T, T - 273.15, P / 1e5)
            K = self.K_values(T, P)
            alpha = self.relative_volatilities(T, P)
            header = f"{'Composé':<15} {'Tb (°C)':<12} {'Psat (kPa)':<15} {'K':<12} {'α':<12}"
            logger.info(header)
            logger.info("-" * len(header))
            for i, comp in enumerate(self.compounds):
                Psat = comp.vapor_pressure(T) / 1000.0
                logger.info(f"{comp.name:<15} {comp.Tb-273.15:<12.2f} {Psat:<15.3f} {K[i]:<12.5g} {alpha[i]:<12.5g}")


    class ShortcutDistillation:
        """Méthodes simplifiées de dimensionnement (Fenske, Underwood, Gilliland, Kirkbride)."""

        def __init__(self, thermo_package: ThermodynamicPackage, F: float, z_F: List[float], P: float = 101325.0):
            self.thermo = thermo_package
            self.F = float(F)
            self.z_F = np.asarray(z_F, dtype=float)
            if abs(np.sum(self.z_F) - 1.0) > 1e-9:
                self.z_F = self.z_F / max(np.sum(self.z_F), 1e-12)
            self.P = float(P)
            self.n_comp = len(self.z_F)
            self._identify_key_components()
            # placeholders
            self.D = self.B = None
            self.x_D = self.x_B = None
            self.N_min = None
            self.R_min = None
            self.theta = None

        def _identify_key_components(self):
            T_avg = float(np.mean([c.Tb for c in self.thermo.compounds]))
            alpha = self.thermo.relative_volatilities(T_avg, self.P)
            sorted_indices = np.argsort(alpha)[::-1]
            threshold = 0.01
            self.LK_idx = next((i for i in sorted_indices if self.z_F[i] > threshold), sorted_indices[0])
            self.HK_idx = next((i for i in sorted_indices[::-1] if self.z_F[i] > threshold), sorted_indices[-1])
            logger.info("Composés clés: LK=%s, HK=%s", self.thermo.compound_names[self.LK_idx], self.thermo.compound_names[self.HK_idx])

        def material_balance(self, recovery_LK_D: float = 0.95, recovery_HK_B: float = 0.95) -> Tuple[float, float, np.ndarray, np.ndarray]:
            LK_in_feed = self.F * self.z_F[self.LK_idx]
            HK_in_feed = self.F * self.z_F[self.HK_idx]
            LK_in_D = recovery_LK_D * LK_in_feed
            LK_in_B = LK_in_feed - LK_in_D
            HK_in_B = recovery_HK_B * HK_in_feed
            HK_in_D = HK_in_feed - HK_in_B
            d = np.zeros(self.n_comp, dtype=float)
            b = np.zeros(self.n_comp, dtype=float)
            d[self.LK_idx] = LK_in_D
            d[self.HK_idx] = HK_in_D
            b[self.LK_idx] = LK_in_B
            b[self.HK_idx] = HK_in_B

            # distribution des non-clés
            T_avg = float(np.mean([c.Tb for c in self.thermo.compounds]))
            alpha = self.thermo.relative_volatilities(T_avg, self.P)
            for i in range(self.n_comp):
                if i == self.LK_idx or i == self.HK_idx:
                    continue
                if alpha[i] > alpha[self.LK_idx]:
                    d[i] = self.F * self.z_F[i]
                    b[i] = 0.0
                elif alpha[i] < alpha[self.HK_idx]:
                    d[i] = 0.0
                    b[i] = self.F * self.z_F[i]
                else:
                    denom = (alpha[self.LK_idx] - alpha[self.HK_idx])
                    if abs(denom) < 1e-12:
                        ratio = 0.5
                    else:
                        ratio = (alpha[i] - alpha[self.HK_idx]) / denom
                    d[i] = ratio * self.F * self.z_F[i]
                    b[i] = (1.0 - ratio) * self.F * self.z_F[i]

            D = float(np.sum(d))
            B = float(np.sum(b))
            if D <= 0 or B <= 0:
                raise ValueError("Débits D ou B non physiques (<=0). Vérifie z_F et récupérations.")
            x_D = d / D
            x_B = b / B
            self.D, self.B, self.x_D, self.x_B = D, B, x_D, x_B
            return D, B, x_D, x_B

        def fenske_equation(self) -> Tuple[float, float]:
            T_top = self.thermo.compounds[self.LK_idx].Tb
            T_bottom = self.thermo.compounds[self.HK_idx].Tb
            T_avg = 0.5 * (T_top + T_bottom)
            alpha = self.thermo.relative_volatilities(T_avg, self.P)
            # rapport des clés
            ratio_D = max(self.x_D[self.LK_idx] / max(self.x_D[self.HK_idx], 1e-12), 1e-12)
            ratio_B = max(self.x_B[self.LK_idx] / max(self.x_B[self.HK_idx], 1e-12), 1e-12)
            alpha_LK_HK = max(alpha[self.LK_idx] / max(alpha[self.HK_idx], 1e-12), 1e-12)
            N_min = np.log(ratio_D / ratio_B) / np.log(alpha_LK_HK)
            self.N_min = float(max(N_min, 0.0))
            self.alpha_avg = float(alpha_LK_HK)
            return self.N_min, self.alpha_avg

        def underwood_method(self, q: float = 1.0) -> Tuple[float, float]:
            T_avg = float(np.mean([c.Tb for c in self.thermo.compounds]))
            alpha = self.thermo.relative_volatilities(T_avg, self.P)

            def eq(theta):
                # évite singularité
                denom = (alpha - theta)
                if np.any(np.isclose(denom, 0.0)):
                    return np.inf
                return float(np.sum(alpha * self.z_F / denom) - (1.0 - q))

            alpha_HK = alpha[self.HK_idx]
            alpha_LK = alpha[self.LK_idx]
            a_min = float(alpha_HK + 1e-6)
            a_max = float(alpha_LK - 1e-6)
            try:
                theta = brentq(eq, a_min, a_max, maxiter=200)
            except Exception as e:
                logger.warning("Underwood brentq échoué: %s. Tentative de balayage.", e)
                # balayage pour trouver racine approximative
                thetas = np.linspace(alpha_HK + 1e-6, alpha_LK - 1e-6, 200)
                vals = np.array([eq(t) for t in thetas])
                sign_changes = np.where(np.sign(vals[:-1]) * np.sign(vals[1:]) < 0)[0]
                if len(sign_changes) > 0:
                    i = sign_changes[0]
                    theta = float(brentq(eq, thetas[i], thetas[i+1]))
                else:
                    theta = 0.5 * (alpha_HK + alpha_LK)
                    logger.warning("Impossible de trouver theta précisément. Utilisation d'une valeur moyenne: %g", theta)

            # calcul R_min
            # R_min + 1 = sum(alpha_i * x_D_i / (alpha_i - theta))
            denom = (alpha - theta)
            denom = np.where(np.isclose(denom, 0.0), 1e-12, denom)
            R_min_plus_1 = float(np.sum(alpha * self.x_D / denom))
            R_min = max(R_min_plus_1 - 1.0, 0.0)
            self.R_min = float(R_min)
            self.theta = float(theta)
            return self.R_min, self.theta

        def gilliland_correlation(self, R: float) -> float:
            if self.R_min is None or self.N_min is None:
                raise RuntimeError("Calculer d'abord N_min et R_min (Fenske + Underwood).")
            X = (R - self.R_min) / (R + 1.0)
            X = float(np.clip(X, 0.0, 0.999999))
            # formule approchée de Gilliland (empirique). On utilise une formulation stable.
            # On utilise la forme proposée par Eduljee/empirique : Y = 1 - exp(...)
            # protéger contre valeurs numériques qui donnent sqrt negative
            denom = (11.0 + 117.2 * X)
            sqrt_term = max(X + 1e-12, 1e-12)
            exponent = (1.0 + 54.4 * X) * (X - 1.0) / (denom * np.sqrt(sqrt_term))
            Y = 1.0 - np.exp(exponent)
            if Y >= 1.0:
                return float(self.N_min + 1.0e6)
            N = float(self.N_min + Y / max(1.0 - Y, 1e-12))
            return N

        def kirkbride_equation(self, N_total: int) -> Tuple[int, int, int]:
            if self.D is None or self.B is None:
                raise RuntimeError("Appeler material_balance() avant Kirkbride.")
            ratio_term = (self.B / self.D) * (self.z_F[self.HK_idx] / max(self.z_F[self.LK_idx], 1e-12)) * \
                        ( (self.x_B[self.LK_idx] / max(self.x_D[self.HK_idx], 1e-12)) ** 2 )
            log_ratio = 0.206 * np.log(max(ratio_term, 1e-12))
            N_R_over_N_S = np.exp(log_ratio)
            N_S = N_total / (1.0 + N_R_over_N_S)
            N_R = N_total - N_S
            feed_stage = int(np.ceil(N_R)) + 1
            return int(np.ceil(N_R)), int(np.floor(N_S)), feed_stage

        def complete_shortcut_design(self, recovery_LK_D: float = 0.95, recovery_HK_B: float = 0.95,
                                    R_factor: float = 1.3, q: float = 1.0, efficiency: float = 0.70) -> dict:
            logger.info("Dimensionnement par méthodes simplifiées")
            D, B, x_D, x_B = self.material_balance(recovery_LK_D, recovery_HK_B)
            logger.info("D=%.3f kmol/h, B=%.3f kmol/h", D, B)
            N_min, alpha_avg = self.fenske_equation()
            logger.info("N_min=%.3f, alpha_avg=%.3g", N_min, alpha_avg)
            R_min, theta = self.underwood_method(q)
            logger.info("R_min=%.3f, theta=%.6g", R_min, theta)
            R = R_factor * R_min
            N_theoretical = self.gilliland_correlation(R)
            N_real = int(np.ceil(N_theoretical / max(efficiency, 1e-6)))
            N_R, N_S, feed_stage = self.kirkbride_equation(N_real)
            L = R * D
            V = L + D
            L_prime = L + self.F * q
            V_prime = V

            results = {
                "D": D, "B": B, "x_D": x_D, "x_B": x_B,
                "N_min": N_min, "alpha_avg": alpha_avg,
                "R_min": R_min, "theta": theta, "R": R,
                "N_theoretical": N_theoretical, "N_real": N_real,
                "efficiency": efficiency, "N_R": N_R, "N_S": N_S, "feed_stage": feed_stage,
                "L": L, "V": V, "L_prime": L_prime, "V_prime": V_prime,
                "recovery_LK_D": recovery_LK_D, "recovery_HK_B": recovery_HK_B
            }
            return results


    # Exemple d'utilisation rapide
    def example_usage():
        # définir composés (nom selon thermo.Chemical)
        comps = [Compound("benzene"), Compound("toluene"), Compound("p-xylene")]
        thermo = ThermodynamicPackage(comps)
        F = 100.0  # kmol/h
        zF = [0.5, 0.4, 0.1]
        sd = ShortcutDistillation(thermo, F, zF)
        results = sd.complete_shortcut_design()
        thermo.print_properties(T=353.15, P=101325.0)
        logger.info("Résumé: D=%.3f kmol/h, N_real=%d", results["D"], results["N_real"])
        return results


    if __name__ == "__main__":
        example_usage()
