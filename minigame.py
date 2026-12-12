"""20-second arcade minigame: Catch the Dried Fish (终端接小鱼干)."""

from __future__ import annotations

import random

STAGE_WIDTH = 34
STAGE_HEIGHT = 10
GAME_DURATION = 20.0
CAT_WIDTH = 7
MOVE_STEP = 3

ITEM_SPECS = {
    "fish": {
        "symbol": "<><",
        "points": 10,
        "color": "\033[96m",
        "sound": "score",
        "label": "+10!",
    },
    "gold": {
        "symbol": "[G]",
        "points": 50,
        "color": "\033[93m",
        "sound": "gold_score",
        "label": "+50!!",
    },
    "bomb": {
        "symbol": "(*)",
        "points": -20,
        "color": "\033[91m",
        "sound": "bomb",
        "label": "BOOM!",
    },
}


def _render_cells_line(cells: list[tuple[str, str]]) -> str:
    """Serialize a 34-cell row of (char, ansi_color) into an ANSI string."""
    parts: list[str] = []
    cur_color = ""
    for ch, color in cells:
        if color != cur_color:
            if cur_color:
                parts.append("\033[0m")
            if color:
                parts.append(color)
            cur_color = color
        parts.append(ch)
    if cur_color:
        parts.append("\033[0m")
    return "".join(parts)


class FishMinigame:
    """Arcade fish-catching minigame rendered inside the 34x10 stage."""

    def __init__(self, duration: float = GAME_DURATION, rng: random.Random | None = None) -> None:
        self.duration = float(duration)
        self.rng = rng or random.Random()
        self.elapsed = 0.0
        self.score = 0
        self.combo = 0
        self.fish_caught = 0
        self.gold_caught = 0
        self.bombs_hit = 0
        self.cat_x = (STAGE_WIDTH - CAT_WIDTH) // 2
        self.items: list[dict[str, object]] = []
        self.tick_count = 0
        self.feedback_text = ""
        self.feedback_color = "\033[96m"
        self.feedback_ticks = 0
        self.cat_mood = "normal"
        self.cat_mood_ticks = 0
        self.finished = False

    def handle_action(self, action: str | None) -> None:
        if action == "left":
            self.cat_x = max(1, self.cat_x - MOVE_STEP)
        elif action == "right":
            self.cat_x = min(STAGE_WIDTH - CAT_WIDTH - 1, self.cat_x + MOVE_STEP)

    def spawn_item(self, kind: str | None = None, x: int | None = None, y: int = 1) -> dict[str, object]:
        if kind is None:
            roll = self.rng.random()
            if roll < 0.65:
                kind = "fish"
            elif roll < 0.80:
                kind = "gold"
            else:
                kind = "bomb"
        if x is None:
            x = self.rng.randint(1, STAGE_WIDTH - 4)
        else:
            x = max(1, min(STAGE_WIDTH - 4, x))
        item = {"kind": kind, "x": int(x), "y": int(y)}
        self.items.append(item)
        return item

    def step(
        self,
        action: str | None = None,
        dt: float = 0.125,
        allow_random_spawn: bool = True,
    ) -> list[str]:
        """Advance minigame by one tick (default 8 FPS = 0.125s). Returns sound events."""
        if self.finished:
            return []

        self.handle_action(action)
        self.tick_count += 1
        self.elapsed += dt

        if self.feedback_ticks > 0:
            self.feedback_ticks -= 1
            if self.feedback_ticks == 0:
                self.feedback_text = ""
        if self.cat_mood_ticks > 0:
            self.cat_mood_ticks -= 1
            if self.cat_mood_ticks == 0:
                self.cat_mood = "normal"

        sounds: list[str] = []

        if allow_random_spawn and (self.tick_count % 5 == 1) and len(self.items) < 6:
            self.spawn_item()

        # Move items downward every 2 ticks so players can react comfortably at 8 FPS.
        move_down = (self.tick_count % 2 == 0)
        remaining_items: list[dict[str, object]] = []
        cat_left = self.cat_x
        cat_right = self.cat_x + CAT_WIDTH - 1

        for item in self.items:
            ix = int(item["x"])  # type: ignore[arg-type]
            iy = int(item["y"])  # type: ignore[arg-type]
            if move_down:
                iy += 1
                item["y"] = iy

            item_left = ix
            item_right = ix + 2
            caught = iy >= 8 and not (item_right < cat_left or item_left > cat_right)

            if caught:
                kind = str(item["kind"])
                spec = ITEM_SPECS[kind]
                pts = int(spec["points"])
                if kind == "fish":
                    self.fish_caught += 1
                    self.combo += 1
                    self.score += pts
                    self.cat_mood = "happy"
                elif kind == "gold":
                    self.gold_caught += 1
                    self.combo += 1
                    self.score += pts
                    self.cat_mood = "happy"
                else:
                    self.bombs_hit += 1
                    self.combo = 0
                    self.score = max(0, self.score + pts)
                    self.cat_mood = "hurt"

                self.cat_mood_ticks = 4
                self.feedback_text = str(spec["label"])
                self.feedback_color = str(spec["color"])
                self.feedback_ticks = 5
                sounds.append(str(spec["sound"]))
                continue

            if iy < STAGE_HEIGHT:
                remaining_items.append(item)

        self.items = remaining_items
        if self.elapsed >= self.duration:
            self.elapsed = self.duration
            self.finished = True
        return sounds

    def get_result(self) -> dict[str, int | float]:
        return {
            "score": self.score,
            "fish_caught": self.fish_caught,
            "gold_caught": self.gold_caught,
            "bombs_hit": self.bombs_hit,
            "duration": round(self.elapsed, 2),
        }

    def render_lines(self) -> list[str]:
        """Render the 34x10 minigame grid with exact visible column alignment."""
        grid: list[list[tuple[str, str]]] = [
            [(" ", "") for _ in range(STAGE_WIDTH)] for _ in range(STAGE_HEIGHT)
        ]

        # Row 0: HUD
        remain = max(0.0, self.duration - self.elapsed)
        hud = f"TIME:{remain:4.1f}s  SCORE:{self.score:04d}  x{self.combo:<2d}"
        hud = hud[:STAGE_WIDTH].ljust(STAGE_WIDTH)
        for col, ch in enumerate(hud):
            grid[0][col] = (ch, "\033[97m")

        # Rows 1..9: Falling items
        for item in self.items:
            ix = int(item["x"])  # type: ignore[arg-type]
            iy = int(item["y"])  # type: ignore[arg-type]
            if 1 <= iy < STAGE_HEIGHT:
                spec = ITEM_SPECS[str(item["kind"])]
                sym = str(spec["symbol"])
                col_ansi = str(spec["color"])
                for offset, ch in enumerate(sym):
                    pos = ix + offset
                    if 0 <= pos < STAGE_WIDTH:
                        grid[iy][pos] = (ch, col_ansi)

        # Floating catch feedback above cat
        if self.feedback_text:
            fb_x = max(1, min(STAGE_WIDTH - len(self.feedback_text) - 1, self.cat_x + 1))
            for offset, ch in enumerate(self.feedback_text):
                grid[7][fb_x + offset] = (ch, self.feedback_color)

        # Rows 8..9: Player cat
        ear_row = " /\\_/\\ "
        if self.cat_mood == "happy":
            face_row = "( ^O^ )"
            cat_color = "\033[93m"
        elif self.cat_mood == "hurt":
            face_row = "( >_< )"
            cat_color = "\033[91m"
        else:
            face_row = "( o.o )"
            cat_color = "\033[96m"

        for offset, ch in enumerate(ear_row):
            pos = self.cat_x + offset
            if 0 <= pos < STAGE_WIDTH:
                grid[8][pos] = (ch, cat_color)
        for offset, ch in enumerate(face_row):
            pos = self.cat_x + offset
            if 0 <= pos < STAGE_WIDTH:
                grid[9][pos] = (ch, cat_color)

        return [_render_cells_line(row) for row in grid]
