# core/visualizations.py
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from typing import List, Optional
import numpy as np

def plot_basis_comparison(alice_bases: List[int], bob_bases: List[int], 
                         alice_bits: List[int], bob_bits: List[int],
                         eve_log: Optional[List[bool]] = None):
    """
    Visual comparison of Alice and Bob's bases with bit values.
    Shows where bases matched/mismatched and where Eve intercepted.
    """
    n = len(alice_bases)
    fig, ax = plt.subplots(figsize=(min(20, n*0.5), 6))
    
    basis_names = ['Z', 'X', 'Y']
    
    # Plot Alice's choices (top row)
    for i in range(n):
        color = 'lightblue' if alice_bits[i] == 0 else 'darkblue'
        if eve_log and eve_log[i]:
            color = 'red'  # Eve intercepted
        
        rect = mpatches.Rectangle((i, 1.5), 0.8, 0.4, 
                                  facecolor=color, edgecolor='black')
        ax.add_patch(rect)
        ax.text(i+0.4, 1.7, f"{alice_bits[i]}\n{basis_names[alice_bases[i]]}", 
               ha='center', va='center', fontsize=8)
    
    # Plot Bob's choices (bottom row)
    for i in range(n):
        color = 'lightgreen' if bob_bits[i] == 0 else 'darkgreen'
        rect = mpatches.Rectangle((i, 0.5), 0.8, 0.4, 
                                  facecolor=color, edgecolor='black')
        ax.add_patch(rect)
        ax.text(i+0.4, 0.7, f"{bob_bits[i]}\n{basis_names[bob_bases[i]]}", 
               ha='center', va='center', fontsize=8)
    
    # Draw connection lines
    for i in range(n):
        if alice_bases[i] == bob_bases[i]:
            # Matched basis - solid green line
            ax.plot([i+0.4, i+0.4], [1.5, 0.9], 'g-', linewidth=2)
        else:
            # Mismatched basis - dashed red line
            ax.plot([i+0.4, i+0.4], [1.5, 0.9], 'r--', linewidth=1)
    
    ax.set_xlim(-0.5, n)
    ax.set_ylim(0, 2.5)
    ax.set_xlabel('Qubit Index')
    ax.set_yticks([0.7, 1.7])
    ax.set_yticklabels(['Bob', 'Alice'])
    ax.set_title('BB84 Basis Comparison')
    
    # Legend
    legend_elements = [
        mpatches.Patch(color='lightblue', label='Alice bit=0'),
        mpatches.Patch(color='darkblue', label='Alice bit=1'),
        mpatches.Patch(color='lightgreen', label='Bob bit=0'),
        mpatches.Patch(color='darkgreen', label='Bob bit=1'),
        mpatches.Patch(color='red', label='Eve intercepted'),
    ]
    ax.legend(handles=legend_elements, loc='upper right')
    
    plt.tight_layout()
    return fig


def plot_qber_vs_params(results: List[dict]):
    """
    Plot QBER trends across different parameter configurations.
    Useful for batch experiments.
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    
    # Extract data
    noise_levels = [r['noise_p'] for r in results]
    qbers = [r['qber_after_ec'] for r in results]
    eve_present = [r['eve'] for r in results]
    
    # Plot 1: QBER vs Noise
    colors = ['red' if eve else 'blue' for eve in eve_present]
    ax1.scatter(noise_levels, qbers, c=colors, s=100, alpha=0.6)
    ax1.set_xlabel('Channel Noise (p)')
    ax1.set_ylabel('QBER')
    ax1.set_title('QBER vs Channel Noise')
    ax1.grid(True, alpha=0.3)
    ax1.axhline(y=0.11, color='orange', linestyle='--', 
                label='Security threshold')
    
    # Plot 2: Key Length vs QBER
    sifted_lens = [r['sifted_len'] for r in results]
    pa_lens = [r['pa_len'] for r in results]
    
    ax2.scatter(qbers, sifted_lens, label='Sifted', s=100, alpha=0.6)
    ax2.scatter(qbers, pa_lens, label='Post-PA', s=100, alpha=0.6)
    ax2.set_xlabel('QBER')
    ax2.set_ylabel('Key Length (bits)')
    ax2.set_title('Key Length vs QBER')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    return fig


def plot_key_generation_flow(n: int, kept: int, sifted: int, final: int):
    """
    Sankey-style flow diagram showing key generation stages.
    """
    fig, ax = plt.subplots(figsize=(10, 6))
    
    stages = ['Raw\nQubits', 'Basis\nMatch', 'Error\nCorrection', 'Privacy\nAmplification']
    values = [n, kept, sifted, final]
    
    # Bar heights
    bar_width = 0.6
    colors = ['#3498db', '#2ecc71', '#f39c12', '#e74c3c']
    
    for i, (stage, val, color) in enumerate(zip(stages, values, colors)):
        ax.barh(i, val, bar_width, color=color, alpha=0.7)
        ax.text(val + 2, i, f'{val} bits', va='center', fontsize=11)
        ax.text(-5, i, stage, va='center', ha='right', fontsize=10, fontweight='bold')
        
        # Draw flow arrows
        if i < len(stages) - 1:
            ax.annotate('', xy=(0, i-0.5), xytext=(0, i+0.5),
                       arrowprops=dict(arrowstyle='->', lw=2, color='gray'))
    
    ax.set_xlim(-10, max(values) + 20)
    ax.set_ylim(-0.5, len(stages) - 0.5)
    ax.set_xlabel('Key Length (bits)')
    ax.set_title('BB84 Key Generation Flow')
    ax.set_yticks([])
    ax.grid(axis='x', alpha=0.3)
    
    plt.tight_layout()
    return fig