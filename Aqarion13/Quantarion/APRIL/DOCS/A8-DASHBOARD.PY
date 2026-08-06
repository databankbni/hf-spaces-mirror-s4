#!/usr/bin/env python3
"""
KAPREKAR INTERACTIVE DASHBOARD - FULL IMPLEMENTATION
Real-time analysis, visualization, and exploration
"""

import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

class KaprekarDashboard:
    """Interactive Kaprekar analysis dashboard"""
    
    def __init__(self):
        self.cache = {}
        self.load_data()
    
    def load_data(self):
        """Pre-compute all data"""
        print("\n" + "="*80)
        print("LOADING KAPREKAR BASIN DATA")
        print("="*80 + "\n")
        
        self.depths = {}
        self.skeletons = defaultdict(set)
        self.image_values = set()
        
        for n in range(1, 10000):
            if n % 10 == 0:
                continue
            d = self.depth(n)
            if d is not None:
                self.depths[n] = d
                self.skeletons[d].add(n)
                self.image_values.add(self.T(n))
        
        print(f"✓ Total elements in Domain B: {len(self.depths):,}")
        print(f"✓ Image size: {len(self.image_values)}")
        print(f"✓ Skeletons: {len(self.skeletons)}")
        print()
    
    @staticmethod
    def T(n):
        """Kaprekar map: T(n) = largest - smallest"""
        if n == 0:
            return 0
        digits = sorted(f"{n:04d}")
        largest = int("".join(reversed(digits)))
        smallest = int("".join(digits))
        return largest - smallest
    
    def depth(self, n, max_iter=20):
        """Compute depth to 6174"""
        if n == 6174:
            return 0
        x = n
        for d in range(1, max_iter + 1):
            x = self.T(x)
            if x == 6174:
                return d
        return None
    
    def trajectory(self, n):
        """Get full trajectory to 6174"""
        path = [n]
        x = n
        while x != 6174 and len(path) < 20:
            x = self.T(x)
            path.append(x)
        return path
    
    def analyze_number(self, n):
        """Detailed analysis of a single number"""
        print(f"\n{'='*80}")
        print(f"DETAILED ANALYSIS: {n:04d}")
        print(f"{'='*80}\n")
        
        # Digits
        digits_str = f"{n:04d}"
        digits = [int(d) for d in digits_str]
        print(f"Digits: {' '.join(digits_str)}")
        print(f"Sorted (asc):  {' '.join(sorted(digits_str))}")
        print(f"Sorted (desc): {' '.join(sorted(digits_str, reverse=True))}\n")
        
        # Trajectory
        path = self.trajectory(n)
        print(f"Trajectory to 6174 (depth={len(path)-1}):")
        for i, val in enumerate(path):
            if i == 0:
                print(f"  {i}: {val:5d}")
            else:
                print(f"  {i}: {val:5d} ← T({path[i-1]:5d})")
        
        print()
    
    def print_skeleton_summary(self):
        """Print summary of all skeletons"""
        print(f"\n{'='*80}")
        print("SKELETON SUMMARY")
        print(f"{'='*80}\n")
        
        for d in sorted(self.skeletons.keys()):
            size = len(self.skeletons[d])
            print(f"S_{d}: {size:5d} elements")
        
        total = sum(len(self.skeletons[d]) for d in self.skeletons)
        print(f"{'─'*30}")
        print(f"Total: {total:5d} elements\n")
    
    def print_depth_statistics(self):
        """Print depth distribution statistics"""
        print(f"\n{'='*80}")
        print("DEPTH STATISTICS")
        print(f"{'='*80}\n")
        
        depths_list = list(self.depths.values())
        
        print(f"Mean depth: {np.mean(depths_list):.4f}")
        print(f"Median depth: {np.median(depths_list):.4f}")
        print(f"Std dev: {np.std(depths_list):.4f}")
        print(f"Variance: {np.var(depths_list):.8f}")
        print(f"Variance/π: {np.var(depths_list) / np.pi:.8f}\n")
    
    def generate_all_visualizations(self):
        """Generate all visualizations"""
        print(f"\n{'='*80}")
        print("GENERATING VISUALIZATIONS")
        print(f"{'='*80}\n")
        
        self.plot_skeleton_sizes()
        self.plot_depth_distribution()
        self.plot_spectral_analysis()
        self.plot_trajectory_sample()
        self.plot_image_heatmap()
        
        print("✓ All visualizations complete\n")
    
    def plot_skeleton_sizes(self):
        """Plot skeleton sizes"""
        depths = sorted(self.skeletons.keys())
        sizes = [len(self.skeletons[d]) for d in depths]
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', 
                 '#98D8C8', '#F7DC6F', '#BB8FCE']
        bars = ax.bar(depths, sizes, color=colors, edgecolor='black', 
                     linewidth=2, alpha=0.8)
        
        for bar, size in zip(bars, sizes):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{int(size)}', ha='center', va='bottom', 
                   fontsize=12, fontweight='bold')
        
        ax.set_xlabel('Depth τ', fontsize=13, fontweight='bold')
        ax.set_ylabel('Number of Elements', fontsize=13, fontweight='bold')
        ax.set_title('Kaprekar Basin: Skeleton Sizes', fontsize=15, fontweight='bold')
        ax.set_xticks(depths)
        ax.grid(axis='y', alpha=0.3, linestyle='--')
        
        plt.tight_layout()
        plt.savefig('kaprekar_skeleton_sizes.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print("✓ Saved: kaprekar_skeleton_sizes.png")
    
    def plot_depth_distribution(self):
        """Plot depth distribution"""
        depths_list = list(self.depths.values())
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        counts, bins, patches = ax.hist(depths_list, bins=np.arange(0.5, 8.5, 1),
                                        color='steelblue', edgecolor='black',
                                        linewidth=1.5, alpha=0.7)
        
        # Highlight bimodal peaks
        patches[2].set_facecolor('#FF6B6B')
        patches[6].set_facecolor('#FF6B6B')
        
        for i, (count, patch) in enumerate(zip(counts, patches)):
            height = patch.get_height()
            ax.text(patch.get_x() + patch.get_width()/2., height,
                   f'{int(count)}', ha='center', va='bottom', 
                   fontsize=11, fontweight='bold')
        
        ax.set_xlabel('Depth τ', fontsize=13, fontweight='bold')
        ax.set_ylabel('Number of Elements', fontsize=13, fontweight='bold')
        ax.set_title('Kaprekar Basin: Depth Distribution (Bimodal)', 
                    fontsize=14, fontweight='bold')
        ax.set_xticks(range(1, 8))
        ax.grid(axis='y', alpha=0.3, linestyle='--')
        
        plt.tight_layout()
        plt.savefig('kaprekar_depth_distribution.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print("✓ Saved: kaprekar_depth_distribution.png")
    
    def plot_spectral_analysis(self):
        """Plot spectral analysis"""
        nodes = sorted(self.depths.keys())
        node_to_idx = {n: i for i, n in enumerate(nodes)}
        n_nodes = len(nodes)
        
        A = np.zeros((n_nodes, n_nodes))
        for n in nodes:
            T_n = self.T(n)
            if T_n in node_to_idx:
                i = node_to_idx[n]
                j = node_to_idx[T_n]
                A[i, j] = 1
                A[j, i] = 1
        
        D = np.diag(np.sum(A, axis=1))
        L = D - A
        
        eigenvalues = np.sort(np.real(np.linalg.eigvals(L)))
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # Spectrum
        ax = axes[0]
        ax.scatter(range(len(eigenvalues)), eigenvalues, alpha=0.6, s=20, color='steelblue')
        ax.axhline(eigenvalues[1], color='r', linestyle='--', linewidth=2, 
                  label=f'μ₁ = {eigenvalues[1]:.6f}')
        ax.set_xlabel('Index', fontsize=12, fontweight='bold')
        ax.set_ylabel('Eigenvalue', fontsize=12, fontweight='bold')
        ax.set_title('Laplacian Eigenvalue Spectrum', fontsize=13, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        
        # Gaps
        ax = axes[1]
        gaps = np.diff(eigenvalues[:50])
        ax.bar(range(len(gaps)), gaps, color='coral', alpha=0.7, edgecolor='black')
        ax.axhline(eigenvalues[1], color='r', linestyle='--', linewidth=2, 
                  label='Spectral gap μ₁')
        ax.set_xlabel('Gap index', fontsize=12, fontweight='bold')
        ax.set_ylabel('Gap size', fontsize=12, fontweight='bold')
        ax.set_title('Consecutive Eigenvalue Gaps', fontsize=13, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig('kaprekar_spectral_analysis.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print("✓ Saved: kaprekar_spectral_analysis.png")
    
    def plot_trajectory_sample(self):
        """Plot sample trajectories"""
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        
        samples = [1234, 2468, 5555, 9999]
        
        for idx, (ax, n) in enumerate(zip(axes.flat, samples)):
            path = self.trajectory(n)
            
            ax.plot(range(len(path)), path, 'o-', linewidth=2, markersize=8, 
                   color='steelblue', markerfacecolor='lightblue', markeredgewidth=2)
            
            ax.axhline(6174, color='r', linestyle='--', linewidth=2, alpha=0.7, label='6174')
            
            ax.set_xlabel('Iteration', fontsize=11, fontweight='bold')
            ax.set_ylabel('Value', fontsize=11, fontweight='bold')
            ax.set_title(f'Trajectory: {n:04d} → 6174 (depth={len(path)-1})', 
                        fontsize=12, fontweight='bold')
            ax.grid(True, alpha=0.3)
            ax.legend()
        
        plt.tight_layout()
        plt.savefig('kaprekar_trajectories.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print("✓ Saved: kaprekar_trajectories.png")
    
    def plot_image_heatmap(self):
        """Plot image value heatmap"""
        image_list = sorted(self.image_values)
        
        fig, ax = plt.subplots(figsize=(12, 8))
        
        # Create 2D grid
        grid = np.zeros((10, 10))
        for v in image_list:
            row = v // 1000
            col = (v % 1000) // 100
            grid[row, col] += 1
        
        im = ax.imshow(grid, cmap='YlOrRd', aspect='auto', origin='lower')
        
        ax.set_xlabel('Hundreds digit', fontsize=12, fontweight='bold')
        ax.set_ylabel('Thousands digit', fontsize=12, fontweight='bold')
        ax.set_title('Kaprekar Image: Value Distribution', fontsize=14, fontweight='bold')
        
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label('Count', fontsize=11, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig('kaprekar_image_heatmap.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print("✓ Saved: kaprekar_image_heatmap.png")

def main():
    """Main dashboard execution"""
    
    print("\n" + "╔" + "="*78 + "╗")
    print("║" + " "*20 + "KAPREKAR BASIN INTERACTIVE DASHBOARD" + " "*22 + "║")
    print("╚" + "="*78 + "╝\n")
    
    dashboard = KaprekarDashboard()
    
    dashboard.print_skeleton_summary()
    dashboard.print_depth_statistics()
    
    print("\n" + "="*80)
    print("EXAMPLE ANALYSES")
    print("="*80)
    
    dashboard.analyze_number(6174)
    dashboard.analyze_number(1234)
    dashboard.analyze_number(9998)
    
    dashboard.generate_all_visualizations()
    
    print("="*80)
    print("DASHBOARD COMPLETE - READY FOR PUBLICATION")
    print("="*80)

if __name__ == '__main__':
    main()