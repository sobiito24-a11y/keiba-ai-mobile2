"""Streamlit Cloud entrypoint for Keiba AI Mobile."""

import importlib
import app

if getattr(app, "DISPLAY_RELEASE", None) != "2026.12.21-nar-pedigree-1":
    importlib.invalidate_caches()
    for module in ("prestart_display", "pedigree_fit", "nar_blood", "pedigree_reference",
                   "game_ui_frames", "game_ui_uploads", "race_explorer_ui", "game_race_ui"):
        importlib.reload(importlib.import_module("core." + module))
    importlib.reload(app)

main = app.main


if __name__ == "__main__":
    main()
