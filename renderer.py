"""Fixed-size 2D framebuffer, 5-zone UI, Matrix rain, OSC 0 title, Boss mode & Chaos."""

from __future__ import annotations

import math
import os
import random
import re
import sys
import time
import unicodedata
from typing import Any

from animations import SKIN_ORDER, SKINS, STAGE_HEIGHT, STAGE_WIDTH

TOTAL_WIDTH = 78
TOTAL_HEIGHT = 19
LEFT_STAGE_W = STAGE_WIDTH  # 34
RIGHT_CONTENT_W = 37
DIVIDER_COL = 37

CPU_BAR_ROW = 8
CPU_BAR_SLOTS_COL = 44  # │ (37) + ' ' (38) + 'CPU ' (39..42) + '[' (43) -> '#' at 44..55
CPU_BAR_WIDTH = 12

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_GLITCH_CHARS = ("#", "@", "%", "!", "?", "/", "\\", "^", "$", "~", "*")
_GLITCH_COLORS = ("\033[91m", "\033[95m", "\033[96m", "\033[93m")
_RAINBOW = ("\033[91m", "\033[93m", "\033[92m", "\033[96m", "\033[94m", "\033[95m")
_MATRIX_GLYPHS = ("0", "1", ":", ".", ";", "+")

FORBIDDEN_FALLBACK_CHARS = frozenset("\u2726\u2727\u2736\u2734\u26a1")
AMBIGUOUS_SAFE_MAP: dict[str, str] = {
    "\u00b7": "-",
    "\u2014": "--",
    "\u00b1": "+/-",
    "\u266a": "#",
    "\u00b4": "'",
    "\u2726": "*",
    "\u2727": "+",
    "\u2736": "x",
    "\u2734": "o",
    "\u26a1": "!",
}
BOX_CHARS_UNICODE: dict[str, str] = {
    "tl": "┌",
    "tr": "┐",
    "bl": "└",
    "br": "┘",
    "h": "─",
    "v": "│",
    "tm": "┬",
    "bm": "┴",
    "lm": "├",
    "rm": "┤",
}
BOX_CHARS_ASCII: dict[str, str] = {
    "tl": "+",
    "tr": "+",
    "bl": "+",
    "br": "+",
    "h": "-",
    "v": "|",
    "tm": "+",
    "bm": "+",
    "lm": "+",
    "rm": "+",
}
_BOX_TO_ASCII: dict[str, str] = {
    BOX_CHARS_UNICODE[k]: BOX_CHARS_ASCII[k] for k in BOX_CHARS_UNICODE
}
_BOX_GLYPH_SET = frozenset(BOX_CHARS_UNICODE.values())

_WINDOW_LABELS = {
    "dev": "开发工具",
    "entertainment": "娱乐摸鱼",
    "error": "报错页面",
    "gemini_kin": "同门阵营",
    "rival_ai": "竞品吃醋",
    "other": "桌面常规",
}


def detect_ascii_borders() -> bool:
    """Return True on legacy Windows conhost where Unicode box drawing may misalign."""
    if os.name != "nt":
        return False
    try:
        if not sys.stdout.isatty():
            return False
    except Exception:
        return False
    return not any(
        var in os.environ
        for var in ("WT_SESSION", "TERM_PROGRAM", "ConEmuPID", "ANSICON")
    )


def sanitize_display_text(text: str, allow_box: bool = True) -> str:
    """Replace East-Asian ambiguous and fallback-unsafe glyphs with fixed-width ASCII."""
    out: list[str] = []
    for ch in str(text):
        o = ord(ch)
        if o < 128:
            out.append(ch)
            continue
        if ch in AMBIGUOUS_SAFE_MAP:
            out.append(AMBIGUOUS_SAFE_MAP[ch])
            continue
        if ch in _BOX_TO_ASCII:
            out.append(ch if allow_box else _BOX_TO_ASCII[ch])
            continue
        if ch in FORBIDDEN_FALLBACK_CHARS:
            out.append("*")
            continue
        if unicodedata.east_asian_width(ch) == "A":
            out.append("?")
            continue
        out.append(ch)
    return "".join(out)


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def char_width(ch: str) -> int:
    if not ch:
        return 0
    o = ord(ch)
    if o < 128:
        return 0 if (o < 32 or o == 127) else 1
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    eaw = unicodedata.east_asian_width(ch)
    if eaw in ("F", "W"):
        return 2
    if eaw in ("Na", "H", "N"):
        return 1
    return 1  # Box drawing in Unicode mode; non-box 'A' glyphs are sanitized to ASCII


def display_width(text: str) -> int:
    clean = strip_ansi(text)
    return sum(char_width(ch) for ch in clean)


def truncate_to_width(text: str, max_width: int) -> str:
    cur = 0
    out: list[str] = []
    for ch in text:
        w = char_width(ch)
        if cur + w > max_width:
            break
        out.append(ch)
        cur += w
    return "".join(out)


def pad_to_width(text: str, width: int) -> str:
    w = display_width(text)
    if w > width:
        plain = strip_ansi(text)
        clipped = truncate_to_width(plain, width)
        return clipped + " " * (width - display_width(clipped))
    return text + " " * (width - w)


def wrap_text(text: str, width: int, max_lines: int = 2) -> list[str]:
    lines: list[str] = []
    cur: list[str] = []
    cur_w = 0

    for ch in text.replace("\n", " "):
        w = char_width(ch)
        if cur_w + w > width:
            lines.append("".join(cur))
            if len(lines) >= max_lines:
                last = lines[-1]
                while display_width(last) > max(0, width - 2) and last:
                    last = last[:-1]
                lines[-1] = last + ".."
                return [pad_to_width(line, width) for line in lines]
            cur = [ch]
            cur_w = w
        else:
            cur.append(ch)
            cur_w += w

    if cur or not lines:
        lines.append("".join(cur))
    while len(lines) < max_lines:
        lines.append("")
    return [pad_to_width(line, width) for line in lines[:max_lines]]


def make_bar(percent: float, width: int = 12) -> str:
    pct = max(0.0, min(100.0, float(percent)))
    filled = int(round(pct / 100.0 * width))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def _shift_line_horizontal(line: str, offset: int) -> str:
    """Shift a fixed-width ASCII line horizontally by offset (-1..+1) within 34 cols."""
    if offset == 0:
        return line
    padded = line.ljust(LEFT_STAGE_W)[:LEFT_STAGE_W]
    if offset > 0:
        return (" " * offset + padded)[:LEFT_STAGE_W]
    shift = abs(offset)
    return (padded[shift:] + " " * shift)[:LEFT_STAGE_W]


class FrameBuffer:
    """Fixed 78x19 2D framebuffer with CJK overlap safety and text-protection layer."""

    def __init__(self, width: int = TOTAL_WIDTH, height: int = TOTAL_HEIGHT) -> None:
        self.width = width
        self.height = height
        # Cell: [char, ansi_color, is_wide_continuation, protected]
        self.grid: list[list[list[Any]]] = [
            [[" ", "", False, False] for _ in range(width)] for _ in range(height)
        ]

    def _clear_overlap(self, row: int, col: int) -> None:
        cell = self.grid[row][col]
        if cell[2]:  # continuation of wide char at col - 1
            if col - 1 >= 0:
                self.grid[row][col - 1] = [" ", "", False, False]
            self.grid[row][col] = [" ", "", False, False]
        elif char_width(str(cell[0])) == 2:
            if col + 1 < self.width and self.grid[row][col + 1][2]:
                self.grid[row][col + 1] = [" ", "", False, False]
            self.grid[row][col] = [" ", "", False, False]

    def put_cell(
        self,
        row: int,
        col: int,
        ch: str,
        color: str = "",
        protect: bool = False,
    ) -> None:
        if not (0 <= row < self.height and 0 <= col < self.width):
            return
        if not ch:
            ch = " "
        w = char_width(ch)
        is_prot = bool(protect and ch != " ")
        self._clear_overlap(row, col)
        if w == 2:
            if col + 1 >= self.width:
                self.grid[row][col] = [" ", color, False, False]
                return
            self._clear_overlap(row, col + 1)
            self.grid[row][col] = [ch, color, False, is_prot]
            self.grid[row][col + 1] = ["", color, True, is_prot]
        else:
            self.grid[row][col] = [ch, color, False, is_prot]

    def put_particle(self, row: int, col: int, ch: str, color: str = "") -> bool:
        """Draw chaos particles freely in left stage, or only on blank cells elsewhere."""
        if not (0 <= row < self.height and 0 <= col < self.width):
            return False
        if char_width(ch) != 1:
            return False
        in_left_stage = (5 <= row <= 14) and (2 <= col <= 35)
        if in_left_stage:
            self.put_cell(row, col, ch, color, protect=False)
            return True
        cell = self.grid[row][col]
        if cell[0] == " " and not cell[2] and not cell[3]:
            self.put_cell(row, col, ch, color, protect=False)
            return True
        return False

    def put_text(
        self,
        row: int,
        col: int,
        text: str,
        color: str = "",
        max_width: int | None = None,
        protect: bool = False,
    ) -> int:
        if not (0 <= row < self.height):
            return col
        cur_col = col
        written_w = 0
        for ch in text:
            w = char_width(ch)
            if max_width is not None and written_w + w > max_width:
                break
            if cur_col + w > self.width:
                break
            if cur_col >= 0:
                self.put_cell(row, cur_col, ch, color, protect=protect)
            cur_col += w
            written_w += w
        return cur_col

    def put_ansi_text(
        self,
        row: int,
        col: int,
        text: str,
        default_color: str = "",
        max_width: int | None = None,
        protect: bool = False,
    ) -> int:
        if not (0 <= row < self.height):
            return col
        cur_col = col
        written_w = 0
        cur_color = default_color
        pos = 0
        for match in _ANSI_RE.finditer(text):
            chunk = text[pos:match.start()]
            for ch in chunk:
                w = char_width(ch)
                if max_width is not None and written_w + w > max_width:
                    return cur_col
                if cur_col + w > self.width:
                    return cur_col
                if cur_col >= 0:
                    self.put_cell(row, cur_col, ch, cur_color, protect=protect)
                cur_col += w
                written_w += w
            seq = match.group(0)
            cur_color = default_color if seq == "\033[0m" else seq
            pos = match.end()

        for ch in text[pos:]:
            w = char_width(ch)
            if max_width is not None and written_w + w > max_width:
                break
            if cur_col + w > self.width:
                break
            if cur_col >= 0:
                self.put_cell(row, cur_col, ch, cur_color, protect=protect)
            cur_col += w
            written_w += w
        return cur_col

    def get_cell(self, row: int, col: int) -> tuple[str, str, bool]:
        cell = self.grid[row][col]
        return str(cell[0]), str(cell[1]), bool(cell[2])

    def render_lines(self) -> list[str]:
        lines: list[str] = []
        for row in range(self.height):
            parts: list[str] = []
            cur_color = ""
            for col in range(self.width):
                ch, color, is_cont, _ = self.grid[row][col]
                if is_cont:
                    continue
                if color != cur_color:
                    if cur_color:
                        parts.append("\033[0m")
                    if color:
                        parts.append(color)
                    cur_color = color
                parts.append(ch)
            if cur_color:
                parts.append("\033[0m")
            lines.append("".join(parts))
        return lines


class MatrixRain:
    """Subtle dark-green Matrix code rain rendered smoothly at 30 FPS on empty cells."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.drops: list[float] = [float(self.rng.randint(-8, STAGE_HEIGHT)) for _ in range(LEFT_STAGE_W)]
        self.speeds: list[float] = [5.5 if (c % 2 == 0) else 8.5 for c in range(LEFT_STAGE_W)]
        self._tick = 0

    def step(self, dt: float = 1.0 / 30.0) -> None:
        self._tick += 1
        dt = max(0.0, min(0.25, float(dt)))
        for c in range(0, LEFT_STAGE_W, 2):
            self.drops[c] += self.speeds[c] * dt
            if self.drops[c] > STAGE_HEIGHT + 4.0:
                self.drops[c] = float(self.rng.randint(-6, -1))

    def apply_background(self, fb: FrameBuffer) -> int:
        """Draw rain ONLY into empty unprotected cells in rows 5..14, cols 2..35."""
        drawn = 0
        for c in range(0, LEFT_STAGE_W, 2):
            head = int(self.drops[c])
            col = 2 + c
            for tail_idx in range(4):
                r_local = head - tail_idx
                if 0 <= r_local < STAGE_HEIGHT:
                    row = 5 + r_local
                    cell = fb.grid[row][col]
                    if cell[0] == " " and not cell[2] and not cell[3]:
                        glyph = _MATRIX_GLYPHS[(c + r_local + (self._tick // 3)) % len(_MATRIX_GLYPHS)]
                        color = "\033[32m" if tail_idx == 0 else "\033[2;32m"
                        fb.put_cell(row, col, glyph, color, protect=False)
                        drawn += 1
        return drawn


class WindowTitleManager:
    """Builds and rate-limits Windows Terminal OSC 0 dynamic window titles."""

    DEFAULT_TITLE = "Windows PowerShell"
    BOSS_TITLE = "PowerShell - Release Build [x64]"

    _KAOMOJI = {
        "idle": "(=^.^=)",
        "slack": "(-.-)zZ",
        "coding": "(>o<)/*",
        "overload": "(X_X)!!",
        "strike": "(>_<)!",
        "eat": "(^O^)<><",
        "pet": "(=w=)<3",
        "laser_chase": "(O.O)*",
        "dizzy": "(@_@)~",
        "catnip": "(*w*)~*",
        "rhythm": "(^w^)#",
        "thinking": "(*_*)..",
        "apology": "(or2)",
        "jealous": "(>_<)hmph",
        "gemini_kin": "(*w*)!",
    }

    _DRAMATIC_LINES = (
        "别写Bug了先喝口水喵",
        "本喵正在暗中观察你的终端...",
        "代码和猫总有一个能跑起来",
        "今日功德 +1 赛博护体中",
    )

    def __init__(self, min_interval: float = 1.0) -> None:
        self.min_interval = float(min_interval)
        self._last_emit_ts = 0.0
        self._last_title = ""
        self._tick = 0

    @staticmethod
    def format_osc0_title(title: str) -> str:
        clean = re.sub(r"[\x00-\x1f\x7f]", "", str(title))
        return f"\x1b]0;{clean}\x07"

    def build_title(
        self,
        state: str,
        cpu_percent: float,
        pomodoro_active: bool = False,
        pomodoro_str: str = "25:00",
        boss_mode: bool = False,
        catnip_active: bool = False,
        dizzy_active: bool = False,
    ) -> str:
        if boss_mode:
            return self.BOSS_TITLE
        if pomodoro_active:
            return f"(=^w^=) 番茄监工 {pomodoro_str} | CPU {cpu_percent:.0f}%"
        if dizzy_active:
            return f"(@_@)~ 晕猫转圈中! | CPU {cpu_percent:.0f}%"
        if catnip_active:
            return f"(*w*)~* 赛博猫薄荷上头! | CPU {cpu_percent:.0f}%"

        self._tick += 1
        kao = self._KAOMOJI.get(state, "(=^.^=)")
        if self._tick % 8 == 0:
            drama = self._DRAMATIC_LINES[(self._tick // 8) % len(self._DRAMATIC_LINES)]
            return f"{kao} {drama} | CPU {cpu_percent:.0f}%"
        return f"{kao} {state} | CPU {cpu_percent:.0f}%"

    def maybe_emit(
        self,
        title: str,
        now: float | None = None,
        force: bool = False,
    ) -> bool:
        ts = time.monotonic() if now is None else float(now)
        if not force and (ts - self._last_emit_ts) < self.min_interval:
            return False
        if not force and title == self._last_title and (ts - self._last_emit_ts) < 5.0:
            return False
        self._last_emit_ts = ts
        self._last_title = title
        sys.stdout.write(self.format_osc0_title(title))
        sys.stdout.flush()
        return True

    def restore_default(self) -> None:
        try:
            sys.stdout.write(self.format_osc0_title(self.DEFAULT_TITLE))
            sys.stdout.flush()
        except Exception:
            pass


class BossModeController:
    """Hardcore Boss-Key camouflage streaming realistic Verilog or PyTorch logs."""

    _TEMPLATES: dict[str, list[str]] = {
        "verilog": [
            "\033[96m[Vivado 2025.2]\033[0m Starting RTL Synthesis for top_soc_accel_v4 [xc7k325tffg900-2]...",
            "[Synth 8-6157] synthesizing module 'axi_dma_ring_ctrl' [src/rtl/axi_dma_ring_ctrl.sv:42]",
            "[Synth 8-6157] synthesizing module 'systolic_mac_array_16x16' [src/rtl/mac_array.sv:118]",
            "[Opt 31-138] Pushed 128 inverter(s) to 2048 load pin(s). LUTRAM opt complete.",
            "[Place 30-611] Multithreading enabled for place_design using 8 CPUs",
            "[Route 35-16] Router Completed Successfully (Elapsed: 00:00:14 | Peak Mem: 2418 MB)",
            "\033[92m[Timing 38-316]\033[0m Setup WNS = +0.184 ns | TNS = 0.000 ns | Hold WHS = +0.042 ns (MET)",
            "Utilization Summary: LUT 41280/203800 (20.3%) | FF 64512/407600 (15.8%) | DSP 192/840",
            "\033[92m[Bitstream]\033[0m write_bitstream completed: build/artifacts/top_soc_accel_v4.bit",
        ],
        "pytorch": [
            "\033[96m[CUDA]\033[0m Initialized NVIDIA GeForce RTX 4090 (24564 MiB) | torch 2.6.0+cu124 | AMP=bf16",
            "[DataLoader] Prefetching 128,000 shards (num_workers=8, pin_memory=True)...",
            "Epoch [04/20] Step [0200/1600] | Loss: 1.4821 | LR: 3.00e-04 | [####------] 12.5% | 48.2k tok/s",
            "Epoch [04/20] Step [0600/1600] | Loss: 1.1934 | LR: 2.85e-04 | [######----] 37.5% | 49.1k tok/s",
            "Epoch [04/20] Step [1000/1600] | Loss: 0.9412 | LR: 2.52e-04 | [########--] 62.5% | 49.5k tok/s",
            "Epoch [04/20] Step [1600/1600] | Loss: 0.7850 | LR: 2.10e-04 | [##########] 100%  | 49.8k tok/s",
            "\033[93m[Eval]\033[0m Validation PPL: 9.42 | Top-1 Acc: 86.73% | Grad Norm: 0.412",
            "\033[92m[Checkpoint]\033[0m Saved weights to checkpoints/ckpt_epoch_04_bf16.safetensors (1.82 GB)",
        ],
        "gemini_runtime": [
            "\033[94m[Gemini Runtime]\033[0m Agent Engine v3.15 | Transport: gRPC-TLS | Context Window: 2,000,000",
            "[Router] Thinking Budget: 8192 tok | Thinking Tokens: 1,428 | Tool Calls: 4 (0 errors)",
            "\033[92m[Prompt Cache]\033[0m Prompt Cache Hit: 94.6% (182,400 / 192,810 input tokens cached)",
            "[Context Usage] Active Context Usage: 192,810 / 2,000,000 (9.6%) | KV-Cache: 1.14 GB",
            "\033[96m[Telemetry]\033[0m TTFT Latency: 184 ms | Stream Throughput: 142.8 tok/s | P99 Latency: 412 ms",
            "[Verifier] Safety & Grounding Alignment: PASS | Output Checksum: sha256:9f82a1e4c0b7",
        ],
    }

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.active = False
        self.template_name = "verilog"
        self._line_idx = 0

    def enter(self, template: str | None = None) -> str:
        self.active = True
        self.template_name = (
            template
            if template in self._TEMPLATES
            else self.rng.choice(("verilog", "pytorch", "gemini_runtime"))
        )
        self._line_idx = 0
        return WindowTitleManager.BOSS_TITLE

    def next_line(self) -> str:
        lines = self._TEMPLATES[self.template_name]
        line = lines[self._line_idx % len(lines)]
        self._line_idx += 1
        return line

    def exit(self) -> None:
        self.active = False


class ChaosEngine:
    """Fourth-wall chaos physics: CPU '#' block kicking, divider perching, border glitch."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.balls: list[dict[str, Any]] = []
        self.total_bounces = 0
        self.perch_remaining = 0.0
        self.glitch_applied_count = 0
        self._demo_phase_timer = 0.0

    @property
    def is_active(self) -> bool:
        return bool(self.balls) or self.perch_remaining > 0.0

    def trigger_kick_block(self, cpu_percent: float = 50.0, count: int = 1) -> int:
        filled = max(1, min(CPU_BAR_WIDTH, int(round(max(10.0, cpu_percent) / 100.0 * CPU_BAR_WIDTH))))
        spawned = 0
        for idx in range(count):
            offset = max(0, filled - 1 - (idx % filled))
            knocked_col = CPU_BAR_SLOTS_COL + offset
            vx = -3.4 if idx % 2 == 0 else -2.6
            vy = 1.15 if idx % 2 == 0 else -1.25
            self.balls.append(
                {
                    "x": float(knocked_col),
                    "y": float(CPU_BAR_ROW),
                    "vx": vx,
                    "vy": vy,
                    "ttl": 9.0,
                    "knocked_col": knocked_col,
                    "trail": [],
                }
            )
            spawned += 1
        return spawned

    def trigger_perch_pomodoro(self, duration: float = 8.0) -> None:
        self.perch_remaining = max(self.perch_remaining, float(duration))

    def step(
        self,
        dt: float,
        idle_seconds: float,
        is_pet_mode: bool,
        cpu_percent: float,
        chaos_demo: bool = False,
    ) -> str | None:
        triggered_event: str | None = None

        active_balls: list[dict[str, Any]] = []
        for ball in self.balls:
            ball["ttl"] = float(ball["ttl"]) - dt
            if ball["ttl"] <= 0.0:
                continue

            trail: list[tuple[int, int]] = ball["trail"]
            cur_pt = (int(round(ball["x"])), int(round(ball["y"])))
            if not trail or trail[-1] != cur_pt:
                trail.append(cur_pt)
                if len(trail) > 4:
                    trail.pop(0)

            nx = float(ball["x"]) + float(ball["vx"]) * dt * 8.0
            ny = float(ball["y"]) + float(ball["vy"]) * dt * 4.5

            if nx <= 1.0:
                nx = 1.0 + (1.0 - nx)
                ball["vx"] = abs(float(ball["vx"]))
                self.total_bounces += 1
            elif nx >= TOTAL_WIDTH - 2.0:
                nx = (TOTAL_WIDTH - 2.0) - (nx - (TOTAL_WIDTH - 2.0))
                ball["vx"] = -abs(float(ball["vx"]))
                self.total_bounces += 1

            if ny <= 3.0:
                ny = 3.0 + (3.0 - ny)
                ball["vy"] = abs(float(ball["vy"]))
                self.total_bounces += 1
            elif ny >= 14.0:
                ny = 14.0 - (ny - 14.0)
                ball["vy"] = -abs(float(ball["vy"]))
                self.total_bounces += 1

            ball["x"] = max(1.0, min(float(TOTAL_WIDTH - 2), nx))
            ball["y"] = max(3.0, min(14.0, ny))
            active_balls.append(ball)

        self.balls = active_balls

        if self.perch_remaining > 0.0:
            self.perch_remaining = max(0.0, self.perch_remaining - dt)

        if chaos_demo and is_pet_mode:
            self._demo_phase_timer += dt
            if not self.balls:
                self.trigger_kick_block(max(65.0, cpu_percent), count=2)
                triggered_event = "chaos_kick"
            if self.perch_remaining <= 0.0 and int(self._demo_phase_timer) % 10 < 5:
                self.trigger_perch_pomodoro(duration=5.0)
                if triggered_event is None:
                    triggered_event = "chaos_perch"
            return triggered_event

        if is_pet_mode and idle_seconds >= 35.0 and not self.is_active:
            if self.rng.random() < min(0.25, 0.40 * dt):
                if self.rng.random() < 0.55:
                    self.trigger_kick_block(cpu_percent, count=1)
                    triggered_event = "chaos_kick"
                else:
                    self.trigger_perch_pomodoro(duration=7.5)
                    triggered_event = "chaos_perch"

        return triggered_event

    def apply_to_framebuffer(
        self,
        fb: FrameBuffer,
        glitch_active: bool,
        frame_idx: int,
        skin_accent: str = "\033[96m",
    ) -> None:
        for ball in self.balls:
            k_col = int(ball["knocked_col"])
            if CPU_BAR_SLOTS_COL <= k_col < CPU_BAR_SLOTS_COL + CPU_BAR_WIDTH:
                fb.put_cell(CPU_BAR_ROW, k_col, "_", "\033[90m", protect=False)

            for t_idx, (tx, ty) in enumerate(ball["trail"]):
                sym = "." if t_idx < 2 else "*"
                fb.put_particle(ty, tx, sym, "\033[90m")

            bx = int(round(ball["x"]))
            by = int(round(ball["y"]))
            b_color = "\033[93m" if (frame_idx % 2 == 0) else "\033[96m"
            fb.put_particle(by, bx, "#", b_color)

        if self.perch_remaining > 0.0:
            fb.put_text(6, 12, "...翻墙摸鱼中...", "\033[90m", max_width=20, protect=False)
            perch_col = 34 if (frame_idx % 4 < 2) else 35
            for idx, ch in enumerate(" /\\_/\\ "):
                fb.put_particle(3, perch_col + 27 + idx, ch, skin_accent)
            for idx, ch in enumerate("( =w= )>"):
                fb.put_particle(5, perch_col + 26 + idx, ch, skin_accent)
            fb.put_text(6, perch_col, "~>~zzz~< [猫猫翻墙占领中]", "\033[93m", protect=False)

        if glitch_active:
            border_coords: list[tuple[int, int]] = []
            for c in range(TOTAL_WIDTH):
                border_coords.append((0, c))
                border_coords.append((2, c))
                border_coords.append((15, c))
                border_coords.append((18, c))
            for r in range(3, 15):
                border_coords.append((r, 0))
                border_coords.append((r, DIVIDER_COL))
                border_coords.append((r, TOTAL_WIDTH - 1))

            sample_count = min(14, len(border_coords))
            for r, c in self.rng.sample(border_coords, sample_count):
                g_ch = self.rng.choice(_GLITCH_CHARS)
                g_col = self.rng.choice(_GLITCH_COLORS)
                fb.put_cell(r, c, g_ch, g_col, protect=False)
            self.glitch_applied_count += 1


def _build_pet_hotkey_lines(
    pomodoro_active: bool,
    bongo_enabled: bool,
    sound_muted: bool,
    ascii_borders: bool = False,
) -> tuple[str, str]:
    """Build 2-row unabbreviated grouped hotkey bar including [X]老板键."""
    dim = "\033[90m"
    rst = "\033[0m"
    pomo_col = "\033[93m" if pomodoro_active else dim
    bongo_col = "\033[96m" if bongo_enabled else dim
    mute_col = "\033[91m" if sound_muted else dim
    sep = BOX_CHARS_ASCII["v"] if ascii_borders else BOX_CHARS_UNICODE["v"]

    line1 = f"互动: [F]喂食  [P]撸猫  [R]彩蛋  {sep}  玩法: [G]游乐厅 (接鱼干/4K音游)"
    line2 = (
        f"系统: {pomo_col}[T]番茄钟{rst}  {bongo_col}[B]Bongo{rst}  "
        f"[C]换肤  {mute_col}[M]静音{rst}  [X]老板键  [Q]退出"
    )
    return line1, line2


def build_dashboard_framebuffer(
    stage_lines: list[str],
    stage_header: str,
    stage_color: str,
    bubble_text: str,
    sys_info: dict[str, Any],
    pomodoro_str: str,
    pomodoro_active: bool,
    save_mgr: Any,
    sound_muted: bool,
    mode: str = "pet",
    bongo_info: dict[str, Any] | None = None,
    chaos: ChaosEngine | None = None,
    glitch_active: bool = False,
    frame_idx: int = 0,
    rhythm_offset_ms: int | None = None,
    foreground_cat: str = "other",
    on_strike: bool = False,
    gaze_offset: int = 0,
    laser_pos: tuple[int, int] | None = None,
    catnip_active: bool = False,
    matrix_rain: MatrixRain | None = None,
    matrix_active: bool = False,
    anim_time: float | None = None,
    ascii_borders: bool | None = None,
) -> FrameBuffer:
    """Compose the 5-zone 78x19 dual-column UI inside a text-protected 2D framebuffer."""
    fb = FrameBuffer(TOTAL_WIDTH, TOTAL_HEIGHT)
    use_ascii = detect_ascii_borders() if ascii_borders is None else bool(ascii_borders)
    box = BOX_CHARS_ASCII if use_ascii else BOX_CHARS_UNICODE
    allow_box = not use_ascii
    v_sep = box["v"]
    h_sep = box["h"]

    skin_id = str(save_mgr.data["current_skin"])
    skin_meta = SKINS.get(skin_id, SKINS["classic"])
    unlocked = list(save_mgr.data["unlocked_skins"])

    # Outer & inner borders
    fb.put_text(0, 0, box["tl"] + h_sep * (TOTAL_WIDTH - 2) + box["tr"])
    fb.put_cell(1, 0, v_sep)
    fb.put_cell(1, TOTAL_WIDTH - 1, v_sep)
    fb.put_text(2, 0, box["lm"] + h_sep * (LEFT_STAGE_W + 2) + box["tm"] + h_sep * (RIGHT_CONTENT_W + 2) + box["rm"])
    fb.put_text(15, 0, box["lm"] + h_sep * (LEFT_STAGE_W + 2) + box["bm"] + h_sep * (RIGHT_CONTENT_W + 2) + box["rm"])
    fb.put_cell(16, 0, v_sep)
    fb.put_cell(16, TOTAL_WIDTH - 1, v_sep)
    fb.put_cell(17, 0, v_sep)
    fb.put_cell(17, TOTAL_WIDTH - 1, v_sep)
    fb.put_text(18, 0, box["bl"] + h_sep * (TOTAL_WIDTH - 2) + box["br"])

    for r in range(3, 15):
        fb.put_cell(r, 0, v_sep)
        fb.put_cell(r, DIVIDER_COL, v_sep)
        fb.put_cell(r, TOTAL_WIDTH - 1, v_sep)

    fb.put_text(6, DIVIDER_COL, box["lm"] + h_sep * (RIGHT_CONTENT_W + 2) + box["rm"])
    fb.put_text(11, DIVIDER_COL, box["lm"] + h_sep * (RIGHT_CONTENT_W + 2) + box["rm"])

    # ------------------------------------------------------------------
    # Zone 1: Top global status bar (row 1, unabbreviated, protected)
    # ------------------------------------------------------------------
    bongo_enabled = bool(bongo_info and bongo_info.get("enabled"))
    apm_str = f"\033[96m{int(bongo_info.get('apm', 0))}\033[0m" if bongo_enabled else "\033[90m关闭\033[0m"
    pomo_top = f"\033[93m{pomodoro_str}\033[0m" if pomodoro_active else "\033[90m关闭\033[0m"
    sound_top = "\033[91m静音\033[0m" if sound_muted else "\033[92m开启\033[0m"
    mood_label = "举牌罢工" if on_strike else ("猫薄荷上头" if catnip_active else str(sys_info["mood_label"]))
    mood_col = (
        "\033[95m" if catnip_active
        else ("\033[91m" if (on_strike or sys_info["mood"] == "overload") else "\033[92m")
    )

    skin_name = sanitize_display_text(skin_meta["name"], allow_box=allow_box)
    top_status = (
        f"皮肤:{skin_meta['accent_color']}{skin_name}\033[0m {v_sep} "
        f"状态:{mood_col}{mood_label}\033[0m {v_sep} "
        f"APM:{apm_str} {v_sep} "
        f"番茄钟:{pomo_top} {v_sep} "
        f"音效:{sound_top}"
    )
    fb.put_ansi_text(
        1,
        2,
        pad_to_width(top_status, TOTAL_WIDTH - 4),
        default_color="",
        max_width=TOTAL_WIDTH - 4,
        protect=True,
    )

    # ------------------------------------------------------------------
    # Zone 2: Left stage (rows 3..14, cols 2..35)
    # ------------------------------------------------------------------
    safe_header = sanitize_display_text(stage_header, allow_box=allow_box)
    fb.put_text(3, 2, pad_to_width(safe_header, LEFT_STAGE_W), stage_color, max_width=LEFT_STAGE_W, protect=True)
    fb.put_text(4, 2, h_sep * LEFT_STAGE_W, "\033[90m", max_width=LEFT_STAGE_W)

    effective_lines = [
        stage_lines[idx] if idx < len(stage_lines) else (" " * LEFT_STAGE_W)
        for idx in range(STAGE_HEIGHT)
    ]

    if mode == "pet":
        if catnip_active:
            t_wave = (frame_idx * 0.125) if anim_time is None else float(anim_time)
            dy = int(round(math.sin(t_wave * 5.2) * 1.4))
            blank_row = " " * LEFT_STAGE_W
            shifted = [blank_row] * STAGE_HEIGHT
            for i in range(STAGE_HEIGHT):
                dst_i = i + dy
                if 0 <= dst_i < STAGE_HEIGHT:
                    shifted[dst_i] = effective_lines[i]
            effective_lines = shifted
        elif gaze_offset != 0:
            effective_lines = [_shift_line_horizontal(ln, gaze_offset) for ln in effective_lines]

    rainbow_phase = frame_idx if anim_time is None else int(anim_time * 10.0)
    for idx in range(STAGE_HEIGHT):
        row = 5 + idx
        raw_line = effective_lines[idx]
        if mode in ("minigame", "rhythm"):
            fb.put_ansi_text(row, 2, raw_line, default_color="", max_width=LEFT_STAGE_W)
        elif catnip_active and mode == "pet":
            clean = pad_to_width(raw_line, LEFT_STAGE_W)
            for c_idx, ch in enumerate(clean[:LEFT_STAGE_W]):
                if ch != " ":
                    r_col = _RAINBOW[(idx + c_idx // 3 + rainbow_phase) % len(_RAINBOW)]
                    fb.put_cell(row, 2 + c_idx, ch, r_col, protect=False)
        else:
            safe_row = sanitize_display_text(raw_line, allow_box=allow_box)
            fb.put_text(row, 2, pad_to_width(safe_row, LEFT_STAGE_W), stage_color, max_width=LEFT_STAGE_W)

    # Render low-saturation dark-green Matrix rain ONLY on empty unprotected cells
    if matrix_active and matrix_rain is not None and mode == "pet":
        matrix_rain.apply_background(fb)

    # Render jumping red laser dot '*' inside left stage
    if laser_pos is not None and mode == "pet":
        lx, ly = int(laser_pos[0]), int(laser_pos[1])
        if 2 <= lx <= 35 and 5 <= ly <= 14:
            fb.put_cell(ly, lx, "*", "\033[91m", protect=False)

    # ------------------------------------------------------------------
    # Zone 3: Right top [动态吐槽] (rows 3..5)
    # ------------------------------------------------------------------
    if mode in ("rhythm", "rhythm_calib") and rhythm_offset_ms is not None:
        talk_title = f"\033[96m[动态吐槽]\033[0m 偏移:\033[93m{rhythm_offset_ms:+d}ms\033[0m"
    else:
        talk_title = "\033[96m[动态吐槽]\033[0m"
    bubble_lines = wrap_text(sanitize_display_text(bubble_text, allow_box=allow_box), RIGHT_CONTENT_W, max_lines=2)
    fb.put_ansi_text(3, 39, pad_to_width(talk_title, RIGHT_CONTENT_W), max_width=RIGHT_CONTENT_W, protect=True)
    fb.put_ansi_text(4, 39, bubble_lines[0], max_width=RIGHT_CONTENT_W, protect=True)
    fb.put_ansi_text(5, 39, bubble_lines[1], max_width=RIGHT_CONTENT_W, protect=True)

    # ------------------------------------------------------------------
    # Zone 4: Right middle [硬件通感] (rows 7..10)
    # ------------------------------------------------------------------
    cpu = float(sys_info["cpu"])
    mem = float(sys_info["mem"])
    source_tag = "模拟波动" if sys_info["is_simulated"] else "实时监测"
    plugged = sys_info["power_plugged"]
    pwr_str = "AC通电" if plugged is True else ("电池中" if plugged is False else "未知")
    win_str = _WINDOW_LABELS.get(foreground_cat, "桌面常规")

    cpu_color = "\033[91m" if cpu > 85 else ("\033[93m" if cpu >= 40 else "\033[92m")
    mem_color = "\033[91m" if mem > 85 else "\033[96m"

    hw_rows = [
        pad_to_width(f"\033[93m[硬件通感]\033[0m {source_tag}", RIGHT_CONTENT_W),
        pad_to_width(f"CPU {cpu_color}{make_bar(cpu, CPU_BAR_WIDTH)}\033[0m {cpu:5.1f}%", RIGHT_CONTENT_W),
        pad_to_width(f"MEM {mem_color}{make_bar(mem, CPU_BAR_WIDTH)}\033[0m {mem:5.1f}%", RIGHT_CONTENT_W),
        pad_to_width(f"电源:{pwr_str} {v_sep} 前台:{win_str}", RIGHT_CONTENT_W),
    ]
    for idx, hw_text in enumerate(hw_rows):
        fb.put_ansi_text(7 + idx, 39, hw_text, max_width=RIGHT_CONTENT_W, protect=True)

    # ------------------------------------------------------------------
    # Zone 5: Right bottom [养成档案] (rows 12..14)
    # ------------------------------------------------------------------
    rhythm_scores: dict[str, int] = dict(save_mgr.data.get("rhythm_best_scores", {}))
    best_rhythm = max(rhythm_scores.values(), default=0)
    fc_count = len(save_mgr.data.get("rhythm_fc_tracks", []))
    files_digested = int(save_mgr.data.get("files_digested", 0))
    badges = " ".join(
        f"\033[1m{SKINS[s]['accent_color']}{SKINS[s]['short_name']}\033[0m"
        if s == skin_id
        else f"\033[90m{SKINS[s]['short_name']}\033[0m"
        for s in unlocked
    )

    arch_rows = [
        pad_to_width(
            f"\033[95m[养成档案]\033[0m 陪伴:{save_mgr.format_companion_time()} {v_sep} 饭碗:{files_digested}个",
            RIGHT_CONTENT_W,
        ),
        pad_to_width(
            f"接鱼最高:{save_mgr.data['high_score']} {v_sep} 音游:{best_rhythm} 全连:{fc_count}",
            RIGHT_CONTENT_W,
        ),
        pad_to_width(
            f"图鉴{len(unlocked)}/{len(SKIN_ORDER)}:{badges}",
            RIGHT_CONTENT_W,
        ),
    ]
    for idx, a_text in enumerate(arch_rows):
        fb.put_ansi_text(12 + idx, 39, a_text, max_width=RIGHT_CONTENT_W, protect=True)

    # ------------------------------------------------------------------
    # Bottom 2-line unabbreviated grouped hotkey bar (rows 16 & 17)
    # ------------------------------------------------------------------
    if mode == "minigame":
        hk1 = "玩法: [A]/[左方向] 左移  [D]/[右方向] 右移  (接小鱼干+10 金罐头+50)"
        hk2 = f"系统: [M]静音开关  {v_sep}  [Q]/[ESC] 结束本局并结算成绩"
    elif mode == "game_menu":
        hk1 = "选择: [1] 终端接小鱼干 (20秒街机)  [2] 4K 赛博音游 (60FPS低延迟)"
        hk2 = "系统: [ESC] / [Q] 返回赛博猫桌面陪伴"
    elif mode == "rhythm_menu":
        hk1 = "选曲: [1] 致爱丽丝(Easy)  [2] 土耳其进行曲(Normal)  [3] 电子木鱼(Hard)"
        hk2 = f"工具: [C] 音频延迟自动校准  {v_sep}  系统: [M]静音开关  [ESC] 返回上一级"
    elif mode == "rhythm":
        hk1 = "击打: [D] [F] [J] [K] 对应四轨下落音符  (支持双押与快速交互)"
        hk2 = f"校准: [ [ ] 减5ms  [ ] ] 加5ms  {v_sep}  系统: [M]静音开关  [ESC] 立即中断退出"
    elif mode == "rhythm_calib":
        hk1 = "跟拍: 跟随 120 BPM 节拍器敲击 [SPACE] 或 [D/F/J/K] 采样音频偏移"
        hk2 = f"系统: [M]静音开关  {v_sep}  [ESC] 取消校准并返回选曲菜单"
    elif mode == "rhythm_result":
        hk1 = "结算: 查看准确率、评级与 Full Combo 状态"
        hk2 = f"操作: [R] 再来一局  {v_sep}  系统: [M]静音开关  [ESC] 返回选曲菜单"
    else:
        hk1, hk2 = _build_pet_hotkey_lines(
            pomodoro_active, bongo_enabled, sound_muted, ascii_borders=use_ascii
        )

    fb.put_ansi_text(
        16,
        2,
        pad_to_width(hk1, TOTAL_WIDTH - 4),
        default_color="",
        max_width=TOTAL_WIDTH - 4,
        protect=True,
    )
    fb.put_ansi_text(
        17,
        2,
        pad_to_width(hk2, TOTAL_WIDTH - 4),
        default_color="",
        max_width=TOTAL_WIDTH - 4,
        protect=True,
    )

    if chaos is not None:
        chaos.apply_to_framebuffer(
            fb,
            glitch_active=glitch_active,
            frame_idx=frame_idx,
            skin_accent=skin_meta["accent_color"],
        )

    return fb


def build_sync_payload(lines: list[str]) -> bytes:
    """Wrap a complete frame in DEC 2026 synchronized update sequences as UTF-8 bytes."""
    body = "\n".join(f"{line}\x1b[K" for line in lines)
    text = f"\x1b[?2026h\x1b[H{body}\x1b[J\x1b[?2026l"
    return text.encode("utf-8", errors="replace")


def flush_frame_sync(lines: list[str]) -> None:
    """Write DEC 2026 synchronized frame atomically via stdout.buffer."""
    payload = build_sync_payload(lines)
    buf = getattr(sys.stdout, "buffer", None)
    if buf is not None:
        buf.write(payload)
        buf.flush()
    else:
        sys.stdout.write(payload.decode("utf-8", errors="replace"))
        sys.stdout.flush()


class DirtyDiffRenderer:
    """Row-level dirty diff emitter with DEC 2026 synchronized atomic writes."""

    def __init__(self) -> None:
        self._prev_lines: list[str] | None = None
        self._last_term_size: tuple[int, int] | None = None
        self._last_size_check_ts = 0.0

    def invalidate(self) -> None:
        """Force full redraw on next flush (call on mode switches or boss-key exit)."""
        self._prev_lines = None

    def _check_resized(self, now: float) -> bool:
        if (now - self._last_size_check_ts) < 0.5:
            return False
        self._last_size_check_ts = now
        try:
            sz = os.get_terminal_size()
            cur = (int(sz.columns), int(sz.lines))
        except Exception:
            return False
        if self._last_term_size is None:
            self._last_term_size = cur
            return False
        if cur != self._last_term_size:
            self._last_term_size = cur
            return True
        return False

    def build_diff_payload(
        self,
        lines: list[str],
        force_full: bool = False,
        now: float | None = None,
    ) -> tuple[bytes, int]:
        """Return (utf8_dec2026_bytes, dirty_row_count). Emits only changed rows."""
        ts = time.monotonic() if now is None else float(now)
        resized = self._check_resized(ts)
        need_full = force_full or resized or self._prev_lines is None or len(self._prev_lines) != len(lines)

        chunks: list[str] = []
        if resized:
            chunks.append("\x1b[2J")

        dirty_rows = 0
        if need_full:
            for idx, line in enumerate(lines):
                chunks.append(f"\x1b[{idx + 1};1H{line}\x1b[K")
            dirty_rows = len(lines)
        else:
            assert self._prev_lines is not None
            for idx, line in enumerate(lines):
                if line != self._prev_lines[idx]:
                    chunks.append(f"\x1b[{idx + 1};1H{line}\x1b[K")
                    dirty_rows += 1

        self._prev_lines = list(lines)
        if dirty_rows == 0:
            return b"", 0

        if need_full:
            chunks.append("\x1b[J")

        payload = f"\x1b[?2026h{''.join(chunks)}\x1b[?2026l".encode("utf-8", errors="replace")
        return payload, dirty_rows

    def flush(self, lines: list[str], force_full: bool = False) -> int:
        payload, dirty_rows = self.build_diff_payload(lines, force_full=force_full)
        if not payload:
            return 0
        buf = getattr(sys.stdout, "buffer", None)
        if buf is not None:
            buf.write(payload)
            buf.flush()
        else:
            sys.stdout.write(payload.decode("utf-8", errors="replace"))
            sys.stdout.flush()
        return dirty_rows
