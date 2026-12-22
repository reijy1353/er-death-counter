"""Tkinter overlay: small always-on-top box + boss search popup."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from .bosses import search
from .fonts import ui_font
from .state import CounterState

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


# Elden Ring menu palette
BG = "#0d0c0a"  # near-black
FG = "#c8b27a"  # pale menu gold
TEXT = "#e9e0c9"  # parchment beige
DIM = "#857d6c"  # faded
SELECT = "#4a3f22"  # dark gold highlight
RED = "#c8402f"
NO_NAME = "Couldn't read the name - F7"
NO_BOSS = "— No boss (exploring) —"


class Overlay:
    def __init__(self, root: tk.Tk, opacity: float = 0.70) -> None:
        self.root = root
        self.font = ui_font()  # Cinzel (bundled) or Segoe UI if it can't load
        root.title("ER Death Counter")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", opacity)
        root.configure(bg=FG)  # 1px gold showing around the inner frame = border
        self._dragged = False  # until the user drags it, keep the box in the top-right corner

        inner = tk.Frame(root, bg=BG)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        self.boss_label = tk.Label(inner, bg=BG, fg=FG, font=(self.font, 14, "bold"))
        self.divider = tk.Canvas(inner, bg=BG, height=12, highlightthickness=0, width=260)
        self.count_label = tk.Label(inner, bg=BG, fg=TEXT, font=(self.font, 12))
        self.status_label = tk.Label(inner, bg=BG, fg=DIM, font=(self.font, 9))
        self.boss_label.pack(fill="x", padx=18, pady=(8, 0))
        self.divider.pack(fill="x", padx=18, pady=2)
        self.count_label.pack(fill="x", padx=18)
        self.status_label.pack(fill="x", padx=18, pady=(2, 8))
        self.divider.bind("<Configure>", lambda e: self._draw_divider())
        for w in (root, inner, self.boss_label, self.divider, self.count_label, self.status_label):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<Button-3>", lambda e: root.destroy())  # right-click = close

        self._user_hidden = False  # F11
        self.auto_visible = True  # False while another app is in front
        self._popup: tk.Toplevel | None = None
        self._drag = (0, 0)

    # --- display -----------------------------------------------------------
    def _draw_divider(self) -> None:
        """Thin gold line with a small diamond in the middle, like Elden Ring menus."""
        c = self.divider
        c.delete("all")
        w, mid = c.winfo_width(), c.winfo_width() // 2
        c.create_line(0, 6, mid - 9, 6, fill=FG)
        c.create_line(mid + 9, 6, w, 6, fill=FG)
        c.create_polygon(mid, 1, mid + 5, 6, mid, 11, mid - 5, 6, fill=FG, outline=FG)

    def render(self, state: CounterState, status: str) -> None:
        if state.boss is None and state.nameless is not None:
            self.boss_label.config(text=NO_NAME, fg=RED)
        else:
            self.boss_label.config(text=state.boss or "No boss selected", fg=FG)
        self.count_label.config(
            text=f"Boss {state.boss_deaths}  ·  Session {state.session}  ·  Total {state.total}"
        )
        self.status_label.config(text=status)
        if not self._dragged:
            self._snap_top_right()

    def _snap_top_right(self, margin: int = 20) -> None:
        self.root.update_idletasks()
        x = self.root.winfo_screenwidth() - self.root.winfo_reqwidth() - margin
        self.root.geometry(f"+{x}+{margin}")

    def _popup_xy(self, width: int = 380) -> tuple[int, int]:
        """Just below the box, kept on screen when the box sits at the right edge."""
        self.root.update_idletasks()  # real size, or the popup lands on top of the box
        x = min(self.root.winfo_x(), self.root.winfo_screenwidth() - width - 10)
        return x, self.root.winfo_y() + self.root.winfo_height() + 8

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
        self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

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
        pop.title("Pick a boss")
        pop.attributes("-topmost", True)
        pop.configure(bg=BG)
        x, y = self._popup_xy()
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
                listbox.insert("end", NO_BOSS)  # F7 + Enter = deselect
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
            if name == NO_BOSS:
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
        x, y = self._popup_xy()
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
