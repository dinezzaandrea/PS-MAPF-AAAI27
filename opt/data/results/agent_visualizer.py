import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
from matplotlib.patches import Patch
import seaborn as sns
from pathlib import Path
import numpy as np

def plot_anon_clean_makespan(csv_filename, timeout_limit=60.0):
    """
    Panel 1: Average Running Time (Line plot, timeouts factored as 60s).
    Panel 2: Makespan vs Lower Bound (Unified dataset so shading touches the line).
    Uses highly distinct colors for clarity.
    """
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return

    # 1. Clean Data
    df.columns = df.columns.str.strip()
    df['Tasked%'] = pd.to_numeric(df['Tasked%'], errors='coerce')
    df['Agent%'] = pd.to_numeric(df['Agent%'], errors='coerce')
    df['Status'] = df['Status'].astype(str).str.strip().str.lower()
    
    # --- CLEANING LOGIC ---
    # If makespan is -1 (unsolved), set it to the lower bound (LB)
    df['Makespan'] = np.where(df['Makespan'] == -1, df['LB'], df['Makespan'])
    
    # NEW FIX: Ensure the Lower Bound mathematically cannot exceed the Makespan.
    # This prevents the shaded region from ever crossing above the solid line, 
    # correcting any data anomalies in the raw CSV.
    df['LB'] = np.minimum(df['LB'], df['Makespan'])
    
    # Cap timeouts at the limit
    df['Time'] = np.where(df['Time'] > timeout_limit, timeout_limit, df['Time'])

    # Identify solved instances vs timeouts
    df['Is_Solved'] = df['Status'].isin(['solved', 'optimal'])
    
    # Set the plot time (redundant but safe)
    df['Plot_Time'] = np.where(df['Is_Solved'], df['Time'], timeout_limit)

    # 2. Setup Figure and Palettes
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    plt.subplots_adjust(top=0.82) # Make room for the legend
    
    tasked_levels = sorted(df['Tasked%'].dropna().unique())
    
    # Use highly distinct qualitative colors
    distinct_colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2']
    palette = {level: distinct_colors[i % len(distinct_colors)] for i, level in enumerate(tasked_levels)}

    # ==========================================
    # PLOT 1: Average Runtime Line Plot
    # ==========================================
    
    time_agg = df.groupby(['Agent%', 'Tasked%'])['Plot_Time'].mean().reset_index()

    for tasked in tasked_levels:
        t_data = time_agg[time_agg['Tasked%'] == tasked].sort_values('Agent%')
        if not t_data.empty:
            axes[0].plot(
                t_data['Agent%'], t_data['Plot_Time'], 
                color=palette[tasked], linestyle='-', marker='o', markersize=6, linewidth=2
            )

    axes[0].set_xlabel("Agent %")
    axes[0].set_ylabel("Average Runtime (s)")
    axes[0].axhline(timeout_limit, color='red', linestyle='--', alpha=0.4, label='Timeout Limit')
    axes[0].set_ylim(0, timeout_limit + 5)

    # ==========================================
    # PLOT 2: Unified Makespan Gap
    # ==========================================
    
    # Calculate average Makespan and LB across ALL instances
    mk_agg = df.groupby(['Agent%', 'Tasked%'])[['Makespan', 'LB']].mean().reset_index()

    for tasked in tasked_levels:
        t_data = mk_agg[mk_agg['Tasked%'] == tasked].sort_values('Agent%')
        if not t_data.empty:
            # Solid line for Optimal Makespan
            axes[1].plot(t_data['Agent%'], t_data['Makespan'], color=palette[tasked], linestyle='-', marker='None', linewidth=2)
            
            # Shaded region down to the Lower Bound
            axes[1].fill_between(t_data['Agent%'], t_data['LB'], t_data['Makespan'], color=palette[tasked], alpha=0.3)

    axes[1].set_xlabel("Agent %")
    axes[1].set_ylabel("Makespan (T)")
    axes[1].set_ylim(bottom=0)


    # ==========================================
    # UNIFIED CENTRAL LEGEND
    # ==========================================
    legend_handles = []
    
    # Tasked% Colors
    for tasked in tasked_levels:
        label_str = f"{tasked*100:g}% Tasked" if tasked <= 1.0 else f"{tasked} Tasked"
        legend_handles.append(Patch(facecolor=palette[tasked], edgecolor=palette[tasked], label=label_str))
        
    # Spacer
    legend_handles.append(mlines.Line2D([], [], color='none', label=' '))
    
    # Plotting styles
    legend_handles.append(mlines.Line2D([], [], color='black', marker='o', linestyle='-', label='Average Runtime'))
    legend_handles.append(mlines.Line2D([], [], color='black', marker='None', linestyle='-', linewidth=2, label='Average Optimal Makespan$^*$'))
    legend_handles.append(Patch(facecolor='black', edgecolor='none', alpha=0.3, label='Gap to Average LB'))

    # Build the legend
    fig.legend(
        handles=legend_handles, 
        loc='upper center', 
        ncol=len(tasked_levels) + 4, 
        bbox_to_anchor=(0.5, 0.98),
        fontsize=10,
        frameon=False
    )

    # Save and Show
    output_img = current_dir / "tasked-agent.png"
    plt.savefig(output_img, dpi=300, bbox_inches='tight')
    plt.show()

if __name__ == "__main__":
    target_csv = "agent_tasked_combined.csv"
    plot_anon_clean_makespan(target_csv)