# 1. LOCAL DASHBOARD (30 seconds)
python3 -m http.server 8080
# → http://localhost:8080/M18-DASH.HTML

# 2. 54×54 SPECTRAL (5 minutes)
python3 -c "
import numpy as np
def kaprekar_step(n): 
    s=str(n).zfill(4)
    return int(''.join(sorted(s,reverse=True)))-int(''.join(sorted(s)))
states=sorted({kaprekar_step(n) for n in range(1000,10000) 
               if len(set(str(n).zfill(4)))>1})
A=np.zeros((54,54))
for i,s1 in enumerate(states): 
    A[i,states.index(kaprekar_step(s1))]=1
L=np.eye(54)-A
λ=np.sort(np.linalg.eigvals(L))
print('λ₂(Fiedler) =',λ[1])
"

# 3. GitHub Pages backup (5 minutes)
git add M18-DASH.HTML
git commit -m "M18 ground truth Mar18"
git push origin main