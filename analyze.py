#!/usr/bin/env python3
"""
PS-MAPF Integrated Visualisation and Performance Analysis Suite.

This unified module executes:
1. Agent Density runtime & gap analysis on 'test1.csv' (plot_agent_density).
2. Pivot Density success rate, makespan evaluation, and execution time
   statistics on 'test2.csv' (plot_pivot_density).
3. Compact tabular performance reporting across multiple metrics (Avg_RunTime,
   Avg_Makespan, Avg_Flowtime, and Success_Rate) for each map and globally from
   'test3.csv' (analyze_results), controllable via 'common_instances_only',
   without generating any plots or requiring external manifests.
"""

import csv
import os
from pathlib import Path

import matplotlib.lines as mlines
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.patches import Patch

# Standardized solver ordering across reporting tables and plots
ORDERED_SOLVERS = ["BA", "SH", "LH", "RND", "LC", "MC"]


# ==============================================================================
# SECTION 1: AGENT DENSITY ANALYSIS (test1.csv)
# ==============================================================================
def plot_agent_density(csv_filename: str, timeout_limit: float = 60.0):
    """
    Generates a two-panel figure:
      - Left: Average Runtime vs. Agent % across different Tasked % levels.
      - Right: Average Makespan and Optimality Gap (Makespan vs LB).
    """
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename

    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"[ERROR] Could not find {file_path}")
        return

    # CLEANING DATA
    df.columns = df.columns.str.strip()
    df["Tasked%"] = pd.to_numeric(df["Tasked%"], errors="coerce")
    df["Agent%"] = pd.to_numeric(df["Agent%"], errors="coerce")

    # Resolve status column name dynamically ('SAT Status' in new format vs 'Status' legacy)
    status_col = "SAT Status" if "SAT Status" in df.columns else "Status"
    df["Status"] = df[status_col].astype(str).str.strip().str.lower()

    # Renaming the SAT (Optimal) columns to the standard Makespan/Time variables
    if "SAT Makespan" in df.columns:
        df["Makespan"] = pd.to_numeric(df["SAT Makespan"], errors="coerce")
    if "SAT Time" in df.columns:
        df["Time"] = pd.to_numeric(df["SAT Time"], errors="coerce")

    # If makespan is -1 (unsolved), set it to the lower bound (LB)
    df["Makespan"] = np.where(df["Makespan"] == -1, df["LB"], df["Makespan"])
    df["LB"] = np.minimum(df["LB"], df["Makespan"])

    # Cap timeouts at the limit
    df["Time"] = np.where(df["Time"] > timeout_limit, timeout_limit, df["Time"])

    # Identify solved instances vs timeouts
    df["Is_Solved"] = df["Status"].isin(["solved", "optimal", "success"])

    # Set the plot time
    df["Plot_Time"] = np.where(df["Is_Solved"], df["Time"], timeout_limit)

    # FIGURE SETUP
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(8.45, 4.62))
    plt.subplots_adjust(
        top=0.83, bottom=0.20, left=0.08, right=0.98, wspace=0.25
    )

    tasked_levels = sorted(df["Tasked%"].dropna().unique())
    agent_ticks = sorted(df["Agent%"].dropna().unique())

    distinct_colors = [
        "#1f77b4",
        "#ff7f0e",
        "#2ca02c",
        "#d62728",
        "#9467bd",
        "#8c564b",
        "#e377c2",
    ]
    palette = {
        level: distinct_colors[i % len(distinct_colors)]
        for i, level in enumerate(tasked_levels)
    }

    # PLOT 1: Average Runtime Line Plot (Left)
    time_agg = (
        df.groupby(["Agent%", "Tasked%"])["Plot_Time"].mean().reset_index()
    )

    for tasked in tasked_levels:
        t_data = time_agg[time_agg["Tasked%"] == tasked].sort_values("Agent%")
        if not t_data.empty:
            axes[0].plot(
                t_data["Agent%"],
                t_data["Plot_Time"],
                color=palette[tasked],
                linestyle="-",
                marker="o",
                markersize=5,
                linewidth=1.5,
            )

    axes[0].set_xlabel("Agent %", fontsize=12)
    axes[0].set_ylabel("Average Runtime (s)", fontsize=12)
    axes[0].tick_params(axis="both", which="major", labelsize=10)
    axes[0].axhline(timeout_limit, color="red", linestyle="--", alpha=0.4)
    axes[0].set_ylim(0, timeout_limit + 5)
    if len(agent_ticks) > 0:
        axes[0].set_xticks(agent_ticks)

    # PLOT 2: Makespan Gap (Right)
    mk_agg = (
        df.groupby(["Agent%", "Tasked%"])[["Makespan", "LB"]]
        .mean()
        .reset_index()
    )

    for tasked in tasked_levels:
        t_data = mk_agg[mk_agg["Tasked%"] == tasked].sort_values("Agent%")
        if not t_data.empty:
            axes[1].plot(
                t_data["Agent%"],
                t_data["Makespan"],
                color=palette[tasked],
                linestyle="-",
                marker="None",
                linewidth=1.5,
            )
            axes[1].fill_between(
                t_data["Agent%"],
                t_data["LB"],
                t_data["Makespan"],
                color=palette[tasked],
                alpha=0.3,
            )

    axes[1].set_xlabel("Agent %", fontsize=12)
    axes[1].set_ylabel("Average Makespan (T)", fontsize=12)
    axes[1].tick_params(axis="both", which="major", labelsize=10)
    axes[1].set_ylim(bottom=0)
    if len(agent_ticks) > 0:
        axes[1].set_xticks(agent_ticks)

    handles_top = []
    for tasked in tasked_levels:
        label_str = (
            f"{tasked*100:g}% Tasked" if tasked <= 1.0 else f"{tasked} Tasked"
        )
        handles_top.append(
            Patch(
                facecolor=palette[tasked],
                edgecolor=palette[tasked],
                label=label_str,
            )
        )

    handles_top.append(
        mlines.Line2D(
            [],
            [],
            color="black",
            marker="o",
            linestyle="-",
            label="Average Runtime",
        )
    )
    handles_top.append(
        mlines.Line2D([], [], color="red", linestyle="--", label="Timeout Limit")
    )

    fig.legend(
        handles=handles_top,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.81),
        ncol=3,
        fontsize=16,
        frameon=False,
        columnspacing=1.0,
    )

    handles_bottom = [
        mlines.Line2D(
            [],
            [],
            color="black",
            marker="None",
            linestyle="-",
            linewidth=2,
            label="Average Optimal Makespan$^*$",
        ),
        Patch(
            facecolor="black",
            edgecolor="none",
            alpha=0.3,
            label="Gap to Average LB",
        ),
    ]

    fig.legend(
        handles=handles_bottom,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.12),
        ncol=2,
        fontsize=16,
        frameon=False,
    )

    output_img = current_dir / "tasked-agent.png"
    plt.savefig(output_img, dpi=300)
    plt.close()
    print(f"[SUCCESS] Generated {output_img.name}")


# ==============================================================================
# SECTION 2: PIVOT DENSITY ANALYSIS (test2.csv)
# ==============================================================================
def plot_pivot_density(csv_filename: str):
    """
    Generates a two-panel figure evaluating Pivot % variations:
      - Left: Success rate (%) on a logarithmic horizontal scale.
      - Right: Average Makespan comparison between SAT, PPP heuristics, and LB.
    Also prints global execution time statistics for Optimal and PPP solvers.
    """
    current_dir = Path(__file__).resolve().parent
    file_path = current_dir / csv_filename

    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(f"[ERROR] Could not find {file_path}")
        return

    pivot_col = "Pivot%"
    sat_col = "SAT Makespan"
    lb_col = "LB"
    ppp_algs = ["LH Makespan", "RND Makespan", "LC Makespan", "MC Makespan"]
    ppp_time_cols = ["LH Time", "RND Time", "LC Time", "MC Time"]

    # Determine which instances are successes
    df["SAT_Success"] = df[sat_col] != -1
    df["PPP_Success"] = (df[ppp_algs] != -1).any(axis=1)

    # AGGREGATE DATA
    grouped_all = df.groupby(pivot_col)
    pivot_vals_success = list(grouped_all.groups.keys())

    sat_success_rate = grouped_all["SAT_Success"].mean() * 100
    ppp_success_rate = grouped_all["PPP_Success"].mean() * 100

    # Makespan averages
    df_makespan = df[df["PPP_Success"]].copy()

    # Calculate PPP minimum Makespan across heuristics
    ppp_makespans = df_makespan[ppp_algs].replace(-1, np.inf)
    df_makespan["PPP_Makespan"] = ppp_makespans.min(axis=1)

    # Handle SAT timeouts (Replace -1 with LB)
    df_makespan.loc[~df_makespan["SAT_Success"], sat_col] = df_makespan.loc[
        ~df_makespan["SAT_Success"], lb_col
    ]

    grouped_makespan = df_makespan.groupby(pivot_col)
    pivot_vals_makespan = list(grouped_makespan.groups.keys())

    sat_avg_makespan = grouped_makespan[sat_col].mean()
    ppp_avg_makespan = grouped_makespan["PPP_Makespan"].mean()
    lb_avg_makespan = grouped_makespan[lb_col].mean()

    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(8.45, 4.62))
    plt.subplots_adjust(
        top=0.82, bottom=0.15, left=0.08, right=0.98, wspace=0.25
    )

    # PLOT 1: Success rate plot (Left)
    axes[0].plot(
        pivot_vals_success,
        sat_success_rate,
        marker="o",
        color="green",
        linestyle="-",
        linewidth=1.5,
    )
    axes[0].plot(
        pivot_vals_success,
        ppp_success_rate,
        marker="s",
        color="blue",
        linestyle="--",
        linewidth=1.5,
    )

    axes[0].set_xlabel("Pivot % (Log Scale)", fontsize=12)
    axes[0].set_ylabel("Percentage Solved (%)", fontsize=12)
    axes[0].set_ylim(-5, 105)
    axes[0].tick_params(axis="both", which="major", labelsize=10)
    axes[0].set_xscale("log")

    # PLOT 2: Makespan averages plot (Right)
    axes[1].plot(
        pivot_vals_makespan,
        lb_avg_makespan,
        marker="x",
        color="gray",
        linestyle=":",
        linewidth=1.5,
    )
    axes[1].plot(
        pivot_vals_makespan,
        sat_avg_makespan,
        marker="o",
        color="green",
        linestyle="-",
        linewidth=1.5,
    )
    axes[1].plot(
        pivot_vals_makespan,
        ppp_avg_makespan,
        marker="s",
        color="blue",
        linestyle="--",
        linewidth=1.5,
    )

    axes[1].set_xlabel("Pivot % (Log Scale)", fontsize=12)
    axes[1].set_ylabel("Average Makespan (T)", fontsize=12)
    axes[1].set_ylim(bottom=0)
    axes[1].tick_params(axis="both", which="major", labelsize=10)
    axes[1].set_xscale("log")

    legend_handles = [
        mlines.Line2D(
            [],
            [],
            color="green",
            marker="o",
            linestyle="-",
            linewidth=1.5,
            label="Optimal",
        ),
        mlines.Line2D(
            [],
            [],
            color="blue",
            marker="s",
            linestyle="--",
            linewidth=1.5,
            label="PPP",
        ),
        mlines.Line2D(
            [],
            [],
            color="gray",
            marker="x",
            linestyle=":",
            linewidth=1.5,
            label="Lower Bound",
        ),
    ]

    fig.legend(
        handles=legend_handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.85),
        ncol=3,
        fontsize=16,
        frameon=False,
        columnspacing=1.0,
    )

    output_img = current_dir / "pivot.png"
    plt.savefig(output_img, dpi=300)
    plt.close()
    print(f"[SUCCESS] Generated {output_img.name}")

    # ========================================================
    # GLOBAL AVERAGE EXECUTION TIMES REPORTING
    # ========================================================
    df["Optimal_Solved"] = df["SAT_Success"].astype(int)
    df["PPP_Solved"] = df["PPP_Success"].astype(int)
    df["PPP_Time"] = df[ppp_time_cols].mean(axis=1)

    print("\n" + "=" * 70)
    print(" GLOBAL AVERAGE EXECUTION TIMES (All processed instances)")
    print("=" * 70)
    if "SAT Time" in df.columns:
        print(f"Optimal (SAT Time)         : {df['SAT Time'].mean():.3f} s")
    print(f"PPP (Average across orders): {df['PPP_Time'].mean():.3f} s")

    df_solved_both = df[
        (df["PPP_Solved"] == 1) & (df["Optimal_Solved"] == 1)
    ].copy()

    print("\n" + "=" * 70)
    print(" GLOBAL AVERAGE TIMES (Instances solved by both PPP and Optimal)")
    print("=" * 70)
    if not df_solved_both.empty:
        if "SAT Time" in df_solved_both.columns:
            print(
                f"Optimal (SAT Time)         : {df_solved_both['SAT Time'].mean():.3f} s"
            )
        print(
            f"PPP (Average across orders): {df_solved_both['PPP_Time'].mean():.3f} s"
        )
    else:
        print("No instances solved by both PPP and Optimal.")


# ==============================================================================
# SECTION 3: COMPACT TABULAR BENCHMARK REPORTING (test3.csv)
# ==============================================================================
def reshape_test3_to_long(df_wide: pd.DataFrame) -> pd.DataFrame:
    """
    Converts a single-row wide benchmark DataFrame ('test3.csv') into a long format
    where each row represents a single solver's execution on a scenario.
    """
    records = []
    for _, row in df_wide.iterrows():
        scen_name = row.get("Scen File", "")
        map_name = row.get("Map File", "")
        agent_pct = pd.to_numeric(row.get("Agent%", np.nan), errors="coerce")
        tasked_pct = pd.to_numeric(row.get("Tasked%", np.nan), errors="coerce")
        pivot_pct = pd.to_numeric(row.get("Pivot%", np.nan), errors="coerce")

        for solver in ORDERED_SOLVERS:
            status_col = f"{solver} Status"
            mk_col = f"{solver} Makespan"
            ft_col = f"{solver} Flowtime"
            time_col = f"{solver} Time"

            if status_col not in df_wide.columns:
                continue

            records.append(
                {
                    "Scenario": scen_name,
                    "Map_File": map_name,
                    "Pivot": pivot_pct,
                    "Agent%": agent_pct,
                    "Tasked%": tasked_pct,
                    "Solver_Name": solver,
                    "Status": str(row.get(status_col, "SKIP"))
                    .strip()
                    .upper(),
                    "Makespan": pd.to_numeric(
                        row.get(mk_col, -1), errors="coerce"
                    ),
                    "Flowtime": pd.to_numeric(
                        row.get(ft_col, -1), errors="coerce"
                    ),
                    "RunTime": pd.to_numeric(
                        row.get(time_col, 0.0), errors="coerce"
                    ),
                }
            )

    return pd.DataFrame(records)


def compute_compact_summary_table(
    data_slice: pd.DataFrame, common_instances_only: bool = True
) -> pd.DataFrame:
    """
    Computes a compact summary table with strict column ordering:
    [Solver_Name, Avg_RunTime, Avg_Makespan, Avg_Flowtime, Success_Rate]
    - If common_instances_only is True, Avg_RunTime, Avg_Makespan, and Avg_Flowtime
      are evaluated ONLY on instances solved by ALL 6 solvers.
    - If common_instances_only is False, averages are computed over all solved
      instances for each individual solver independently.
    - Success_Rate is always computed over all instances evaluated.
    """
    # 1. Compute Success Rate over ALL scenarios
    stats = data_slice.groupby("Solver_Name", observed=True).agg(
        Total=("Scenario", "count"),
        Solved=("Makespan", lambda x: (x != -1).sum()),
    )
    stats["Success_Rate"] = (
        (stats["Solved"] / stats["Total"]) * 100
    ).round(2)

    # 2. Compute average metrics based on parameter selection
    solved_mask = data_slice["Makespan"] != -1
    solved_df = data_slice[solved_mask]

    if common_instances_only:
        scen_success_counts = solved_df.groupby("Scenario", observed=True)[
            "Solver_Name"
        ].nunique()
        num_active_solvers = data_slice["Solver_Name"].nunique()
        common_solved_scenarios = scen_success_counts[
            scen_success_counts == num_active_solvers
        ].index

        if len(common_solved_scenarios) > 0:
            eval_slice = data_slice[
                data_slice["Scenario"].isin(common_solved_scenarios)
            ]
            avg_metrics = eval_slice.groupby("Solver_Name", observed=True)[
                ["RunTime", "Makespan", "Flowtime"]
            ].mean()
        else:
            avg_metrics = pd.DataFrame(
                np.nan,
                index=stats.index,
                columns=["RunTime", "Makespan", "Flowtime"],
            )
    else:
        avg_metrics = solved_df.groupby("Solver_Name", observed=True)[
            ["RunTime", "Makespan", "Flowtime"]
        ].mean()

    # 3. Combine and strictly reorder columns
    combined = avg_metrics.join(stats[["Success_Rate"]])
    combined.rename(
        columns={
            "RunTime": "Avg_RunTime",
            "Makespan": "Avg_Makespan",
            "Flowtime": "Avg_Flowtime",
        },
        inplace=True,
    )

    combined["Avg_RunTime"] = combined["Avg_RunTime"].round(4)
    combined["Avg_Makespan"] = combined["Avg_Makespan"].round(2)
    combined["Avg_Flowtime"] = combined["Avg_Flowtime"].round(2)

    col_order = ["Avg_RunTime", "Avg_Makespan", "Avg_Flowtime", "Success_Rate"]
    combined = combined[col_order]

    return combined.reset_index()


def analyze_results(
    results_file: str = "test3.csv", common_instances_only: bool = True
):
    """
    Performs compact tabular reporting (Avg_RunTime, Avg_Makespan, Avg_Flowtime, Success_Rate)
    for each individual map and across the entire dataset from 'test3.csv'.
    No plots or images are generated.
    """
    if not os.path.isfile(results_file):
        print(f"[ERROR] Input benchmark file missing: {results_file}")
        return

    # 1. LOAD AND RESHAPE DATA
    df_wide = pd.read_csv(results_file)
    df = reshape_test3_to_long(df_wide)

    # Ensure rigid categorical ordering
    df["Solver_Name"] = pd.Categorical(
        df["Solver_Name"], categories=ORDERED_SOLVERS, ordered=True
    )
    unique_maps = df["Map_File"].dropna().unique()

    mode_label = (
        "Common instances solved by all 6 solvers"
        if common_instances_only
        else "All solved instances per solver"
    )
    print(f"\n[INFO] Tabular Evaluation Mode: {mode_label}\n")

    # 2. COMPACT PERFORMANCE SUMMARY BY INDIVIDUAL MAP
    print("--- COMPACT PERFORMANCE SUMMARY BY MAP ---\n")
    for map_file in unique_maps:
        print(f"================ MAP: {map_file} ================")
        map_df = df[df["Map_File"] == map_file]
        compact_map_table = compute_compact_summary_table(
            map_df, common_instances_only=common_instances_only
        )
        print(compact_map_table.to_string(index=False))

    print("-----------------------------------------------\n")

    # 3. COMPACT GLOBAL PERFORMANCE SUMMARY (AVERAGE OVER ALL MAPS)
    print("--- COMPACT GLOBAL PERFORMANCE SUMMARY (ALL MAPS) ---\n")
    compact_global_table = compute_compact_summary_table(
        df, common_instances_only=common_instances_only
    )
    print(compact_global_table.to_string(index=False))
    print("\n-----------------------------------------------\n")


if __name__ == "__main__":
    print("==================================================")
    print("1. Running Agent Density Evaluation (test1.csv)")
    plot_agent_density("test1.csv")

    print("\n==================================================")
    print("2. Running Pivot Density Evaluation (test2.csv)")
    plot_pivot_density("test2.csv")

    print("\n==================================================")
    print("3. Running Tabular Benchmark Reports (test3.csv)")
    analyze_results("test3.csv", common_instances_only=False)

    print("\n[DONE] All analytical suites executed.")
