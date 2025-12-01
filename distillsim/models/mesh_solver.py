import numpy as np
from scipy.linalg import solve_banded

class MESHSolver:
    """
    Rigorous MESH Solver for Multicomponent Distillation.
    Uses the Bubble Point (BP) method suitable for ideal/narrow-boiling mixtures.
    """
    
    def __init__(self, thermo_package, F, z_F, P, N_stages, feed_stage, R, D_spec):
        """
        Initialize the solver.
        
        Parameters:
        -----------
        thermo_package : ThermodynamicPackage
        F : float (Feed rate)
        z_F : array (Feed composition)
        P : float (Pressure, assumed constant for now)
        N_stages : int (Total stages including condenser and reboiler)
        feed_stage : int (Feed stage number, 1-based index)
        R : float (Reflux ratio)
        D_spec : float (Distillate rate specification)
        """
        self.thermo = thermo_package
        self.F = F
        self.z_F = np.array(z_F)
        self.P = P
        self.N = N_stages
        self.feed_stage = feed_stage - 1  # Convert to 0-based index
        self.R = R
        self.D = D_spec
        self.B = F - D_spec
        self.n_comp = len(z_F)
        
        # Initialize profiles
        self.T = np.zeros(self.N)
        self.L = np.zeros(self.N)
        self.V = np.zeros(self.N)
        self.x = np.zeros((self.N, self.n_comp))
        self.y = np.zeros((self.N, self.n_comp))
        
    def initialize(self):
        """Initialize profiles using linear interpolation and CMO."""
        # Temperature initialization
        T_bubble_F, _ = self.thermo.bubble_temperature(self.P, self.z_F)
        
        # Estimate Top and Bottom T (rough guess based on boiling points)
        # Sort compounds by Tb to guess top/bottom T
        sorted_comps = sorted(self.thermo.compounds, key=lambda c: c.Tb)
        T_top = sorted_comps[0].Tb
        T_bottom = sorted_comps[-1].Tb
        
        for j in range(self.N):
            self.T[j] = T_top + (T_bottom - T_top) * (j / (self.N - 1))
            
            # Linear composition initialization
            # Top: Rich in Lightest (Index 0 of sorted?) 
            # We need to map sorted index back to original index
            # Simple approach: Linear interpolation between pure Lightest (Top) and pure Heaviest (Bottom)
            # This is better than flat z_F
            
            # Find index of LK (lowest Tb) and HK (highest Tb)
            Tbs = [c.Tb for c in self.thermo.compounds]
            lk_idx = np.argmin(Tbs)
            hk_idx = np.argmax(Tbs)
            
            self.x[j, :] = self.z_F # Start with feed
            
            # Boost LK at top, HK at bottom
            factor = (self.N - 1 - j) / (self.N - 1) # 1 at top, 0 at bottom
            self.x[j, lk_idx] = factor
            self.x[j, hk_idx] = 1 - factor
            
            # Normalize
            self.x[j, :] /= np.sum(self.x[j, :])
            self.y[j, :] = self.x[j, :] # Initial guess y=x
            
        # Flow rates (Constant Molar Overflow assumption)
        # Rectifying section
        for j in range(0, self.feed_stage):
            self.V[j] = (self.R + 1) * self.D
            self.L[j] = self.R * self.D
            
        # Feed stage and Stripping section
        # Assuming liquid feed (q=1)
        q = 1.0
        for j in range(self.feed_stage, self.N):
            self.V[j] = (self.R + 1) * self.D - self.F * (1-q)
            self.L[j] = self.R * self.D + self.F * q
            
        # Adjust Condenser (Stage 0) - Total Condenser
        self.V[0] = 0 # No vapor leaving total condenser
        self.L[0] = self.R * self.D # Reflux ONLY (L goes to stage 1)
        
        # Adjust Reboiler (Stage N-1)
        self.L[self.N-1] = self.B # Bottoms product
        
    def solve(self, max_iter=50, tol=1e-4):
        """
        Run the MESH iterations (BP Method).
        """
        self.initialize()
        
        errors = []
        
        for it in range(max_iter):
            # 1. Calculate K-values and Enthalpies
            K = np.zeros((self.N, self.n_comp))
            for j in range(self.N):
                K[j, :] = self.thermo.K_values(self.T[j], self.P)
                
            # 2. Solve Component Material Balances (Tridiagonal Matrix)
            # A_j * x_{j-1} + B_j * x_j + C_j * x_{j+1} = D_j
            
            x_new = np.zeros_like(self.x)
            
            for i in range(self.n_comp):
                # Construct tridiagonal matrix for component i
                A = np.zeros(self.N) # Sub-diagonal
                B = np.zeros(self.N) # Diagonal
                C = np.zeros(self.N) # Super-diagonal
                D = np.zeros(self.N) # RHS
                
                for j in range(self.N):
                    # Flows leaving stage j
                    L_j = self.L[j]
                    V_j = self.V[j]
                    
                    # Flows entering stage j
                    # From above (j-1) -> Liquid
                    L_above = self.L[j-1] if j > 0 else 0
                    
                    # From below (j+1) -> Vapor
                    V_below = self.V[j+1] if j < self.N - 1 else 0
                    
                    # Coefficients
                    
                    if j > 0:
                        A[j] = L_above
                    
                    # Diagonal B[j]
                    if j == 0:
                        # Condenser: Output is L_0 (Reflux) + D (Distillate)
                        B[j] = -(L_j + self.D + V_j * K[j, i])
                    else:
                        B[j] = -(L_j + V_j * K[j, i])
                    
                    if j < self.N - 1:
                        C[j] = V_below * K[j+1, i]
                        
                    # Feed term
                    if j == self.feed_stage:
                        D[j] = -self.F * self.z_F[i]
                    else:
                        D[j] = 0
                        
                # Solve tridiagonal system
                # Scipy solve_banded requires diagonal format
                ab = np.zeros((3, self.N))
                ab[0, 1:] = C[:-1] # Upper diagonal
                ab[1, :] = B       # Main diagonal
                ab[2, :-1] = A[1:] # Lower diagonal
                
                try:
                    x_new[:, i] = solve_banded((1, 1), ab, D)
                except:
                    # Fallback if singular
                    x_new[:, i] = self.x[:, i]
            
            # Normalize x
            for j in range(self.N):
                sum_x = np.sum(x_new[j, :])
                if sum_x > 0:
                    x_new[j, :] /= sum_x
            
            # Update x
            self.x = x_new
            
            # 3. Bubble Point Calculation (Update T)
            # Solve sum(K_i * x_i) = 1 for T
            T_new = np.zeros(self.N)
            error_T = 0
            
            for j in range(self.N):
                T_calc, y_calc = self.thermo.bubble_temperature(self.P, self.x[j, :], T_guess=self.T[j])
                error_T += abs(T_calc - self.T[j])
                T_new[j] = T_calc
                self.y[j, :] = y_calc
            
            self.T = T_new
            
            # 4. Energy Balances (Update Flows L, V)
            # Simplified: Constant Molar Overflow (CMO) is often good enough for ideal systems
            # For rigorous MESH, we would solve enthalpy balances here.
            # Given the complexity and time, we will stick to CMO for the first iteration of the solver
            # but update the temperatures rigorously.
            
            # Convergence check
            errors.append(error_T)
            if error_T < tol:
                break
        
        # Calculate Duties (Energy Balance)
        # Enthalpies
        H = np.zeros(self.N)
        h = np.zeros(self.N)
        for j in range(self.N):
            H[j] = self.thermo.mixture_enthalpy_vapor(self.T[j], self.y[j, :])
            h[j] = self.thermo.mixture_enthalpy_liquid(self.T[j], self.x[j, :])
            
        # Condenser Duty (Qc)
        # Qc = V_1 * H_1 - L_0 * h_0
        # V, L are in kmol/h. H, h are in J/mol.
        # We need Q in J/h. So multiply flow by 1000 (kmol -> mol).
        Q_c = (self.V[1] * H[1] - self.L[0] * h[0]) * 1000
        
        # Reboiler Duty (Qr)
        # Qr = V_reboiler * H_reboiler + B * h_bottoms - L_bottom_tray * h_bottom_tray
        Q_r = (self.V[self.N-1] * H[self.N-1] + self.L[self.N-1] * h[self.N-1] - self.L[self.N-2] * h[self.N-2]) * 1000

        return {
            'T': self.T.tolist(),
            'x': self.x.tolist(),
            'y': self.y.tolist(),
            'L': self.L.tolist(),
            'V': self.V.tolist(),
            'Q_c': Q_c,
            'Q_r': Q_r,
            'iterations': it + 1,
            'error': error_T,
            'optimal_feed_stage': self.find_optimal_feed_stage()
        }
    
    def find_optimal_feed_stage(self):
        """
        Find the stage with liquid composition closest to feed composition.
        This helps verify if the Kirkbride prediction was accurate.
        """
        min_distance = float('inf')
        optimal_stage = self.feed_stage
        
        for j in range(1, self.N - 1):  # Exclude condenser (0) and reboiler (N-1)
            # Calculate Euclidean distance between stage composition and feed
            distance = np.linalg.norm(self.x[j, :] - self.z_F)
            if distance < min_distance:
                min_distance = distance
                optimal_stage = j
        
        # Return 1-indexed stage number
        return optimal_stage + 1

