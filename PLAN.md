# Textual Scrollable Article UI Plan

## Problem and approach

The default CLI path currently prints a static Rich `WikiLayout`; `ui.py` has a Rich-rendered article viewport and scroll offset but no interactive event loop. Add a dedicated Textual app module to own app initialization, terminal presentation/configuration, key bindings, and wiring to the existing UI. Reuse the current Rich panel/rendering work where practical, while placing article text and the infobox in independently scrollable Textual containers.

## Scope and behavior

- Launch the Textual UI for the default article command when stdin and stdout are terminals. Keep the current non-interactive Rich rendering as the fallback; leave `--list` and `--search` behavior unchanged.
- Keep the title, references, and infobox regions in the existing overall layout. The references region remains fixed and lists only references whose markers occur in the currently visible article text or visible infobox rows.
- Start keyboard focus on article content. Up/Down and Page Up/Page Down scroll the focused article or infobox; Tab switches focus between those panels. Other panels remain fixed for this initial version.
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

3. **todo-3-cli-textual-dispatch — Wiring interactive CLI dispatch**
   - Launch Textual for the default article command only in interactive terminals.
   - Preserve Rich rendering for non-TTY output.
   - Leave `--list` and `--search` behavior unchanged.
   - Depends on todo-1-textual-app.

4. **todo-4-textual-tests — Adding and running focused validation**
   - Add focused tests for scrolling, visible references, and CLI dispatch.
   - Run the focused and full existing pytest suites where practical.
   - Run compile checks.
   - Depends on todo-2-scrollable-references and todo-3-cli-textual-dispatch.

## Notes

- The parser numbers internal links and inserts `[n]` markers into article text; infobox extraction also retains text markers. Use these markers to derive the currently visible reference subset.
- Existing `test/` tests use pytest. Keep changes localized to `src/wikicli/app.py`, `src/wikicli/ui.py`, `src/wikicli/__main__.py`, and focused tests under `test/`.
