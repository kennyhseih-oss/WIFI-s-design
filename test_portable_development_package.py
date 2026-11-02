import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class PortableDevelopmentPackageTests(unittest.TestCase):
    def test_runtime_and_development_dependency_manifests_exist(self):
        runtime = ROOT / "requirements.txt"
        development = ROOT / "requirements-dev.txt"
        pdf_rendering = ROOT / "requirements-pdf-rendering.txt"

        self.assertTrue(runtime.is_file())
        self.assertTrue(development.is_file())
        self.assertTrue(pdf_rendering.is_file())
        runtime_text = runtime.read_text(encoding="utf-8")
        development_text = development.read_text(encoding="utf-8")
        pdf_rendering_text = pdf_rendering.read_text(encoding="utf-8")
        for package in ("Pillow", "python-pptx", "pypdf"):
            self.assertRegex(runtime_text, rf"(?mi)^\s*{re.escape(package)}(?:[<>=!~].*)?$")
        self.assertNotIn("pypdfium2", runtime_text)
        self.assertRegex(pdf_rendering_text, r"(?mi)^\s*pypdfium2(?:[<>=!~].*)?$")
        self.assertIn("-r requirements.txt", development_text)
        self.assertRegex(development_text, r"(?mi)^\s*reportlab(?:[<>=!~].*)?$")

    def test_start_script_prefers_project_virtualenv_and_has_no_machine_specific_python(self):
        script = (ROOT / "start.ps1").read_text(encoding="utf-8")
        normalized = script.lower()

        self.assertIn(".venv\\scripts\\python.exe", normalized)
        self.assertLess(normalized.index(".venv\\scripts\\python.exe"), normalized.index("get-command py"))
        self.assertNotRegex(script, r"C:\\Users\\Administrator\\\.cache\\codex-runtimes")
        self.assertIn("workspace_data", normalized)

    def test_gitignore_keeps_formal_data_and_local_secrets_out_of_git(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for entry in ("/workspace_data/", "/outputs/", "/.backups/", "*.log", ".env", "*.pptx", "*.pdf"):
            self.assertIn(entry, ignore)

    def test_development_guide_separates_code_from_formal_data(self):
        guide = ROOT / "DEVELOPMENT.md"
        self.assertTrue(guide.is_file())
        text = guide.read_text(encoding="utf-8")
        for required in ("requirements.txt", "requirements-pdf-rendering.txt", ".venv", "workspace_data", "API Key", "Pull Request"):
            self.assertIn(required, text)
        self.assertIn("不要", text)
        self.assertIn("DEVELOPMENT.md", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_environment_template_contains_no_machine_specific_paths_or_secrets(self):
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertNotRegex(template, r"(?i)[A-Z]:\\")
        self.assertNotRegex(template, r"(?i)C:\\Users\\")
        for key_name in ("DASHSCOPE_API_KEY", "OPENAI_API_KEY"):
            values = [line.split("=", 1)[1].strip() for line in template.splitlines() if line.strip().startswith(key_name + "=")]
            self.assertTrue(all(not value for value in values), f"{key_name} must not contain a value")


if __name__ == "__main__":
    unittest.main()
