# Textual Scrollable Article UI Plan

## Problem and approach

The default CLI path currently prints a static Rich `WikiLayout`; `ui.py` has a Rich-rendered article viewport and scroll offset but no interactive event loop. Add a dedicated Textual app module to own app initialization, terminal presentation/configuration, key bindings, and wiring to the existing UI. Reuse the current Rich panel/rendering work where practical, while placing article text and the infobox in independently scrollable Textual containers.

## Scope and behavior

- Launch the Textual UI for the default article command when stdin and stdout are terminals. Keep the current non-interactive Rich rendering as the fallback; leave `--list` and `--search` behavior unchanged.
- Keep the title, references, and infobox regions in the existing overall layout. The references region remains fixed and lists only references whose markers occur in the currently visible article text or visible infobox rows.
- Start keyboard focus on article content. Up/Down and Page Up/Page Down scroll the focused article or infobox; Tab switches focus between those panels. Other panels remain fixed for this initial version.
- The `textual` dependency is already declared; avoid dependency changes unless implementation reveals a concrete need.

## Todos

1. Add a Textual app module to configure and initialize the app, compose the existing UI panels, and define focus and scrolling controls.
2. Make article and infobox content independently scrollable; update the fixed references panel from markers visible in both viewports.
3. Wire the default CLI path to launch Textual only for interactive terminals and preserve the current non-TTY rendering; keep list/search modes untouched.
4. Add focused tests for scrolling, visible references, and CLI dispatch; run the focused and full existing test suites plus compile checks.

## Notes

- The parser numbers internal links and inserts `[n]` markers into article text; infobox extraction also retains text markers. Use these markers to derive the currently visible reference subset.
- Existing `test/` tests use pytest. Keep changes localized to `src/wikicli/app.py`, `src/wikicli/ui.py`, `src/wikicli/__main__.py`, and focused tests under `test/`.
