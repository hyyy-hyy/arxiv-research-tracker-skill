from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SKILL = REPOSITORY / "skills" / "arxiv-research-tracker"
FETCHER = SKILL / "scripts" / "fetch_arxiv.py"
MARK_SEEN = SKILL / "scripts" / "mark_seen.py"
CONFIG = SKILL / "assets" / "default-config.json"
FIXTURE = REPOSITORY / "tests" / "fixtures" / "arxiv-feed.xml"


def load_fetcher():
    spec = importlib.util.spec_from_file_location("fetch_arxiv", FETCHER)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load fetch_arxiv.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SkillMetadataTests(unittest.TestCase):
    def test_skill_frontmatter_and_ui_metadata(self) -> None:
        skill_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        ui_text = (SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8")

        self.assertTrue(skill_text.startswith("---\n"))
        self.assertIn("\nname: arxiv-research-tracker\n", skill_text)
        self.assertIn("\ndescription:", skill_text)
        self.assertNotIn("TODO", skill_text)
        self.assertIn("$arxiv-research-tracker", ui_text)

    def test_default_config_is_original_topic_profile(self) -> None:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))

        self.assertEqual(config["categories"], ["cs.CV", "cs.AI", "cs.LG", "cs.CL"])
        self.assertEqual(config["max_selected"], 20)
        self.assertNotIn("interests", config)
        self.assertIn("扩散模型", config["research_topic"])


class FetcherUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fetcher = load_fetcher()

    def test_query_builder(self) -> None:
        query = self.fetcher.build_query(["cs.CV", "cs.AI"], ["text-to-image"])
        self.assertEqual(query, '(cat:cs.CV OR cat:cs.AI) AND (all:"text-to-image")')

    def test_fixture_metadata(self) -> None:
        papers = self.fetcher.parse_feed(FIXTURE.read_bytes())

        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]["id"], "2608.00001")
        self.assertEqual(
            papers[0]["title"],
            "A Test Diffusion Model for Multimodal Image Generation",
        )
        self.assertEqual(papers[0]["authors"], ["Ada Example", "Lin Test"])
        self.assertEqual(papers[0]["primary_category"], "cs.CV")


class WorkflowTests(unittest.TestCase):
    def run_command(self, *arguments: object, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, *(str(argument) for argument in arguments)],
            check=check,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_fetch_commit_and_deduplicate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "output"
            state = root / "state" / "seen.json"

            first = self.run_command(
                FETCHER,
                "--config",
                CONFIG,
                "--output-dir",
                output,
                "--state",
                state,
                "--lookback-days",
                36500,
                "--fixture",
                FIXTURE,
            )
            first_result = json.loads(first.stdout)
            candidates = Path(first_result["candidate_json"])
            payload = json.loads(candidates.read_text(encoding="utf-8"))

            self.assertEqual(first_result["candidate_count"], 1)
            self.assertEqual(payload["papers"][0]["id"], "2608.00001")

            report = output / "digest.md"
            report.write_text("# Test digest\n", encoding="utf-8")
            committed = self.run_command(
                MARK_SEEN,
                "--candidates",
                candidates,
                "--state",
                state,
                "--report",
                report,
            )
            self.assertEqual(json.loads(committed.stdout)["added"], 1)

            second = self.run_command(
                FETCHER,
                "--config",
                CONFIG,
                "--output-dir",
                output,
                "--state",
                state,
                "--lookback-days",
                36500,
                "--fixture",
                FIXTURE,
            )
            self.assertEqual(json.loads(second.stdout)["candidate_count"], 0)

    def test_missing_report_does_not_create_state(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidates = root / "candidates.json"
            state = root / "state.json"
            candidates.write_text(
                json.dumps({"papers": [{"id": "2608.00001", "title": "Fixture"}]}),
                encoding="utf-8",
            )

            result = self.run_command(
                MARK_SEEN,
                "--candidates",
                candidates,
                "--state",
                state,
                "--report",
                root / "missing.md",
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(state.exists())


if __name__ == "__main__":
    unittest.main()
