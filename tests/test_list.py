"""Behavioral regression coverage for the kit skill catalog."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "list.py"
SPEC = importlib.util.spec_from_file_location("kit_catalog", SCRIPT)
catalog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(catalog)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.kit = Path(self.tmp.name).resolve()

    def write(self, relative, text):
        target = self.kit / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def skill(self, path, name="example"):
        self.write(f"{path}/SKILL.md", f"---\nname: {name}\ndescription: Use when testing\n---\n# Example\n")

    def plugin(self, root, manifest="plugin.json", name="bundle", version="1.2.3"):
        data = {"name": name}
        if version is not None:
            data["version"] = version
        self.write(f"{root}/{manifest}", json.dumps(data))

    def entries(self):
        result = catalog.build_catalog(self.kit)
        self.assertEqual(result["kit"], str(self.kit.resolve()))
        return result["skills"]

    def test_standalone_preserves_catalog_fields(self):
        self.skill("skills/global/plain", "plain")
        self.assertEqual(self.entries(), [{
            "name": "plain", "description": "Use when testing",
            "category": "global", "path": "skills/global/plain",
            "form": "dir", "plugin": None,
        }])

    def test_supported_manifest_layouts(self):
        for manifest in ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"):
            with self.subTest(manifest=manifest):
                root = "plugins/" + manifest.split("/")[0].replace(".", "_")
                self.plugin(root, manifest)
                self.skill(f"{root}/skills/example")
                entry = next(e for e in self.entries() if e["path"] == f"{root}/skills/example")
                self.assertEqual(entry["plugin"], {
                    "name": "bundle", "version": "1.2.3", "path": root,
                    "manifest": f"{root}/{manifest}", "skill_path": "skills/example",
                })

    def test_manifest_priority_at_same_plugin_root(self):
        root = "plugins/multiple"
        self.plugin(root, ".claude-plugin/plugin.json", "claude")
        self.plugin(root, ".codex-plugin/plugin.json", "codex")
        self.skill(f"{root}/skills/example")
        self.assertEqual(self.entries()[0]["plugin"]["name"], "codex")
        self.plugin(root, "plugin.json", "portable")
        self.assertEqual(self.entries()[0]["plugin"]["name"], "portable")

    def test_nearest_ancestor_owns_nested_skill(self):
        self.plugin("plugins/outer", name="outer")
        self.plugin("plugins/outer/nested/inner", ".claude-plugin/plugin.json", "inner")
        self.skill("plugins/outer/skills/outer-skill")
        self.skill("plugins/outer/nested/inner/skills/inner-skill")
        entries = {e["path"]: e for e in self.entries()}
        self.assertEqual(entries["plugins/outer/skills/outer-skill"]["plugin"]["name"], "outer")
        inner = entries["plugins/outer/nested/inner/skills/inner-skill"]["plugin"]
        self.assertEqual(inner["name"], "inner")
        self.assertEqual(inner["path"], "plugins/outer/nested/inner")
        self.assertEqual(inner["skill_path"], "skills/inner-skill")

    def test_submodule_form_is_inherited_without_prefix_collision(self):
        self.write(".gitmodules", '[submodule "bundle"]\n\tpath = plugins/bundle\n\turl = https://example.com/bundle.git\n')
        self.plugin("plugins/bundle")
        self.skill("plugins/bundle/skills/example")
        self.write("plugins/bundle/skills/example/.source.json", '{"source":"https://example.com/skill"}')
        self.skill("plugins/bundle-copy/skills/example")
        entries = {e["path"]: e for e in self.entries()}
        self.assertEqual(entries["plugins/bundle/skills/example"]["form"], "submodule")
        self.assertEqual(entries["plugins/bundle-copy/skills/example"]["form"], "dir")

    def test_invalid_manifests_do_not_crash_or_claim_skill(self):
        for index, content in enumerate(("{broken", "[]", "null", '{"name":42}', '{"name":" "}')):
            root = f"plugins/invalid-{index}"
            self.write(f"{root}/plugin.json", content)
            self.skill(f"{root}/skills/example")
        self.assertEqual(len(self.entries()), 5)
        self.assertTrue(all(e["plugin"] is None for e in self.entries()))

    def test_invalid_manifest_allows_valid_alternative(self):
        self.write("plugins/fallback/plugin.json", "{broken")
        self.plugin("plugins/fallback", ".codex-plugin/plugin.json", version=None)
        self.skill("plugins/fallback/skills/example")
        plugin = self.entries()[0]["plugin"]
        self.assertEqual(plugin["manifest"], "plugins/fallback/.codex-plugin/plugin.json")
        self.assertNotIn("version", plugin)

    def test_same_named_skills_in_distinct_plugins_are_retained(self):
        for name in ("one", "two"):
            self.plugin(f"plugins/{name}", name=name)
            self.skill(f"plugins/{name}/skills/shared", "shared")
        entries = self.entries()
        self.assertEqual(len(entries), 2)
        self.assertEqual({e["name"] for e in entries}, {"shared"})
        self.assertEqual({e["plugin"]["name"] for e in entries}, {"one", "two"})

    def test_download_source_and_git_exclusion_are_preserved(self):
        self.skill("skills/imported")
        self.write("skills/imported/.source.json", '{"source":"https://example.com/source"}')
        self.skill(".git/fixtures/hidden")
        entries = self.entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["form"], "download")
        self.assertEqual(entries[0]["source"], "https://example.com/source")
        self.assertIsNone(entries[0]["plugin"])

    def test_symlinked_skill_directory_is_discovered_and_cycle_safe(self):
        external = tempfile.TemporaryDirectory()
        self.addCleanup(external.cleanup)
        ext_root = Path(external.name).resolve()
        ext_skill = ext_root / "linked-demo"
        ext_skill.mkdir(parents=True)
        (ext_skill / "SKILL.md").write_text(
            "---\nname: linked-demo\ndescription: External skill\n---\n# Demo\n",
            encoding="utf-8",
        )
        # Create a symlink cycle inside the external tree
        (ext_root / "loop").symlink_to(ext_root)

        link_parent = self.kit / "skills" / "linked"
        link_parent.mkdir(parents=True, exist_ok=True)
        (link_parent / "external-repo").symlink_to(ext_root)

        entries = self.entries()
        self.assertEqual(entries, [{
            "name": "linked-demo",
            "description": "External skill",
            "category": "linked/external-repo",
            "path": "skills/linked/external-repo/linked-demo",
            "form": "symlink",
            "plugin": None,
        }])


if __name__ == "__main__":
    unittest.main()
