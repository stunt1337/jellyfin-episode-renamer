"""Optional tools for the desktop application."""
import os
import tkinter as tk
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from tkinter import ttk, messagebox, simpledialog

import tmdb_client
from library_tools import auto_jobs, release_candidates, review_plan
from rename_ops import rename_files, rename_history_runs, restore_run


class LibraryTools:
    def add_tools(self, frame):
        button = ttk.Menubutton(frame, text="Tools")
        menu = tk.Menu(button, tearoff=False)
        button.configure(menu=menu)
        button.grid(row=0, column=1, padx=(8, 0))
        for label, command in [
            ("Auto preview…", self.auto_preview),
            ("Find titles on TMDB…", self.lookup_titles),
            ("Clear TMDB episode names", self.clear_titles),
            ("Review release extras…", self.review_extras),
            ("Rename history…", self.history_dialog),
            ("About TMDB…", self.tmdb_credits),
        ]:
            menu.add_command(label=label, command=command)
        self.tmdb_names = {}
        self.tmdb_context = None

    def background(self, title, work, done):
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        dialog.grab_set()
        cancelled = Event()
        result = Queue()
        ttk.Label(dialog, text=title + " …", padding=20).pack()

        def cancel():
            cancelled.set()
            dialog.destroy()

        ttk.Button(dialog, text="Cancel", command=cancel).pack(pady=10)
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        folder = self.folder_var.get()

        def worker():
            try:
                result.put(work(cancelled.is_set))
            except Exception as exc:
                result.put(exc)

        def poll():
            if cancelled.is_set():
                return
            if result.empty():
                self.after(80, poll)
                return
            dialog.destroy()
            if folder != self.folder_var.get():
                return
            value = result.get()
            if isinstance(value, Exception):
                self.show_error(title, str(value))
            else:
                done(value)

        Thread(target=worker, daemon=True).start()
        poll()

    def choose_rows(self, title, labels, action, callback, multiple=False):
        if not labels:
            messagebox.showinfo(title, "No matching entries.")
            return
        window = tk.Toplevel(self)
        window.title(title)
        window.transient(self)
        window.grab_set()
        window.geometry("780x400")
        listing = tk.Listbox(window, selectmode="extended" if multiple else "browse", exportselection=False)
        for axis in ("y", "x"):
            bar = ttk.Scrollbar(window, orient="vertical" if axis == "y" else "horizontal",
                                command=getattr(listing, axis + "view"))
            bar.pack(side="right" if axis == "y" else "bottom", fill=axis)
            listing.configure(**{axis + "scrollcommand": bar.set})
        for label in labels:
            listing.insert("end", label)

        def submit():
            selected = listing.curselection()
            if selected:
                window.destroy()
                callback(selected)

        ttk.Button(window, text=action, command=submit).pack(side="bottom", pady=8)
        listing.pack(fill="both", expand=True)

    def library_root(self):
        value = self.folder_var.get().strip()
        root = Path(value).expanduser().resolve()
        if not value or not root.is_dir():
            messagebox.showerror("Folder", "Choose an existing folder first.")
            return None
        return root

    def auto_preview(self):
        root = self.library_root()
        if not root:
            return
        scan = messagebox.askyesnocancel("Auto preview", "Scan codecs and resolution with ffprobe?\n"
                                         "Choose No for filename detection only.")
        if scan is None:
            return
        extensions = self.video_extensions()
        self.background("Inspecting downloads", lambda stop: auto_jobs(root, extensions, scan, stop),
                        lambda jobs: self.show_batch_dialog(jobs) if jobs else
                        messagebox.showinfo("Auto preview", "No videos found."))

    def review_extras(self):
        root = self.library_root()
        if not root:
            return
        extensions = self.video_extensions()

        def display(rows):
            def move(indices):
                try:
                    items = review_plan(root, [rows[i][0] for i in indices])
                    if messagebox.askyesno("Move to review", f"Move {len(items)} selected file(s) to "
                                            f"{root / '.jellyfin-review'}? Restore via Rename history."):
                        rename_files(items, cleanup_empty_dirs=False)
                        self.clear_preview_state()
                        self.status_var.set(f"Moved {len(items)} file(s) to review.")
                except (ValueError, OSError, RuntimeError) as exc:
                    self.show_error("Release review", str(exc))
            self.choose_rows("Release extras", [f"{reason}    {p.relative_to(root)}" for p, reason in rows],
                             "Move selected to review…", move, True)
        self.background("Finding release extras", lambda stop: list(release_candidates(root, extensions, stop)), display)

    def history_dialog(self):
        runs = [r for r in reversed(rename_history_runs()) if r.get("items") and not r.get("undone_at")]

        def restore(indices):
            run = runs[indices[0]]
            entries = run["items"]
            sample = "\n".join(f"{e['new_path']} → {e['old_path']}" for e in entries[:5])
            if not messagebox.askyesno("Undo run", f"Restore {len(entries)} item(s)?\n\n{sample}"):
                return
            try:
                count = restore_run(run)
                self.clear_preview_state()
                self.status_var.set(f"Restored {count} item(s).")
            except (OSError, RuntimeError, ValueError) as exc:
                self.show_error("Cannot undo", str(exc))
        labels = [f"{r['run_id']}   {len(r['items'])} items   {r['items'][0]['old_path']}" for r in runs]
        self.choose_rows("Rename history", labels, "Undo selected run…", restore)

    def clear_titles(self):
        self.tmdb_names = {}
        self.tmdb_context = None
        if self.plan:
            self.preview()

    def tmdb_credits(self):
        window = tk.Toplevel(self)
        window.title("About TMDB")
        logo = tk.PhotoImage(file=str(Path(__file__).parent / "docs" / "tmdb.png"))
        window.logo = logo
        ttk.Label(window, image=logo, padding=16).pack()
        ttk.Label(window, text="This product uses the TMDB API but is not endorsed or certified by TMDB.",
                  padding=12, wraplength=380).pack()
        ttk.Button(window, text="Close", command=window.destroy).pack(pady=8)

    def lookup_titles(self):
        query = self.series_var.get().strip()
        movie = self.movie_mode_var.get()
        if not query or not self.library_root():
            messagebox.showinfo("TMDB", "Choose a folder and enter a title.")
            return
        if not messagebox.askokcancel("TMDB", f"Search TMDB for “{query}” in German?\n"
                                     "This product uses the TMDB API but is not endorsed or certified by TMDB."):
            return
        token = os.environ.get("TMDB_READ_TOKEN") or simpledialog.askstring(
            "TMDB", "API Read Access Token (not saved)", show="*", parent=self)
        if not token:
            return

        def results(matches):
            def select(indices):
                identifier, title, year = matches[indices[0]]
                self.tmdb_names = {}
                self.series_var.set(title)
                self.year_var.set(year)
                self.preview()
                if movie or not self.plan:
                    return
                seasons = {n.season for n in self.review_numbers.values()}
                if not seasons or not messagebox.askyesno("TMDB", f"Load episode names for {len(seasons)} season(s)?"):
                    return

                def apply_names(names):
                    self.tmdb_context = (self.folder_var.get(), title, year)
                    self.tmdb_names = names
                    self.preview()
                self.background("Loading episode names",
                                lambda stop: tmdb_client.episode_titles(token, identifier, seasons, stop), apply_names)
            self.choose_rows("TMDB results", [f"{t} ({y})    TMDB {i}" for i, t, y in matches],
                             "Use selected title and year", select)
        self.background("Searching TMDB", lambda stop: tmdb_client.search(token.strip(), query, movie), results)
