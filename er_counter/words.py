"""The counter's two languages: English, and Elden Rong (English with way too much Elden Ring in it).

Errors and anything that asks you to do something stay in normal English, so nobody gets stuck."""
from __future__ import annotations

ELDEN_RONG = {
    # the counter
    "No boss selected": "No foe ahead",
    "Boss": "Foe",
    "Session": "Shame",
    "Total": "Total shame",
    "Auto: reading game": "The Two Fingers are watching",
    "Waiting for Elden Ring...": "Waiting for a Tarnished...",
    "Saved! F8 again = undo": "Great enemy felled! F8 again = undo",
    "Pick a boss": "Choose your pain",
    "— No boss (exploring) —": "— No foe (picking flowers) —",
    # history files
    "Boss deaths": "Deaths to great enemies",
    "Other deaths": "Gravity, the Undefeated",
    "Total deaths": "YOU DIED",
    # settings window
    "ER Death Counter settings": "Roundtable Fold",
    "Theme": "Great Rune",
    "Look": "Drip",
    "Behaviour": "Poise",
    "Strength": "Vigor",
    "Color": "Dye",
    "Corner": "Grace Site",
    "Language": "Tongue",
    "Game": "Fog Gate",
    "box": "The Golden Border",
    "quiet": "Maidenless Mode",
    "number": "only the pain",
    "one line": "straight sword",
    "two lines": "twinblade",
    "always faint": "always hollow",
    "faint + glow": "hollow + grace",
    "hidden until you die": "hidden, ambush ahead",
    "gold": "Erdtree gold",
    "white": "Spirit Ash white",
    "red": "Scarlet Rot red",
    "blue": "Glintstone blue",
    "top right": "top right ahead",
    "top left": "top left ahead",
    "bottom right": "bottom right ahead",
    "bottom left": "bottom left ahead",
    "not set": "no gate ahead",
    "Fake death": "Foul Tarnished",
    "Save": "Rest at Grace",
    "Add to desktop": "Summon to desktop",
    "Game + counter": "The suffering + the shame",
    "Only the counter": "Only the shame",
    "Only the game": "Only the suffering",
    "Arrows = choose  ·  Enter = save  ·  Esc = close  ·  Click the picture = next one":
        "Arrows = choose  ·  Enter = rest  ·  Esc = flee  ·  Touch the picture = travel",
    "Saved! The counter changes by itself.": "Grace restored! The counter changes by itself.",
}


def translate(text: str, language: str) -> str:
    """text in that language. What has no Elden Rong version stays English."""
    return ELDEN_RONG.get(text, text) if language == "elden_rong" else text
