"""Tkinter overlay: small always-on-top box + boss search popup."""
from __future__ import annotations

import time
import tkinter as tk
from typing import Callable

from .bosses import search
from .fonts import ui_font
from .settings import COLORS, Settings, color_code
from .state import CounterState
from .themes import BG, DIM, NO_NAME, TEXT, BoxView, QuietView
from .words import translate


def _foreground_window() -> int:
    import ctypes

    return ctypes.windll.user32.GetForegroundWindow()


def _steal_focus(hwnd: int) -> None:
    """Bring hwnd to the front even when another app (the game) has focus.
    Windows blocks plain SetForegroundWindow from background apps, so we briefly
    attach to the foreground window's input thread first."""
    import ctypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    fg = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg, None)
    me = kernel32.GetCurrentThreadId()
    attached = fg_thread and fg_thread != me and user32.AttachThreadInput(me, fg_thread, True)
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(me, fg_thread, False)


def _give_focus_back(hwnd: int) -> None:
    import ctypes

    if hwnd:
        ctypes.windll.user32.SetForegroundWindow(hwnd)


FG = COLORS["gold"]  # popups
SELECT = "#4a3f22"  # dark gold highlight
NO_BOSS = "— No boss (exploring) —"

BRIGHT = 0.95  # the quiet theme while it's lit up
GLOW_MS = 4000
MESSAGE_MS = 5000
FADE_STEP, FADE_MS = 0.03, 30
TITLE_BAR = 40  # about how much Windows adds to a popup's height


class Overlay:
    def __init__(self, root: tk.Tk | tk.Toplevel, settings: Settings | None = None,
                 preview: bool = False) -> None:
        """preview = inside the settings window: can't be moved or closed, stays where it's put."""
        self.root = root
        self.preview = preview
        self.font = ui_font()  # Cinzel (bundled) or Segoe UI if it can't load
        root.title("ER Death Counter")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        self._dragged = False  # until the user drags it, keep the box in its corner

        self.box = BoxView(root, self.font)
        self.quiet = QuietView(root, self.font)
        self.boss_label = self.box.boss_label
        self.count_label = self.box.count_label
        self.status_label = self.box.status_label
        if not preview:
            for w in (root, *self._all_widgets(root)):
                w.bind("<ButtonPress-1>", self._drag_start)
                w.bind("<B1-Motion>", self._drag_move)
                w.bind("<Button-3>", lambda e: root.destroy())  # right-click = close

        self._user_hidden = False  # F11
        self.auto_visible = True  # False while another app is in front
        self._popup: tk.Toplevel | None = None
        self._drag = (0, 0)
        self._anchor = ("right", 0, 0)  # where you dragged it: (side, x of that side, y)
        self._shown: tuple[CounterState, str] = (CounterState(), "")
        self._message: str | None = None  # last message from render
        self._note = ""  # message on the quiet theme right now
        self._note_job: str | None = None
        self._light_job: str | None = None  # waiting to fade, or fading
        self._light_until = 0.0
        self.settings = settings or Settings()
        self.apply(self.settings)

    def _all_widgets(self, parent: tk.Misc) -> list[tk.Misc]:
        found = []
        for child in parent.winfo_children():
            found += [child, *self._all_widgets(child)]
        return found

    # --- display -----------------------------------------------------------
    def apply(self, settings: Settings) -> None:
        """Change the look, also while running."""
        if settings.corner != self.settings.corner:
            self._dragged = False  # a new corner wins over where you dragged it
        missed = self._message if settings.theme != self.settings.theme else None
        self.settings = settings
        self._clear_note()
        quiet = settings.theme == "quiet"
        color = color_code(settings.color)
        self.box.pack_forget()
        self.quiet.pack_forget()
        if quiet:
            self.root.configure(bg=BG)
            self.quiet.pack(fill="both", expand=True)
        else:
            self.root.configure(bg=color)  # 1px showing around the box = border
            self.box.pack(fill="both", expand=True, padx=1, pady=1)
        self.root.attributes("-transparentcolor", BG if quiet else "")
        self._rest()
        self._draw()
        if missed:
            self.say(missed)  # the box had it in its status line

    def render(self, state: CounterState, status: str, message: str | None = None) -> None:
        """message: worth knowing even without a status line, so the quiet theme shows it a moment."""
        self._shown = (state, status)
        if message != self._message:
            self._message = message
            if message:
                self.say(message)
            else:
                self._clear_note()
        self._draw()

    def _draw(self) -> None:
        state, status = self._shown
        color = color_code(self.settings.color)
        if self.settings.theme == "quiet":
            self.quiet.draw(state, self.settings.quiet_look, self._note, color, self._side(),
                            self.settings.language)
        else:
            self.box.draw(state, status, color, self.settings.language)
        if not self.preview:
            self._place()

    # --- quiet theme: lighting up ------------------------------------------
    def glow(self) -> None:
        """Something happened (death, fight, kill)."""
        if self.settings.theme == "quiet" and self.settings.quiet_mode != "faint":
            self._light_up(GLOW_MS)

    def say(self, text: str) -> None:
        """Show text under the counts for a moment. The box has its status line for that."""
        if self.settings.theme != "quiet":
            return
        self._clear_note()
        self._note = text
        self._note_job = self.root.after(MESSAGE_MS, self._note_over)
        self._light_up(MESSAGE_MS)
        self._draw()

    def _note_over(self) -> None:
        self._clear_note()
        self._draw()

    def _clear_note(self) -> None:
        if self._note_job:
            self.root.after_cancel(self._note_job)
        self._note_job, self._note = None, ""

    def _rest_opacity(self) -> float:
        if self.settings.theme != "quiet":
            return self.settings.opacity
        return 0.0 if self.settings.quiet_mode == "hidden" else self.settings.quiet_opacity

    def _light_up(self, ms: int) -> None:
        self._light_until = max(self._light_until, time.monotonic() + ms / 1000)
        self._cancel_light()
        self.root.attributes("-alpha", max(BRIGHT, self._rest_opacity()))
        left = int((self._light_until - time.monotonic()) * 1000)
        self._light_job = self.root.after(max(1, left), self._fade)

    def _fade(self) -> None:
        opacity = float(self.root.attributes("-alpha")) - FADE_STEP
        if opacity <= self._rest_opacity():
            self._rest()
            return
        self.root.attributes("-alpha", opacity)
        self._light_job = self.root.after(FADE_MS, self._fade)

    def _rest(self) -> None:
        self._cancel_light()
        self._light_until = 0.0
        self.root.attributes("-alpha", self._rest_opacity())

    def _cancel_light(self) -> None:
        if self._light_job:
            self.root.after_cancel(self._light_job)
        self._light_job = None

    def _side(self) -> str:
        """The side of the screen it's on: "left" or "right"."""
        return self._anchor[0] if self._dragged else self.settings.corner.split("_")[1]

    def _place(self) -> None:
        """Longer text grows towards the middle of the screen, not over the edge."""
        if not self._dragged:
            self._snap_to_corner()
            return
        side, x, y = self._anchor
        if side == "right":
            self.root.update_idletasks()
            x -= self.root.winfo_reqwidth()
        self.root.geometry(f"+{x}+{y}")

    def _snap_to_corner(self, margin: int = 20) -> None:
        self.root.update_idletasks()
        x = y = margin
        if self.settings.corner.endswith("right"):
            x = self.root.winfo_screenwidth() - self.root.winfo_reqwidth() - margin
        if self.settings.corner.startswith("bottom"):
            y = self.root.winfo_screenheight() - self.root.winfo_reqheight() - margin
        self.root.geometry(f"+{x}+{y}")

    def _popup_xy(self, height: int, width: int = 380) -> tuple[int, int]:
        """Just below the box, or above it when there's no room. Kept on screen at the right edge."""
        self.root.update_idletasks()  # real size, or the popup lands on top of the box
        x = min(self.root.winfo_x(), self.root.winfo_screenwidth() - width - 10)
        y = self.root.winfo_y() + self.root.winfo_height() + 8
        if y + height + TITLE_BAR > self.root.winfo_screenheight():
            y = max(0, self.root.winfo_y() - height - TITLE_BAR - 8)
        return x, y

    def toggle(self) -> None:
        """F11. Ignored while auto-hidden: F11 in a browser means fullscreen, not our box."""
        if not self.auto_visible:
            return
        self._user_hidden = not self._user_hidden
        self._apply_visibility()

    def set_auto_visible(self, visible: bool) -> None:
        if visible != self.auto_visible:
            self.auto_visible = visible
            self._apply_visibility()

    def _apply_visibility(self) -> None:
        if self.auto_visible and not self._user_hidden:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
        else:
            self.root.withdraw()

    def _drag_start(self, e: tk.Event) -> None:
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e: tk.Event) -> None:
        self._dragged = True
        x, y = e.x_root - self._drag[0], e.y_root - self._drag[1]
        width, screen = self.root.winfo_width(), self.root.winfo_screenwidth()
        # % screen: about right on a second monitor too
        left = (x + width // 2) % screen < screen // 2
        self._anchor = ("left", x, y) if left else ("right", x + width, y)
        self.root.geometry(f"+{x}+{y}")

    # --- search popup ------------------------------------------------------
    def open_search(self, bosses: list[str], on_pick: Callable[[str | None], None]) -> None:
        """on_pick(name), or on_pick(None) for "No boss" (top entry when nothing is typed)."""
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.lift()
            self._popup.focus_force()
            return
        previous = _foreground_window()  # the game: give focus back when done
        pop = tk.Toplevel(self.root)
        self._popup = pop
        pop.title(translate("Pick a boss", self.settings.language))
        no_boss = translate(NO_BOSS, self.settings.language)
        pop.attributes("-topmost", True)
        pop.configure(bg=BG)
        x, y = self._popup_xy(340)
        pop.geometry(f"380x340+{x}+{y}")

        tk.Label(pop, text="Type a boss name (Enter = pick, Esc = cancel)",
                 bg=BG, fg=DIM, font=(self.font, 9)).pack(fill="x", padx=8, pady=(8, 2))
        query = tk.StringVar()
        entry = tk.Entry(pop, textvariable=query, font=(self.font, 12), bg="#222222", fg=TEXT,
                         insertbackground=FG, relief="flat")
        entry.pack(fill="x", padx=8, pady=4)
        listbox = tk.Listbox(pop, font=(self.font, 11), bg="#1a1a1a", fg=FG, relief="flat",
                             selectbackground=SELECT, activestyle="none", height=12)
        listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        def refresh(*_: object) -> None:
            listbox.delete(0, "end")
            if not query.get().strip():
                listbox.insert("end", no_boss)  # F7 + Enter = deselect
                listbox.itemconfig(0, fg=DIM)
            for name in search(query.get(), bosses):
                listbox.insert("end", name)
            if listbox.size():
                listbox.selection_set(0)
                listbox.activate(0)

        def move(delta: int) -> str:
            if not listbox.size():
                return "break"
            cur = listbox.curselection()
            i = max(0, min(listbox.size() - 1, (cur[0] if cur else -1) + delta))
            listbox.selection_clear(0, "end")
            listbox.selection_set(i)
            listbox.activate(i)
            listbox.see(i)
            return "break"

        def close(*_: object) -> None:
            self._popup = None
            pop.destroy()
            _give_focus_back(previous)

        def pick(*_: object) -> None:
            cur = listbox.curselection()
            name = listbox.get(cur[0]) if cur else query.get().strip()
            if name == no_boss:
                on_pick(None)
            elif name:  # no match -> typed text becomes a custom boss (Reforged)
                on_pick(name)
            close()

        query.trace_add("write", refresh)
        entry.bind("<Return>", pick)
        entry.bind("<Escape>", close)
        entry.bind("<Down>", lambda e: move(1))
        entry.bind("<Up>", lambda e: move(-1))
        listbox.bind("<Double-Button-1>", pick)
        pop.protocol("WM_DELETE_WINDOW", close)
        refresh()
        def grab_focus() -> None:
            if pop.winfo_exists():
                pop.update_idletasks()
                _steal_focus(int(pop.wm_frame(), 16))
                pop.focus_force()
                entry.focus_set()

        pop.after(50, grab_focus)


    # --- "new or renamed character?" popup ---------------------------------
    def ask_character(self, name: str, existing: list[str], guess: str | None,
                      on_answer: Callable[[str | None], None]) -> None:
        """on_answer(None) = brand new character, on_answer(old_name) = renamed from old_name."""
        previous = _foreground_window()
        pop = tk.Toplevel(self.root)
        pop.title("New character")
        pop.attributes("-topmost", True)
        pop.configure(bg=BG)
        x, y = self._popup_xy(260)
        pop.geometry(f"380x260+{x}+{y}")

        tk.Label(pop, text=f'New character: "{name}"', bg=BG, fg=FG,
                 font=(self.font, 12, "bold")).pack(fill="x", padx=8, pady=(8, 0))
        tk.Label(pop, text="Arrows + Enter to choose", bg=BG, fg=DIM,
                 font=(self.font, 9)).pack(fill="x", padx=8)
        listbox = tk.Listbox(pop, font=(self.font, 11), bg="#1a1a1a", fg=FG, relief="flat",
                             selectbackground=SELECT, activestyle="none")
        listbox.pack(fill="both", expand=True, padx=8, pady=8)
        choices: list[str | None] = [None] + existing
        listbox.insert("end", "New character (start at 0)")
        for old in existing:
            hint = "   (same death count)" if old == guess else ""
            listbox.insert("end", f"Renamed from: {old}{hint}")
        start = choices.index(guess) if guess in choices else 0
        listbox.selection_set(start)
        listbox.activate(start)

        answered = False

        def answer(choice: str | None) -> None:
            nonlocal answered
            if answered:
                return
            answered = True
            pop.destroy()
            _give_focus_back(previous)
            on_answer(choice)

        def confirm(*_: object) -> None:
            cur = listbox.curselection()
            answer(choices[cur[0]] if cur else None)

        listbox.bind("<Return>", confirm)
        listbox.bind("<Double-Button-1>", confirm)
        listbox.bind("<Escape>", lambda e: answer(None))
        pop.protocol("WM_DELETE_WINDOW", lambda: answer(None))

        def grab_focus() -> None:
            if pop.winfo_exists():
                pop.update_idletasks()
                _steal_focus(int(pop.wm_frame(), 16))
                pop.focus_force()
                listbox.focus_set()

        pop.after(50, grab_focus)


if __name__ == "__main__":  # demo
    from .bosses import load_bosses

    root = tk.Tk()
    ov = Overlay(root)
    st = CounterState()
    st.set_boss("Malenia, Blade of Miquella")
    st.add_deaths(47)
    ov.render(st, "demo mode")

    def picked(name: str) -> None:
        st.set_boss(name)
        ov.render(st, f"picked {name}")

    root.after(500, lambda: ov.open_search(load_bosses(), picked))
    root.mainloop()
