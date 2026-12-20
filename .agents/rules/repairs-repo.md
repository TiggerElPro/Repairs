---
description: Rules for maintaining this console repair portfolio repository and syncing Wallapop listings.
---

# Console Repair Portfolio Rules

- **Language:** Write all documentation, folder slugs, README files, and commit messages in **English**. Translate Spanish Wallapop titles cleanly into English.
- **No dates in folder names or README templates:** Use sequential 3-digit numbering only (`repairs/001-console-slug/`, `repairs/002-console-slug/`, ...).
- **Never overwrite edited notes:** When syncing from Wallapop, run `python scripts/sync_wallapop.py` (use `--dry-run` first to review). Existing folders under `repairs/`, their `README.md` files, and existing rows in the root `README.md` summary table must NEVER be overwritten.
- **New listing template:** Every new repair folder must contain `photos/photo-1.jpg`, `photo-2.jpg`, etc., and a `README.md` matching `TEMPLATE.md` (`# Repair #[NUMBER] - [English Console Title]`, `## Problem`, `## Repair Explanation`, `## Photos`).
- **Root index:** Keep the `<!-- NEW_REPAIRS_HERE -->` marker at the bottom of the summary table in `README.md` so future syncs append new entries with Status `Pending notes`.
- **Tracking synced items:** Do not delete `scripts/manifest.json` — it tracks Wallapop item IDs to prevent duplicate folders on future runs.
- **Filtering:** Only include gaming consoles, handhelds, controllers, and console repair parts. Exclude standalone games, books, phones, watches, clothing, and household items.
