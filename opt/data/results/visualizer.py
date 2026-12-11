import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

def plot_phase_transitions(csv_filename, independent_var, output_prefix="plot"):
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return

    #Clean up column names just in case there are trailing spaces
    df.columns = df.columns.str.strip()

    #figure out which instances are solved
    df['Is_Solved'] = df['Status'].apply(
        lambda x: 1 if str(x).lower().strip() == 'solved' else 0
    )
    
    #set unsolved instances to have 60 seconds runtime with a new column
    df['Plot_Time'] = df.apply(
        lambda row: row['Time'] if row['Is_Solved'] == 1 else 60.0, axis=1
    )

    #set up the visualization style
    sns.set_theme(style="whitegrid")
    
    #create a figure with 3 subplots
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    #PLOT 1: Solved Percentage
    solved_rates = df.groupby(independent_var)['Is_Solved'].mean() * 100
    
    axes[0].plot(solved_rates.index, solved_rates.values, marker='o', linestyle='-', color='b')
    axes[0].set_xlabel(independent_var)
    axes[0].set_ylabel("Solved%")
    axes[0].set_ylim(-5, 105)

    #PLOT 2: Running Time
    #plotting the full dataframe using the new Plot_Time column
    sns.scatterplot(
        data=df, 
        x=independent_var, 
        y='Plot_Time', 
        ax=axes[1], 
        color='red', 
        alpha=0.7
    )
    
    #add horizontal dotted line for timeouts
    axes[1].axhline(y=60, color='gray', linestyle=':', linewidth=2)
    
    axes[1].set_xlabel(independent_var)
    axes[1].set_ylabel("Runtime (s)")
    axes[1].set_ylim(bottom=0, top=65)

    #PLOT 3: Makespan vs Lower Bound
    #Use full df, not just solved instances (unsolved use highest T found)
    avg_metrics = df.groupby(independent_var)[['LB', 'Makespan']].mean()
    
    #plot average lower bound
    axes[2].plot(
        avg_metrics.index, 
        avg_metrics['LB'], 
        marker='s', 
        color='gray', 
        linestyle='--', 
        label='Average Lower Bound'
    )
    #plot average makespan
    axes[2].plot(
        avg_metrics.index, 
        avg_metrics['Makespan'], 
        marker='o', 
        color='green', 
        linestyle='-', 
        label='Average Optimal Makespan$^*$'
    )
    
    axes[2].set_xlabel(independent_var)
    axes[2].set_ylabel("Makespan (T)")
    axes[2].legend()

    # Adjust layout and save/show
    plt.tight_layout()
    
    # Clean up the independent variable name for the output file
    safe_var_name = independent_var
    if "%" in independent_var:
        safe_var_name = safe_var_name.replace('%', 'Pct')
    if " " in independent_var:
        safe_var_name = safe_var_name.replace(' ', '_')
        
    output_img = current_dir / f"{safe_var_name}2.png"
    plt.savefig(output_img, dpi=300)
    print(f"Saved plot to {output_img}")
    
    plt.show()


def plot_formulations(csv_filename, independent_var, output_prefix="plot"):
    """
    Reads the CSV and generates two plots comparing three formulations:
    1. Solved Percentage (3 lines)
    2. Running Time (Dodged scatter plots)
    """
    # 1. Load the data
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename
    
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return

    # Clean up column names to remove any accidental whitespace
    df.columns = df.columns.str.strip()

    # Define the formulations and their expected column prefixes
    formulations = ['Base', 'Anon Untasked', 'Full Anon']
    
    # Define colors for consistency across all plots
    colors = {'Base': 'blue', 'Anon Untasked': 'orange', 'Full Anon': 'green'}

    # 2. Prepare the Data
    for form in formulations:
        status_col = f'{form} Status'
        if status_col in df.columns:
            df[f'{form}_Is_Solved'] = df[status_col].apply(
                lambda x: 1 if str(x).lower().strip() == 'solved' else 0
            )
        else:
            print(f"Warning: Column '{status_col}' not found in CSV.")

    # Set up the visualization style
    sns.set_theme(style="whitegrid")
    
    # Changed to 1 row, 2 columns and adjusted width
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
    # Updated Title
    fig.suptitle(f"Formulation Performance vs {independent_var}", fontsize=16)

    # ==========================================
    # --- PLOT 1: Solved Percentage ---
    # ==========================================
    for form in formulations:
        if f'{form}_Is_Solved' in df.columns:
            solved_rates = df.groupby(independent_var)[f'{form}_Is_Solved'].mean() * 100
            axes[0].plot(
                solved_rates.index, 
                solved_rates.values, 
                marker='o', 
                linestyle='-', 
                color=colors[form],
                label=form
            )
            
    axes[0].set_xlabel(independent_var)
    axes[0].set_ylabel("Percentage Solved (%)")
    axes[0].set_ylim(-5, 105)
    axes[0].legend(title="Formulation")

    # ==========================================
    # --- PLOT 2: Running Time (Scatter Plot) ---
    # ==========================================
    time_data = []
    for form in formulations:
        time_col = f'{form} Time'
        if f'{form}_Is_Solved' in df.columns and time_col in df.columns:
            solved_df = df[df[f'{form}_Is_Solved'] == 1]
            for _, row in solved_df.iterrows():
                time_data.append({
                    'Formulation': form,
                    independent_var: row[independent_var],
                    'Runtime (s)': row[time_col]
                })
                
    time_df = pd.DataFrame(time_data)

    if not time_df.empty:
        sns.stripplot(
            data=time_df, 
            x=independent_var, 
            y='Runtime (s)', 
            hue='Formulation',
            palette=colors,
            ax=axes[1], 
            alpha=0.6, 
            jitter=True,
            dodge=False 
        )
    axes[1].set_xlabel(independent_var)
    axes[1].set_ylabel("Runtime (s)")
    axes[1].set_ylim(bottom=0)

    # Adjust layout and save/show
    plt.tight_layout()
    
    safe_var_name = independent_var.replace('%', '').replace(' ', '_')
    output_img = current_dir / f"formulations_{safe_var_name}.png"
    plt.savefig(output_img, dpi=300)
    print(f"Saved plot to {output_img}")
    
    plt.show()


if __name__ == "__main__":
    # Example Usage:
    target_csv = "pivot2.csv" 
    target_variable = "Pivot%"  
    
    plot_phase_transitions(target_csv, target_variable)
    #plot_formulations(target_csv, target_variable)