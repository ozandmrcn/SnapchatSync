# SnapchatSync

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none-success)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)

Merge multiple Snapchat data exports into one always-growing local archive with a modern, fully offline viewer.

Every Snapchat export is a snapshot. A newer download may no longer contain data that an older one had, and neither file is a complete history on its own. **SnapchatSync** takes an old export and a new export, merges them into a single `synceddata/` archive, removes duplicates, keeps every media file, and regenerates a browsable HTML viewer that follows the original Snapchat export layout.

The tool is a single Python file, uses only the standard library, and never deletes or overwrites your data.

---

## Highlights

- **Union-only merging** — the archive only grows; nothing is ever deleted.
- **Folder or ZIP input** — every source can be a folder or a `.zip`, mixed freely.
- **Incremental updates** — after the first run, only the new export is added to the existing archive.
- **Recovers missing messages** — messages that exist only in the original HTML subpages are imported back into JSON.
- **Modern offline viewer** — landing page, galleries, lightbox, thumbnails, dark/light theme, per-conversation media view.
- **Automatic backups** — JSON, HTML and other archive folders are copied to `synceddata/backups/<timestamp>/` before each update, with a browsable sync history.
- **Single-account enforcement** — refuses to mix data from two different Snapchat usernames.
- **No dependencies** — no `pip install`, no virtualenv, no build step.

## Requirements

- Python 3.8 or newer (the code only uses the standard library).
- A Snapchat "Download My Data" export, extracted or as a ZIP.

## Quick start

1. Put your exports next to `sync.py`:

   ```
   SnapchatSync/
   ├─ sync.py
   ├─ olddata/      (or olddata.zip)
   └─ newdata/      (or newdata.zip)
   ```

2. Run the script from anywhere — paths are resolved relative to `sync.py`, not the current directory:

   ```bash
   python sync.py
   ```

3. Wait for the summary. Your archive is ready in `synceddata/`.

4. Open `synceddata/index.html` in a browser. Sync history is at `synceddata/backups/index.html`.

On the next Snapchat download, replace the contents of `newdata/` (or `newdata.zip`) with the fresh export and run `python sync.py` again.

## Input sources

| Role | Folder | ZIP | Meaning |
|------|--------|-----|---------|
| Old export | `olddata/` | `olddata.zip` | The first/older Snapchat export |
| New export | `newdata/` | `newdata.zip` | The newest Snapchat export |
| Single source | `firstdata/` | `firstdata.zip` | One export used as the only source (initial setup) |
| Existing archive | `synceddata/` | `synceddata.zip` | The merged archive produced by this tool |

Each role is resolved independently, so combinations such as `olddata.zip` + `newdata/` or `newdata.zip` + `synceddata/` all work.

- If a role has **both** a folder and a ZIP, the tool asks which one to read (for `olddata` and `newdata`).
- If a role has only one form, it is used automatically without asking.
- `synceddata.zip` is only extracted into `synceddata/` when the folder does not exist; an existing folder is never replaced.
- `firstdata` (folder or ZIP) takes priority: when present, it is the only source and `olddata`/`newdata` are ignored.
- The result is **always** written as the `synceddata/` folder, never as a ZIP.

Each source must contain the usual Snapchat export structure: `json/`, `html/`, and, when available, `chat_media/`, `memories/` and `index.html`.

## How a run works

The tool checks whether `synceddata/json/` already exists and picks one of two modes:

### Action 1 — first run (no archive yet)

`olddata` and `newdata` are merged together into a new `synceddata/` archive. If only one of them is present, that one is used. `firstdata` is used alone when it exists.

### Action 2 — subsequent runs (archive exists)

Only `newdata` is merged into the existing `synceddata/`. `olddata` JSON is no longer read because it was already merged in a previous run; it is still scanned so that any media file missing from the archive can be copied over.

### Merge pipeline

1. **Back up** the current archive (only when `synceddata/` already exists).
2. **Merge JSON** — `chat_history.json` and `snap_history.json` are merged per conversation and deduplicated by `Created(microseconds)` (falling back to `Created`), newest first. All other JSON files are merged recursively; object keys are unioned and lists are deduplicated by their identifying field.
3. **Import from HTML** — original `html/chat_history/subpage_*.html` and `html/snap_history/subpage_*.html` pages are parsed to recover messages that are missing from JSON, so nothing is lost when an export omits JSON entries.
4. **Copy media** — `chat_media/`, `memories/`, unknown top-level folders and `html/` asset folders are copied into the archive. Files that already exist are skipped, never overwritten. Media is copied before HTML generation so new thumbnails and galleries are complete.
5. **Regenerate HTML** — all viewer pages are rebuilt from the merged data.
6. **Build the landing page** — `synceddata/index.html` is regenerated with current counts and links.
7. **Record history** — the run is appended to `synceddata/backups/_history.json` and `synceddata/backups/index.html` is refreshed.

The terminal prints a summary at the end: username, conversation counts, subpage counts, media counts and the archive location.

## Output layout

```
synceddata/
├─ index.html                    # modern landing page with counts and section cards
├─ json/                         # merged JSON archive
├─ html/
│  ├─ chat_history.html          # conversation list
│  ├─ snap_history.html          # snap conversation list
│  ├─ saved_media.html           # saved chat media gallery
│  ├─ memories_history.html      # memories gallery
│  ├─ chat_history/subpage_<id>.html
│  ├─ snap_history/subpage_<id>.html
│  ├─ friends.html, account.html, ranking.html, ...
├─ chat_media/                   # saved chat media (images/videos)
├─ memories/                     # memory media files
└─ backups/
   ├─ <YYYYMMDD_HHMMSS>/         # copies of json/, html/ and other folders
   │  └─ meta.json
   ├─ _history.json              # machine-readable run history
   └─ index.html                 # browsable sync history
```

The following viewer pages are regenerated on every run:

- **Conversations:** `chat_history.html`, `snap_history.html`, and one subpage per conversation under `chat_history/` and `snap_history/`.
- **Galleries:** `saved_media.html`, `memories_history.html`.
- **Tables:** `friends.html`, `story_history.html`, `account_history.html`, `terms_history.html`, `snapchat_ai.html`.
- **Account and activity:** `account.html`, `user_profile.html`, `ranking.html`, `location_history.html`, `subscriptions.html`, `cameos_metadata.html`, `bitmoji.html`, `snap_map_places_history.html`, `in_app_reports.html`, `talk_history.html`.
- **Static pages:** `faq.html`, `in_app_surveys.html`, `feature_emails.html`, `search_history.html` are copied from the newest source and restyled.

## Viewer features

- **Landing page** — dark, Snapchat-styled overview with the account name, conversation/media/memory counts and a card for every section that exists.
- **Chat and snap subpages** — messages rendered as cards with type badges; media attached to a message is shown inline as a thumbnail.
- **Lightbox** — click any media to open it large, with previous/next buttons, arrow-key and `Esc` support, and a thumbnail strip. The strip has scroll arrows and shows real first-frame previews for videos.
- **Per-conversation media button** — a floating **Media (N)** button opens every media item in that conversation in the lightbox.
- **Saved media gallery** (`saved_media.html`) — all `chat_media/` files, newest first, 75 per page with numbered page buttons. Cards show direction, person, conversation and date when the data allows it (for example `Me → someone · 2026-07-20`), plus the source (Chat/Snap).
- **Memories gallery** (`memories_history.html`) — grid of all memories, newest first, with date, location and type. Items without a usable download URL are matched to files by date, and files on disk are listed even when no JSON record exists.
- **My AI page** — card layout with colored `SNAP`/`CHAT` badges instead of a plain table.
- **Account page** — includes a table of the usernames found in the merged sources.
- **Dark/light theme** — toggle on every regenerated page; the choice is stored in `localStorage` and respects the system preference on first load.
- **Turkish interface** — English section and record names from the export are translated to Turkish, so the generated archive UI is Turkish even when the source data is English.

## Safety guarantees

- **No deletions.** Merging is additive; the archive can only grow.
- **No media overwrites.** A file is copied only if it does not already exist at the destination.
- **Backups before changes.** When the archive exists, `json/`, `html/` and other archive folders are copied to `synceddata/backups/<timestamp>/` first. Media folders are excluded from backups to avoid duplicating gigabytes of files.
- **Nothing is written as a ZIP.** The result is always the `synceddata/` folder.
- **One account only.** If `json/account.json` reports different usernames in the merged sources, the run stops with an error instead of mixing two people's data.

## Username handling

The username is read from `json/account.json` → `Basic Information` → `Username` in each source:

- Same username everywhere, or only one source has a username → the merge continues normally.
- Different usernames → the run is aborted on purpose with a list of the detected usernames. Merge the data of a single account at a time.

## Troubleshooting

| Problem | Cause / fix |
|---------|-------------|
| `HATA: Ne olddata ne de newdata bulunamadı.` | Neither source is next to `sync.py`. Add `olddata/` or `newdata/` (or their ZIPs). |
| Run stops with two usernames listed | The sources belong to different Snapchat accounts; this is blocked by design. |
| A page is missing from the archive | The source export did not include that page's HTML shell, so it cannot be regenerated. |
| Turkish characters look broken in the console | Terminal encoding only. Generated files are written as UTF-8. |
| Something failed | The traceback is written to `__pycache__/last_error.log` in the working directory. |

## Notes and limitations

- The **documentation is English; the generated viewer UI is Turkish**, because the HTML templates and translation table are built into `sync.py`.
- There are no command-line flags. Behavior is controlled purely by which folders/ZIPs are present.
- The whole JSON archive is loaded into memory; this is fine for typical Snapchat exports but not intended for multi-gigabyte datasets.
- The tool never removes old data, so if you delete a conversation on Snapchat, its archived copy remains.
- `olddata/` JSON can be discarded after the first successful sync, but keep the folder (or at least its media) if you want missing media files to be recoverable.

## Repository layout

| Path | Purpose |
|------|---------|
| `sync.py` | The entire tool: input resolution, JSON/HTML merging, media copying, viewer generation, backups |
| `README.md` | This document |
| `LICENSE` | MIT license |
| `AGENTS.md` | Repository instructions for AI coding agents |
| `olddata/`, `newdata/`, `firstdata/`, `synceddata/`, `*.zip` | Local data (git-ignored) |

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Ozan Demircan.
