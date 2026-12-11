#!/usr/bin/python
from pathlib import Path
import numpy as np

class Map:
    def __init__(self, map_path):
        """
        Manages the loading, parsing, and visualization of the grid map.

        Args:
            map_path (str or Path): The file path to the .map file.
        """
        self.path = Path(map_path)
        self.name = self.path.name

        self.grid = None
        self.rows = 0
        self.columns = 0

        self._load_map()

    def _load_map(self):
        """
        Reads the .map file and constructs a native NumPy boolean grid.
        True represents an obstacle, False represents a free cell.
        """
        if not self.path.is_file():
            raise FileNotFoundError(f"Map '{self.path}': file not found.")

        # Use an iterator to save RAM on massive map files
        with open(self.path, 'r') as f:
            first_line = f.readline()

            # Determine format
            if "type" in first_line:
                # MovingAI format
                self.rows = int(f.readline().split()[1])
                self.columns = int(f.readline().split()[1])
                f.readline() # Skip the "map" keyword line
            else:
                # Basic format
                self.rows, self.columns = [int(x) for x in first_line.split()]

            # Build the grid using fast list comprehension
            grid_data = []
            for line in f:
                stripped = line.strip()
                if not stripped:
                    continue

                # Directly map characters to boolean values
                row = [cell in ['@', 'T', 'O'] for cell in stripped]
                grid_data.append(row)

        # Convert to a contiguous 2D NumPy array for O(1) performance in solvers
        self.grid = np.array(grid_data, dtype=bool)

    def print_locations(self, title, locations):
        """
        Prints the map grid to the console, overlaying specific locations.
        Optimized to avoid string concatenation bottlenecks.

        Args:
            title (str): Header text.
            locations (list of tuples): Coordinates to display.
        """
        print(f'\n--- {title} ---')

        starts_map = np.full((self.rows, self.columns), -1, dtype=np.int32)
        for i, (r, c) in enumerate(locations):
            starts_map[r, c] = i

        # Build output using a list (significantly faster than += string concatenation)
        output = []
        for r in range(self.rows):
            row_chars = []
            for c in range(self.columns):
                val = starts_map[r, c]
                if val >= 0:
                    row_chars.append(str(val))
                elif self.grid[r, c]:
                    row_chars.append('@')
                else:
                    row_chars.append('.')
            output.append(' '.join(row_chars))

        print('\n'.join(output))


class Instance:
    def __init__(self, map_dir, scen_file, codes_t=None, codes_u=None):
        """
        Parses the scenario file, extracts agents, and loads the Map.

        Args:
            map_dir (str): Directory containing the map files.
            scen_file (str): Path to the scenario file.
            codes_t (list): Identifiers for 'tasked' agents. Default ['1'].
            codes_u (list): Identifiers for 'untasked' agents. Default ['0'].
        """
        self.map_dir = Path(map_dir)
        self.map_filename = None
        self.map_data = None
        self.scen_file = Path(scen_file)

        # Use SETS instead of LISTS for O(1) lookup speed during parsing
        self.codes_t = set(str(c) for c in codes_t) if codes_t else {'1'}
        self.codes_u = set(str(c) for c in codes_u) if codes_u else {'0'}

        self.starts_tasked = []
        self.starts_untasked = []
        self.stations = []
        self.pivots = []

        self._load_instance()

    def _load_instance(self):
        """
        Streams the .scen file (avoiding full RAM load) and populates coordinates.
        """
        if not self.scen_file.is_file():
            raise FileNotFoundError(f"Scenario '{self.scen_file}': file not found.")

        with open(self.scen_file, 'r') as f:
            # Skip the version header
            next(f)

            # Process file line by line lazily
            for line in f:
                parts = line.split()
                if len(parts) < 8:
                    continue

                current_code = parts[0]
                is_tasked = current_code in self.codes_t
                is_untasked = current_code in self.codes_u

                if not (is_tasked or is_untasked):
                    continue

                # --- CONSISTENCY CHECK ---
                map_name_in_line = parts[1]
                if self.map_filename is None:
                    self.map_filename = map_name_in_line
                elif self.map_filename != map_name_in_line:
                    raise ValueError(
                        f"Consistency Error in '{self.scen_file}': "
                        f"Expected map '{self.map_filename}', but found '{map_name_in_line}'."
                    )

                start_col, start_row = int(parts[4]), int(parts[5])
                goal_col, goal_row = int(parts[6]), int(parts[7])

                # 1. Parse Stations (Anonymous Goals)
                if goal_col != -1 and goal_row != -1:
                    self.stations.append((goal_row, goal_col))

                # 2. Parse Starts and Pivots
                if start_col != -1 and start_row != -1:
                    start_coord = (start_row, start_col)

                    # Pivot criteria: valid start, but -1 -1 goal
                    if goal_col == -1 and goal_row == -1:
                        self.pivots.append(start_coord)
                    else:
                        if is_tasked:
                            self.starts_tasked.append(start_coord)
                        elif is_untasked:
                            self.starts_untasked.append(start_coord)

        if self.map_filename:
            map_path = self.map_dir / self.map_filename
            self.map_data = Map(map_path)
        else:
            raise ValueError("No map name found in the scenario file (or no agents matched the codes).")

    @property
    def all_starts(self):
        """
        Returns the combined list of all starting positions (tasked + untasked).
        Note: Pivots are excluded from this specific list.
        """
        return self.starts_tasked + self.starts_untasked

    def print_instance(self):
        """Helper method to visually print all categories on the loaded grid map."""
        if not self.map_data:
            print("Warning: No map data loaded to print.")
            return

        print(f"=== Loaded Map: {self.map_data.name} ===")
        self.map_data.print_locations("Tasked Locations", self.starts_tasked)
        self.map_data.print_locations("Untasked Locations", self.starts_untasked)
        self.map_data.print_locations("Pivot Locations", self.pivots)
        self.map_data.print_locations("Station Locations", self.stations)
