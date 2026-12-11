#!/usr/bin/python
"""
Base Solver Module for Pivot-Station Multi-Agent Path Finding (PS-MAPF).

This module defines the abstract base class that all routing engines
(Optimal, Independent, Prioritized, etc.) must inherit from to maintain
interface consistency across the execution pipeline.
"""

from abc import ABC, abstractmethod
import numpy as np

class BaseSolver(ABC):
    def __init__(self, instance):
        """
        Initializes the base solver with the problem instance context.

        Args:
            instance (Instance): The loaded scenario and map representation.
        """
        self.instance = instance
        self.map_data = instance.map_data

        # Shortcuts for quick access inside individual solver logic
        # self.grid is now a highly optimized NumPy boolean array
        self.grid = self.map_data.grid
        self.rows = self.map_data.rows
        self.columns = self.map_data.columns

    @abstractmethod
    def find_solution(self, options=None):
        """
        Abstract method to execute the pathfinding algorithm.
        Must be overridden by all concrete solver subclasses.

        Args:
            options (list, optional): Tuning options or heuristics (e.g., ordering).

        Returns:
            tuple: (paths, exec_time)
                - paths (list of lists of tuples): A sequence of (row, col)
                  coordinates for each agent, or None if no solution is found.
                - exec_time (float): Total execution time of the solver in seconds.
        """
        pass
