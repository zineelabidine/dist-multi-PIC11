import numpy as np
from models.compound import Compound
from models.thermodynamics import ThermodynamicPackage
from models.shortcut_methods import ShortcutDistillation
from models.mesh_solver import MESHSolver

def run_benchmark():
    print("--- Running Benchmark against Aspen Plus Data ---")
    
    # 1. Setup System (Aspen Inputs)
    # Feed: Benzene 0.333, Toluene 0.333, o-Xylene 0.334
    comp_names = ["Benzene", "Toluene", "o-Xylene"]
    compounds = [Compound(name) for name in comp_names]
    thermo = ThermodynamicPackage(compounds)
    
    F = 100 # kmol/h
    z_F = np.array([0.333, 0.333, 0.334])
    z_F = z_F / np.sum(z_F) # Normalize
    P = 101325 # 1 atm in Pa
    q = 1.0 # Saturated Liquid
    
    print(f"Feed: F={F}, z={z_F}")
    print(f"Pressure: {P} Pa")
    
    # 2. Shortcut Method
    shortcut = ShortcutDistillation(thermo, F, z_F, P)
    
    # Aspen Specs:
    # LK: Benzene, Recovery in Distillate = 0.95
    # HK: o-Xylene, Recovery in Distillate = 0.05 => Recovery in Bottoms = 0.95
    recov_LK_D = 0.95
    recov_HK_B = 0.95 
    
    # Force key indices to match Aspen (Benzene=0, o-Xylene=2)
    shortcut.LK_idx = 0
    shortcut.HK_idx = 2
    
    print(f"Specs: Recov_LK(D)={recov_LK_D}, Recov_HK(B)={recov_HK_B}")
    
    D, B, x_D, x_B = shortcut.material_balance(recov_LK_D, recov_HK_B)
    N_min, alpha_avg = shortcut.fenske_equation()
    R_min, theta = shortcut.underwood_method(q)
    
    # Aspen Input: Reflux Ratio = -1.3 (meaning 1.3 * Rmin)
    R_factor = 1.3
    R = R_factor * R_min
    
    N_theo = shortcut.gilliland_correlation(R)
    efficiency = 1.0 # Aspen theoretical stages
    N_real = int(np.ceil(N_theo / efficiency))
    
    N_R, N_S, feed_stage = shortcut.kirkbride_equation(N_real)
    
    print("\n--- Shortcut Results (My App) ---")
    print(f"D: {D:.4f} kmol/h (Aspen: 51.86)")
    print(f"B: {B:.4f} kmol/h (Aspen: 48.14)")
    print(f"R_min: {R_min:.4f} (Aspen: 0.354)")
    print(f"R: {R:.4f} (Aspen: 0.460)")
    print(f"N_min: {N_min:.4f} (Aspen: 3.23)")
    print(f"N_theo: {N_theo:.4f} (Aspen: 8.52)")
    print(f"Feed Stage: {feed_stage} (Aspen: 4.94 -> ~5)")
    
    print("\n--- Compositions (My App) ---")
    print("Distillate (xD):")
    for i, name in enumerate(comp_names):
        print(f"  {name}: {x_D[i]:.4f} (Aspen: {[0.610, 0.358, 0.032][i]})")
        
    print("Bottoms (xB):")
    for i, name in enumerate(comp_names):
        print(f"  {name}: {x_B[i]:.4f} (Aspen: {[0.035, 0.306, 0.659][i]})")

    # 3. MESH Simulation
    print("\n--- Running MESH Solver ---")
    solver = MESHSolver(thermo, F, z_F, P, N_stages=N_real, feed_stage=feed_stage, R=R, D_spec=D)
    mesh_res = solver.solve()
    
    print(f"MESH Iterations: {mesh_res['iterations']}")
    print(f"MESH Error: {mesh_res['error']}")
    print(f"Top Temp: {mesh_res['T'][0]-273.15:.2f} C (Aspen: 89.4)")
    print(f"Bottom Temp: {mesh_res['T'][-1]-273.15:.2f} C (Aspen: 126.9)")
    print(f"Condenser Duty (Qc): {mesh_res['Q_c']/3600000:.3f} kW (Aspen: -680.7)")
    print(f"Reboiler Duty (Qr): {mesh_res['Q_r']/3600000:.3f} kW (Aspen: 715.3)")

if __name__ == "__main__":
    run_benchmark()
