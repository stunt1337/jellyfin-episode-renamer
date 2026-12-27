import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from library_tools import auto_jobs, release_candidates, review_plan
from planners import build_multi_season_episode_plans
from rename_ops import rename_files, rename_history_runs, undo_from_history, undo_from_log
from tmdb_client import search, episode_titles


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.log = self.root / "rename-log.json"
        self.history = self.root / "rename-history.json"

    def files(self, *names):
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()

    @patch("tmdb_client.urlopen")
    def test_token_stays_on_original_request(self, opened):
        import io
        from urllib.request import HTTPRedirectHandler
        opened.return_value = io.BytesIO(b'{"results":[]}')
        self.assertEqual(search("example", "Demo", True), [])
        req = opened.call_args.args[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer example")
        redirected = HTTPRedirectHandler().redirect_request(
            req, None, 302, "", {}, "https://example.org/")
        self.assertFalse(redirected.has_header("Authorization"))

    def test_preflight_before_first_move(self):
        self.files("first.mkv")
        first = self.root / "first.mkv"
        plan = [(first, self.root / "new.mkv"), (self.root / "second.mkv", self.root / "other.mkv")]
        with self.assertRaises(FileNotFoundError):
            rename_files(plan, self.log)
        self.files("second.mkv", ".rename_tmp_2_second.mkv")
        with self.assertRaises(FileExistsError):
            rename_files(plan, self.log)
        self.assertTrue(first.exists())
        self.assertFalse(self.log.exists())

    def test_auto_mixed_tree(self):
        self.files("Film.2024.1080p.mkv", "Show/Season 01/03.mkv", "Show/Season 01/03.de.srt",
                   "Show.S00E01/video.mkv", "A.S02E02-E03.mkv", "unknown.mkv", "sample.mkv")
        jobs = auto_jobs(self.root, {".mkv"})
        self.assertEqual(len(jobs), 5)
        self.assertEqual([j.folder.name for j in jobs if j.errors], ["unknown.mkv"])
        targets = {str(i.new_path.relative_to(self.root)) for j in jobs for i in j.items}
        self.assertEqual(targets, {"Film (2024)/Film (2024).mkv", "Show/Season 01/Show - S01E03.mkv",
                                  "Show/Season 01/Show - S01E03.de.srt", "Show/Season 00/Show - S00E01.mkv",
                                  "A/Season 02/A - S02E02-E03.mkv"})

    def test_ambiguous_and_duplicates_blocked(self):
        self.files("a/Film.2021.mkv", "b/Film.2021.mp4", "A.S02E02/A.S02E03.mkv",
                   "Show (2023)/E03.mkv", "Season 02/Show.S03E01.mkv")
        jobs = auto_jobs(self.root, {".mkv", ".mp4"})
        self.assertEqual(len(jobs), 5)
        self.assertTrue(all(j.errors for j in jobs))
        self.assertFalse(auto_jobs(self.root, {".mkv"}, cancelled=lambda: True))

    def test_review_and_restore(self):
        self.files("sample.mkv", "Release.txt", "Show.nfo", "video.mkv", "Show.trickplay/Release.txt")
        paths = [p for p, reason in release_candidates(self.root, {".mkv"})]
        self.assertEqual({p.name for p in paths}, {"sample.mkv", "Release.txt"})
        rename_files(review_plan(self.root, paths), self.log, cleanup_empty_dirs=False)
        self.assertFalse(list(release_candidates(self.root, {".mkv"})))
        self.assertEqual(len(auto_jobs(self.root, {".mkv"})), 1)
        self.assertEqual(undo_from_log(self.log), 2)
        self.assertTrue(all(p.exists() for p in paths))
        with self.assertRaises(RuntimeError):
            undo_from_log(self.log)

    def test_history_chain_and_missing_source(self):
        self.files("a.mkv", "b.mkv")
        a, b, c, d = [self.root / (name + ".mkv") for name in "abcd"]
        rename_files([(a, c), (b, d)], self.log)
        rename_files([(d, b)], self.log)
        first, second = [r["run_id"] for r in rename_history_runs(self.history)]
        self.assertNotEqual(first, second)
        with self.assertRaises(RuntimeError):
            undo_from_history(first, self.history)
        self.assertTrue(c.exists())
        undo_from_history(second, self.history)
        undo_from_history(first, self.history)
        self.assertTrue(a.exists() and b.exists())

    def test_legacy_same_second_runs(self):
        self.files("first.mkv", "second.mkv")
        for name in ("first", "second"):
            rename_files([(self.root / (name + ".mkv"), self.root / (name + "-new.mkv"))], self.log)
        runs = rename_history_runs(self.history)
        runs[0]["run_id"] = runs[1]["run_id"]
        self.history.write_text(json.dumps({"runs": runs}))
        with self.assertRaises(RuntimeError):
            undo_from_history(runs[0]["run_id"], self.history)
        undo_from_log(self.log)
        self.assertTrue((self.root / "second.mkv").exists())
        self.assertTrue((self.root / "first-new.mkv").exists())

    @patch("tmdb_client.request")
    def test_titles_flow_to_sidecars(self, request):
        request.side_effect = [{"results": [{"id": 8, "name": "Test", "first_air_date": "2021-10-10"}]},
                               {"episodes": [{"episode_number": 2, "name": "A/B"}]}]
        self.assertEqual(search("token", "Test", False), [(8, "Test", "2021")])
        titles = episode_titles("token", 8, {1}, lambda: False)
        self.files("Test.S01E02.mkv", "Test.S01E02.de.srt")
        plans = build_multi_season_episode_plans(self.root, "Test", 1, {".mkv"}, True, True, False,
                                                 episode_titles=titles)
        self.assertEqual([i.new_path.name for i in plans[0].all_items],
                         ["Test - S01E02 - A B.mkv", "Test - S01E02 - A B.de.srt"])
