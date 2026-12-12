"""Fourth-wall integrations using Python stdlib + Win32 ctypes + pathlib.Path."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import hashlib
import math
import os
import re
import shutil
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

CF_UNICODETEXT = 13
MAX_CLIPBOARD_BYTES = 10 * 1024  # 10 KB hard limit
HIGH_APM_THRESHOLD = 180

# Standard keyboard VK codes polled solely for press-rate APM (never logged as chars)
_BONGO_VKS: tuple[int, ...] = (
    (0x08, 0x09, 0x0D, 0x1B, 0x20)
    + (0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E)
    + tuple(range(0x30, 0x5B))
    + tuple(range(0x60, 0x70))
    + tuple(range(0xBA, 0xE0))
)

if os.name == "nt":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _user32.GetForegroundWindow.argtypes = []
    _user32.GetForegroundWindow.restype = wintypes.HWND

    _user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _user32.GetWindowTextLengthW.restype = ctypes.c_int

    _user32.GetWindowTextW.argtypes = [wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
    _user32.GetWindowTextW.restype = ctypes.c_int

    _user32.OpenClipboard.argtypes = [wintypes.HWND]
    _user32.OpenClipboard.restype = wintypes.BOOL

    _user32.CloseClipboard.argtypes = []
    _user32.CloseClipboard.restype = wintypes.BOOL

    _user32.GetClipboardData.argtypes = [ctypes.c_uint]
    _user32.GetClipboardData.restype = wintypes.HANDLE

    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    _user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    _user32.GetCursorPos.restype = wintypes.BOOL

    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetSystemMetrics.restype = ctypes.c_int

    _kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
    _kernel32.GlobalLock.restype = ctypes.c_void_p

    _kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
    _kernel32.GlobalUnlock.restype = wintypes.BOOL

    _kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
    _kernel32.GlobalSize.restype = ctypes.c_size_t
else:
    _user32 = None
    _kernel32 = None


def get_app_dir() -> Path:
    """Return runtime root directory compatible with PyInstaller sys.frozen."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def classify_window_title(title: str) -> str:
    """Classify a foreground window title into error / gemini_kin / rival_ai / ent / dev / other."""
    low = title.strip().lower()
    if not low:
        return "other"

    error_kw = (
        "traceback", "exception", "error", "crash", "fatal", "failed",
        "报错", "异常", "崩溃", "蓝屏", "500 internal", "404 not found",
    )
    if any(k in low for k in error_kw):
        return "error"

    gemini_kw = ("gemini", "antigravity", "ai studio", "aistudio")
    if any(k in low for k in gemini_kw):
        return "gemini_kin"

    rival_kw = ("chatgpt", "openai", "claude", "deepseek")
    if any(k in low for k in rival_kw):
        return "rival_ai"

    ent_kw = (
        "bilibili", "哔哩哔哩", "b站", "youtube", "steam", "genshin",
        "原神", "崩坏", "鸣潮", "英雄联盟", "league of legends", "valorant",
        "dota", "minecraft", "twitch", "斗鱼", "虎牙", "抖音", "netflix",
    )
    if any(k in low for k in ent_kw):
        return "entertainment"

    dev_kw = (
        "visual studio", "vscode", "pycharm", "intellij", "cursor",
        "vim", "neovim", "powershell", "terminal",
        "command prompt", "cmd.exe", "git", "github", "gitlab",
        "python", "wsl", "notepad++", "sublime",
    )
    if any(k in low for k in dev_kw):
        return "dev"

    return "other"


class ForegroundWatcher:
    """Watches active foreground window title and reacts on category shifts."""

    def __init__(self, cooldown_seconds: float = 12.0) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.last_category = "other"
        self.last_title = ""
        self._last_trigger_ts = 0.0

    @staticmethod
    def get_active_title() -> str:
        if _user32 is None:
            return ""
        try:
            hwnd = _user32.GetForegroundWindow()
            if not hwnd:
                return ""
            length = _user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return ""
            buf = ctypes.create_unicode_buffer(length + 1)
            _user32.GetWindowTextW(hwnd, buf, length + 1)
            return buf.value
        except Exception:
            return ""

    def poll(self, now: float | None = None, title_override: str | None = None) -> dict[str, Any] | None:
        ts = time.monotonic() if now is None else now
        title = title_override if title_override is not None else self.get_active_title()
        if not title or "cyber-pet" in title.lower() or "cyber cat" in title.lower():
            return None

        cat = classify_window_title(title)
        changed = cat != self.last_category
        self.last_title = title
        self.last_category = cat

        if cat == "other" or not changed:
            return None
        if (ts - self._last_trigger_ts) < self.cooldown_seconds and title_override is None:
            return None

        self._last_trigger_ts = ts
        if cat == "error":
            return {
                "category": cat,
                "title": title,
                "action_state": "firefighter",
                "bubble_key": "window_err",
                "unlock_gemini": False,
            }
        if cat == "gemini_kin":
            return {
                "category": cat,
                "title": title,
                "action_state": "gemini_kin",
                "bubble_key": "window_gemini",
                "unlock_gemini": True,
            }
        if cat == "rival_ai":
            return {
                "category": cat,
                "title": title,
                "action_state": "jealous",
                "bubble_key": "window_rival",
                "unlock_gemini": False,
            }
        if cat == "entertainment":
            return {
                "category": cat,
                "title": title,
                "action_state": "tilt",
                "bubble_key": "window_ent",
                "unlock_gemini": False,
            }
        return {
            "category": cat,
            "title": title,
            "action_state": "coding",
            "bubble_key": "window_dev",
            "unlock_gemini": False,
        }


_ERROR_RE = re.compile(
    r"(Traceback\s*\(most recent call last\)|"
    r"\b[A-Za-z_]*Error\b|\b[A-Za-z_]*Exception\b|\bFATAL\b|\bpanic:)",
    re.IGNORECASE,
)
_CODE_RE = re.compile(
    r"(^\s*(def|class|import|from|function|const|let|var|public|private|SELECT|INSERT)\b|"
    r"=>|;\s*$|\{\s*$)",
    re.MULTILINE,
)


_APOLOGY_KW = ("不对", "错了", "幻觉", "重来", "胡说")


def classify_clipboard_text(text: str) -> str:
    """Classify clipboard text (<=10KB) into error / apology / code / normal / too_large."""
    if not text:
        return "normal"
    if len(text.encode("utf-8", errors="ignore")) > MAX_CLIPBOARD_BYTES:
        return "too_large"
    if _ERROR_RE.search(text):
        return "error"
    if any(kw in text for kw in _APOLOGY_KW):
        return "apology"
    if _CODE_RE.search(text):
        return "code"
    return "normal"


class ClipboardWatcher:
    """Reads CF_UNICODETEXT safely (<=10KB) only when explicitly enabled."""

    def __init__(self, enabled: bool = False) -> None:
        self.enabled = bool(enabled)
        self._last_hash: str | None = None
        self._initialized = False

    def set_enabled(self, enabled: bool) -> bool:
        self.enabled = bool(enabled)
        if self.enabled:
            self._initialized = False
        else:
            self._last_hash = None
            self._initialized = False
        return self.enabled

    @staticmethod
    def read_clipboard_text() -> str | None:
        if _user32 is None or _kernel32 is None:
            return None
        opened = False
        try:
            if not _user32.OpenClipboard(None):
                return None
            opened = True
            handle = _user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return None
            # Reject overly large buffers before locking
            byte_size = _kernel32.GlobalSize(handle)
            if byte_size == 0 or byte_size > (MAX_CLIPBOARD_BYTES * 2 + 4):
                return None
            ptr = _kernel32.GlobalLock(handle)
            if not ptr:
                return None
            try:
                text = ctypes.wstring_at(ptr)
            finally:
                _kernel32.GlobalUnlock(handle)

            if len(text.encode("utf-8", errors="ignore")) > MAX_CLIPBOARD_BYTES:
                return None
            return text
        except Exception:
            return None
        finally:
            if opened:
                try:
                    _user32.CloseClipboard()
                except Exception:
                    pass

    def poll(self, text_override: str | None = None) -> dict[str, str] | None:
        if text_override is None and not self.enabled:
            return None
        text = text_override if text_override is not None else self.read_clipboard_text()
        if text is None:
            return None

        encoded = text.encode("utf-8", errors="ignore")
        if len(encoded) > MAX_CLIPBOARD_BYTES:
            return None

        digest = hashlib.sha256(encoded).hexdigest()
        if not self._initialized:
            self._last_hash = digest
            self._initialized = True
            if text_override is None:
                return None

        if digest == self._last_hash:
            return None
        self._last_hash = digest

        cat = classify_clipboard_text(text)
        if cat == "error":
            return {
                "category": "error",
                "hash": digest,
                "action_state": "firefighter",
                "bubble_key": "firefighter",
            }
        if cat == "apology":
            return {
                "category": "apology",
                "hash": digest,
                "action_state": "apology",
                "bubble_key": "apology",
            }
        if cat == "code":
            return {
                "category": "code",
                "hash": digest,
                "action_state": "tilt",
                "bubble_key": "code_roast",
            }
        return None


_FORTUNES: tuple[tuple[str, str], ...] = (
    ("大吉", "今日宜重构与上线，Bug 自动绕道三米开外！"),
    ("中吉", "编译一次通过，咖啡热度刚刚好，适合写核心模块~"),
    ("小吉", "测试全绿小确幸！记得顺手 git commit 防丢失。"),
    ("上签", "灵感如泉涌，连命名变量都毫不费力！"),
    ("摸鱼签", "算力积蓄中，偷喝一口赛博冰美式再战吧~"),
)


class CyberFoodBowl:
    """Manages food_bowl/ -> digested/ safe file archiving and MD5 fortune telling."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        self.base_dir = Path(base_dir) if base_dir is not None else get_app_dir()
        self.bowl_dir = self.base_dir / "food_bowl"
        self.digested_dir = self.base_dir / "digested"
        self.ensure_dirs()

    def ensure_dirs(self) -> None:
        self.bowl_dir.mkdir(parents=True, exist_ok=True)
        self.digested_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def compute_md5(file_path: Path) -> str:
        hasher = hashlib.md5()
        with file_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def is_gemini_snack(filename: str) -> bool:
        low = filename.lower()
        return ("gemini" in low) or ("banana" in low)

    @staticmethod
    def fortune_from_md5(md5_hex: str, filename: str) -> tuple[str, str, bool]:
        if CyberFoodBowl.is_gemini_snack(filename):
            msg = (
                f"* Prompt Cache: HIT! 吞下[{filename}] MD5:{md5_hex[:6]} "
                "* 触发双子四角星【SSR运势签】Thinking 深度对齐 100%！"
            )
            return "SSR*", msg, True

        idx = int(md5_hex[:8], 16) % len(_FORTUNES)
        level, tip = _FORTUNES[idx]
        msg = (
            f"Prompt Cache: MISS (Cold Input) 吞掉[{filename}] "
            f"MD5:{md5_hex[:6]} 今日赛博运势【{level}】{tip}"
        )
        return level, msg, False

    def _unique_archive_path(self, name: str) -> Path:
        candidate = self.digested_dir / name
        if not candidate.exists():
            return candidate
        stem = Path(name).stem
        suffix = Path(name).suffix
        stamp = int(time.time())
        counter = 1
        while True:
            alt = self.digested_dir / f"{stem}_{stamp}_{counter}{suffix}"
            if not alt.exists():
                return alt
            counter += 1

    def poll(self) -> list[dict[str, Any]]:
        """Safely archive files dropped in food_bowl/ to digested/ (never deletes!)."""
        self.ensure_dirs()
        results: list[dict[str, Any]] = []
        for entry in sorted(self.bowl_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_file():
                continue
            if entry.name.startswith(".") or entry.name.endswith(".tmp"):
                continue
            try:
                md5_hex = self.compute_md5(entry)
                dst = self._unique_archive_path(entry.name)
                shutil.move(str(entry), str(dst))
                level, fortune_msg, unlock_gemini = self.fortune_from_md5(md5_hex, entry.name)
                results.append(
                    {
                        "filename": entry.name,
                        "archived_path": str(dst),
                        "md5": md5_hex,
                        "fortune_level": level,
                        "fortune_text": fortune_msg,
                        "unlock_gemini": unlock_gemini,
                    }
                )
            except Exception:
                continue
        return results


class BongoTracker:
    """Privacy-safe global keyboard APM tracker (counts press timestamps only)."""

    ACTIVE_HOLD_SEC = 0.55
    BURST_WINDOW_SEC = 2.0
    SAMPLER_INTERVAL_SEC = 0.008  # 125 Hz high-precision tap capture

    def __init__(self, enabled: bool = False, window_seconds: float = 5.0) -> None:
        self.enabled = bool(enabled)
        self.window_seconds = float(window_seconds)
        self._lock = threading.Lock()
        self._press_times: deque[float] = deque()
        self._prev_down: dict[int, bool] = {vk: False for vk in _BONGO_VKS}
        self._paw_side = 0
        self._last_press_ts: float = -1e9
        self._pending_new_presses: int = 0
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._sampler_armed = False
        self._sampler_thread: threading.Thread | None = None
        if self.enabled:
            with self._lock:
                self._prime_key_states()

    def _prime_key_states(self) -> None:
        """Seed _prev_down and clear stale 0x0001 async bits so toggling [B] emits no phantom tap."""
        if _user32 is None:
            return
        get_async = _user32.GetAsyncKeyState
        for vk in _BONGO_VKS:
            raw = get_async(vk)
            self._prev_down[vk] = bool(raw & 0x8000)

    def _poll_hardware_once(self, ts: float) -> None:
        """Poll all non-modifier VKs under lock, capturing ultra-short taps via 0x0001 bit."""
        if not self.enabled or _user32 is None:
            return
        get_async = _user32.GetAsyncKeyState
        for vk in _BONGO_VKS:
            raw = get_async(vk)
            down = bool(raw & 0x8000)
            was_pressed = bool(raw & 0x0001)
            prev = self._prev_down[vk]
            if (down and not prev) or (not down and not prev and was_pressed):
                self._press_times.append(ts)
                self._paw_side ^= 1
                self._last_press_ts = ts
                self._pending_new_presses += 1
            self._prev_down[vk] = down

    def _ensure_sampler_thread(self) -> None:
        if not self._sampler_armed or not self.enabled:
            return
        if self._sampler_thread is not None and self._sampler_thread.is_alive():
            return
        self._stop_event.clear()
        with self._lock:
            self._prime_key_states()
        self._wake_event.set()
        self._sampler_thread = threading.Thread(target=self._sampler_loop, name="bongo-sampler", daemon=True)
        self._sampler_thread.start()

    def start_sampler(self) -> None:
        """Arm the 125 Hz Bongo tap sampler; spawns thread lazily when enabled."""
        self._sampler_armed = True
        self._ensure_sampler_thread()

    def stop_sampler(self) -> None:
        """Disarm and stop the background Bongo tap sampler daemon thread cleanly."""
        self._sampler_armed = False
        self._stop_event.set()
        self._wake_event.set()
        if self._sampler_thread is not None and self._sampler_thread.is_alive():
            self._sampler_thread.join(timeout=0.5)
        self._sampler_thread = None

    def _sampler_loop(self) -> None:
        while not self._stop_event.is_set():
            if not self.enabled:
                self._wake_event.wait(0.2)
                self._wake_event.clear()
                continue
            with self._lock:
                if self.enabled:
                    self._poll_hardware_once(time.monotonic())
            self._stop_event.wait(self.SAMPLER_INTERVAL_SEC)

    def set_enabled(self, enabled: bool) -> bool:
        spawn_needed = False
        with self._lock:
            self.enabled = bool(enabled)
            if self.enabled:
                self._prime_key_states()
                self._wake_event.set()
                spawn_needed = self._sampler_armed
            else:
                self._press_times.clear()
                self._pending_new_presses = 0
                self._last_press_ts = -1e9
                self._wake_event.clear()
            result = self.enabled
        if spawn_needed:
            self._ensure_sampler_thread()
        return result

    def toggle(self) -> bool:
        return self.set_enabled(not self.enabled)

    def inject_presses(self, count: int, now: float | None = None) -> None:
        """Inject synthetic press timestamps (used by self-test without logging keys)."""
        ts = time.monotonic() if now is None else float(now)
        n = max(0, count)
        with self._lock:
            for _ in range(n):
                self._press_times.append(ts)
                self._paw_side ^= 1
            if n > 0:
                self._last_press_ts = ts
                self._pending_new_presses += n

    def sample(self, now: float | None = None) -> dict[str, Any]:
        ts = time.monotonic() if now is None else float(now)
        with self._lock:
            sampler_alive = self._sampler_thread is not None and self._sampler_thread.is_alive()
            if now is None and not sampler_alive:
                self._poll_hardware_once(ts)

            cutoff = ts - self.window_seconds
            while self._press_times and self._press_times[0] < cutoff:
                self._press_times.popleft()

            scale = 60.0 / max(1.0, self.window_seconds)
            apm = int(round(len(self._press_times) * scale))

            since_last = max(0.0, ts - self._last_press_ts) if self._last_press_ts > 0.0 else 999.0
            active = bool(self.enabled and self._last_press_ts > 0.0 and since_last <= self.ACTIVE_HOLD_SEC)

            burst_cutoff = ts - self.BURST_WINDOW_SEC
            burst_count = sum(1 for t in self._press_times if t >= burst_cutoff)
            burst_apm = int(round(burst_count * (60.0 / self.BURST_WINDOW_SEC)))
            high_apm = bool(active and (burst_apm >= HIGH_APM_THRESHOLD or apm >= HIGH_APM_THRESHOLD))

            new_presses = self._pending_new_presses
            self._pending_new_presses = 0
            paw_side = self._paw_side

        return {
            "enabled": self.enabled,
            "apm": apm,
            "high_apm": high_apm,
            "paw_side": paw_side,
            "active": active,
            "new_presses": new_presses,
            "since_last_press": since_last,
            "burst_apm": burst_apm,
        }


class MouseLaserTracker:
    """Tracks cursor X position for cat gaze, laser-pointer chase, and dizzy shake easter egg."""

    WINDOW_SEC = 0.5
    LASER_SPEED_THRESHOLD = 1400.0
    DIZZY_SPEED_THRESHOLD = 1800.0
    DIZZY_STREAK_SEC = 3.0
    DIZZY_DURATION_SEC = 5.0

    def __init__(self) -> None:
        self._samples: deque[tuple[float, int]] = deque()
        self._laser_until = 0.0
        self._dizzy_until = 0.0
        self._shake_streak_sec = 0.0
        self._last_sample_ts = 0.0
        self._last_high_shake_ts = 0.0

    @staticmethod
    def get_cursor_x_and_screen_w() -> tuple[int, int] | None:
        if _user32 is None:
            return None
        try:
            pt = POINT()
            if not _user32.GetCursorPos(ctypes.byref(pt)):
                return None
            screen_w = int(_user32.GetSystemMetrics(0))
            if screen_w <= 0:
                screen_w = 1920
            return int(pt.x), screen_w
        except Exception:
            return None

    def sample(
        self,
        now: float | None = None,
        cursor_x: int | None = None,
        screen_w: int | None = None,
    ) -> dict[str, Any]:
        ts = time.monotonic() if now is None else float(now)

        if cursor_x is not None and screen_w is not None:
            cx, sw = int(cursor_x), max(1, int(screen_w))
        else:
            pos = self.get_cursor_x_and_screen_w()
            if pos is None:
                return {
                    "gaze_offset": 0,
                    "gaze_label": "center",
                    "speed": 0.0,
                    "reversals": 0,
                    "laser_active": ts < self._laser_until,
                    "laser_pos": None,
                    "dizzy_active": ts < self._dizzy_until,
                    "dizzy_triggered": False,
                }
            cx, sw = pos

        ratio = max(0.0, min(1.0, cx / sw))
        if ratio < 0.35:
            gaze_offset, gaze_label = -1, "left"
        elif ratio > 0.65:
            gaze_offset, gaze_label = 1, "right"
        else:
            gaze_offset, gaze_label = 0, "center"

        self._samples.append((ts, cx))
        cutoff = ts - self.WINDOW_SEC
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

        travel = 0
        reversals = 0
        prev_dir = 0
        pts = list(self._samples)
        for i in range(1, len(pts)):
            dx = pts[i][1] - pts[i - 1][1]
            travel += abs(dx)
            if abs(dx) >= 12:
                cur_dir = 1 if dx > 0 else -1
                if prev_dir != 0 and cur_dir != prev_dir:
                    reversals += 1
                prev_dir = cur_dir

        span = max(0.125, pts[-1][0] - pts[0][0]) if len(pts) >= 2 else self.WINDOW_SEC
        speed = travel / span

        if reversals >= 1 and speed >= self.LASER_SPEED_THRESHOLD:
            self._laser_until = max(self._laser_until, ts + 1.2)

        step_dt = max(0.0, min(0.5, ts - self._last_sample_ts)) if self._last_sample_ts > 0.0 else 0.0
        self._last_sample_ts = ts

        if reversals >= 1 and speed >= self.DIZZY_SPEED_THRESHOLD:
            self._shake_streak_sec += step_dt
            self._last_high_shake_ts = ts
        elif (ts - self._last_high_shake_ts) > 0.6:
            self._shake_streak_sec = 0.0

        dizzy_triggered = False
        if self._shake_streak_sec >= self.DIZZY_STREAK_SEC and ts >= self._dizzy_until:
            self._dizzy_until = ts + self.DIZZY_DURATION_SEC
            self._shake_streak_sec = 0.0
            dizzy_triggered = True

        laser_active = (ts < self._laser_until) and (ts >= self._dizzy_until)
        laser_pos: tuple[int, int] | None = None
        if laser_active:
            # Smooth 30 FPS continuous figure-8 laser trajectory anchored around cursor ratio
            base_col = 5 + int(round(ratio * 25))
            hop_x = int(round(math.sin(ts * 9.5) * 4.0))
            hop_y = 9 + int(round(math.cos(ts * 6.8) * 3.0))
            lx = max(3, min(34, base_col + hop_x))
            ly = max(5, min(13, hop_y))
            laser_pos = (lx, ly)

        return {
            "gaze_offset": gaze_offset,
            "gaze_label": gaze_label,
            "speed": round(speed, 1),
            "reversals": reversals,
            "laser_active": laser_active,
            "laser_pos": laser_pos,
            "dizzy_active": ts < self._dizzy_until,
            "dizzy_triggered": dizzy_triggered,
        }


class FourthWallManager:
    """Coordinates foreground, clipboard, food bowl, Bongo APM, and mouse laser trackers."""

    def __init__(
        self,
        base_dir: Path | str | None = None,
        bongo_enabled: bool = False,
        clipboard_enabled: bool = False,
    ) -> None:
        self.foreground = ForegroundWatcher()
        self.clipboard = ClipboardWatcher(enabled=clipboard_enabled)
        self.food_bowl = CyberFoodBowl(base_dir=base_dir)
        self.bongo = BongoTracker(enabled=bongo_enabled)
        self.mouse = MouseLaserTracker()

    def poll_fast(self, now: float | None = None) -> dict[str, Any]:
        info = self.bongo.sample(now=now)
        info["mouse"] = self.mouse.sample(now=now)
        return info


class BackgroundProbeWorker:
    """Daemon worker offloading psutil, foreground window, clipboard, and food_bowl I/O."""

    def __init__(
        self,
        monitor: Any,
        fourth_wall: FourthWallManager,
        poll_interval: float = 0.35,
    ) -> None:
        self.monitor = monitor
        self.fourth_wall = fourth_wall
        self.poll_interval = max(0.2, float(poll_interval))
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self._sys_snapshot: dict[str, Any] = dict(self.monitor.update(force=True))
        self._foreground_cat: str = str(self.fourth_wall.foreground.last_category)
        self._window_events: list[dict[str, Any]] = []
        self._clipboard_events: list[dict[str, Any]] = []
        self._food_events: list[dict[str, Any]] = []
        self._power_events: list[str] = []

    def start(self) -> None:
        self.fourth_wall.bongo.start_sampler()
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="bg-probe", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop_event.is_set():
            ts = time.monotonic()
            try:
                sys_info = self.monitor.update(now=ts, force=True)
                win_ev = self.fourth_wall.foreground.poll(now=ts)
                cb_ev = (
                    self.fourth_wall.clipboard.poll()
                    if self.fourth_wall.clipboard.enabled
                    else None
                )
                foods = self.fourth_wall.food_bowl.poll()
                fg_cat = str(self.fourth_wall.foreground.last_category)
            except Exception:
                sys_info = None
                win_ev = None
                cb_ev = None
                foods = []
                fg_cat = None

            with self._lock:
                if sys_info is not None:
                    pwr_ev = sys_info.get("power_event")
                    if pwr_ev:
                        self._power_events.append(str(pwr_ev))
                    self._sys_snapshot = dict(sys_info)
                if fg_cat is not None:
                    self._foreground_cat = fg_cat
                if win_ev is not None:
                    self._window_events.append(win_ev)
                if cb_ev is not None:
                    self._clipboard_events.append(cb_ev)
                if foods:
                    self._food_events.extend(foods)

            self._stop_event.wait(self.poll_interval)

    def get_snapshot(self) -> tuple[dict[str, Any], str]:
        """Thread-safe zero-blocking read of latest hardware & foreground category snapshot."""
        with self._lock:
            return dict(self._sys_snapshot), self._foreground_cat

    def drain_events(self) -> dict[str, Any]:
        """Thread-safe zero-blocking drain of transient background events."""
        with self._lock:
            win_list = list(self._window_events)
            cb_list = list(self._clipboard_events)
            food_list = list(self._food_events)
            pwr_list = list(self._power_events)
            self._window_events.clear()
            self._clipboard_events.clear()
            self._food_events.clear()
            self._power_events.clear()
        return {
            "window": win_list[-1] if win_list else None,
            "clipboard": cb_list[-1] if cb_list else None,
            "foods": food_list,
            "power_event": pwr_list[-1] if pwr_list else None,
        }

    def stop(self) -> None:
        self.fourth_wall.bongo.stop_sampler()
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=0.6)
        self._thread = None
