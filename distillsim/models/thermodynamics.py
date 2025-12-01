import numpy as np
from scipy.optimize import fsolve

class ThermodynamicPackage:
    """
    Thermodynamic package for mixture calculations (VLE, Enthalpy).
    Currently supports Ideal Liquid / Ideal Gas (Raoult's Law).
    """
    
    def __init__(self, compounds):
        self.compounds = compounds
        self.n_comp = len(compounds)
        self.compound_names = [c.name for c in compounds]
        
    def K_values(self, T, P, x=None):
        """Calculate K-values for all compounds."""
        K = np.array([comp.K_value(T, P) for comp in self.compounds])
        return K
    
    def relative_volatilities(self, T, P, ref_index=-1):
        """Calculate relative volatilities (alpha)."""
        K = self.K_values(T, P)
        K_ref = K[ref_index]
        return K / K_ref
    
    def bubble_temperature(self, P, x, T_guess=None):
        """
        Calculate Bubble Point Temperature.
        Solve: sum(K_i * x_i) = 1
        """
        x = np.array(x)
        if T_guess is None:
            # Weighted average of boiling points
            T_guess = np.sum([x[i] * self.compounds[i].Tb for i in range(self.n_comp)])
        
        def equation(T):
            K = self.K_values(T, P)
            return np.sum(K * x) - 1.0
        
        try:
            T_bubble = fsolve(equation, T_guess)[0]
            K = self.K_values(T_bubble, P)
            y = K * x
            y = y / np.sum(y)
            return T_bubble, y
        except:
            return T_guess, x.copy() # Fallback
            
    def dew_temperature(self, P, y, T_guess=None):
        """
        Calculate Dew Point Temperature.
        Solve: sum(y_i / K_i) = 1
        """
        y = np.array(y)
        if T_guess is None:
            T_guess = np.sum([y[i] * self.compounds[i].Tb for i in range(self.n_comp)])
            
        def equation(T):
            K = self.K_values(T, P)
            return np.sum(y / K) - 1.0
            
        try:
            T_dew = fsolve(equation, T_guess)[0]
            K = self.K_values(T_dew, P)
            x = y / K
            x = x / np.sum(x)
            return T_dew, x
        except:
            return T_guess, y.copy()
            
    def mixture_enthalpy_liquid(self, T, x, T_ref=298.15):
        """Calculate liquid mixture enthalpy (Ideal mixing)."""
        return np.sum([x[i] * self.compounds[i].enthalpy_liquid(T, T_ref) 
                      for i in range(self.n_comp)])
                      
    def mixture_enthalpy_vapor(self, T, y, T_ref=298.15):
        """Calculate vapor mixture enthalpy (Ideal mixing)."""
        return np.sum([y[i] * self.compounds[i].enthalpy_vapor(T, T_ref) 
                      for i in range(self.n_comp)])
