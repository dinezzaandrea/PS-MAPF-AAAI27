import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
from matplotlib.patches import Patch
import seaborn as sns
from pathlib import Path
import numpy as np


import matplotlib.pyplot as plt
import matplotlib.ticker as ticker



def plot_agent_density(csv_filename, timeout_limit=60.0):
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return



    #CLEANING DATA
    df.columns = df.columns.str.strip()
    df['Tasked%'] = pd.to_numeric(df['Tasked%'], errors='coerce')
    df['Agent%'] = pd.to_numeric(df['Agent%'], errors='coerce')
    df['Status'] = df['Status'].astype(str).str.strip().str.lower()
    
    #renaming the SAT (Optimal) columns to the standard Makespan/Time variables
    if 'SAT Makespan' in df.columns:
        df['Makespan'] = pd.to_numeric(df['SAT Makespan'], errors='coerce')
    if 'SAT Time' in df.columns:
        df['Time'] = pd.to_numeric(df['SAT Time'], errors='coerce')
    
    # If makespan is -1 (unsolved), set it to the lower bound (LB)
    df['Makespan'] = np.where(df['Makespan'] == -1, df['LB'], df['Makespan'])
    
    # # NEW FIX: Ensure the Lower Bound mathematically cannot exceed the Makespan.
    # # This prevents the shaded region from ever crossing above the solid line, 
    # # correcting any data anomalies in the raw CSV.
    # df['LB'] = np.minimum(df['LB'], df['Makespan'])
    
    # Cap timeouts at the limit
    df['Time'] = np.where(df['Time'] > timeout_limit, timeout_limit, df['Time'])

    # Identify solved instances vs timeouts
    df['Is_Solved'] = df['Status'].isin(['solved', 'optimal'])
    
    # Set the plot time
    df['Plot_Time'] = np.where(df['Is_Solved'], df['Time'], timeout_limit)

    #FIGURE SETUP
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    plt.subplots_adjust(top=0.82) # Make room for the legend
    
    tasked_levels = sorted(df['Tasked%'].dropna().unique())

    distinct_colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2']
    palette = {level: distinct_colors[i % len(distinct_colors)] for i, level in enumerate(tasked_levels)}

    #PLOT 1: Average Runtime Line Plot
    time_agg = df.groupby(['Agent%', 'Tasked%'])['Plot_Time'].mean().reset_index()

    for tasked in tasked_levels:
        t_data = time_agg[time_agg['Tasked%'] == tasked].sort_values('Agent%')
        if not t_data.empty:
            axes[0].plot(
                t_data['Agent%'], t_data['Plot_Time'], 
                color=palette[tasked], linestyle='-', marker='o', markersize=6, linewidth=2
            )

    axes[0].set_xlabel("Agent %")
    axes[0].set_ylabel("Runtime (s)")
    axes[0].axhline(timeout_limit, color='red', linestyle='--', alpha=0.4, label='Timeout Limit')
    axes[0].set_ylim(0, timeout_limit + 5)

    #PLOT 2: Makespan Gap
    #Calculate average Makespan and LB across ALL instances
    mk_agg = df.groupby(['Agent%', 'Tasked%'])[['Makespan', 'LB']].mean().reset_index()

    for tasked in tasked_levels:
        t_data = mk_agg[mk_agg['Tasked%'] == tasked].sort_values('Agent%')
        if not t_data.empty:
            #Solid line for Optimal Makespan
            axes[1].plot(t_data['Agent%'], t_data['Makespan'], color=palette[tasked], linestyle='-', marker='None', linewidth=2)
            
            #Shaded region down to the Lower Bound
            axes[1].fill_between(t_data['Agent%'], t_data['LB'], t_data['Makespan'], color=palette[tasked], alpha=0.3)

    axes[1].set_xlabel("Agent %")
    axes[1].set_ylabel("Average Makespan (T)")
    axes[1].set_ylim(bottom=0)

    ###################
    #LEGEND (to update)
    ###################

    legend_handles = []
    
    #Tasked% Colors
    for tasked in tasked_levels:
        label_str = f"{tasked*100:g}% Tasked" if tasked <= 1.0 else f"{tasked} Tasked"
        legend_handles.append(Patch(facecolor=palette[tasked], edgecolor=palette[tasked], label=label_str))
        
    #Spacer
    legend_handles.append(mlines.Line2D([], [], color='none', label=' '))
    
    #Plotting styles
    legend_handles.append(mlines.Line2D([], [], color='black', marker='o', linestyle='-', label='Average Runtime'))
    legend_handles.append(mlines.Line2D([], [], color='black', marker='None', linestyle='-', linewidth=2, label='Average Optimal Makespan$^*$'))
    legend_handles.append(Patch(facecolor='black', edgecolor='none', alpha=0.3, label='Gap to Average LB'))

    #Build the legend
    fig.legend(
        handles=legend_handles, 
        loc='upper center', 
        ncol=len(tasked_levels) + 4, 
        bbox_to_anchor=(0.5, 0.98),
        fontsize=10,
        frameon=False
    )

    #Save and Show
    output_img = current_dir / "tasked-agent.png"
    plt.savefig(output_img, dpi=300, bbox_inches='tight')
    plt.show()


def plot_pivot_density(csv_filename):
    # Load the dataset
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return

    #column mapping/cleaning data
    pivot_col = 'Pivot%'
    sat_col = 'SAT Makespan'
    lb_col = 'LB'
    ppp_algs = ['LH Makespan', 'RND Makespan', 'LC Makespan', 'MC Makespan']

    #determine which instances are successes
    df['SAT_Success'] = df[sat_col] != -1
    df['PPP_Success'] = (df[ppp_algs] != -1).any(axis=1)

    #AGGREGATE DATA

    #success rate
    grouped_all = df.groupby(pivot_col)
    pivot_vals_success = list(grouped_all.groups.keys())
    
    sat_success_rate = grouped_all['SAT_Success'].mean() * 100
    ppp_success_rate = grouped_all['PPP_Success'].mean() * 100 

    #makespan averages
    #throw out instances that PPP did not solve for makespan calculations
    df_makespan = df[df['PPP_Success']].copy()

    #Calculate PPP Makespan
    #Replace -1 with infinity so the min() function ignores timeouts
    ppp_makespans = df_makespan[ppp_algs].replace(-1, np.inf)
    df_makespan['PPP_Makespan'] = ppp_makespans.min(axis=1)

    #Handle SAT timeouts (Replace -1 with LB)
    #This only applies to instances PPP solved (since we already filtered out PPP failures)
    df_makespan.loc[~df_makespan['SAT_Success'], sat_col] = df_makespan.loc[~df_makespan['SAT_Success'], lb_col]

    #Group filtered data by Pivot%
    grouped_makespan = df_makespan.groupby(pivot_col)
    pivot_vals_makespan = list(grouped_makespan.groups.keys())

    sat_avg_makespan = grouped_makespan[sat_col].mean()
    ppp_avg_makespan = grouped_makespan['PPP_Makespan'].mean()
    lb_avg_makespan = grouped_makespan[lb_col].mean()

    #PLOTS

    plt.style.use('seaborn-v0_8-whitegrid')
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))


    #success rate plot
    ax1.semilogx(pivot_vals_success, sat_success_rate, marker='o', color='green', linestyle='-', linewidth=2, label='Optimal')
    ax1.semilogx(pivot_vals_success, ppp_success_rate, marker='s', color='blue', linestyle='--', linewidth=2, label='PPP')

    ax1.set_xlabel('Pivot% (Log Scale)', fontsize=11)
    ax1.set_ylabel('Percentage Solved (%)', fontsize=11)
    ax1.set_ylim(-5, 105)

    #makespan averages plot
    ax2.semilogx(pivot_vals_makespan, sat_avg_makespan, marker='o', color='green', linestyle='-', linewidth=2)
    ax2.semilogx(pivot_vals_makespan, ppp_avg_makespan, marker='s', color='blue', linestyle='--', linewidth=2)
    ax2.semilogx(pivot_vals_makespan, lb_avg_makespan, marker='x', color='gray', linestyle=':', linewidth=2, label='Lower Bound')

    ax2.set_xlabel('Pivot% (Log Scale)', fontsize=11)
    ax2.set_ylabel('Makespan (T)', fontsize=11)

    #legend
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()

    #Combine handles and labels 
    fig.legend(handles1 + handles2, labels1 + labels2, loc='upper center', bbox_to_anchor=(0.5, 0.93), ncol=3, frameon=False, fontsize=11)

    #Adjust layout so the legend doesn't overlap the titles
    plt.tight_layout(rect=[0, 0, 1, 0.9])

    #Save and show
    output_img = current_dir / "pivot.png"
    plt.savefig(output_img, dpi=300, bbox_inches='tight')
    plt.show()

if __name__ == "__main__":
    target_csv = "test4.csv"
    plot_agent_density(target_csv)

    target_csv = "test2.csv"
    plot_pivot_density(target_csv)