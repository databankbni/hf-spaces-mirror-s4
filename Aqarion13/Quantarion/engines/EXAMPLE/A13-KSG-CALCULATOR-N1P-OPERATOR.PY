class KaprekarCalculator:
    def __init__(self):
        self.history = []
    
    def step(self, n):
        """Single Kaprekar step: largest - smallest digit sort."""
        s = str(n).zfill(4)
        large = int(''.join(sorted(s, reverse=True)))
        small = int(''.join(sorted(s)))
        return large - small
    
    def run(self, start, max_steps=10):
        """Run routine, return path and status."""
        self.history = [start]
        current = start
        for _ in range(max_steps):
            next_val = self.step(current)
            self.history.append(next_val)
            if next_val == 6174:
                return self.history, "Reached Kaprekar constant (6174)"
            if next_val == 0 or next_val in self.history[:-1]:
                return self.history, "Cycle or zero detected"
            current = next_val
        return self.history, f"Stopped after {max_steps} steps"
    
    def n1p_demo(self, z0=0.1, s=0.0, steps=5):
        """N1P operator demo (from spectral geometry context)."""
        z = z0
        path = [z]
        for _ in range(steps):
            z_next = ((1 + z) / (1 - z))**2 + s
            path.append(z_next)
            z = z_next
        return path

# Interactive usage example:
calc = KaprekarCalculator()
print(calc.run(3524))  # Try your number here
print(calc.n1p_demo(z0=0.1624))  # PHI-377 mu1 anchor demo