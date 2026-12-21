import unittest

from check_backend import validate, validate_scene


def scene():
    return {"rows": [dict(spec=spec, lit=2000, different=4, meanError=.001,
                          batches=[1, 4, 3, 6, 5, 2, 7])
                     for spec in [[1280, 720, 960], [1920, 1080, 4800]]]}


class BackendTests(unittest.TestCase):
    def test_pixel(self):
        for green in (127, 128):
            validate({"pixel": [64, green, 255, 255]})
        for invalid in (None, {}, {"pixel": [0, 0, 0, 0]}):
            with self.assertRaises(ValueError):
                validate(invalid)

    def test_scene(self):
        self.assertEqual(validate_scene(scene(), True)["rows"][0]["median_ms"], 4)

    def test_invalid_scene(self):
        for key, value in (("lit", 0), ("different", 15000), ("meanError", 2),
                           ("spec", [1, 1, 1]), ("batches", [float("nan")]*7)):
            data = scene()
            data["rows"][0][key] = value
            with self.assertRaises(ValueError):
                validate_scene(data, True)


if __name__ == "__main__":
    unittest.main()
