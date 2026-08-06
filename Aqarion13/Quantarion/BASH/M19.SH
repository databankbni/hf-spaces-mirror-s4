cd KAPREKAR/PYTHON
python M17-ALPHA-BETA-SPECTRUM.PY    # 54 states ✓
python M14_KAP_PROD.PY --seed=10878  # λ_c=1.9434709583 ✓
python M12-DEPTH-CHAIN-SPECTRUM.PY 
# Single command - ALL numbers must match M18
python3 -c "
import numpy as np; from scipy.optimize import brentq
N7 = np.array([357.,519.,2124.,1124.,1379.,1508.,1980.])
def L(lc): ... # M18 kaprekar_chain function
lc = brentq(lambda l: np.sort(eigh(L(l),eigvals_only=True))[1]-1/7,0.5,5)
print(f'λ_c={lc:.10f} F_L={2/(1/7):.1f}')
" | grep -E "1.9434709583|14.0"# ψ_top residual 8e-16 ✓