# Textual Scrollable Article UI Plan

## Problem and approach

The default CLI path currently prints a static Rich `WikiLayout`; `ui.py` has a Rich-rendered article viewport and scroll offset but no interactive event loop. Add a dedicated Textual app module to own app initialization, terminal presentation/configuration, key bindings, and wiring to the existing UI. Reuse the current Rich panel/rendering work where practical, while placing article text and the infobox in independently scrollable Textual containers.

## Scope and behavior

- Launch the Textual UI for the default article command when stdin and stdout are terminals. If Textual is unavailable or encounters a recognized terminal-startup failure, report the failure and try a `rich.Live` TTY fallback. If that fallback encounters a recognized terminal-rendering failure, report it and degrade to plain text rather than crashing. When stdin and stdout are not both terminals, use plain-text article output; leave `--list` and `--search` behavior unchanged.
- Keep the title, references, and infobox regions in the existing overall layout. The references region remains fixed and lists only references whose markers occur in the currently visible article text or visible infobox rows.
- Start keyboard focus on article content. Up/Down and Page Up/Page Down scroll the focused article or infobox; Tab switches focus between those panels. Other panels remain fixed for this initial version.
- The Textual references panel is keyboard-focusable; Tab cycles through article, infobox, and references. Up/Down select a visible reference, Enter opens it, and `b` or Backspace returns to the previous article.
- Load linked articles through a callback supplied by the CLI and run network fetches in a Textual worker. Report fetch failures and keep the current article open.
- In the Rich.Live fallback, scrolling either content pane moves both proportionally through their respective scrollable ranges, so both panes reach their ends together; references are derived from markers visible in either pane.
- In plain-text mode, print infobox content followed by article text. When both stdin and stdout are terminals, allow link selection by number or unique text match (list ambiguous matches), `b` for back, and `q` or blank Enter to quit; otherwise print once and exit. Terminal detection selects interactive versus one-shot behavior; when interactive, navigation semantics remain consistent.
- The `textual` dependency is already declared; avoid dependency changes unless implementation reveals a concrete need.

## Todos

1. **DONE — todo-1-textual-app — Adding Textual app module**
   - Implement `src/wikicli/app.py` to initialize and compose the Textual app.
   - Reuse existing UI data and define focus and scrolling controls.
   - Keep `src/wikicli/ui.py` unchanged unless implementation requires it.

2. **DONE — todo-2-scrollable-references — Adding scrollable panels and references**
   - Make article and infobox content independently scrollable.
   - Update the fixed references panel from markers visible in the article text or infobox rows.
   - Depends on todo-1-textual-app.

3. **DONE — todo-3-cli-textual-dispatch — Wiring interactive CLI dispatch**
   - Launch Textual for the default article command only in interactive terminals.
   - Preserve the then-current Rich fallback; its behavior is extended by rich-live-fallback.
   - Leave `--list` and `--search` behavior unchanged.
   - Depends on todo-1-textual-app.

4. **DONE — rich-live-fallback — Adding Rich.Live and plain-text fallbacks**
   - Add a repeatable Rich.Live TTY renderer for Textual-unavailable and recognized terminal-startup failures.
   - Keep title and references fixed; scrolling either content pane moves both proportionally through their respective scrollable ranges so both ends coincide, with references filtered to visible markers from both panes.
   - Support TTY keyboard scrolling without adding dependencies.
   - When stdin and stdout are not both terminals, print the infobox then article as plain text and exit. When both are terminals, support link selection by number or unique text match (listing ambiguous matches), `b` back, and `q` or blank Enter to quit. Keep navigation semantics consistent across interactive renderers.
   - Report Textual import failures and recognized terminal-startup errors, then try Rich.Live. If Rich.Live encounters a recognized terminal-rendering failure, report it and continue to plain text; do not crash on these expected environment failures.
   - Keep unexpected application failures visible rather than silently misclassifying them as fallback conditions. Define and test the recognized environment-error boundaries instead of catching all exceptions.
   - Preserve `--list` and `--search` behavior.
   - Fix the unavailable-Textual path: the current import guard prints a warning but leaves the TTY dispatch attempting to use an undefined `WikiApp`.
   - Depends on todo-1-textual-app and todo-2-scrollable-references.

5. **DONE — todo-5-textual-tests — Adding and running focused validation**
   - Add focused tests for scrolling, visible references, CLI dispatch, Textual import/startup fallback and propagation of unexpected errors, proportional Rich.Live scroll synchronization, and plain-text output/navigation in interactive and non-interactive modes.
   - Run the focused and full existing pytest suites where practical.
   - Run compile checks.
   - Depends on todo-2-scrollable-references, todo-3-cli-textual-dispatch, and rich-live-fallback.

6. **DONE — textual-reference-navigation — Adding Textual reference navigation**
   - Replace the display-only reference table with a focusable list of visible links.
   - Support keyboard selection, Enter to load the selected article, and `b`/Backspace to return to the previous article.
   - Inject the article loader from the CLI, run fetches in a Textual worker, and surface network errors without losing the current article.
   - Add focused tests for opening links, back navigation, fetch failures, and CLI loader wiring.
   - Depends on todo-1-textual-app and todo-2-scrollable-references.

## Notes

- The parser numbers internal links and inserts `[n]` markers into article text; infobox extraction also retains text markers. Use these markers to derive the currently visible reference subset.
- The default non-TTY article path currently renders the static Rich layout instead of the planned plain-text fallback. `--search` uses a separate pager/browser path; preserve its current behavior rather than folding it into this fallback.
- Existing `test/` tests use pytest. Keep changes localized to `src/wikicli/app.py`, `src/wikicli/ui.py`, `src/wikicli/__main__.py`, and focused tests under `test/`.
- Advance between fallback stages for recognized environment failures, reporting each one; unexpected application errors must remain visible and must not be silently treated as environment failures.
- `WikiApp` previously rendered visible references as a static Rich table; the Textual navigation task extends this panel without changing Rich.Live or plain-text navigation.
