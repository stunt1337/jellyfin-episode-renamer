"""Episode numbering hints for the interactive preview."""
import re
from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class EpisodeNumber:
    season: int
    start: int
    end: int | None
    source: str

    @property
    def code(self):
        tail = f"-E{self.end:02d}" if self.end is not None else ""
        return f"S{self.season:02d}E{self.start:02d}{tail}"


def parse_edit(value: str) -> EpisodeNumber:
    match = re.fullmatch(r"S([0-9]{1,2})E([0-9]{1,3})(?:-E([0-9]{1,3}))?", value.strip(), re.I)
    if not match:
        raise ValueError("Enter S01E03 or S01E03-E04.")
    season, start, end = match.groups()
    if end and int(end) <= int(start):
        raise ValueError("The last episode must follow the first.")
    return EpisodeNumber(int(season), int(start), int(end) if end else None, "Manual")


def episode_gaps(numbers):
    spans = defaultdict(list)
    for number in numbers:
        if number.season:
            spans[number.season].append((number.start, number.end or number.start))
    gaps = []
    for season, ranges in sorted(spans.items()):
        last = None
        for start, end in sorted(ranges):
            if last is not None and start > last + 1:
                gaps.append(EpisodeNumber(season, last + 1, start - 1 if start > last + 2 else None, "Gap").code)
            last = max(last or 0, end)
    return gaps
