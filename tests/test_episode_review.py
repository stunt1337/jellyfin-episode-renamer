import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from episode_review import episode_gaps, parse_edit
from planners import flatten_plan
from rename_ops import rename_files, undo_from_log, validate_plan


class EpisodeReviewTests(unittest.TestCase):
    def test_internal_gaps_only(self):
        codes = "S00E01 S00E05 S01E03-E05 S01E04 S01E07 S01E10 S02E03"
        self.assertEqual(episode_gaps(map(parse_edit, codes.split())), ["S01E06", "S01E08-E09"])

    def test_invalid_edits(self):
        for value in ("S01E03-E02", "../S01E01", "S01", "S01E1234"):
            with self.assertRaises(ValueError):
                parse_edit(value)

    def test_form_edit_and_undo(self):
        from jellyfin_episode_renamer_gui import EpisodeRenamerApp
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Show" / "Season 01"
            folder.mkdir(parents=True)
            video = folder / "Show.S01E03.mkv"
            sub = video.with_suffix(".en.srt")
            video.touch()
            sub.touch()
            app = Mock()
            settings = dict(folder=str(folder), series="Show", season="1", start_episode="1",
                            extensions="mkv", year="", movie_mode=False, show_mode=True,
                            multi_season=False, recursive=True, episode_from_path=False,
                            include_sidecars=True, flatten=False, rename_show_folder=False,
                            normalize_season_folder=True, normalize_show_nfo=False,
                            media_tags_in_folders=False, split_versions=False)
            for key, value in settings.items():
                getattr(app, key + "_var").get.return_value = value
            app.current_media_tag_resolver.return_value = None
            app.episode_overrides = {}
            def refresh():
                app.episode_plans = EpisodeRenamerApp._build_episode_plans_from_form(app)
                app.plan = flatten_plan(app.episode_plans)
                EpisodeRenamerApp._fill_table(app, app.plan)
            app.tree.get_children.return_value = ()
            app.preview.side_effect = refresh
            app.conflict_plan_indices = set()
            app._warning_text_for_item.return_value = ""
            refresh()
            self.assertEqual(app.review_numbers[video].source, "Check order")
            app.tree.identify_row.return_value = "0"
            app.tree.identify_region.return_value = "cell"
            with patch("tkinter.simpledialog.askstring", return_value="S02E04-E05"):
                EpisodeRenamerApp.edit_episode(app, Mock())
            expected = folder.parent / "Season 02" / "Show - S02E04-E05.mkv"
            self.assertEqual({i.new_path for i in app.plan}, {expected, expected.with_suffix(".en.srt")})
            self.assertFalse(validate_plan(app.plan))
            log = root / "undo.json"
            rename_files(app.plan, log)
            self.assertTrue(expected.exists())
            undo_from_log(log)
            self.assertTrue(video.exists() and sub.exists())
            app.folder_var.get.return_value = str(folder.parent)
            app.multi_season_var.get.return_value = True
            refresh()
            self.assertEqual(app.plan[0].new_path, expected)
            app.episode_overrides.clear()
            refresh()
            self.assertEqual(app.review_numbers[video].source, "Path")
            self.assertEqual(app.review_numbers[video].code, "S01E03")
