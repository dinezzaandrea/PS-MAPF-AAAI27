#!/usr/bin/env python3
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
from matplotlib import animation
import matplotlib.patheffects as pe

# ==========================================
# COLOR PALETTE
# ==========================================
COLOR_TASKED = 'dodgerblue'     # Agents that have yet to pass through a Pivot
COLOR_TASKED_DONE = 'darkviolet'# Agents that have already passed through a Pivot
COLOR_UNTASKED = 'darkorange'   # Agents heading directly to the Station
COLOR_PIVOT = 'mediumorchid'    # Pivot locations
COLOR_STATION = 'mediumseagreen'# Station locations
COLOR_OBSTACLE = 'dimgray'      # Grid obstacles

class Animation:
    def __init__(self, instance, paths):
        """
        Initializes the interactive animation for the PS-MAPF execution pipeline.

        Args:
            instance (Instance): The loaded scenario and map object.
            paths (list): Evaluated paths for all agents from the solver.
        """
        self.grid = instance.map_data.grid
        self.rows = instance.map_data.rows
        self.cols = instance.map_data.columns

        self.paths = paths if paths else []
        self.num_tasked = len(instance.starts_tasked)
        self.num_untasked = len(instance.starts_untasked)

        self.T = max(len(p) - 1 for p in self.paths) if self.paths else 0

        aspect = self.cols / self.rows
        self.fig = plt.figure(frameon=False, figsize=(4 * aspect, 4))
        self.ax = self.fig.add_subplot(111, aspect='equal')
        self.fig.subplots_adjust(left=0, right=1, bottom=0, top=1, wspace=None, hspace=None)

        self.patches = []
        self.artists = []
        self.agents = dict()
        self.agent_names = dict()

        # --- PRECOMPUTE PIVOT VISIT TIMES ---
        # Save the timestep when the tasked agent visits the pivot in a dictionary
        self.pivots_set = set(instance.pivots)
        self.pivot_times = {}
        for i in range(self.num_tasked):
            self.pivot_times[i] = -1
            if len(self.paths) > i and self.paths[i]:
                for t_idx, node in enumerate(self.paths[i]):
                    if tuple(node) in self.pivots_set:
                        self.pivot_times[i] = t_idx
                        break

        # --- GRID & BOUNDARIES SETUP ---
        x_min, y_min = -0.5, -0.5
        x_max, y_max = self.cols - 0.5, self.rows - 0.5

        plt.xlim(x_min, x_max)
        plt.ylim(y_min, y_max)
        self.ax.invert_yaxis()

        self.patches.append(Rectangle((x_min, y_min), x_max - x_min, y_max - y_min, facecolor='none', edgecolor='gray'))
        for r in range(self.rows):
            for c in range(self.cols):
                if self.grid[r][c]:
                    self.patches.append(Rectangle((c - 0.5, r - 0.5), 1, 1, facecolor=COLOR_OBSTACLE, edgecolor='gray'))

        # --- PS-MAPF TOPOLOGY: STATIONS & PIVOTS ---
        for (r, c) in instance.stations:
            self.patches.append(Rectangle((c - 0.35, r - 0.35), 0.7, 0.7, facecolor=COLOR_STATION,
                                          edgecolor='black', alpha=0.5, zorder=1))
        for (r, c) in instance.pivots:
            self.patches.append(Rectangle((c - 0.35, r - 0.35), 0.7, 0.7, facecolor=COLOR_PIVOT,
                                          edgecolor='black', alpha=0.5, zorder=1))

        # --- AGENTS SETUP ---
        # Dynamic font size calculation to prevent overflow
        dynamic_fontsize = max(6, 14 - (max(self.cols, self.rows) // 10))
        agent_radius = 0.35

        for i, path in enumerate(self.paths):
            if not path:
                continue

            r_start, c_start = path[0]
            is_tasked = i < self.num_tasked

            # Determine initial color
            if is_tasked:
                # If the agent spawns directly on the pivot (time 0), immediately assign the 'DONE' color
                color = COLOR_TASKED_DONE if self.pivot_times.get(i, -1) == 0 else COLOR_TASKED
            else:
                color = COLOR_UNTASKED

            self.agents[i] = Circle((c_start, r_start), agent_radius, facecolor=color, edgecolor='black', zorder=3)
            self.agents[i].original_face_color = color
            self.patches.append(self.agents[i])

            # Text: The base color of the number matches the circle, the white border creates contrast
            self.agent_names[i] = self.ax.text(c_start, r_start, str(i),
                                               color=color,
                                               fontsize=dynamic_fontsize, fontweight='bold',
                                               ha='center', va='center', zorder=4,
                                               path_effects=[pe.withStroke(linewidth=2, foreground='white')])
            self.artists.append(self.agent_names[i])

        self.animation = animation.FuncAnimation(self.fig, self.animate_func,
                                                 init_func=self.init_func,
                                                 frames=int(self.T + 1) * 10,
                                                 interval=100,
                                                 blit=True)

    def save(self, file_name, speed=1):
        self.animation.save(
            file_name,
            fps=10 * speed,
            dpi=200,
            savefig_kwargs={"pad_inches": 0, "bbox_inches": "tight"})

    @staticmethod
    def show():
        plt.show()

    def init_func(self):
        for p in self.patches:
            self.ax.add_patch(p)
        for a in self.artists:
            self.ax.add_artist(a)
        return self.patches + self.artists

    def animate_func(self, t):
        current_time = t / 10.0

        # Temporary array for vectorized position optimization
        positions = np.zeros((len(self.agents), 2))
        idx_to_agent = {}

        for k, path in enumerate(self.paths):
            if not path:
                continue

            pos = self.get_state(current_time, path)

            # --- DYNAMIC COLOR UPDATING ---
            if k < self.num_tasked:
                p_time = self.pivot_times.get(k, -1)
                # If it's a tasked agent and the current time has reached or passed the pivot time
                if p_time != -1 and current_time >= p_time:
                    current_color = COLOR_TASKED_DONE
                else:
                    current_color = COLOR_TASKED
            else:
                current_color = COLOR_UNTASKED

            # Update metadata and on-screen color (for both the circle and the number)
            self.agents[k].original_face_color = current_color
            self.agents[k].set_facecolor(current_color)
            self.agent_names[k].set_color(current_color)

            # Update positions
            self.agents[k].center = (pos[1], pos[0])
            self.agent_names[k].set_position((pos[1], pos[0]))

            positions[k] = [pos[1], pos[0]]
            idx_to_agent[k] = k

        # --- OPTIMIZATION: Vectorized Collision Check (O(1) in C) ---
        if len(positions) > 1:
            diff = positions[:, np.newaxis, :] - positions[np.newaxis, :, :]
            dist_sq = np.sum(diff**2, axis=-1)
            np.fill_diagonal(dist_sq, np.inf)

            collisions = np.argwhere(dist_sq < 0.49)

            already_warned = set()
            for i, j in collisions:
                if (i, j) not in already_warned and (j, i) not in already_warned:
                    agent_i = idx_to_agent[i]
                    agent_j = idx_to_agent[j]
                    self.agents[agent_i].set_facecolor('red')
                    self.agents[agent_j].set_facecolor('red')
                    print(f"[GUI WARNING] Collision visually detected ({agent_i}, {agent_j}) at time {current_time:.1f}")
                    already_warned.add((i, j))

        return self.patches + self.artists

    @staticmethod
    def get_state(t, path):
        idx = int(t)
        if idx < 0:
            return np.array(path[0])
        elif idx >= len(path) - 1:
            return np.array(path[-1])
        else:
            pos_last = np.array(path[idx])
            pos_next = np.array(path[idx + 1])
            frac = t - idx
            return pos_last + (pos_next - pos_last) * frac
