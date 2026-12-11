import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import re

def plot_phase_transitions(csv_filename, independent_var, output_prefix="plot"):
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename

    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"Error: Could not find {file_path}")
        return

    df.columns = df.columns.str.strip()

    if independent_var == "Grid Size":
        def extract_grid_size(map_str):
            match_grid = re.search(r"grid_(\d+)_(\d+)", str(map_str))
            if match_grid:
                return int(match_grid.group(1))
            match_custom = re.search(r"custom_(\d+)x(\d+)", str(map_str))
            if match_custom:
                return int(match_custom.group(1))
            return None

        df["Grid Size"] = df["Map File"].apply(extract_grid_size)

    df['Is_Solved'] = df['SAT Status'].apply(
        lambda x: 1 if str(x).lower().strip() == 'solved' else 0
    )

    df['Plot_Time'] = df.apply(
        lambda row: row['SAT Time'] if row['Is_Solved'] == 1 else 60.0, axis=1
    )

    sns.set_theme(style="whitegrid")

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))

    solved_rates = df.groupby(independent_var)['Is_Solved'].mean() * 100

    axes[0].plot(solved_rates.index, solved_rates.values, marker='o', linestyle='-', color='b')
    axes[0].set_xlabel(independent_var)
    axes[0].set_ylabel("Solved%")
    axes[0].set_ylim(-5, 105)

    sns.scatterplot(
        data=df,
        x=independent_var,
        y='Plot_Time',
        ax=axes[1],
        color='red',
        alpha=0.7
    )

    axes[1].axhline(y=60, color='gray', linestyle=':', linewidth=2)

    axes[1].set_xlabel(independent_var)
    axes[1].set_ylabel("Runtime (s)")
    axes[1].set_ylim(bottom=0, top=65)

    avg_metrics = df.groupby(independent_var)[['LB', 'SAT Makespan']].mean()

    axes[2].plot(
        avg_metrics.index,
        avg_metrics['LB'],
        marker='s',
        color='gray',
        linestyle='--',
        label='Average Lower Bound'
    )
    axes[2].plot(
        avg_metrics.index,
        avg_metrics['SAT Makespan'],
        marker='o',
        color='green',
        linestyle='-',
        label='Average Optimal Makespan$^*$'
    )

    axes[2].set_xlabel(independent_var)
    axes[2].set_ylabel("Makespan (T)")
    axes[2].legend()

    plt.tight_layout()

    safe_var_name = independent_var
    if "%" in independent_var:
        safe_var_name = safe_var_name.replace('%', 'Pct')
    if " " in independent_var:
        safe_var_name = safe_var_name.replace(' ', '_')

    output_img = current_dir / f"{output_prefix}_{safe_var_name}.png"
    plt.savefig(output_img, dpi=300)
    print(f"Saved plot to {output_img}")

    plt.show()


if __name__ == "__main__":
    plot_phase_transitions("test4.csv", independent_var="Grid Size", output_prefix="test4")

    plot_phase_transitions("test5.csv", independent_var="Obstacle%", output_prefix="test5")

    plot_phase_transitions("test6.csv", independent_var="Station%", output_prefix="test6")
