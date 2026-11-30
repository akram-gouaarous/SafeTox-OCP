"""Tests du TAF4 : python -m unittest test_evacuation"""
import math
import unittest

import evacuation as ev


class PetitesGrilles(unittest.TestCase):
    def test_ligne_droite(self):
        g = [[1, 1, 1, 4]]
        r = ev.dijkstra(g, (0, 0))
        self.assertEqual(r.chemin, [(0, 0), (0, 1), (0, 2), (0, 3)])
        self.assertAlmostEqual(r.longueur_m, 15)

    def test_contourne_obstacle(self):
        g = [[1, 2, 4],
             [1, 2, 1],
             [1, 1, 1]]
        r = ev.dijkstra(g, (0, 0), diagonals=False)
        self.assertEqual(len(r.chemin) - 1, 6)
        self.assertNotIn((0, 1), r.chemin)

    def test_pas_de_coupe_angle(self):
        g = [[1, 2],
             [2, 4]]
        self.assertFalse(ev.dijkstra(g, (0, 0)).trouve)

    def test_diagonale(self):
        g = [[1, 1], [1, 4]]
        r = ev.dijkstra(g, (0, 0))
        self.assertAlmostEqual(r.cout, math.sqrt(2))

    def test_sortie_la_plus_proche(self):
        g = [[4, 1, 1, 1, 1, 1, 4]]
        self.assertEqual(ev.dijkstra(g, (0, 2)).sortie, (0, 0))

    def test_depart_sur_obstacle(self):
        self.assertFalse(ev.dijkstra([[2, 4]], (0, 0)).trouve)

    def test_risque_fait_contourner(self):
        # deux couloirs : celui du haut est court mais exposé
        g = [[1, 1, 1, 1, 1],
             [1, 2, 2, 2, 4],
             [1, 1, 1, 1, 1]]
        src = ev.Source(0, 2, 100, 0.5)
        risk = ev.risk_grid(3, 5, src)
        court = ev.dijkstra(g, (1, 0), diagonals=False)
        sur = ev.dijkstra(g, (1, 0), risk=risk, lam=10, diagonals=False)
        self.assertIn((0, 2), court.chemin)
        self.assertIn((2, 2), sur.chemin)

    def test_seuil_bloque(self):
        g = [[1, 1, 4]]
        risk = [[0, 90, 0]]
        self.assertFalse(ev.dijkstra(g, (0, 0), risk=risk, block_threshold=75).trouve)
        self.assertTrue(ev.dijkstra(g, (0, 0), risk=risk, block_threshold=95).trouve)

    def test_lambda_zero_egal_distance(self):
        g = ev.load_matrix()
        risk = ev.risk_grid(len(g), len(g[0]), ev.Source(40, 63))
        a = ev.dijkstra(g, (60, 70))
        b = ev.dijkstra(g, (60, 70), risk=risk, lam=0)
        self.assertAlmostEqual(a.cout, b.cout)


class PlanOCP(unittest.TestCase):
    def test_matrice(self):
        g = ev.load_matrix()
        self.assertEqual((len(g), len(g[0])), (70, 80))
        self.assertEqual(len(ev.exits_of(g)), 2)

    def test_toutes_les_voies_atteignent_une_sortie(self):
        g = ev.load_matrix()
        for l in range(0, 70, 7):
            for c in range(0, 80, 7):
                if g[l][c] == ev.VOIE:
                    self.assertTrue(ev.dijkstra(g, (l, c)).trouve, (l, c))

    def test_risque_reduit_exposition(self):
        g = ev.load_matrix()
        risk = ev.risk_grid(70, 80, ev.Source(40, 63, 100, .08))
        court = ev.summarize(ev.dijkstra(g, (60, 70)).chemin, 0, risk, 0)
        sur = ev.dijkstra(g, (60, 70), risk=risk, lam=5, block_threshold=75)
        self.assertTrue(sur.trouve)
        self.assertLessEqual(sur.exposition, court.exposition)
        self.assertGreaterEqual(sur.longueur_m, court.longueur_m)


if __name__ == '__main__':
    unittest.main()
