"""The light check measures the shade, and tells a scene with indirect light from one without."""

import unittest

import numpy as np

import support  # noqa: F401 - it lets the tests find the tools
import light_check


class Light(unittest.TestCase):
    UNLIT = np.array([[0.04, 0.05], [0.8, 0.9]])  # a wall in shade, and a street in the sun

    def test_brighter_shade_counts_and_brighter_sun_does_not(self):
        self.assertAlmostEqual(light_check.gain_in_shade(np.array([[0.08, 0.10], [0.8, 0.9]]), self.UNLIT), 2)
        self.assertAlmostEqual(light_check.gain_in_shade(np.array([[0.04, 0.05], [1.0, 1.0]]), self.UNLIT), 1)


if __name__ == "__main__":
    unittest.main()
