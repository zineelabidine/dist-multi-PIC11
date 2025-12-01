from thermo.chemical import Chemical

class Compound:
    """
    Represents a chemical compound with its thermodynamic properties.
    Wrapper around thermo.Chemical.
    """
    
    def __init__(self, name):
        """
        Initialize the compound from the thermo database.
        
        Parameters:
        -----------
        name : str
            Name of the compound (e.g., 'benzene', 'toluene', 'xylene')
        """
        self.name = name
        try:
            self.chem = Chemical(name)
            
            # Critical properties
            self.Tc = self.chem.Tc  # Critical Temperature (K)
            self.Pc = self.chem.Pc  # Critical Pressure (Pa)
            self.omega = self.chem.omega  # Acentric factor
            
            # Normal properties
            self.Tb = self.chem.Tb  # Normal Boiling Point (K)
            self.MW = self.chem.MW  # Molecular Weight (g/mol)
            
            # For enthalpy (if available)
            self.Hfus = self.chem.Hfusm if self.chem.Hfusm else 0
            
        except Exception as e:
            raise ValueError(f"Unable to load compound '{name}': {e}")
    
    def vapor_pressure(self, T):
        """
        Calculate vapor pressure at temperature T.
        """
        self.chem.T = T
        Psat = self.chem.Psat
        return Psat if Psat else 1e-10
    
    def K_value(self, T, P):
        """
        Calculate K-value (K = y/x) assuming Raoult's Law (Ideal).
        K = Psat(T) / P
        """
        Psat = self.vapor_pressure(T)
        return Psat / P
    
    def enthalpy_liquid(self, T, T_ref=298.15):
        """
        Calculate liquid molar enthalpy at T relative to T_ref.
        """
        self.chem.T = T
        try:
            # Use heat capacity if available
            Cp_liquid = self.chem.Cplm  # J/(mol·K)
            H_L = Cp_liquid * (T - T_ref)
            return H_L
        except:
            # Simple approximation
            return 4.18 * self.MW * (T - T_ref)
    
    def enthalpy_vapor(self, T, T_ref=298.15):
        """
        Calculate vapor molar enthalpy at T relative to T_ref.
        """
        H_L = self.enthalpy_liquid(T, T_ref)
        self.chem.T = T
        Hvap = self.chem.Hvapm if self.chem.Hvapm else 40000  # Use MOLAR Hvap (J/mol)
        return H_L + Hvap
    
    def __repr__(self):
        return f"Compound(name='{self.name}', Tb={self.Tb-273.15:.1f}°C)"
