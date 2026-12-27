"""Explicit, read-only TMDB lookups. Credentials never enter request URLs."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from library_tools import safe_name


def request(token, endpoint, **params):
    url = "https://api.themoviedb.org/3/" + endpoint + "?" + urlencode(dict(language="de-DE", **params))
    req = Request(url, headers={"Accept": "application/json"})
    req.add_unredirected_header("Authorization", "Bearer " + token.strip())
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def search(token, query, movie):
    kind = "movie" if movie else "tv"
    results = request(token, "search/" + kind, query=query)["results"]
    matches = []
    for row in results:
        title = safe_name(row.get("title" if movie else "name") or "")
        date = row.get("release_date" if movie else "first_air_date") or ""
        if title:
            matches.append((int(row["id"]), title, date[:4] if date[:4].isdigit() else ""))
    return matches


def episode_titles(token, series_id, seasons, cancelled):
    names = {}
    for season in sorted(seasons):
        if cancelled():
            break
        data = request(token, f"tv/{series_id}/season/{season}")
        for row in data["episodes"]:
            title = safe_name(row.get("name") or "")
            if title:
                names[season, int(row["episode_number"])] = title
    return names
