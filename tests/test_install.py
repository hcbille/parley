#!/usr/bin/env python3
"""Unit tests for Parley's installer, palettes, textures, and CSS generation.

Run with:
    python3 -m unittest discover -s tests -v
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import install


def _load_make_textures():
    path = os.path.join(REPO_ROOT, "theme", "textures", "make-textures.py")
    spec = importlib.util.spec_from_file_location("make_textures_mod", path)
    # Don't re-run top-level file generation on import: inspect functions directly if needed.
    return path


def _strip_css_strings_and_comments(css):
    return install._STRING_OR_COMMENT.sub(
        lambda m: "" if m.group(0).startswith("/*") else '""', css
    )


class ColourAndContrastTests(unittest.TestCase):
    def test_mix_endpoints_and_midpoint(self):
        self.assertEqual(install.mix("#000000", 0, "#ffffff"), "#ffffff")
        self.assertEqual(install.mix("#000000", 100, "#ffffff"), "#000000")
        self.assertEqual(install.mix("#000000", 50, "#ffffff"), "#808080")

    def test_contrast_ratio_black_white(self):
        self.assertAlmostEqual(install.contrast_ratio("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(install.contrast_ratio("#123456", "#123456"), 1.0, places=2)

    def test_resolve_mix_and_contrast(self):
        known = {"bg": "#002b36", "bright": "#fdf6e3", "accent": "#2aa198", "dark": "#101010"}
        self.assertEqual(install.resolve("mix(bg 50%, bright)", known), "#7e908c")
        self.assertEqual(install.resolve("contrast(accent, bg, bright)", known), "#002b36")
        self.assertEqual(install.resolve("contrast(dark, bg, bright)", known), "#fdf6e3")
        # Nested expression inside contrast()
        self.assertEqual(install.resolve("contrast(mix(bg 90%, bright), bg, bright)", known), "#fdf6e3")
        with self.assertRaises(ValueError):
            install.resolve("nonexistent", known)

    def test_all_palettes_resolve_and_meet_wcag_targets(self):
        palettes = install.load_palettes()
        self.assertGreaterEqual(len(palettes), 16)
        for pid, p in palettes.items():
            with self.subTest(palette=pid):
                colours, name, appearance = install.palette_colours(pid)
                self.assertIn(appearance, ("dark", "light"))
                self.assertTrue(name)
                roles = install.role_colours(colours)
                c = roles["colors"]
                # Every colour role resolves to #rrggbb
                for rk, rv in c.items():
                    self.assertTrue(install.is_hex(rv), f"{pid}.{rk}={rv!r}")
                # User bubble text meets WCAG AA (>= 4.5:1) against messageSurface
                me_cr = install.contrast_ratio(c["messageForeground"], c["messageSurface"])
                self.assertGreaterEqual(me_cr, 4.5, f"{pid} messageForeground contrast {me_cr:.2f}")
                # Sidebar is tonally distinct from background
                self.assertNotEqual(colours["sidebar"], colours["background"], f"{pid} sidebar == background")
                # Composer placeholder meets >= 3.0:1 against surface
                ph_cr = install.contrast_ratio(c["placeholder"], c["surface"])
                self.assertGreaterEqual(ph_cr, 3.0, f"{pid} placeholder/surface contrast {ph_cr:.2f}")
                # Paired palettes are symmetric and opposite appearance
                if p.get("pair"):
                    other = palettes[p["pair"]]
                    self.assertEqual(other.get("pair"), pid)
                    self.assertNotEqual(other["appearance"], appearance)

    def test_custom_dark_accent_auto_contrasts_button_foreground(self):
        colours, _, _ = install.palette_colours("solarized-dark", accent="#101820")
        roles = install.role_colours(colours)
        self.assertEqual(roles["colors"]["accentForeground"], colours["bright"])
        self.assertGreater(install.contrast_ratio(roles["colors"]["accentForeground"], "#101820"), 12.0)

    def test_normalize_palette_case_and_display_name(self):
        palettes = install.load_palettes()
        self.assertEqual(install.normalize_palette("Nord", palettes), "nord")
        self.assertEqual(install.normalize_palette("Nord Light", palettes), "nord-light")
        self.assertEqual(install.normalize_palette("Dracula Alucard", palettes), "dracula-alucard")
        self.assertEqual(install.normalize_palette("One Light", palettes), "one-light")
        self.assertEqual(install.normalize_palette("Solarized Dark", palettes), "solarized-dark")
        self.assertEqual(install.normalize_palette("Rose Pine", palettes), "rose-pine")
        self.assertEqual(install.normalize_palette("Rosé Pine Dawn", palettes), "rose-pine-dawn")
        self.assertEqual(install.normalize_palette("catppuccin latte", palettes), "catppuccin-latte")
        with self.assertRaises(SystemExit):
            install.normalize_palette("nonexistent-palette", palettes)

    def test_parse_colours_validation(self):
        parsed = install.parse_colours(["background=#123", "me-text=#ABCDEF"])
        self.assertEqual(parsed, {"background": "#112233", "me-text": "#abcdef"})
        with self.assertRaises(SystemExit):
            install.parse_colours(["badslot=#112233"])
        with self.assertRaises(SystemExit):
            install.parse_colours(["background=nothex"])


class CssBuildAndSizeTests(unittest.TestCase):
    def _assert_balanced(self, css):
        stripped = _strip_css_strings_and_comments(css)
        self.assertEqual(stripped.count("{"), stripped.count("}"), "Unbalanced braces")
        self.assertEqual(stripped.count("("), stripped.count(")"), "Unbalanced parens")
        self.assertEqual(stripped.count("["), stripped.count("]"), "Unbalanced brackets")

    def test_build_modes_balanced_and_marker_stripping(self):
        colours, _, _ = install.palette_colours("solarized-dark")
        projs = [("Juniper", ["proj-1"]), ("Home Lab", ["proj-2"])]

        # Default: hover_actions=True, sidebar_hover=False
        css_default = install.build(projs, True, colours, {}, sidebar_hover=False, hover_actions=True)
        self._assert_balanced(css_default)
        self.assertIn("--messenger-me-bubble", css_default)
        self.assertNotIn("HIDE ACTIONS:", css_default)
        self.assertNotIn("sidebar-gap", css_default)
        self.assertNotIn("data-popup-open", css_default)
        self.assertIn('[aria-label$=", Juniper"]', css_default)
        self.assertNotIn("MESSENGER_PROJECTS", install.compact(css_default))
        self.assertNotIn("MESSENGER_NAMES", install.compact(css_default))

        # --no-hover-actions + --sidebar-on-hover
        css_hide = install.build(projs, True, colours, {}, sidebar_hover=True, hover_actions=False)
        self._assert_balanced(css_hide)
        self.assertNotIn("--messenger-me-bubble", css_hide)
        self.assertIn("sidebar-gap", css_hide)
        self.assertIn("data-popup-open", css_hide)
        self.assertIn("HIDE ACTIONS:", css_hide)

        # No projects, no default chat
        css_plain = install.build([], False, colours, {})
        self._assert_balanced(css_plain)
        self.assertNotIn("/* 4. Default chat", css_plain)
        self.assertNotIn("/* 5. Messenger", css_plain)

    def test_auto_light_dark_and_size_limit_with_topographic(self):
        palettes = install.load_palettes()
        topo_path = os.path.join(REPO_ROOT, "theme", "textures", "topographic.css")
        with open(topo_path, encoding="utf-8") as f:
            topo = f.read()

        projs = [("Juniper", ["00000000-0000-0000-0000-000000000001"])]
        for pid, p in palettes.items():
            if not p.get("pair") or p["appearance"] != "dark":
                continue
            with self.subTest(pair=f"{pid}+{p['pair']}"):
                c_dark, _, _ = install.palette_colours(pid)
                c_light, _, app_light = install.palette_colours(p["pair"])
                css = install.build(
                    projs, True, c_dark, {"auto": True},
                    sidebar_hover=True, hover_actions=True,
                    pair_colours=c_light, pair_appearance=app_light,
                )
                tex = install.fill_texture(topo, c_dark, "dark", c_light, app_light)
                full = install.compact(css + "\n" + tex)
                self._assert_balanced(full)
                self.assertIn(":root.dark{", full.replace(" ", ""))
                self.assertLess(len(full), install.CSS_LIMIT, f"{pid} auto+topo exceeded 100k ({len(full)})")

    def test_compact_preserves_settings_and_data_urls(self):
        sample = (
            '/* install.py settings: {"palette": "nord"} */\n'
            '/* drop comment */\n'
            ':root {\n'
            '  --x: "/* keep */";\n'
            '  --y: url("data:image/svg+xml,/*keep*/");\n'
            '}\n'
        )
        out = install.compact(sample)
        self.assertTrue(out.startswith('/* install.py settings: {"palette": "nord"} */\n'))
        self.assertNotIn("drop comment", out)
        self.assertIn('"/* keep */"', out)
        self.assertIn('url("data:image/svg+xml,/*keep*/")', out)

    def test_topographic_svg_has_no_tiny_boxy_closed_loops(self):
        topo_path = os.path.join(REPO_ROOT, "theme", "textures", "topographic.css")
        with open(topo_path, encoding="utf-8") as f:
            css = f.read()
        m = re.search(r'url\("data:image/svg\+xml,([^"]+)"\)', css)
        self.assertIsNotNone(m)
        svg = urllib.parse.unquote(m.group(1))
        self.assertIn("stroke-linecap='round'", svg)
        d = re.search(r"d='([^']+)'", svg).group(1)
        subpaths = [s for s in d.split("M") if s]
        self.assertGreater(len(subpaths), 20)
        closed = [s for s in subpaths if s.endswith("z")]
        self.assertGreater(len(closed), 0)
        for sp in closed:
            pts = len(re.findall(r"-?\d*\.?\d+", sp)) // 2
            self.assertGreater(pts, 6, f"Tiny boxy closed contour found ({pts} pts)")


class NeededNamesCheckTests(unittest.TestCase):
    def test_needed_names_covers_blind_spots(self):
        sample = [("Example", ["00000000-0000-0000-0000-000000000000"])]
        css = install.build(sample, sidebar_hover=True, keep_all_optional=True) + "\n" + install.wallpaper_css()
        needs = install.needed_names(css, sample_names={"Example", ", Example"})
        # Class substring selector (previously blind spot)
        self.assertIn(("class-match", "[[data-sidebar-state=collapsed]"), needs)
        # Non-boolean aria literal (previously blind spot)
        self.assertIn(("value", 'aria-current="page"'), needs)
        # Overridden app CSS variables (previously blind spot)
        for var in ("--chat-content-max-width", "--app-scrollbar-thumb", "--diff-addition", "--theme-background-image"):
            self.assertIn(("variable", var), needs)
        # No sample project name leaks into checks
        self.assertNotIn(("value", 'aria-label="Example"'), needs)
        # Locale-dependent Attach files selector is gone
        self.assertNotIn(("value", 'aria-label="Attach files"'), needs)


class CliEndToEndTests(unittest.TestCase):
    def _run(self, *cli_args):
        return subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "install.py"), *cli_args],
            capture_output=True, text=True,
        )

    def test_build_validates_colours_and_case_folds_accent_and_palette(self):
        ok = self._run("--build", "--project", " Juniper ", "--palette", "Solarized Dark",
                       "--accent", "Magenta", "--colour", "background=#101820",
                       "--auto", "--no-hover-actions")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("--palette-background: #101820;", ok.stdout)
        self.assertIn(":root.dark {", ok.stdout)
        self.assertIn('[aria-label$=", Juniper"]', ok.stdout)
        self.assertIn('--messenger-name: "Juniper";', ok.stdout)
        self.assertNotIn("--messenger-me-bubble", ok.stdout)

        bad_slot = self._run("--build", "--colour", "bogus=#112233")
        self.assertNotEqual(bad_slot.returncode, 0)
        bad_hex = self._run("--build", "--colour", "background=nope")
        self.assertNotEqual(bad_hex.returncode, 0)

    def test_install_auto_wallpaper_backup_pruning_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            wp_src = os.path.join(tmp, "bg.png")
            # Minimal valid PNG header bytes
            with open(wp_src, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

            # Install with auto light/dark + custom wallpaper + hover actions off
            res = self._run(
                "--userdata", tmp, "--app", os.path.join(tmp, "missing.asar"),
                "--project", "Juniper", "--palette", "Catppuccin Mocha", "--auto",
                "--no-hover-actions", "--wallpaper", wp_src, "--wallpaper-opacity", "0.3",
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            self.assertNotIn("Appearance mode to", res.stdout)

            # Single-appearance install prints an Appearance mode notice
            res_single = self._run(
                "--userdata", tmp, "--app", os.path.join(tmp, "missing.asar"),
                "--palette", "nord", "--no-auto",
            )
            self.assertEqual(res_single.returncode, 0, res_single.stderr + res_single.stdout)
            self.assertIn("Appearance mode to Dark", res_single.stdout)

            # Restore auto mode with Catppuccin Mocha for the remaining assertions below
            res = self._run(
                "--userdata", tmp, "--app", os.path.join(tmp, "missing.asar"),
                "--project", "Juniper", "--palette", "Catppuccin Mocha", "--auto",
                "--no-hover-actions", "--wallpaper", wp_src, "--wallpaper-opacity", "0.3",
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

            themes_dir = os.path.join(tmp, "themes")
            base_json = os.path.join(themes_dir, "parley.json")
            wp_json = os.path.join(themes_dir, "parley-wallpaper.json")
            wp_img = os.path.join(themes_dir, "parley-wallpaper.png")
            self.assertTrue(os.path.isfile(base_json))
            self.assertTrue(os.path.isfile(wp_json))
            self.assertTrue(os.path.isfile(wp_img))

            with open(base_json, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["appearance"], "dark")
            self.assertIn("variants", data)
            self.assertIn("light", data["variants"])
            self.assertEqual(data["name"], "Parley · Catppuccin Violet")
            self.assertIn(":root.dark", data["css"])
            self.assertNotIn("--messenger-me-bubble", data["css"])

            with open(wp_json, encoding="utf-8") as f:
                wp_data = json.load(f)
            self.assertIn("var(--theme-background-image)", wp_data["css"])
            self.assertIn("70%", wp_data["css"])  # 1.0 - 0.30 = 70% scrim

            # Backup pruning keeps at most BACKUP_KEEP files per theme id
            backups_dir = os.path.join(tmp, "theme-backups")
            os.makedirs(backups_dir, exist_ok=True)
            for i in range(8):
                with open(os.path.join(backups_dir, f"parley-2026010{i}-000000.json"), "w") as f:
                    f.write("{}")
            install.prune_backups(backups_dir, "parley", keep=install.BACKUP_KEEP)
            remaining = [fn for fn in os.listdir(backups_dir) if fn.startswith("parley-")]
            self.assertEqual(len(remaining), install.BACKUP_KEEP)

            # --no-wallpaper removes wallpaper theme + image
            res_nowp = self._run(
                "--userdata", tmp, "--app", os.path.join(tmp, "missing.asar"),
                "--no-wallpaper",
            )
            self.assertEqual(res_nowp.returncode, 0, res_nowp.stderr + res_nowp.stdout)
            self.assertFalse(os.path.exists(wp_json))
            self.assertFalse(os.path.exists(wp_img))

            # Unrelated user theme in themes/ is untouched by --uninstall
            other_theme = os.path.join(themes_dir, "my-other-theme.json")
            with open(other_theme, "w", encoding="utf-8") as f:
                json.dump({"name": "Other", "appearance": "dark", "colors": {}}, f)

            # --uninstall removes all parley*.json and keeps unrelated themes
            res_un = self._run("--userdata", tmp, "--uninstall")
            self.assertEqual(res_un.returncode, 0, res_un.stderr + res_un.stdout)
            self.assertFalse(os.path.exists(base_json))
            self.assertTrue(os.path.exists(other_theme))
            remaining_parley = [fn for fn in os.listdir(themes_dir) if fn.startswith("parley")]
            self.assertEqual(remaining_parley, [])


if __name__ == "__main__":
    unittest.main()
