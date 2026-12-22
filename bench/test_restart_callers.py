import unittest

if __package__:
    from .restart_callers import coverage
else:
    from restart_callers import coverage


class CallerTest(unittest.TestCase):
    def setUp(self):
        def node(identity, column, *children, script="1"):
            return dict(id=identity, children=children, callFrame=dict(
                scriptId=script, lineNumber=0, columnNumber=column))

        self.profile = dict(nodes=[
            node(1, 0, 2, 5), node(2, 1, 3, 4), node(3, 2),
            node(4, 1), node(5, 1, script="2")],
            samples=[2, 3, 4, 5], timeDeltas=[1000, 500, 500, 500])
        self.target = ("1", 0, 1)

    def test_boundaries_and_recursion(self):
        rows = coverage(self.profile, -1, iter([(0, 1), (1, 2)]), self.target)
        self.assertEqual(rows, [
            dict(total=2, direct=1, inclusive=2, callers={("1", 0, 0): 2}),
            dict(total=2, direct=1, inclusive=1, callers={self.target: 1})])

    def test_non_script_frame(self):
        self.profile['nodes'][0]['callFrame']['scriptId'] = '0'
        with self.assertRaises(ValueError):
            coverage(self.profile, 0, [], ('0', 0, 0))

    def test_missing_frame_and_mismatched_samples(self):
        with self.assertRaises(ValueError):
            coverage(self.profile, 0, [], ("2", 0, 99))
        self.profile["samples"].pop()
        with self.assertRaises(ValueError):
            coverage(self.profile, 0, [(0, 4)], self.target)
