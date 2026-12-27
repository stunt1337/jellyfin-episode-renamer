"""Read-only download inspection and reversible release cleanup plans."""
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from batch_ops import BatchJob
from media_detection import parse_movie_folder_name, normalize_release_name
from media_models import EpisodePlan, RenameItem
from media_paths import (episode_stem, extract_episode_number_with_suffix, extract_episode_span,
                         extract_season_number, natural_key, should_ignore, show_folder_name)
from media_probe import probe_media_tags, MediaProbeError
from media_tags import append_media_tags
from rename_ops import validate_plan
from sidecars import build_sidecar_items

REVIEW = ".jellyfin-review"
EPISODE = re.compile(r"(?i)(?:^|[ ._-])(?:s\d{1,3}e\d{1,3}|\d{1,2}x\d{1,3})(?!\d)")
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


def safe_name(text):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", text).strip(" .-_")


def inspect_video(root, path):
    parts = [path.stem, *reversed(path.relative_to(root).parts[:-1])]
    labels = [extract_season_number(Path(part)) for part in parts]
    seasons = {s for s in labels if s is not None}
    if len(seasons) > 1:
        raise ValueError("Conflicting season labels")
    codes = {match[0].strip(" ._-").lower() for part in parts for match in EPISODE.finditer(part)}
    if len(codes) > 1:
        raise ValueError("Conflicting episode labels")
    if seasons:
        season = seasons.pop()
        index = labels.index(season)
        label = normalize_release_name(parts[index])
        title = re.split(r"(?i)\b(?:s\d+e\d+|\d+x\d+|(?:season|staffel|s)\s*\d+)", label)[0]
        if not safe_name(title) and index + 1 < len(parts):
            title = normalize_release_name(parts[index + 1])
        title, year = parse_movie_folder_name(safe_name(title))
        source = next((p for p in parts if EPISODE.search(p)), parts[0])
        probe = root / (source + ".mkv")
        suffix = extract_episode_number_with_suffix(probe, root)
        span = extract_episode_span(probe, root)
        if not title or not (span or suffix) or (not EPISODE.search(source) and not
                re.fullmatch(r"(?i)(?:ep?|episode[ ._-]?)?\d{1,3}", source)):
            raise ValueError("Unclear episode or series title")
        start, end = (suffix[0], None) if suffix else span
        stem = episode_stem(title, season, start, end, suffix[1] if suffix else "")
        return title, year, season, stem
    if any(re.search(r"(?i)(?:^|[ ._-])(?:episode|ep|e)[ ._-]*[0-9]+", part) for part in parts):
        raise ValueError("No season for episode")
    for part in parts:
        match = YEAR.search(part)
        if match and not re.search(r"(?i)\b(?:episode|ep|e)\s*\d+", part):
            title = safe_name(normalize_release_name(part[:match.start()]).rstrip(" (["))
            if title:
                return title, match[0], None, show_folder_name(title, match[0])
    raise ValueError("No clear season or movie year. Use the regular preview.")


def auto_jobs(root, extensions, scan=False, cancelled=lambda: False):
    jobs = []
    owners = defaultdict(set)
    for path in sorted(root.rglob("*"), key=natural_key):
        if cancelled():
            return []
        if path.suffix.lower() not in extensions or not path.is_file() or should_ignore(path, root):
            continue
        try:
            title, year, season, stem = inspect_video(root, path)
            target = root / show_folder_name(title, year)
            if season is not None:
                target /= f"Season {season:02d}"
            if scan:
                stem = append_media_tags(stem, probe_media_tags(path))
            kind = "movie" if season is None else "video"
            video = RenameItem(path, target / (stem + path.suffix.lower()), kind)
            plan = EpisodePlan(video, tuple(build_sidecar_items(path, target, stem)))
            items = plan.all_items
            for item in items:
                if item.old_path.is_symlink() or not item.new_path.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Unsafe link or destination")
                if item.old_path != item.new_path and (item.new_path.exists() or item.new_path.is_symlink()):
                    raise ValueError(f"Destination occupied: {item.new_path}")
            owners[("video", str(video.new_path.with_suffix("")).casefold())].add(len(jobs))
            for item in items:
                owners[str(item.new_path).casefold()].add(len(jobs))
                owners[str(item.old_path).casefold()].add(len(jobs))
            jobs.append(BatchJob(path, title, year, season, (plan,), items, tuple(validate_plan(list(items)))))
        except (ValueError, MediaProbeError, OSError) as exc:
            jobs.append(BatchJob(path, path.name, "", None, (), (), (str(exc),)))
    for index in {i for group in owners.values() if len(group) > 1 for i in group}:
        job = jobs[index]
        jobs[index] = replace(job, errors=job.errors + ("Duplicate version or shared path. Review separately.",))
    return jobs


def release_candidates(root, extensions, cancelled=lambda: False):
    for path in root.rglob("*"):
        if cancelled():
            return
        if not path.is_file() or path.is_symlink() or any(
                p.startswith(".") or p.lower().endswith(".trickplay") for p in path.relative_to(root).parts):
            continue
        ext = path.suffix.lower()
        if ext in extensions and should_ignore(path, root):
            yield path, "Possible sample"
        elif ext in {".url", ".sfv", ".webloc"} or (
                ext == ".txt" and re.search(r"(?i)\b(advert|promo|readme|release|www)\b", path.stem)):
            yield path, "Release extra"


def review_plan(root, paths):
    target = root / REVIEW / uuid4().hex
    items = []
    for path in paths:
        dest = target / path.relative_to(root)
        if (path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve())
                or (root / REVIEW).is_symlink() or not dest.resolve().is_relative_to(root.resolve())):
            raise ValueError("Unsafe or missing file")
        items.append(RenameItem(path, dest, "review"))
    return items
