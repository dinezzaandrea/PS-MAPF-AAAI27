"""Small regression cases for the solvability checker (stdlib unittest)."""
import unittest
from types import SimpleNamespace
import numpy as np
from feasibility import check_ps_mapf_feasibility


def instance(grid, tasked, untasked, pivots, stations):
    arr = np.array(grid, dtype=bool)
    return SimpleNamespace(map_data=SimpleNamespace(grid=arr, rows=arr.shape[0], columns=arr.shape[1]),
                           starts_tasked=tasked, starts_untasked=untasked,
                           all_starts=tasked + untasked, pivots=pivots, stations=stations)


class FeasibilityTests(unittest.TestCase):
    def test_pivot_free(self):
        self.assertTrue(check_ps_mapf_feasibility(instance([[0,0,0]], [], [(0,0)], [], [(0,2)])))

    def test_full_cycle(self):
        self.assertTrue(check_ps_mapf_feasibility(instance([[0,0],[0,0]], [(1,1)], [(0,0),(0,1),(1,0)], [(0,0)], [(0,0),(0,1),(1,0),(1,1)])))

    def test_station_placement_invariant(self):
        # Tasked agent already on the pivot; the untasked agent need not visit it.
        for stations in [[(0,0),(0,1)],[(0,1),(0,2)]]:
            self.assertTrue(check_ps_mapf_feasibility(instance([[0,0,0]], [(0,0)], [(0,1)], [(0,0)], stations)))

    def test_blocked_tasked_agent(self):
        self.assertFalse(check_ps_mapf_feasibility(instance([[0,0,0]], [(0,2)], [(0,1)], [(0,0)], [(0,1),(0,2)])))

    def test_clear_path(self):
        self.assertTrue(check_ps_mapf_feasibility(instance([[0,0,0]], [(0,2)], [], [(0,0)], [(0,0)])))

    def test_missing_pivot(self):
        self.assertFalse(check_ps_mapf_feasibility(instance([[0,0]], [(0,0)], [], [], [(0,1)])))

    def test_insufficient_stations(self):
        self.assertFalse(check_ps_mapf_feasibility(instance([[0,0]], [], [(0,0),(0,1)], [], [(0,1)])))

    def test_disconnected_components(self):
        self.assertFalse(check_ps_mapf_feasibility(instance([[0,1,0]], [(0,0)], [], [(0,2)], [(0,0)])))


if __name__ == '__main__':
    unittest.main()
