from __future__ import annotations

from pathlib import Path
from episode_review import EpisodeNumber
from typing import Callable

from media_tags import MediaTagOptions, append_media_tags
from media_models import EpisodePlan, RenameItem
from media_paths import (
    episode_target_dir,
    extract_episode_number,
    extract_episode_number_with_suffix,
    extract_episode_span,
    extract_season_number,
    episode_stem,
    movie_stem,
    natural_key,
    should_ignore,
    show_folder_name,
    show_target_dir,
)
from sidecars import (
    build_movie_sidecar_items,
    build_orphan_sidecar_items,
    build_season_sidecar_items,
    build_show_sidecar_items,
    build_sidecar_items,
)

MediaTagResolver = Callable[[Path], MediaTagOptions | None]


def build_plan(
    folder: Path,
    series_name: str,
    season: int,
    start_episode: int,
    extensions: set[str],
    recursive: bool,
    episode_from_path: bool,
) -> list[tuple[Path, Path]]:
    episode_plans = build_episode_plans(
        folder=folder,
        series_name=series_name,
        season=season,
        start_episode=start_episode,
        extensions=extensions,
        recursive=recursive,
        episode_from_path=episode_from_path,
        include_sidecars=False,
        flatten=False,
        series_year="",
        rename_show_folder=False,
        normalize_season_folder=False,
    )
    return [(item.old_path, item.new_path) for item in flatten_plan(episode_plans)]


def build_episode_plans(
    folder: Path,
    series_name: str,
    season: int,
    start_episode: int,
    extensions: set[str],
    recursive: bool,
    episode_from_path: bool,
    include_sidecars: bool,
    flatten: bool,
    series_year: str = "",
    rename_show_folder: bool = False,
    normalize_season_folder: bool = False,
    normalize_show_nfo: bool = False,
    include_show_sidecars: bool = True,
    media_tags: MediaTagOptions | MediaTagResolver | None = None,
    media_tags_in_folders: bool = False,
    split_versions: bool = False,
    selected_files: list[Path] | None = None,
    target_root: Path | None = None,
    overrides: dict[Path, EpisodeNumber] | None = None,
    episode_titles: dict[tuple[int, int], str] | None = None,
) -> list[EpisodePlan]:
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    files = sorted(
        [
            item
            for item in iterator
            if item.is_file() and item.suffix.lower() in extensions
            and not should_ignore(item, folder)
        ],
        key=natural_key,
    )

    if selected_files is not None:
        files = sorted(selected_files, key=natural_key)
    destination_root = target_root if target_root is not None else folder

    plans: list[EpisodePlan] = []
    planned_sidecar_sources: set[Path] = set()
    show_sidecars: list[RenameItem] = []
    season_sidecars: list[RenameItem] = []
    show_dir = show_target_dir(destination_root, series_name, series_year, season, rename_show_folder, normalize_season_folder)
    if include_sidecars and not split_versions and include_show_sidecars and (rename_show_folder or normalize_season_folder):
        show_sidecars = build_show_sidecar_items(
            folder=folder,
            target_dir=show_dir,
            season=season,
            normalize_show_nfo=normalize_show_nfo,
        )
        planned_sidecar_sources.update(item.old_path for item in show_sidecars)
    if include_sidecars and not split_versions and normalize_season_folder:
        season_sidecars = build_season_sidecar_items(
            folder=folder,
            target_dir=show_dir / f"Season {season:02d}",
            season=season,
        )
        planned_sidecar_sources.update(item.old_path for item in season_sidecars)

    for offset, old_path in enumerate(files):
        episode_root = old_path.parent if selected_files is not None else folder
        if selected_files is not None and extract_episode_number(old_path, episode_root) is None:
            episode_root = destination_root
        episode_start = extract_episode_number(old_path, episode_root) if episode_from_path else None
        episode_end = None
        episode_suffix = ""
        if episode_from_path:
            episode_with_suffix = extract_episode_number_with_suffix(old_path, episode_root)
            if episode_with_suffix is not None:
                episode_start, episode_suffix = episode_with_suffix
            else:
                episode_span = extract_episode_span(old_path, episode_root)
                if episode_span is not None:
                    episode_start, episode_end = episode_span
        source = "Path"
        if episode_start is None:
            episode_start = start_episode + offset
            source = "Check order"
        if episode_end == episode_start:
            episode_end = None
        number = (overrides or {}).get(old_path) or EpisodeNumber(season, episode_start, episode_end, source)
        if number.end is not None:
            episode_suffix = ""
        base_stem = episode_stem(series_name, number.season, number.start, number.end, episode_suffix)
        if episode_titles:
            names = [episode_titles.get((number.season, ep)) for ep in range(number.start, (number.end or number.start) + 1)]
            if names and all(names):
                base_stem += " - " + " + ".join(names)
        path_media_tags = media_tags_for_path(media_tags, old_path)
        new_stem = append_media_tags(base_stem, path_media_tags)
        folder_stem = new_stem if media_tags_in_folders else base_stem
        if split_versions:
            target_dir = episode_version_target_dir(
                root=destination_root,
                series_name=series_name,
                series_year=series_year,
                season=season,
                media_tags=path_media_tags,
            )
        else:
            target_dir = episode_target_dir(
                root=destination_root,
                old_path=old_path,
                new_stem=folder_stem,
                series_name=series_name,
                series_year=series_year,
                season=season,
                flatten=flatten,
                rename_show_folder=rename_show_folder,
                normalize_season_folder=normalize_season_folder,
            )
        # Resolve the original show root before changing the destination season.
        if number.season != season and (split_versions or normalize_season_folder):
            target_dir = target_dir.parent / f"Season {number.season:02d}"
        video_item = RenameItem(
            old_path=old_path,
            new_path=target_dir / f"{new_stem}{old_path.suffix.lower()}",
            kind="video",
        )
        sidecars = tuple(build_sidecar_items(old_path, target_dir, new_stem)) if include_sidecars else ()
        planned_sidecar_sources.update(item.old_path for item in sidecars)
        plans.append(EpisodePlan(video=video_item, sidecars=sidecars, number=number))

    if include_sidecars and episode_from_path and selected_files is None:
        orphan_sidecars = build_orphan_sidecar_items(
            folder=folder,
            series_name=series_name,
            season=season,
            recursive=recursive,
            flatten=flatten,
            series_year=series_year,
            rename_show_folder=rename_show_folder,
            normalize_season_folder=normalize_season_folder,
            planned_sources={*files, *planned_sidecar_sources},
            planned_targets={item.new_path for plan in plans for item in plan.sidecars},
        )
        if orphan_sidecars:
            plans.append(
                EpisodePlan(
                    video=RenameItem(folder, folder, "orphan-sidecars"),
                    sidecars=tuple(orphan_sidecars),
                )
            )

    if show_sidecars:
        plans.append(
            EpisodePlan(
                video=RenameItem(folder, folder, "show-sidecars"),
                sidecars=tuple(show_sidecars),
            )
        )

    if season_sidecars:
        plans.append(
            EpisodePlan(
                video=RenameItem(folder, folder, "season-sidecars"),
                sidecars=tuple(season_sidecars),
            )
        )

    return plans


def build_multi_season_episode_plans(
    folder: Path,
    series_name: str,
    start_episode: int,
    extensions: set[str],
    recursive: bool,
    include_sidecars: bool,
    flatten: bool,
    series_year: str = "",
    rename_show_folder: bool = False,
    normalize_season_folder: bool = False,
    normalize_show_nfo: bool = False,
    media_tags: MediaTagOptions | MediaTagResolver | None = None,
    media_tags_in_folders: bool = False,
    split_versions: bool = False,
    overrides: dict[Path, EpisodeNumber] | None = None,
    episode_titles: dict[tuple[int, int], str] | None = None,
) -> list[EpisodePlan]:
    # Scan every video once. A release folder is not necessarily a season folder.
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    files = sorted((p for p in iterator if p.is_file()
                    and p.suffix.lower() in extensions and not should_ignore(p, folder)), key=natural_key)
    groups: dict[tuple[int, Path], list[Path]] = {}
    for path in files:
        season = extract_season_number(path)
        file_season = season
        parent = path.parent
        parent_season = None
        while parent != folder.parent:
            parent_season = extract_season_number(parent)
            if parent_season is not None:
                break
            if parent == folder:
                break
            parent = parent.parent
        if file_season is not None and parent != folder and parent_season is not None and file_season != parent_season:
            raise ValueError(f"Conflicting season in filename and parent folder: {path}")
        parent = path.parent
        while season is None and parent != folder.parent:
            season = extract_season_number(parent)
            if parent == folder:
                break
            parent = parent.parent
        if season is None:
            raise ValueError(f"Cannot determine season for: {path}")
        relative = path.relative_to(folder)
        source = folder / relative.parts[0] if len(relative.parts) > 1 else folder
        groups.setdefault((season, source), []).append(path)

    plans: list[EpisodePlan] = []
    for (season, source), videos in sorted(groups.items(), key=lambda entry: (entry[0][0], str(entry[0][1]))):
        plans.extend(build_episode_plans(
            folder=source, series_name=series_name, season=season,
            start_episode=start_episode, extensions=extensions, recursive=recursive,
            episode_from_path=True, include_sidecars=include_sidecars, flatten=flatten,
            series_year=series_year, rename_show_folder=rename_show_folder,
            normalize_season_folder=normalize_season_folder,
            normalize_show_nfo=False, include_show_sidecars=False,
            media_tags=media_tags, media_tags_in_folders=media_tags_in_folders,
            split_versions=split_versions, selected_files=videos, target_root=folder, overrides=overrides, episode_titles=episode_titles,
        ))
    if plans and include_sidecars and not split_versions and (rename_show_folder or normalize_season_folder):
        season = min(key[0] for key in groups)
        target = show_target_dir(folder, series_name, series_year, season,
                                 rename_show_folder, normalize_season_folder)
        sidecars = build_show_sidecar_items(folder, target, season, normalize_show_nfo)
        # Files with episode identifiers are episode sidecars, not show metadata.
        used = {item.old_path for plan in plans for item in plan.all_items}
        sidecars = [item for item in sidecars if item.old_path not in used
                    and extract_episode_number(item.old_path, folder) is None]
        if sidecars:
            plans.append(EpisodePlan(RenameItem(folder, folder, "show-sidecars"), tuple(sidecars)))
    return plans


def detect_season_folders(folder: Path, extensions: set[str]) -> list[tuple[int, Path]]:
    seasons: list[tuple[int, Path]] = []
    for item in sorted(folder.iterdir(), key=natural_key):
        if should_ignore(item, folder):
            continue
        if item.is_file() and item.suffix.lower() in extensions:
            season = extract_season_number(item)
            if season is not None and (season, folder) not in seasons:
                seasons.append((season, folder))
        elif item.is_dir():
            season = extract_season_number(item)
            if season is None:
                season = first_video_season_number(item, extensions)
            if season is not None:
                seasons.append((season, item))
    return sorted(seasons, key=lambda entry: (entry[0], natural_key(entry[1])))


def first_video_season_number(folder: Path, extensions: set[str]) -> int | None:
    for item in sorted(folder.rglob("*"), key=natural_key):
        if item.is_file() and item.suffix.lower() in extensions and not should_ignore(item, folder):
            season = extract_season_number(item)
            if season is not None:
                return season
    return None


def build_movie_plans(
    folder: Path,
    movie_name: str,
    release_year: str,
    extensions: set[str],
    recursive: bool,
    include_sidecars: bool,
    flatten: bool,
    normalize_movie_nfo: bool = False,
    media_tags: MediaTagOptions | MediaTagResolver | None = None,
    media_tags_in_folders: bool = False,
    split_versions: bool = False,
) -> list[EpisodePlan]:
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    files = sorted(
        [
            item
            for item in iterator
            if item.is_file() and item.suffix.lower() in extensions
            and not should_ignore(item, folder)
        ],
        key=natural_key,
    )

    base_stem = movie_stem(movie_name, release_year)
    plans: list[EpisodePlan] = []
    for old_path in files:
        path_media_tags = media_tags_for_path(media_tags, old_path)
        new_stem = append_media_tags(base_stem, path_media_tags)
        folder_stem = new_stem if media_tags_in_folders else base_stem
        if split_versions:
            target_dir = folder.parent / append_media_tags(base_stem, path_media_tags)
        else:
            target_dir = folder.parent / folder_stem if flatten else old_path.parent
        video_item = RenameItem(
            old_path=old_path,
            new_path=target_dir / f"{new_stem}{old_path.suffix.lower()}",
            kind="movie",
        )
        if include_sidecars and split_versions:
            sidecars = tuple(build_sidecar_items(old_path, target_dir, new_stem))
        elif include_sidecars:
            sidecars = tuple(build_movie_sidecar_items(old_path, target_dir, new_stem, normalize_movie_nfo))
        else:
            sidecars = ()
        plans.append(EpisodePlan(video=video_item, sidecars=sidecars))

    return plans


def media_tags_for_path(
    media_tags: MediaTagOptions | MediaTagResolver | None,
    path: Path,
) -> MediaTagOptions | None:
    if callable(media_tags):
        return media_tags(path)
    return media_tags


def episode_version_target_dir(
    root: Path,
    series_name: str,
    series_year: str,
    season: int,
    media_tags: MediaTagOptions | None,
) -> Path:
    selected_is_season = extract_season_number(root) == season
    show_parent = root.parent.parent if selected_is_season else root.parent
    versioned_show = append_media_tags(show_folder_name(series_name, series_year), media_tags)
    return show_parent / versioned_show / f"Season {season:02d}"


def flatten_plan(plans: list[EpisodePlan]) -> list[RenameItem]:
    return [item for episode_plan in plans for item in episode_plan.all_items]
