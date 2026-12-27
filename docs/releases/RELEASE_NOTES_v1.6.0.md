# Jellyfin Episode Renamer v1.6.0 – Smart Preview & Automation

Double-click a video in Preview to correct its season or episode. The preview updates associated files, shows how each number was assigned and highlights gaps between observed episodes.

## New in Tools

- **Auto preview** scans mixed movie and series folders. Review destinations and conflicts before applying all eligible jobs. Optional ffprobe tags distinguish media versions.
- **Find titles on TMDB** looks up movies, shows and German episode names. Enter a TMDB API Read Access Token when prompted. Local workflows work offline.
- **Review release extras** moves selected files into a hidden review folder for later recovery.
- **Rename history** restores earlier runs, including review moves. Undo dependent jobs newest first.

## Fixes and safeguards

- Multi-season collections retain individual release folders, loose episodes and specials.
- Dropping a season in Show mode enables numbering from paths.
- Missing rename sources and occupied temporary paths stop the job before the first move.

## Getting started

Extract the ZIP into a new folder. Use Python 3.10+ with Tkinter and start `run-gui.command` on macOS, `run-gui.bat` on Windows or `run-gui.sh` on Linux. Drag and drop requires `tkinterdnd2`. Keep your existing settings and history when upgrading.

[German desktop guide](https://github.com/stunt1337/jellyfin-episode-renamer/blob/v1.6.0/docs/GUI_TOOLS.md) · [README](https://github.com/stunt1337/jellyfin-episode-renamer/blob/v1.6.0/README.md)
