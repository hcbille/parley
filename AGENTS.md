# Parley

Parley is a set of chat themes for T3 Code, installed by `install.py`. The README describes each option for humans; this file tells an agent how to install for a user.

## Installing for a user

The installer's own interview runs only in an interactive terminal. As an agent you run the interview yourself, then pass every answer as a flag. Any flag turns the installer's interview off.

1. **Check the prerequisites.** Python 3 runs, and T3 Code's data folder exists (`~/.t3/userdata` by default; `--userdata` points elsewhere).
2. **Read the current state.** Run `python3 install.py --dry-run </dev/null`. It prints the saved choices of an earlier install, or the defaults when there is none. The installer keeps every choice you don't pass a flag for, so an earlier install's settings carry over.
3. **Gather the lists the questions need.**
   - Palettes: `python3 install.py --list-palettes`.
   - Projects (no flag lists them):
     ```sh
     python3 -c "import install, pathlib; print(sorted(install.project_list(pathlib.Path.home()/'.t3/userdata')))"
     ```
4. **Ask the questions below**, a few at a time, showing the current value as the default. Skip a question when its condition doesn't hold. Use only values the user gives.
5. **Show the command, then dry-run it.** Build one command from the answers, add `--dry-run`, run it, and show the user the output.
6. **Install.** Run the same command without `--dry-run`.
7. **Read back.** Confirm `~/.t3/userdata/themes/` holds `parley.json` plus one file per texture (and `parley-wallpaper.json` when a wallpaper was chosen), and that the install output ends with "All found". Done when both hold.
8. **Tell the user the next step:** pick a "Parley · …" theme in T3 Code's settings; if one was already active, switch to another theme and back to reload the CSS.

## The questions

Each answer maps to a flag. Ask every question so the user goes through all the options.

| # | Question | Condition | Flag |
|---|---|---|---|
| 1 | Which projects get the Messenger look (two-sided chat bubbles, pill composer)? | always | `--project "NAME"` per project, or `--no-projects` |
| 2 | Should the other projects get Parley's default chat style, or keep T3 Code's own look? | always | `--default-chat` / `--no-default-chat` |
| 3 | In Messenger projects, show copy/edit/fork/reply buttons when you hover a bubble, or hide them? | at least one Messenger project | `--hover-actions` / `--no-hover-actions` |
| 4 | Which palette? | always | `--palette ID` |
| 5 | Switch between the palette's light and dark version with the system appearance? | the palette has a pair in `--list-palettes` | `--auto` / `--no-auto` |
| 6 | Which accent colour (your bubbles, links, buttons)? A hue name or a hex colour; or keep the palette's own. | always | `--accent HUE\|#HEX` |
| 7 | Replace any single palette colour? Slots are listed by `--list-palettes`. | always | `--colour SLOT=#HEX` per slot; `--reset-colours` clears earlier accent and colours |
| 8 | Hide the open sidebar until you point at the window's left edge? | always | `--sidebar-on-hover` / `--no-sidebar-on-hover` |
| 9 | Add a custom wallpaper theme from a local image (.webp, .png, .jpg, .jpeg, max 16 MB)? | always | `--wallpaper PATH`, or `--no-wallpaper` to remove one |
| 10 | How visible should the wallpaper be, from 0 to 1? Default 0.25. | a wallpaper is chosen | `--wallpaper-opacity N` |

Project names must match T3 Code's project names exactly; a name with no match yet is kept and applies once that project exists.

Example, built from answers:

```sh
python3 install.py --project "Sage" --default-chat --hover-actions \
  --palette solarized-dark --auto --accent cyan --no-sidebar-on-hover --no-wallpaper
```

## Uninstalling

`python3 install.py --uninstall` backs up and removes the Parley themes. Backups go to `~/.t3/userdata/theme-backups/`.
