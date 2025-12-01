import numpy as np
from scipy.optimize import brentq

class ShortcutDistillation:
    """
    Shortcut design methods (Fenske, Underwood, Gilliland, Kirkbride).
    """
    
    def __init__(self, thermo_package, F, z_F, P=101325):
        self.thermo = thermo_package
        self.F = F
        self.z_F = np.array(z_F)
        self.P = P
        self.n_comp = len(z_F)
        
        # Identify key components
        self._identify_key_components()
        
    def _identify_key_components(self):
        # Relative volatilities at average boiling point
        T_avg = np.mean([comp.Tb for comp in self.thermo.compounds])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        
        # Sort by volatility
        sorted_indices = np.argsort(alpha)[::-1]
        
        threshold = 0.01
        
        # Default keys if not found
        self.LK_idx = sorted_indices[0]
        self.HK_idx = sorted_indices[-1]
        
        for idx in sorted_indices:
            if self.z_F[idx] > threshold:
                self.LK_idx = idx
                break
        
        for idx in sorted_indices[::-1]:
            if self.z_F[idx] > threshold:
                self.HK_idx = idx
                break
                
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
        
        # Distribute non-keys
        T_avg = np.mean([comp.Tb for comp in self.thermo.compounds])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        
        for i in range(self.n_comp):
            if i != self.LK_idx and i != self.HK_idx:
                if alpha[i] > alpha[self.LK_idx]:
                    d[i] = self.F * self.z_F[i]
                    b[i] = 0
                elif alpha[i] < alpha[self.HK_idx]:
                    d[i] = 0
                    b[i] = self.F * self.z_F[i]
                else:
                    # Between keys
                    ratio = (alpha[i] - alpha[self.HK_idx]) / (alpha[self.LK_idx] - alpha[self.HK_idx])
                    d[i] = ratio * self.F * self.z_F[i]
                    b[i] = (1 - ratio) * self.F * self.z_F[i]
                    
        self.D = np.sum(d)
        self.B = np.sum(b)
        self.x_D = d / self.D if self.D > 0 else d
        self.x_B = b / self.B if self.B > 0 else b
        
        return self.D, self.B, self.x_D, self.x_B

    def fenske_equation(self):
        T_top = self.thermo.compounds[self.LK_idx].Tb
        T_bottom = self.thermo.compounds[self.HK_idx].Tb
        T_avg = (T_top + T_bottom) / 2
        
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        alpha_LK_HK = alpha[self.LK_idx] / alpha[self.HK_idx]
        
        ratio_D = self.x_D[self.LK_idx] / self.x_D[self.HK_idx]
        ratio_B = self.x_B[self.LK_idx] / self.x_B[self.HK_idx]
        
        N_min = np.log(ratio_D / ratio_B) / np.log(alpha_LK_HK)
        self.N_min = N_min
        return N_min, alpha_LK_HK

    def underwood_method(self, q=1.0):
        T_avg = np.mean([comp.Tb for comp in self.thermo.compounds])
        alpha = self.thermo.relative_volatilities(T_avg, self.P)
        
        def equation1(theta):
            return np.sum(alpha * self.z_F / (alpha - theta)) - (1 - q)
            
        alpha_HK = alpha[self.HK_idx]
        alpha_LK = alpha[self.LK_idx]
        
        try:
            theta = brentq(equation1, alpha_HK + 0.001, alpha_LK - 0.001)
        except:
            theta = (alpha_HK + alpha_LK) / 2
            
        R_min_plus_1 = np.sum(alpha * self.x_D / (alpha - theta))
        self.R_min = max(R_min_plus_1 - 1, 0.1)
        return self.R_min, theta

    def gilliland_correlation(self, R):
        X = (R - self.R_min) / (R + 1)
        exponent = (1 + 54.4*X) * (X - 1) / ((11 + 117.2*X) * np.sqrt(X + 1e-10))
        Y = 1 - np.exp(exponent)
        N = self.N_min + Y / (1 - Y + 1e-10)
        return N

    def kirkbride_equation(self, N_total):
        """
        Kirkbride equation for optimal feed location.
        Returns N_R (rectifying stages), N_S (stripping stages), and feed_stage.
        
        Note: N_total includes all stages (condenser to reboiler)
        Feed stage is counted from top (1-indexed)
        """
        ratio_term = (self.B / self.D) * \
                    (self.z_F[self.HK_idx] / self.z_F[self.LK_idx]) * \
                    (self.x_B[self.LK_idx] / self.x_D[self.HK_idx])**2
        
        log_ratio = 0.206 * np.log(ratio_term + 1e-10)
        N_R_over_N_S = np.exp(log_ratio)
        
        # Use total stages (original Kirkbride formula)
        N_S = N_total / (1 + N_R_over_N_S)
        N_R = N_total - N_S
        
        # Feed stage is after rectifying section (counting from top, 1-indexed)
        # Stage 1 = condenser, so feed is at N_R + 1
        feed_stage = int(np.ceil(N_R)) + 1
        
        return int(np.ceil(N_R)), int(np.ceil(N_S)), feed_stage
