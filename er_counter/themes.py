"""What the overlay looks like: the box, and the quiet theme (just text over the game)."""
from __future__ import annotations

import tkinter as tk

from .state import CounterState
from .words import translate

# Elden Ring menu palette
BG = "#0d0c0a"  # near-black, see-through in the quiet theme
TEXT = "#e9e0c9"  # parchment beige
DIM = "#857d6c"  # faded
RED = "#c8402f"
NO_NAME = "Couldn't read the name - F7"


class BoxView(tk.Frame):
    def __init__(self, root: tk.Misc, font: str) -> None:
        super().__init__(root, bg=BG)
        self.color = TEXT
        self.boss_label = tk.Label(self, bg=BG, font=(font, 14, "bold"))
        self.divider = tk.Canvas(self, bg=BG, height=12, highlightthickness=0, width=260)
        self.count_label = tk.Label(self, bg=BG, fg=TEXT, font=(font, 12))
        self.status_label = tk.Label(self, bg=BG, fg=DIM, font=(font, 9))
        self.boss_label.pack(fill="x", padx=18, pady=(8, 0))
        self.divider.pack(fill="x", padx=18, pady=2)
        self.count_label.pack(fill="x", padx=18)
        self.status_label.pack(fill="x", padx=18, pady=(2, 8))
        self.divider.bind("<Configure>", lambda e: self._draw_divider())

    def _draw_divider(self) -> None:
        """Thin line with a small diamond in the middle, like Elden Ring menus."""
        c, color = self.divider, self.color
        c.delete("all")
        w, mid = c.winfo_width(), c.winfo_width() // 2
        c.create_line(0, 6, mid - 9, 6, fill=color)
        c.create_line(mid + 9, 6, w, 6, fill=color)
        c.create_polygon(mid, 1, mid + 5, 6, mid, 11, mid - 5, 6, fill=color, outline=color)

    def draw(self, state: CounterState, status: str, color: str,
             language: str = "english") -> None:
        if color != self.color:
            self.color = color
            self._draw_divider()
        if state.boss is None and state.nameless is not None:
            self.boss_label.config(text=NO_NAME, fg=RED)
        else:
            self.boss_label.config(text=state.shown_boss or translate("No boss selected", language), fg=color)
        counts = {"Boss": state.boss_deaths, "Session": state.session, "Total": state.total}
        self.count_label.config(
            text="  ·  ".join(f"{translate(name, language)} {n}" for name, n in counts.items()))
        self.status_label.config(text=status)


def quiet_lines(look: str, boss: str | None, boss_deaths: int, total: int,
                language: str = "english") -> tuple[str, str]:
    """(top, bottom) text. Without a boss the total takes over; empty = not shown."""
    if look == "number":
        return "", str(total if boss is None else boss_deaths)
    total_text = f"{translate('Total', language)} {total}"
    if boss is None:
        return "", total_text
    if look == "one_line":
        return "", f"{boss}  ·  {boss_deaths}"
    return boss, f"{boss_deaths}  ·  {total_text}"


class QuietView(tk.Frame):
    SIZES = {"number": 20, "one_line": 13, "two_lines": 11}

    def __init__(self, root: tk.Misc, font: str) -> None:
        super().__init__(root, bg=BG)
        self.font = font
        self.top = tk.Label(self, bg=BG, anchor="e", font=(font, 13, "bold"))
        self.bottom = tk.Label(self, bg=BG, anchor="e")
        self.note = tk.Label(self, bg=BG, fg=TEXT, anchor="e", font=(font, 10, "bold"))

    def draw(self, state: CounterState, look: str, note: str, color: str,
             side: str = "right", language: str = "english") -> None:
        top, bottom = quiet_lines(look, state.shown_boss, state.boss_deaths, state.total, language)
        self.top.config(text=top, fg=color)
        self.bottom.config(text=bottom, fg=TEXT if look == "two_lines" else color,
                           font=(self.font, self.SIZES[look], "bold"))
        self.note.config(text=note)
        for label, text in ((self.top, top), (self.bottom, bottom), (self.note, note)):
            label.pack_forget()
            label.config(anchor="w" if side == "left" else "e")
            if text:
                label.pack(fill="x")
