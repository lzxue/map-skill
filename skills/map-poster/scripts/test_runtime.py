"""Offline regression tests; run with the prepared Skill interpreter."""
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import pmtiles
import setup_env
import tiles


class RuntimeTests(unittest.TestCase):
    def test_environment(self):
        import sys
        self.assertIsNotNone(setup_env.inspect(sys.executable))

    def test_missing_compression_is_not_swallowed(self):
        original = builtins.__import__
        def blocked(name, *args, **kwargs):
            if name in ("brotli", "zstandard"):
                raise ImportError(name)
            return original(name, *args, **kwargs)
        with patch("builtins.__import__", side_effect=blocked):
            for kind in (pmtiles.COMP_BROTLI, pmtiles.COMP_ZSTD):
                with self.assertRaises(pmtiles.MissingCompressionDependency):
                    pmtiles._decompress(b"test", kind)
        with patch.object(tiles, "archive", side_effect=pmtiles.MissingCompressionDependency("missing")):
            with self.assertRaises(pmtiles.MissingCompressionDependency):
                tiles.fetch_many("pmtiles", [(1, 0, 0)], workers=1)

    def test_fallback_and_no_cache(self):
        good = Mock()
        good.get_tile.return_value = b"tile"
        with patch.object(tiles, "archive", side_effect=[RuntimeError("network"), good]) as archive:
            self.assertEqual(tiles.fetch("pmtiles", 1, 0, 0, use_cache=False), b"tile")
            self.assertFalse(archive.call_args.kwargs["use_cache"])

    def test_network_failure_and_partial_warning(self):
        with patch.object(tiles, "fetch", side_effect=RuntimeError("network unavailable")):
            with self.assertRaisesRegex(RuntimeError, "network unavailable"):
                tiles.fetch_many("pmtiles", [(1, 0, 0)], workers=1)
        with patch.object(tiles, "fetch", side_effect=[b"tile", RuntimeError("network unavailable")]):
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                blobs = tiles.fetch_many("pmtiles", [(1, 0, 0), (1, 1, 0)], workers=1)
            self.assertEqual(len(blobs), 1)
            self.assertIn("地图可能不完整", output.getvalue())

    def test_configuration_and_cache_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "sources.json"
            config.write_text(json.dumps({"pmtiles": {"pmtiles_url": "https://example.test/a.pmtiles"}}))
            with patch.dict(os.environ, {"MAP_POSTER_SOURCES": str(config)}), \
                 patch.dict(tiles.SOURCES["pmtiles"], tiles.SOURCES["pmtiles"].copy()):
                tiles._configure_sources()
                self.assertEqual(tiles.pmtiles_urls("pmtiles"), ["https://example.test/a.pmtiles"])
            with patch.dict(tiles.SOURCES["versatiles"], tiles.SOURCES["versatiles"].copy()):
                old = tiles._cache_path("versatiles", 1, 0, 0)
                tiles.SOURCES["versatiles"]["template"] = "https://example.test/{z}/{x}/{y}"
                self.assertNotEqual(old, tiles._cache_path("versatiles", 1, 0, 0))
            config.write_text(json.dumps({"pmtiles": {"pmtiles_url": "file:///bad"}}))
            with patch.dict(os.environ, {"MAP_POSTER_SOURCES": str(config)}):
                with self.assertRaises(ValueError):
                    tiles._configure_sources()

    def test_range_server_cannot_trigger_full_download(self):
        archive = pmtiles.Archive.__new__(pmtiles.Archive)
        archive.url = "https://example.test/archive"
        response = Mock()
        response.status = 200
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch.object(pmtiles.urllib.request, "urlopen", return_value=response), \
             patch.object(pmtiles.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "HTTP Range"):
                archive._range(0, 127)
            response.read.assert_not_called()

    def test_label_free_four_connectivity(self):
        import numpy as np
        from draw import _label_free
        free = np.zeros((7, 7), dtype=bool)
        free[0:2, 0:2] = True
        free[3:5, 3:5] = True
        free[6, 6] = True          # 独立小点，不和方块连通
        labels, ncomp, runs = _label_free(free)
        self.assertEqual(ncomp, 3)
        self.assertEqual(int(labels[0, 0]), int(labels[1, 1]))
        self.assertNotEqual(int(labels[0, 0]), int(labels[3, 3]))
        self.assertGreater(int(labels[6, 6]), 0)
        self.assertEqual(int(labels[2, 6]), 0)

    def test_street_fill_render(self):
        import draw
        import source
        import themes
        from PIL import Image
        scene = source.Scene((-2000, -2000, 2000, 2000))
        scene.roads = []
        for i in (-1000, 0, 1000):
            scene.roads.append(("primary", [(i, -2000), (i, 2000)]))
            scene.roads.append(("primary", [(-2000, i), (2000, i)]))
        theme = themes.get("blocks")
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "blocks.png")
            draw.render(scene, theme,
                        draw.Layout(fig_w=2, fig_h=2, dpi=100, radius=2000,
                                    style="block", text_ratio=0.0),
                        (0, 0), path)
            with Image.open(path) as image:
                image = image.convert("RGB")
                palette = {tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
                           for c in theme["building_cmap"]}
                colors = image.getcolors(image.width * image.height) or []
                # 街区内部应出现调色板里的颜色，而不是只有纸色和道路
                hit = any(tuple(rgb) in palette for _, rgb in colors)
                self.assertTrue(hit)

    def test_offline_render(self):
        import draw
        import source
        import themes
        from PIL import Image
        scene = source.Scene((-1000, -1000, 1000, 1000))
        scene.roads = [("primary", [(-900, -500), (900, 500)]),
                       ("residential", [(-500, 900), (500, -900)])]
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "smoke.png")
            draw.render(scene, themes.get("mp_modern"),
                        draw.Layout(fig_w=2, fig_h=2, dpi=80, radius=1000),
                        (0, 0), path, title="TEST", subtitle="OFFLINE FIXTURE")
            with Image.open(path) as image:
                self.assertGreater(image.width, 100)
                self.assertGreater(image.height, 100)


if __name__ == "__main__":
    unittest.main()
