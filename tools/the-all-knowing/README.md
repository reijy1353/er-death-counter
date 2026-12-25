# The All-Knowing

Like Gideon Ofnir, it watches every boss fight and writes it all down. Made for building the counter, you don't need it to play.

Double-click `record.bat` and play (offline / EasyAntiCheat off only). It stops when the game closes, and it only reads the game's memory.

`play-and-record.bat` does it all at once: the counter, the game and the recorder.

| File in `recordings` | What's in it |
|----------------------|--------------|
| `<date>.txt` | The whole fight: health bars, deaths, and which flags the game turns on |
| `health.txt` | One line per boss: players, health, and what multiplies it (area, difficulty, co-op) |

A line in `health.txt` (made-up numbers):

```
Tree Sentinel | players: 2 | health: 4800 = 1000 x 4.80 | effects: 7000 x3.00, 7400 x1.60 | not counted: 7440 x3.25
```

"Not counted" = the game lists that effect on the boss, but it doesn't change his health.
