"""Unit tests for the clean-room Parley Theme Visualizer (stdlib only)."""

import tempfile
import unittest
from pathlib import Path

import install
from visualizer import fixtures
from visualizer.asar_client import ClientAssets
from visualizer.server import ThemeState, available_textures, generate_sample_wallpaper_png


class VisualizerFixturesTests(unittest.TestCase):
    def test_projects_and_threads_align(self):
        projects = fixtures.build_projects()
        project_ids = {p["id"] for p in projects}
        shells, projections = fixtures.build_threads_and_projections()

        self.assertGreaterEqual(len(projects), 3)
        self.assertEqual(len(shells), len(projections))
        for shell in shells:
            self.assertIn(shell["projectId"], project_ids)
            self.assertIn(shell["id"], projections)
            proj = projections[shell["id"]]
            self.assertEqual(proj["thread"]["id"], shell["id"])
            self.assertEqual(len(proj["turnItems"]), len(proj["visibleTurnItems"]))

    def test_fixtures_cover_key_parley_states(self):
        shells, projections = fixtures.build_threads_and_projections()
        all_types = {
            item["type"]
            for proj in projections.values()
            for item in proj["turnItems"]
        }
        for expected in ("user_message", "assistant_message", "reasoning", "file_change", "command_execution", "file_search", "error"):
            self.assertIn(expected, all_types)
        statuses = {s["status"] for s in shells}
        self.assertIn("running", statuses)
        self.assertIn("completed", statuses)
        self.assertIn("failed", statuses)


class ThemeStateTests(unittest.TestCase):
    def test_builds_default_auto_and_wallpaper_variants(self):
        state = ThemeState(palette="solarized-dark", texture="topographic")
        self.assertEqual(state.built_theme["appearance"], "dark")
        self.assertLessEqual(len(state.built_theme["css"]), install.CSS_LIMIT)
        self.assertNotIn("variants", state.built_theme)

        state.update({"palette": "catppuccin-mocha", "auto": True, "texture": "topographic"})
        self.assertIn("variants", state.built_theme)
        self.assertIn("light", state.built_theme["variants"])
        self.assertLessEqual(len(state.built_theme["css"]), install.CSS_LIMIT)

        state.update({"texture": "wallpaper", "auto": False})
        self.assertIn("background", state.built_theme)
        self.assertIn("--theme-background-image", state.built_theme["css"])

    def test_available_textures_and_sample_wallpaper_png(self):
        tex_ids = {t["id"] for t in available_textures()}
        self.assertTrue({"plain", "topographic", "grain", "plus", "wallpaper"}.issubset(tex_ids))
        png = generate_sample_wallpaper_png(64, 40)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(png.endswith(b"IEND\xaeB`\x82"))


class ClientAssetsTests(unittest.TestCase):
    def test_directory_assets_and_traversal_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<html>ok</html>", encoding="utf-8")
            (root / "assets").mkdir()
            (root / "assets" / "app.js").write_text("console.log(1);", encoding="utf-8")

            client = ClientAssets(client_dir=root)
            body, mime = client.read("/assets/app.js")
            self.assertEqual(body, b"console.log(1);")
            self.assertIn("javascript", mime)
            self.assertIsNone(client.read("/../etc/passwd"))
            self.assertIsNone(client.read("/missing.js"))


if __name__ == "__main__":
    unittest.main()
