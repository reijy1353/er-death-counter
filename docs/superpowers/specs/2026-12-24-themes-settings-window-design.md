# 0.6.0: quiet theme + settings window

## Why

The box is nice but always there. The quiet theme lets you enjoy the game and only notice the
counter when you need it. Changing the look should be easy: scroll through the options in a small
window, see them live, save. Editing `settings.ini` by hand keeps working.

## What you get

**Themes.** `box` is the current look and stays the default. `quiet` is only text over the game,
no background, top-right corner like the box.

| Setting (`[overlay]`) | Values | Default |
|---|---|---|
| `theme` | `box`, `quiet` | `box` |
| `quiet_look` | `number`, `one_line`, `two_lines` | `two_lines` |
| `quiet_mode` | `faint`, `glow`, `hidden` | `glow` |
| `quiet_opacity` | 0.10 to 1.0 | 0.35 |
| `color` | `gold`, `white`, `red`, `blue` (pale), or a code like `#c8b27a` | `gold` |

- `opacity` (0.70) stays the box's own setting. `color` works on both themes.
- Two lines = boss name, then `40  ·  Total 112`. One line = `Tree Sentinel  ·  40`.
  Number = `40`.
- `glow`: lights up to 0.95 for 4 seconds, then fades back to faint. `hidden`: the same, but fades
  to nothing. `faint`: never lights up for events.
- It lights up on a death, when a fight starts and when a boss is saved.
- Quiet has no status line. Messages that matter ("Saved! F8 again = undo", errors, "Couldn't read
  the name - F7") show under the text for a few seconds, in every mode, also `faint` and `hidden`.
- F11, only-over-the-game, dragging and right-click = close work like on the box.

**Settings window.** `settings.bat` opens it. One row per setting (theme, look, behaviour,
strength, color), a live preview, a "Fake death" button to see the glow, and Save.

- Up / down picks a row, left / right changes it, the mouse works too. Keys only work inside the
  window: no global hotkeys, they would react while you play.
- Strength changes `opacity` on the box theme and `quiet_opacity` on the quiet theme.
- Save changes only the values in `settings.ini`. Comments, other sections and unknown lines stay.
  Missing settings are added with their comment.
- The running counter notices the saved file and changes its look without a restart. The settings
  window also works when the counter isn't running.
- Broken or missing values fall back to the defaults, like today.

## Not in 0.6.0

- Changing the F6-F11 hotkeys.
- Boss test fixes and the GitHub release: later (0.6.1).

## Approaches

1. **Window + live update (picked).** Real preview, no restart. Most work.
2. Text menu inside the `.bat`. Simple, but can't show a preview.
3. Window, restart the counter after saving. Less code, annoying to use.

## Left to the builder

Window layout details, how the counter notices the change (checking the file's modified time is
enough), and how the files are split. The preview must use the same drawing code as the overlay,
so it can't look different from the real thing. The prototype in `.superpowers/` is throwaway.
