import unittest
from unittest.mock import patch

from check_metal import gpu_info, probe, verify


class MetalPath(unittest.TestCase):
    def setUp(self):
        self.attrs = dict(displayType="ANGLE_METAL", skiaBackendType="GraphiteDawnMetal")
        self.status = dict(gpu_compositing="enabled", webgl="enabled", rasterization="enabled")
        self.gpu = dict(auxAttributes=self.attrs, featureStatus=self.status)
        self.pixel = dict(renderer="ANGLE Metal Renderer", pixel=[64, 128, 255, 255])

    def test_raster(self):
        self.assertEqual(verify(self.gpu, self.pixel, False)["rasterization"], "enabled")
        with self.assertRaises(ValueError):
            verify(self.gpu, self.pixel, True)
        self.status["rasterization"] = "disabled_software"
        self.assertEqual(verify(self.gpu, self.pixel, True)["angle"], "ANGLE_METAL")

    def test_reject_fallback(self):
        for obj in (self.attrs, self.status, self.pixel):
            for field in obj:
                with self.subTest(field=field), patch.dict(obj, {field: "disabled"}):
                    with self.assertRaises(ValueError):
                        verify(self.gpu, self.pixel, False)

    def test_missing_fields(self):
        for gpu in (None, {}, dict(self.gpu, featureStatus=None), dict(self.gpu, auxAttributes=None)):
            with self.assertRaises(ValueError):
                verify(gpu, self.pixel, False)
        with self.assertRaises(ValueError):
            verify(self.gpu, dict(self.pixel, renderer=None), False)

    @patch("check_metal.orbit_session")
    @patch("check_metal.gpu_info")
    @patch("check_metal.validate_scene")
    def test_fallback_during_draw(self, scene, info, session):
        call = session.return_value.__enter__.return_value
        call.side_effect = [{"result": {"value": self.pixel}}, {"result": {"value": {}}}]
        info.side_effect = [self.gpu, dict(self.gpu, featureStatus={})]
        with self.assertRaises(ValueError):
            probe(False)
        scene.assert_called_once()
        call.side_effect = [{"result": {}}]
        with self.assertRaises(RuntimeError):
            probe(False)

    @patch("check_metal.websocket.create_connection")
    @patch("check_metal.urlopen")
    def test_browser_target(self, request, connect):
        request.return_value.__enter__.return_value.read.return_value = (
            b'{"webSocketDebuggerUrl":"ws://127.0.0.1:1234/devtools/browser/test"}')
        with self.assertRaises(ValueError):
            gpu_info(1235)
        connect.assert_not_called()
        ws = connect.return_value
        ws.recv.side_effect = ['{"method":"event"}', '{"id":1,"result":{"gpu":{"ok":true}}}']
        self.assertEqual(gpu_info(1234), {"ok": True})
        ws.close.assert_called_once()
