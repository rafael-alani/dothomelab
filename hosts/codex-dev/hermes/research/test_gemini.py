"""Offline Gemini tests. No provider, web search, credential or arXiv access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research import gemini


URL = "https://arxiv.org/abs/2501.09747"
TEXT = "This is a short fixture abstract for offline tests."
ANSWER = dict(source=URL, anchor="a short fixture abstract for offline tests.",
              finding="The author reports a difference.", limitation="The sample is small.",
              control="Match wall clock latency and measure closed-loop success.",
              falsifier="Equal performance under the same budget.")


class GeminiTest(unittest.TestCase):
    def setUp(self):
        for name in ("run", "paper"):
            ctx = patch.object(gemini, name)
            setattr(self, name, ctx.start())
            self.addCleanup(ctx.stop)
        for ctx in (patch.dict(os.environ, {"OTHER": "private"}, clear=True),
                    patch.object(gemini.time, "sleep")):
            ctx.start()
            self.addCleanup(ctx.stop)
        command = patch.object(gemini.subprocess, "run")
        self.command = command.start()
        self.addCleanup(command.stop)
        self.command.return_value.stdout = json.dumps(dict(status="SUCCESS", response=json.dumps(ANSWER)))
        self.run.return_value = {"content": "2501.09747 | Action tokens | private notes\n2501.10000 | unrelated"}
        self.paper.return_value = json.dumps(dict(source=URL, citation_title=["Fixture"],
                                                  citation_abstract=[TEXT + " https://example.invalid"]))
        self.check = Mock()

    def review(self):
        return gemini.review("Action tokens?\nprivate comments", "Action encoding\nprivate details", self.check)

    def test_scoped_review(self):
        self.assertIn(URL, self.review())
        self.run.assert_called_once_with("read", "papers/index.md")
        self.paper.assert_called_once_with({"arxiv": "2501.09747", "page": 0})
        self.check.assert_called_once_with()
        self.command.assert_called_once()
        args = self.command.call_args.args[0]
        self.assertNotIn("private", args[2])
        self.assertNotIn("example.invalid", args[2])
        self.assertIn(TEXT, args[2])
        self.assertIn("--sandbox", args)
        self.assertIn("--disable-slash-commands", args)
        policy = json.loads(args[args.index("--settings") + 1])
        self.assertFalse(policy["useG1Credits"])
        self.assertEqual(len(policy["permissions"]["deny"]), 7)
        options = self.command.call_args.kwargs
        self.assertIs(options["stdin"], subprocess.DEVNULL)
        self.assertNotIn("OTHER", options["env"])
        self.assertFalse(Path(options["cwd"]).exists())

    def test_direction_and_spare_without_contracts(self):
        goals = ("Research direction\nTest action representations.\nprivate contracts\n"
                 "Spare research\nCompare a missing control.\nprivate comments")
        gemini.review("Action tokens", goals, self.check)
        prompt = self.command.call_args.args[0][2]
        self.assertIn("Test action representations.", prompt)
        self.assertIn("Compare a missing control.", prompt)
        self.assertNotIn("private", prompt)

    def test_no_match_does_not_send_an_unrelated_paper(self):
        with self.assertRaises(ValueError):
            gemini.review("graph architectures", "Action encoding", self.check)
        self.paper.assert_not_called()
        self.command.assert_not_called()

    def test_unavailable_evidence(self):
        for record in ({"error": "offline"}, {"source": URL + "v1", "citation_abstract": [TEXT]}):
            self.paper.return_value = json.dumps(record)
            with self.assertRaises(ValueError):
                self.review()
        self.command.assert_not_called()

    def test_no_paid_route_or_private_input(self):
        for text in ("https://private.invalid", "secret token", "email@example.invalid", "/private/path"):
            with self.assertRaises(ValueError):
                gemini.review(text, "Action", self.check)
        os.environ["GOOGLE_API_KEY"] = "fixture"
        with self.assertRaises(ValueError):
            self.review()
        self.paper.assert_not_called()
        self.command.assert_not_called()

    def test_recheck_blocks_dispatch(self):
        self.check.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.review()
        self.command.assert_not_called()

    def test_refuses_unverified_evidence(self):
        for bad in (dict(source=URL + "v2"), dict(anchor="invented text not in abstract"),
                    dict(control="Read https://example.invalid"), dict(finding="")):
            self.command.return_value.stdout = json.dumps(
                dict(status="SUCCESS", response=json.dumps({**ANSWER, **bad})))
            with self.assertRaises(ValueError):
                self.review()

    def test_no_fallback_or_prompt_in_diagnostics(self):
        self.command.side_effect = subprocess.CalledProcessError(1, ["agy", "private"])
        with self.assertRaises(ValueError) as error:
            self.review()
        self.assertNotIn("private", str(error.exception))
        self.command.assert_called_once()


if __name__ == "__main__":
    unittest.main()
