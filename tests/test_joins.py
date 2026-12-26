"""The join check has to find a gap that a person would see, and accept parts that meet."""

import unittest

import numpy as np
import trimesh

import support  # noqa: F401 - it lets the tests find the tools
import joins


def pipe(top):
    """A pipe 72 mm wide that ends at this height."""
    c = trimesh.creation.cylinder(0.036, 1.0, sections=18)
    c.apply_translation([0, 0, top - 0.5])
    return c.triangles


GUTTER = trimesh.creation.box(bounds=[[-0.06, -1, 0], [0.06, 1, 0.05]]).triangles
RULE = [{"piece": "pipe", "meets": "gutter"}]


class Joins(unittest.TestCase):
    def test_a_pipe_that_reaches_into_its_gutter_passes(self):
        self.assertEqual(joins.find_broken_joins({"pipe": pipe(0.02), "gutter": GUTTER}, RULE), [])

    def test_the_gap_that_once_got_into_a_film_is_found(self):
        """The first store corner had a downpipe that stopped 22 mm below its gutter. People saw it, the checks did not."""
        found = joins.find_broken_joins({"pipe": pipe(-0.022), "gutter": GUTTER}, RULE)
        self.assertEqual(len(found), 1)
        self.assertIn("22 mm", found[0])

    def test_a_far_gap_is_found_too(self):
        self.assertIn("more than 50 mm", joins.find_broken_joins({"pipe": pipe(-3), "gutter": GUTTER}, RULE)[0])

    def test_a_rail_needs_both_of_its_posts(self):
        posts = {
            f"post {i}": trimesh.creation.box(bounds=[[x - 0.1, -0.1, 0], [x + 0.1, 0.1, 1.2]]).triangles for i, x in enumerate((0, 2))
        }
        rule = [{"piece": "rail", "meets": "post *", "at_least": 2}]
        whole = trimesh.creation.box(bounds=[[-0.05, -0.02, 0.5], [2.05, 0.02, 0.6]]).triangles
        short = trimesh.creation.box(bounds=[[-0.05, -0.02, 0.5], [1.6, 0.02, 0.6]]).triangles
        self.assertEqual(joins.find_broken_joins({**posts, "rail": whole}, rule), [])
        self.assertEqual(len(joins.find_broken_joins({**posts, "rail": short}, rule)), 1)

    def test_a_rule_that_fits_nothing_fails_instead_of_passing_silently(self):
        self.assertEqual(len(joins.find_broken_joins({"gutter": GUTTER}, RULE)), 1)

    def test_large_triangles_do_not_hide_a_gap(self):
        ground = np.array([[[-200, -200, 0], [200, -200, 0], [200, 200, 0]], [[-200, -200, 0], [200, 200, 0], [-200, 200, 0]]], float)
        hovering = trimesh.creation.box(bounds=[[-0.1, -0.1, 0.03], [0.1, 0.1, 1]]).triangles
        self.assertEqual(len(joins.find_broken_joins({"post": hovering, "ground": ground}, [{"piece": "post", "meets": "ground"}])), 1)

    def test_a_post_on_a_wide_field_of_two_triangles_stands_on_it(self):
        ground = np.array([[[-25, -25, 0], [25, -25, 0], [25, 25, 0]], [[-25, -25, 0], [25, 25, 0], [-25, 25, 0]]], float)
        posts = {
            f"post {x} {y}": trimesh.creation.box(bounds=[[x, y, 0], [x + 0.05, y + 0.05, 1]]).triangles for x in (-9, 3) for y in (-7, 5)
        }
        self.assertEqual(joins.find_broken_joins({**posts, "ground": ground}, [{"piece": "post *", "meets": "ground"}]), [])


if __name__ == "__main__":
    unittest.main()
