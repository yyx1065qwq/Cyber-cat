"""4K terminal rhythm game engine, pure-data charts, Win32 edge input thread, and calibrator."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import os
import queue
import statistics
import threading
import time
from typing import Any

from animations import STAGE_HEIGHT, STAGE_WIDTH, normalize_frame
from audio import ChartNote, beat_to_sec

PERFECT_MS = 55.0
GREAT_MS = 110.0
MISS_MS = 150.0
APPROACH_SEC = 0.88

SCORE_PERFECT = 300
SCORE_GREAT = 150

LANE_NAMES = ("D", "F", "J", "K")

# ---------------------------------------------------------------------------
# Pure-data 20~25s 4K charts: (beat, lane, freq_hz)
# ---------------------------------------------------------------------------
_EASY_ALICE_NOTES: list[ChartNote] = [
    # Phrase 1 (beats 0..15)
    (0.0, 2, 659.25), (1.0, 1, 622.25), (2.0, 2, 659.25), (3.0, 1, 622.25),
    (4.0, 2, 659.25), (5.0, 0, 493.88), (6.0, 2, 587.33), (7.0, 1, 523.25),
    (8.0, 0, 440.00), (10.0, 1, 261.63), (11.0, 2, 329.63), (12.0, 0, 440.00),
    (13.0, 1, 493.88), (14.5, 2, 329.63), (15.5, 3, 415.30),
    # Phrase 2 (beats 16..31)
    (16.5, 1, 493.88), (17.5, 2, 523.25), (19.0, 0, 329.63),
    (20.0, 2, 659.25), (21.0, 1, 622.25), (22.0, 2, 659.25), (23.0, 1, 622.25),
    (24.0, 2, 659.25), (25.0, 0, 493.88), (26.0, 2, 587.33), (27.0, 1, 523.25),
    (28.0, 0, 440.00), (29.5, 1, 261.63), (30.5, 2, 329.63), (31.5, 3, 440.00),
    # Finale (beats 32..39.5)
    (32.5, 2, 493.88), (33.5, 1, 329.63), (34.5, 2, 523.25), (35.5, 1, 493.88),
    (36.5, 0, 440.00), (37.5, 1, 523.25), (38.5, 2, 659.25), (39.5, 3, 880.00),
]

_NORMAL_TURKISH_NOTES: list[ChartNote] = [
    # Theme A (beats 0..15.5)
    (0.0, 1, 493.88), (0.5, 0, 440.00), (1.0, 1, 415.30), (1.5, 0, 440.00),
    (2.0, 2, 523.25), (3.0, 1, 523.25),
    (4.0, 2, 587.33), (4.5, 1, 523.25), (5.0, 2, 493.88), (5.5, 1, 523.25),
    (6.0, 3, 659.25), (7.0, 2, 659.25),
    (8.0, 2, 698.46), (8.5, 3, 659.25), (9.0, 2, 622.25), (9.5, 3, 659.25),
    (10.0, 1, 987.77), (10.5, 2, 880.00), (11.0, 1, 830.61), (11.5, 2, 880.00),
    (12.0, 3, 987.77), (12.5, 2, 880.00), (13.0, 1, 830.61), (13.5, 2, 880.00),
    (14.0, 0, 1046.50), (14.0, 3, 523.25), (15.0, 1, 880.00), (15.5, 2, 1046.50),
    # Theme B (beats 16..31.5)
    (16.0, 2, 783.99), (16.5, 1, 880.00), (17.0, 3, 987.77), (17.5, 2, 880.00),
    (18.0, 1, 783.99), (19.0, 0, 659.25),
    (20.0, 1, 783.99), (20.5, 2, 880.00), (21.0, 3, 987.77), (21.5, 2, 880.00),
    (22.0, 1, 783.99), (23.0, 0, 659.25),
    (24.0, 2, 587.33), (24.5, 1, 659.25), (25.0, 2, 698.46), (25.5, 3, 659.25),
    (26.0, 2, 587.33), (26.5, 1, 523.25), (27.0, 0, 493.88), (27.5, 1, 523.25),
    (28.0, 0, 440.00), (28.0, 2, 659.25), (29.0, 1, 523.25), (30.0, 3, 880.00),
    # Finale sprint (beats 32..47.5)
    (32.0, 0, 440.00), (32.5, 1, 493.88), (33.0, 2, 523.25), (33.5, 3, 587.33),
    (34.0, 2, 659.25), (34.5, 1, 587.33), (35.0, 2, 659.25), (35.5, 3, 783.99),
    (36.0, 0, 880.00), (36.5, 2, 987.77), (37.0, 1, 880.00), (37.5, 3, 1046.50),
    (38.5, 1, 783.99), (39.0, 2, 880.00), (40.0, 0, 659.25), (41.0, 1, 783.99),
    (42.0, 2, 880.00), (43.0, 3, 987.77), (44.0, 0, 1046.50), (44.0, 3, 523.25),
    (45.0, 1, 880.00), (46.0, 2, 987.77), (47.0, 0, 1046.50), (47.0, 3, 659.25),
]

_HARD_WOODFISH_NOTES: list[ChartNote] = [
    # Intro wooden fish chant (beats 0..15)
    (0.0, 0, 523.25), (0.5, 2, 587.33), (1.0, 1, 659.25), (1.5, 3, 783.99),
    (2.0, 0, 523.25), (2.0, 3, 783.99), (3.0, 1, 659.25), (3.5, 2, 880.00),
    (4.0, 0, 523.25), (4.5, 1, 659.25), (5.0, 2, 783.99), (5.5, 3, 1046.50),
    (6.0, 1, 880.00), (6.0, 2, 659.25), (7.0, 0, 783.99), (7.5, 3, 987.77),
    (8.0, 0, 659.25), (8.5, 2, 783.99), (9.0, 1, 880.00), (9.5, 3, 1046.50),
    (10.0, 2, 880.00), (10.5, 0, 783.99), (11.0, 3, 1046.50), (11.5, 1, 659.25),
    (12.0, 0, 523.25), (12.0, 2, 783.99), (13.0, 1, 659.25), (13.0, 3, 1046.50),
    (14.0, 0, 587.33), (14.5, 1, 659.25), (15.0, 2, 783.99), (15.5, 3, 880.00),
    # Rapid alternating stream (beats 16..31.5)
    (16.0, 0, 659.25), (16.5, 1, 783.99), (17.0, 2, 880.00), (17.5, 3, 1046.50),
    (18.0, 2, 880.00), (18.5, 1, 783.99), (19.0, 0, 659.25), (19.5, 1, 783.99),
    (20.0, 0, 523.25), (20.0, 3, 1046.50), (21.0, 1, 659.25), (21.0, 2, 880.00),
    (22.0, 0, 659.25), (22.5, 2, 880.00), (23.0, 1, 783.99), (23.5, 3, 1046.50),
    (24.0, 0, 783.99), (24.5, 1, 880.00), (25.0, 2, 1046.50), (25.5, 3, 1174.66),
    (26.0, 1, 880.00), (26.0, 3, 1174.66), (27.0, 0, 783.99), (27.0, 2, 1046.50),
    (28.0, 0, 659.25), (28.5, 3, 1046.50), (29.0, 1, 783.99), (29.5, 2, 880.00),
    (30.0, 0, 523.25), (30.0, 2, 783.99), (31.0, 1, 659.25), (31.0, 3, 1046.50),
    # Cyber wooden-fish frenzy (beats 32..58)
    (32.0, 0, 880.00), (32.5, 2, 1046.50), (33.0, 1, 880.00), (33.5, 3, 1174.66),
    (34.0, 0, 783.99), (34.5, 2, 987.77), (35.0, 1, 783.99), (35.5, 3, 1046.50),
    (36.0, 0, 659.25), (36.0, 3, 1046.50), (37.0, 1, 783.99), (37.0, 2, 880.00),
    (38.0, 0, 523.25), (38.5, 1, 659.25), (39.0, 2, 783.99), (39.5, 3, 880.00),
    (40.0, 3, 1046.50), (40.5, 2, 880.00), (41.0, 1, 783.99), (41.5, 0, 659.25),
    (42.0, 0, 523.25), (42.0, 1, 659.25), (43.0, 2, 783.99), (43.0, 3, 1046.50),
    (44.0, 0, 659.25), (44.5, 2, 880.00), (45.0, 1, 783.99), (45.5, 3, 1046.50),
    (46.0, 0, 880.00), (46.5, 1, 987.77), (47.0, 2, 1046.50), (47.5, 3, 1174.66),
    (48.0, 0, 523.25), (48.0, 3, 1046.50), (49.0, 1, 659.25), (49.0, 2, 880.00),
    (50.0, 0, 783.99), (50.5, 2, 880.00), (51.0, 1, 1046.50), (51.5, 3, 1174.66),
    (52.0, 1, 880.00), (52.0, 3, 1174.66), (53.0, 0, 783.99), (53.0, 2, 1046.50),
    (54.0, 0, 659.25), (54.5, 1, 783.99), (55.0, 2, 880.00), (55.5, 3, 1046.50),
    (56.0, 0, 1046.50), (56.0, 3, 523.25), (57.0, 1, 880.00), (57.0, 2, 659.25),
    (58.0, 0, 1046.50), (58.0, 1, 783.99), (58.0, 2, 659.25), (58.0, 3, 523.25),
]

TRACK_ORDER = ["easy", "normal", "hard"]

RHYTHM_TRACKS: dict[str, dict[str, Any]] = {
    "easy": {
        "id": "easy",
        "name": "8-bit 致爱丽丝变奏",
        "short_name": "致爱丽丝",
        "difficulty": "Easy",
        "bpm": 112.0,
        "lead_in_sec": 1.5,
        "notes": _EASY_ALICE_NOTES,
    },
    "normal": {
        "id": "normal",
        "name": "赛博土耳其进行曲",
        "short_name": "土耳其曲",
        "difficulty": "Normal",
        "bpm": 138.0,
        "lead_in_sec": 1.5,
        "notes": _NORMAL_TURKISH_NOTES,
    },
    "hard": {
        "id": "hard",
        "name": "狂暴电子木鱼狂想曲",
        "short_name": "电子木鱼",
        "difficulty": "Hard",
        "bpm": 168.0,
        "lead_in_sec": 1.5,
        "notes": _HARD_WOODFISH_NOTES,
    },
}

# ---------------------------------------------------------------------------
# 64-bit safe Win32 ReadConsoleInputW native threaded key listener
# ---------------------------------------------------------------------------
STD_INPUT_HANDLE = -10
WAIT_OBJECT_0 = 0x00000000
KEY_EVENT = 0x0001

VK_ACTION_MAP: dict[int, str] = {
    0x44: "lane_0",      # D
    0x46: "lane_1",      # F
    0x4A: "lane_2",      # J
    0x4B: "lane_3",      # K
    0x1B: "esc",         # ESC
    0x4D: "mute",        # M
    0xDB: "offset_down", # [
    0xDD: "offset_up",   # ]
    0x20: "space",       # Space (calibration)
    0x0D: "enter",       # Enter
    0x52: "retry",       # R
}

if os.name == "nt":
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class KEY_EVENT_RECORD(ctypes.Structure):
        _fields_ = [
            ("bKeyDown", wintypes.BOOL),
            ("wRepeatCount", wintypes.WORD),
            ("wVirtualKeyCode", wintypes.WORD),
            ("wVirtualScanCode", wintypes.WORD),
            ("uChar", ctypes.c_wchar),
            ("dwControlKeyState", wintypes.DWORD),
        ]

    class _INPUT_EVENT_UNION(ctypes.Union):
        _fields_ = [
            ("KeyEvent", KEY_EVENT_RECORD),
            ("_padding", ctypes.c_uint8 * 16),
        ]

    class INPUT_RECORD(ctypes.Structure):
        _fields_ = [
            ("EventType", wintypes.WORD),
            ("Event", _INPUT_EVENT_UNION),
        ]

    _k32.GetStdHandle.argtypes = [ctypes.c_int32]
    _k32.GetStdHandle.restype = ctypes.c_void_p

    _k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _k32.WaitForSingleObject.restype = ctypes.c_uint32

    _k32.ReadConsoleInputW.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(INPUT_RECORD),
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
    ]
    _k32.ReadConsoleInputW.restype = wintypes.BOOL

    _k32.FlushConsoleInputBuffer.argtypes = [ctypes.c_void_p]
    _k32.FlushConsoleInputBuffer.restype = wintypes.BOOL
else:
    _k32 = None


class EdgeKeyTracker:
    """Tracks key down states and emits actions strictly on rising edges (False -> True)."""

    def __init__(self, vk_map: dict[int, str] | None = None) -> None:
        self.vk_map = vk_map or VK_ACTION_MAP
        self._down: dict[int, bool] = {}

    def process_key_event(
        self,
        vk_code: int,
        key_down: bool,
        timestamp: float | None = None,
    ) -> tuple[str, float] | None:
        action = self.vk_map.get(int(vk_code))
        if action is None:
            return None
        was_down = self._down.get(int(vk_code), False)
        now_down = bool(key_down)
        self._down[int(vk_code)] = now_down
        if now_down and not was_down:
            ts = time.perf_counter() if timestamp is None else float(timestamp)
            return action, ts
        return None

    def reset(self) -> None:
        self._down.clear()


class ConsoleKeyListener:
    """Dedicated background thread calling WaitForSingleObject + ReadConsoleInputW."""

    def __init__(self) -> None:
        self.events: queue.Queue[tuple[str, float]] = queue.Queue()
        self.tracker = EdgeKeyTracker()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._h_stdin: ctypes.c_void_p | None = None

    def start(self) -> None:
        self.tracker.reset()
        self._stop_event.clear()
        while not self.events.empty():
            try:
                self.events.get_nowait()
            except queue.Empty:
                break
        if _k32 is not None:
            self._h_stdin = _k32.GetStdHandle(STD_INPUT_HANDLE)
            try:
                if self._h_stdin:
                    _k32.FlushConsoleInputBuffer(self._h_stdin)
            except Exception:
                pass
        self._thread = threading.Thread(target=self._run, name="rhythm-input", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        if _k32 is None or not self._h_stdin:
            return
        buf = (INPUT_RECORD * 16)()
        num_read = ctypes.c_uint32(0)

        while not self._stop_event.is_set():
            try:
                wait_rc = _k32.WaitForSingleObject(self._h_stdin, 2)
                if wait_rc != WAIT_OBJECT_0:
                    continue
                ok = _k32.ReadConsoleInputW(self._h_stdin, buf, 16, ctypes.byref(num_read))
                if not ok or num_read.value == 0:
                    time.sleep(0.005)
                    continue
                for i in range(num_read.value):
                    rec = buf[i]
                    if rec.EventType == KEY_EVENT:
                        ke = rec.Event.KeyEvent
                        ev = self.tracker.process_key_event(
                            ke.wVirtualKeyCode,
                            bool(ke.bKeyDown),
                        )
                        if ev is not None:
                            self.events.put(ev)
            except Exception:
                time.sleep(0.005)

    def drain_events(self) -> list[tuple[str, float]]:
        items: list[tuple[str, float]] = []
        while True:
            try:
                items.append(self.events.get_nowait())
            except queue.Empty:
                break
        return items

    def stop(self) -> None:
        self._stop_event.set()
        try:
            if self._thread is not None and self._thread.is_alive():
                self._thread.join(timeout=0.35)
        finally:
            self._thread = None
            if _k32 is not None and self._h_stdin:
                try:
                    _k32.FlushConsoleInputBuffer(self._h_stdin)
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# Rhythm Game Session
# ---------------------------------------------------------------------------
class RhythmGameSession:
    """4K vertical rhythm game engine with sub-ms audio-clock judgement."""

    def __init__(self, track_id: str, offset_ms: int = 0) -> None:
        self.track = RHYTHM_TRACKS[track_id]
        self.track_id = track_id
        self.bpm = float(self.track["bpm"])
        self.lead_in_sec = float(self.track["lead_in_sec"])
        self.offset_ms = max(-300, min(300, int(offset_ms)))

        raw_notes: list[ChartNote] = list(self.track["notes"])
        self.notes: list[dict[str, Any]] = [
            {
                "beat": float(beat),
                "lane": int(lane),
                "freq": float(freq),
                "target_sec": beat_to_sec(beat, self.bpm, self.lead_in_sec),
                "judged": False,
            }
            for beat, lane, freq in sorted(raw_notes, key=lambda x: (x[0], x[1]))
        ]
        max_target = max((n["target_sec"] for n in self.notes), default=self.lead_in_sec)
        self.total_duration_sec = max_target + 1.2

        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.perfect = 0
        self.great = 0
        self.miss = 0
        self.finished = False

        self.lane_flash = [0, 0, 0, 0]
        self.paw_left_ticks = 0
        self.paw_right_ticks = 0
        self.last_judge_text = "READY!"
        self.last_judge_color = "\033[96m"
        self.last_judge_ticks = 30

    def adjust_offset(self, delta_ms: int) -> int:
        self.offset_ms = max(-300, min(300, self.offset_ms + int(delta_ms)))
        return self.offset_ms

    def judge_lane_hit(self, lane: int, hit_audio_sec: float) -> tuple[str | None, float | None]:
        """Evaluate a tap on `lane` at `hit_audio_sec` against the earliest candidate note."""
        if not (0 <= lane <= 3):
            return None, None

        self.lane_flash[lane] = 5
        if lane in (0, 1):
            self.paw_left_ticks = 6
        else:
            self.paw_right_ticks = 6

        adjusted_sec = hit_audio_sec - (self.offset_ms / 1000.0)
        best_note: dict[str, Any] | None = None
        best_abs_ms = 9999.0
        best_delta_ms = 0.0

        for note in self.notes:
            if note["judged"] or note["lane"] != lane:
                continue
            delta_ms = (adjusted_sec - float(note["target_sec"])) * 1000.0
            abs_ms = abs(delta_ms)
            if abs_ms <= MISS_MS and abs_ms < best_abs_ms:
                best_note = note
                best_abs_ms = abs_ms
                best_delta_ms = delta_ms
                break  # notes are sorted chronologically; earliest unjudged in window wins

        if best_note is None:
            return None, None

        best_note["judged"] = True
        if best_abs_ms <= PERFECT_MS:
            self.perfect += 1
            self.combo += 1
            self.score += SCORE_PERFECT
            self.max_combo = max(self.max_combo, self.combo)
            self.last_judge_text = "PERFECT"
            self.last_judge_color = "\033[93m"
            self.last_judge_ticks = 22
            return "PERFECT", best_delta_ms
        if best_abs_ms <= GREAT_MS:
            self.great += 1
            self.combo += 1
            self.score += SCORE_GREAT
            self.max_combo = max(self.max_combo, self.combo)
            self.last_judge_text = "GREAT"
            self.last_judge_color = "\033[92m"
            self.last_judge_ticks = 22
            return "GREAT", best_delta_ms

        self.miss += 1
        self.combo = 0
        self.last_judge_text = "MISS"
        self.last_judge_color = "\033[91m"
        self.last_judge_ticks = 22
        return "MISS", best_delta_ms

    def update(
        self,
        audio_sec: float,
        now_perf: float,
        queued_events: list[tuple[str, float]],
    ) -> None:
        """Advance rhythm session using exact audio clock and queued key timestamps."""
        if self.finished:
            return

        for i in range(4):
            if self.lane_flash[i] > 0:
                self.lane_flash[i] -= 1
        if self.paw_left_ticks > 0:
            self.paw_left_ticks -= 1
        if self.paw_right_ticks > 0:
            self.paw_right_ticks -= 1
        if self.last_judge_ticks > 0:
            self.last_judge_ticks -= 1
            if self.last_judge_ticks == 0:
                self.last_judge_text = ""

        # Process every queued rising-edge hit (supports simultaneous double-taps!)
        for action, ev_perf in queued_events:
            if action.startswith("lane_"):
                lane = int(action[-1])
                lag = max(0.0, min(0.25, now_perf - float(ev_perf)))
                hit_audio_sec = max(0.0, audio_sec - lag)
                self.judge_lane_hit(lane, hit_audio_sec)

        # Auto-miss notes that passed beyond +150ms
        adjusted_sec = audio_sec - (self.offset_ms / 1000.0)
        miss_cutoff = adjusted_sec - (MISS_MS / 1000.0)
        for note in self.notes:
            if not note["judged"] and float(note["target_sec"]) < miss_cutoff:
                note["judged"] = True
                self.miss += 1
                self.combo = 0
                self.last_judge_text = "MISS"
                self.last_judge_color = "\033[91m"
                self.last_judge_ticks = 20

        if audio_sec >= self.total_duration_sec:
            self.finished = True

    def get_result(self) -> dict[str, Any]:
        total = max(1, len(self.notes))
        acc = (self.perfect * 1.0 + self.great * 0.5) / total * 100.0
        full_combo = (self.miss == 0) and (self.perfect + self.great == len(self.notes))
        if acc >= 92.0 and full_combo:
            grade = "S"
        elif acc >= 85.0:
            grade = "A"
        elif acc >= 70.0:
            grade = "B"
        else:
            grade = "C"

        return {
            "track_id": self.track_id,
            "track_name": self.track["name"],
            "difficulty": self.track["difficulty"],
            "score": self.score,
            "max_combo": self.max_combo,
            "perfect": self.perfect,
            "great": self.great,
            "miss": self.miss,
            "total_notes": len(self.notes),
            "accuracy": round(acc, 1),
            "grade": grade,
            "full_combo": full_combo,
        }

    def render_stage_lines(self, audio_sec: float) -> list[str]:
        """Render exact 34x10 ANSI stage with synced Bongo paws & 4K scroll lanes."""
        adjusted_sec = audio_sec - (self.offset_ms / 1000.0)
        lines: list[str] = []

        # Row 0: Cat ears + score + combo
        r0 = f" /\\_/\\  SC:{self.score:05d} x{self.combo:<3d}"
        lines.append(r0[:STAGE_WIDTH].ljust(STAGE_WIDTH))

        # Row 1: Cat face + synced left/right paw slaps + judge text
        l_paw = "_\\" if self.paw_left_ticks > 0 else " \\"
        r_paw = "/_" if self.paw_right_ticks > 0 else "/ "
        face = "(^O^)" if (self.paw_left_ticks or self.paw_right_ticks) else "(o.o)"
        j_txt = self.last_judge_text[:8].ljust(8)
        r1 = f"{l_paw}{face}{r_paw} {j_txt}  {self.offset_ms:+4d}ms"
        lines.append(r1[:STAGE_WIDTH].ljust(STAGE_WIDTH))

        # Rows 2..7: 6 scrolling rows mapped from [adjusted_sec + APPROACH_SEC .. adjusted_sec]
        scroll_rows = 6
        lane_grid: list[list[str]] = [["      " for _ in range(4)] for _ in range(scroll_rows)]
        for note in self.notes:
            if note["judged"]:
                continue
            dt = float(note["target_sec"]) - adjusted_sec
            if -0.09 <= dt <= APPROACH_SEC:
                # dt == 0 -> bottom scroll row 5 (just touching judge line row 8); dt == APPROACH_SEC -> row 0
                norm = max(0.0, min(1.0, 1.0 - (dt / APPROACH_SEC)))
                r_idx = min(scroll_rows - 1, int(norm * (scroll_rows - 0.01)))
                lane = int(note["lane"])
                lane_grid[r_idx][lane] = " \033[96m[==]\033[0m " if lane in (0, 3) else " \033[93m[==]\033[0m "

        for r_idx in range(scroll_rows):
            row_str = "   |" + "|".join(lane_grid[r_idx]) + "|  "
            lines.append(row_str)

        # Row 8: Judgement line
        j_cells = []
        for i in range(4):
            if self.lane_flash[i] > 0:
                j_cells.append("\033[93m******\033[0m")
            else:
                j_cells.append("======")
        lines.append("   +" + "+".join(j_cells) + "+  ")

        # Row 9: Key labels [D] [F] [J] [K]
        k_cells = []
        for i, k_name in enumerate(LANE_NAMES):
            if self.lane_flash[i] > 0:
                k_cells.append(f" \033[92m[{k_name}]\033[0m  ")
            else:
                k_cells.append(f" [{k_name}]  ")
        lines.append("   |" + "|".join(k_cells) + "|  ")

        return lines


# ---------------------------------------------------------------------------
# 8-Beat Audio Offset Calibration Session
# ---------------------------------------------------------------------------
def compute_calibration_offset_ms(deltas_ms: list[float]) -> int:
    """Compute rounded median offset in ms clamped to [-300, 300]."""
    if not deltas_ms:
        return 0
    med = statistics.median(deltas_ms)
    return max(-300, min(300, int(round(med))))


class CalibrationSession:
    """8-beat 120 BPM metronome calibration to measure audio/input offset."""

    def __init__(self, target_beats_sec: list[float]) -> None:
        self.targets = list(target_beats_sec)
        self.deltas_ms: list[float] = []
        self.total_duration_sec = (self.targets[-1] + 0.8) if self.targets else 4.5
        self.finished = False
        self.last_delta_ms: float | None = None
        self.pulse_ticks = 0

    def record_tap(self, tap_audio_sec: float) -> float | None:
        if not self.targets:
            return None
        nearest = min(self.targets, key=lambda t: abs(tap_audio_sec - t))
        delta_ms = (tap_audio_sec - nearest) * 1000.0
        if abs(delta_ms) <= 300.0:
            self.deltas_ms.append(delta_ms)
            self.last_delta_ms = delta_ms
            self.pulse_ticks = 6
            return delta_ms
        return None

    def update(self, audio_sec: float, now_perf: float, queued_events: list[tuple[str, float]]) -> None:
        if self.pulse_ticks > 0:
            self.pulse_ticks -= 1
        for action, ev_perf in queued_events:
            if action in ("space", "enter", "lane_0", "lane_1", "lane_2", "lane_3"):
                lag = max(0.0, min(0.25, now_perf - float(ev_perf)))
                self.record_tap(max(0.0, audio_sec - lag))
        if audio_sec >= self.total_duration_sec:
            self.finished = True

    def result_offset_ms(self) -> int:
        return compute_calibration_offset_ms(self.deltas_ms)

    def render_stage_lines(self, audio_sec: float) -> list[str]:
        beat_idx = sum(1 for t in self.targets if audio_sec >= t)
        flash = any(abs(audio_sec - t) < 0.08 for t in self.targets)
        pulse_bar = "[ *** BEAT! *** ]" if flash else "[   .   .   .   ]"
        last_str = f"{self.last_delta_ms:+.1f}ms" if self.last_delta_ms is not None else "--"
        raw = [
            "  == 音频延迟校准 (120BPM) ==",
            "",
            "  按 [SPACE] 或 D/F/J/K 跟拍",
            f"  节拍:{beat_idx}/8 {pulse_bar}",
            "",
            f"  采样:{len(self.deltas_ms)}  偏移:{last_str}",
            f"  推算偏移: {self.result_offset_ms():+d} ms",
            "",
            "  完成后将自动保存至存档文件",
            "  按 [ESC] 可随时取消返回",
        ]
        return normalize_frame(raw, STAGE_WIDTH, STAGE_HEIGHT)


# ---------------------------------------------------------------------------
# In-stage compact menus & result screen
# ---------------------------------------------------------------------------
def render_game_selector_lines() -> list[str]:
    raw = [
        "    === 赛博街机游乐厅 ===",
        "",
        "  [1] 终端接小鱼干 (20s)",
        "      移动接鱼躲炸弹",
        "",
        "  [2] 4K 赛博音游 (60 FPS)",
        "      D / F / J / K 下落式音游",
        "",
        "  [ESC] / [Q] 返回桌面陪伴",
        "",
    ]
    return normalize_frame(raw, STAGE_WIDTH, STAGE_HEIGHT)


def render_song_menu_lines(save_mgr: Any) -> list[str]:
    best = save_mgr.data.get("rhythm_best_scores", {})
    fcs = set(save_mgr.data.get("rhythm_fc_tracks", []))
    offset_ms = int(save_mgr.data.get("rhythm_offset_ms", 0))
    raw = ["  === 选择 4K 音游曲目 ==="]
    for idx, tid in enumerate(TRACK_ORDER, start=1):
        tr = RHYTHM_TRACKS[tid]
        fc_tag = " [FC]" if tid in fcs else ""
        sc = int(best.get(tid, 0))
        raw.append(f"  [{idx}] {tr['short_name']} ({tr['difficulty']})")
        raw.append(f"      BPM:{int(tr['bpm'])} 最高:{sc}{fc_tag}")
    raw.append(f"  [C] 延迟校准 (偏移:{offset_ms:+d}ms)")
    raw.append("  [ESC] 返回上一级")
    return normalize_frame(raw, STAGE_WIDTH, STAGE_HEIGHT)


def render_result_stage_lines(result: dict[str, Any], is_new_record: bool) -> list[str]:
    fc_badge = " ** FULL COMBO! **" if result["full_combo"] else ""
    new_tag = " (NEW!)" if is_new_record else ""
    raw = [
        f"  [{result['difficulty']}] {result['track_name'][:14]}",
        f"  评级: {result['grade']}   准确率: {result['accuracy']:.1f}%",
        f"  得分: {result['score']}{new_tag}",
        f"  最大连击: {result['max_combo']} / {result['total_notes']}",
        f"  PERFECT : {result['perfect']}",
        f"  GREAT   : {result['great']}",
        f"  MISS    : {result['miss']}",
        fc_badge,
        "  [R] 再来一局   [ESC] 返回选歌",
        "",
    ]
    return normalize_frame(raw, STAGE_WIDTH, STAGE_HEIGHT)
