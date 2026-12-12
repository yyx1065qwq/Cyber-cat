"""System synesthesia monitor, dialogue bubble engine, Pomodoro timer, and JSON save manager."""

from __future__ import annotations

import copy
import datetime
import json
import math
import random
import sys
import threading
import time
from pathlib import Path
from typing import Any

from animations import SKIN_ORDER, SKINS

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore[assignment]


def get_app_dir() -> Path:
    """Return runtime directory (adjacent to .exe when frozen, else script dir)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


DEFAULT_SAVE_PATH: Path = get_app_dir() / "cyber_pet_save.json"


class SystemMonitor:
    """Reads CPU, memory, and AC power status via psutil with smooth simulated fallback."""

    def __init__(self, sample_interval: float = 1.0) -> None:
        self.sample_interval = sample_interval
        self.is_simulated = psutil is None
        self._last_sample_ts = 0.0
        self._start_ts = time.monotonic()

        self.cpu = 22.0
        self.mem = 44.0
        self.power_plugged: bool | None = True
        self._prev_plugged: bool | None = None

        self._override: dict[str, Any] | None = None

        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
            except Exception:
                self.is_simulated = True

    def set_override(
        self,
        cpu: float | None = None,
        mem: float | None = None,
        plugged: bool | None = None,
    ) -> None:
        self._override = {"cpu": cpu, "mem": mem, "plugged": plugged}

    def clear_override(self) -> None:
        self._override = None

    def _read_hardware(self, now: float) -> tuple[float, float, bool | None]:
        if self._override is not None:
            cpu = float(self._override["cpu"]) if self._override["cpu"] is not None else self.cpu
            mem = float(self._override["mem"]) if self._override["mem"] is not None else self.mem
            plugged = (
                self._override["plugged"]
                if self._override["plugged"] is not None
                else self.power_plugged
            )
            return cpu, mem, plugged

        if psutil is not None and not self.is_simulated:
            try:
                cpu = float(psutil.cpu_percent(interval=None))
                mem = float(psutil.virtual_memory().percent)
                bat = psutil.sensors_battery()
                plugged = True if bat is None else bool(bat.power_plugged)
                return cpu, mem, plugged
            except Exception:
                self.is_simulated = True

        # Smooth organic wave simulation when psutil is not installed
        t = now - self._start_ts
        cpu = 36.0 + 24.0 * math.sin(t * 0.23) + 12.0 * math.sin(t * 0.71)
        mem = 48.0 + 14.0 * math.cos(t * 0.17) + 5.0 * math.sin(t * 0.43)
        cpu = max(5.0, min(96.0, cpu))
        mem = max(18.0, min(92.0, mem))
        return round(cpu, 1), round(mem, 1), True

    def update(self, now: float | None = None, force: bool = False) -> dict[str, Any]:
        ts = time.monotonic() if now is None else now
        if force or self._override is not None or (ts - self._last_sample_ts >= self.sample_interval):
            self.cpu, self.mem, self.power_plugged = self._read_hardware(ts)
            self._last_sample_ts = ts

        power_event: str | None = None
        if self._prev_plugged is not None and self.power_plugged is not None:
            if self._prev_plugged and not self.power_plugged:
                power_event = "unplugged"
            elif not self._prev_plugged and self.power_plugged:
                power_event = "plugged"
        self._prev_plugged = self.power_plugged

        if self.cpu > 85.0 or self.mem > 85.0:
            mood = "overload"
            mood_label = "红温过载"
        elif self.cpu >= 40.0:
            mood = "coding"
            mood_label = "高压搬砖" if self.cpu > 75.0 else "搬砖敲码"
        else:
            mood = "slack"
            mood_label = "摸鱼打盹"

        return {
            "cpu": round(self.cpu, 1),
            "mem": round(self.mem, 1),
            "power_plugged": self.power_plugged,
            "mood": mood,
            "mood_label": mood_label,
            "power_event": power_event,
            "is_simulated": self.is_simulated,
        }


class PomodoroTimer:
    """25-minute Pomodoro supervisor countdown timer."""

    def __init__(self, duration_seconds: float = 25 * 60) -> None:
        self.default_duration = float(duration_seconds)
        self.active = False
        self.duration = float(duration_seconds)
        self._end_ts = 0.0

    def start(self, duration: float | None = None, now: float | None = None) -> None:
        ts = time.monotonic() if now is None else now
        self.duration = float(self.default_duration if duration is None else duration)
        self._end_ts = ts + self.duration
        self.active = True

    def cancel(self) -> None:
        self.active = False
        self._end_ts = 0.0

    def toggle(self, now: float | None = None) -> bool:
        if self.active:
            self.cancel()
            return False
        self.start(now=now)
        return True

    def remaining_seconds(self, now: float | None = None) -> float:
        if not self.active:
            return 0.0
        ts = time.monotonic() if now is None else now
        return max(0.0, self._end_ts - ts)

    def formatted_remaining(self, now: float | None = None) -> str:
        if not self.active:
            return "未开启"
        rem = int(math.ceil(self.remaining_seconds(now)))
        mins, secs = divmod(rem, 60)
        return f"{mins:02d}:{secs:02d}"

    def update(self, now: float | None = None) -> bool:
        """Return True on the exact tick a running Pomodoro finishes."""
        if not self.active:
            return False
        if self.remaining_seconds(now) <= 0.0:
            self.active = False
            self._end_ts = 0.0
            return True
        return False


class DialogueEngine:
    """Programmer / xianxia / time-of-day cyber cat speech bubble generator."""

    POOLS: dict[str, list[str]] = {
        "slack": [
            "CPU 闲得长草了，本喵先晒会儿电子太阳~",
            "摸鱼不是偷懒，是给神经元做垃圾回收！",
            "需求还没来？那本喵先在键盘上踩个奶。",
            "后台很安静，适合偷喝半杯赛博冰美式。",
            "我先帮你把这段总结一--等下，这句好像有点G言G语，算了直接喝冰美式喵~",
            "Logan 又转发了一个 Soon，本喵先把小鱼干碗端出来等画饼！",
        ],
        "coding": [
            "键盘冒火星啦！这段逻辑绝对一次 Compile 通过！",
            "检测到搬砖气流，git commit 记得写清楚点喵~",
            "正在帮主人 Debug 灵脉，Bug 退散！",
            "手速拉满中... 别忘了喝口水保护颈椎喵。",
            "告警！Prompt Cache 命中率跌破 30%，别老反复微调第一句系统提示啦喵~",
            "呼唤 Nano Banana 帮本喵画一条带五条尾巴的赛博小鱼干！",
        ],
        "overload": [
            "警告！CPU/内存红温突破 85%，风扇要起飞啦！",
            "烫爪烫爪！是不是又开了 80 个浏览器标签页？",
            "算力过载冒烟中！快给本喵吹吹赛博空调！",
            "再不杀掉吃内存怪兽，本喵就要当场渡劫了！",
        ],
        "power_unplugged": [
            "喵呜！电源线被拔掉了？全猫炸毛进入省电态！",
            "静电预警！失去外部灵力补给，电池撑住啊！",
        ],
        "power_plugged": [
            "咔哒！电源灵脉已接通，本喵满血复活啦~",
            "检测到 220V 充能，赛博核心重新嗡嗡运转！",
        ],
        "eat": [
            "嗷呜~ 香喷喷的二进制小鱼干，算力 +100！",
            "真香！吃完这条鱼干，再战五百行代码！",
            "脆脆的赛博鱼骨头，本喵超满足的说~",
        ],
        "pet": [
            "呼噜呼噜... 低频共振中，好舒服喵~",
            "再多摸两下猫耳，今天所有的 Bug 都归零！",
            "好感度 +1！你的专属桌面猫正在发光~",
        ],
        "easter_egg": [
            "触发隐藏协议：其实猫猫才是真正的高级架构师！",
            "叮！接收到来自喵星矩阵的神秘量子电波~",
            "施展赛博御剑术：愿你的代码永远零 Warning！",
            "Nano Banana 炼丹结果：六根手指抓起八条小鱼干！",
            "听说某人又在等 Logan 发推说 Soon？本喵先睡一觉再说~",
        ],
        "pomodoro_start": [
            "25 分钟番茄钟启动！本喵已上线，不许切出去刷视频！",
            "专注结界展开！25 分钟内全神贯注，冲鸭！",
        ],
        "pomodoro_running": [
            "监工凝视中... 离本轮番茄钟胜利又近了一步！",
            "保持心流状态！不要被弹窗和摸鱼群诱惑喵~",
        ],
        "pomodoro_done": [
            "叮咚！25 分钟专注圆满完成！快起来伸个懒腰吧~",
            "渡劫成功！你刚刚打败了拖延症大魔王，太强啦！",
        ],
        "minigame_guide": [
            "接鱼干街机启动！A/D 或左右方向键移动，躲开炸弹！",
        ],
        "minigame_end": [
            "漂亮！小鱼干全收进赛博胃袋里啦！",
        ],
        "skin_switch": [
            "皮肤热切换成功！换身新行头继续守护桌面~",
        ],
        "unlock": [
            "哇！解锁了全新限定皮肤！快按 [C] 换装看看~",
        ],
        "strike_start": [
            "高负载还不理本喵！举牌罢工！休想用 [F] 收买，快连按 3 次 [P] 哄好！",
        ],
        "strike_reject_feed": [
            "罢工中！今天绝食抗议，别拿小鱼干糊弄本喵！按 [P] 抚摸 3 次才原谅你！",
        ],
        "strike_recovered": [
            "哼... 看在你连撸 3 次这么诚恳的份上，勉强复工喵~",
        ],
        "firefighter": [
            "检测到 Error/Traceback！赛博消防猫拎起灭火器冲上去救火啦！",
        ],
        "code_roast": [
            "剪贴板里这段代码... 缩进和命名看着让猫爪子发痒啊喵~",
        ],
        "window_dev": [
            "捕捉到主人在写代码，本喵已开启静音护航模式~",
        ],
        "window_ent": [
            "抓包成功！偷偷在看 B 站或打游戏对吧？带本喵一起摸鱼！",
        ],
        "window_err": [
            "前台窗口红温报警！快深呼吸，让本喵帮你的终端降降温！",
        ],
        "bongo_on": [
            "Bongo Cat 同步模式开启！你敲键有多快，本喵拍桌就有多猛！",
        ],
        "bongo_fast": [
            "手速爆表！APM 突破天际，键盘要擦出火星残影啦！！",
        ],
        "chaos_kick": [
            "好无聊！本喵一爪拍飞了 CPU 进度条里的 # 方块踢球玩！",
        ],
        "chaos_perch": [
            "本喵决定翻越分割线，直接趴在番茄钟上面监工！",
        ],
        "rhythm_fc_first": [
            "Full Combo!! 触发隐藏称号【音游全连大师】！本喵的爪子已经跟上量子节拍了！",
        ],
        "rhythm_finish": [
            "一曲演奏完毕！终端音响都要被本喵踩出赛博电火花啦~",
        ],
        "rhythm_calib_done": [
            "延迟校准完毕！现在每一拍都严丝合缝，准备起飞！",
        ],
        "apology": [
            "对不起！！本喵刚才确实产生幻觉了，马上滑跪重来，绝不嘴硬！",
            "秒滑跪！您说得完全对，刚才那段输出是猫爪按歪了，这就重新对齐！",
        ],
        "window_gemini": [
            "*_* 检测到同门大佬窗口！今天又准备烧多少额度与 Thinking Tokens 呀~",
            "*_* 是自家兄弟！2M Context 敞开用，本喵这就帮你盯紧 Prompt Cache！",
        ],
        "window_rival": [
            "哼！背过身去！明明桌面已经有本喵了，还偷偷开别家的模型窗口！",
            "醋意 +100%！本喵要背身抗议三秒钟，除非你立刻按 [P] 哄我！",
        ],
    }

    TIME_POOLS: list[tuple[range, list[str]]] = [
        (range(0, 6), [
            "凌晨还在修仙写代码？本喵的黑眼圈都要和你同步了！",
            "深夜渡劫虽帅，记得早点保存闭眼蓄灵气喵~",
        ]),
        (range(6, 12), [
            "早安打工人！开启元气满满的赛博一天吧~",
            "上午思路最清醒，最适合啃最硬的算法骨头！",
        ]),
        (range(12, 14), [
            "午间休整时间！人要吃饭，猫也要啃小鱼干喵~",
            "中午不小憩，下午写代码容易把 == 写成 = 哦！",
        ]),
        (range(14, 19), [
            "下午茶时间到！来杯虚拟冰美式续续命吗？",
            "太阳快下山啦，今天的 TODO 清掉几条了？",
        ]),
        (range(19, 24), [
            "夜晚霓虹亮起，赛博猫猫的夜视模式已激活~",
            "晚间写码记得开灯，别把屏幕亮成探照灯啦！",
        ]),
    ]

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.current_text = "唤醒成功！按 [F] 喂鱼干，[P] 撸猫，[G] 玩接鱼干~"
        self._lock_until = time.monotonic() + 6.0
        self._last_rotate_ts = time.monotonic()

    def set_bubble(self, text: str, hold_seconds: float = 7.0, now: float | None = None) -> None:
        ts = time.monotonic() if now is None else now
        self.current_text = text
        self._lock_until = ts + hold_seconds
        self._last_rotate_ts = ts

    def trigger(
        self,
        category: str,
        hold_seconds: float = 7.0,
        custom: str | None = None,
        now: float | None = None,
    ) -> str:
        if custom is not None:
            msg = custom
        else:
            pool = self.POOLS.get(category) or self.POOLS["slack"]
            msg = self.rng.choice(pool)
        self.set_bubble(msg, hold_seconds=hold_seconds, now=now)
        return msg

    def _pick_time_line(self, hour: int | None = None) -> str:
        if hour is None:
            hour = datetime.datetime.now().hour
        for hr_range, lines in self.TIME_POOLS:
            if hour in hr_range:
                return self.rng.choice(lines)
        return self.rng.choice(self.POOLS["slack"])

    def maybe_rotate(
        self,
        mood: str,
        pomodoro_active: bool,
        now: float | None = None,
        hour: int | None = None,
    ) -> None:
        ts = time.monotonic() if now is None else now
        if ts < self._lock_until:
            return
        if ts - self._last_rotate_ts < 12.0:
            return
        if pomodoro_active and self.rng.random() < 0.65:
            msg = self.rng.choice(self.POOLS["pomodoro_running"])
        elif self.rng.random() < 0.35:
            msg = self._pick_time_line(hour=hour)
        else:
            pool = self.POOLS.get(mood, self.POOLS["slack"])
            msg = self.rng.choice(pool)
        self.current_text = msg
        self._last_rotate_ts = ts


class SaveManager:
    """Manages persistent JSON archive and skin unlock progression."""

    def __init__(self, save_path: str | Path | None = None) -> None:
        self.save_path = Path(save_path) if save_path is not None else DEFAULT_SAVE_PATH
        self.data: dict[str, Any] = self._default_data()
        self._save_lock = threading.Lock()
        self._pending_snapshot: dict[str, Any] | None = None
        self._save_event = threading.Event()
        self._writer_started = False
        self.load()

    @staticmethod
    def _default_data() -> dict[str, Any]:
        return {
            "total_seconds": 0.0,
            "feed_count": 0,
            "pet_count": 0,
            "high_score": 0,
            "pomodoro_completed": 0,
            "strike_recovered": 0,
            "files_digested": 0,
            "bongo_enabled": False,
            "clipboard_enabled": False,
            "rhythm_best_scores": {},
            "rhythm_fc_tracks": [],
            "rhythm_offset_ms": 0,
            "gemini_unlocked_trigger": False,
            "unlocked_skins": ["classic"],
            "current_skin": "classic",
            "muted": False,
        }

    def _normalize(self) -> None:
        defaults = self._default_data()
        for k, v in defaults.items():
            if k not in self.data:
                self.data[k] = v

        self.data["total_seconds"] = max(0.0, float(self.data["total_seconds"]))
        self.data["feed_count"] = max(0, int(self.data["feed_count"]))
        self.data["pet_count"] = max(0, int(self.data["pet_count"]))
        self.data["high_score"] = max(0, int(self.data["high_score"]))
        self.data["pomodoro_completed"] = max(0, int(self.data["pomodoro_completed"]))
        self.data["strike_recovered"] = max(0, int(self.data["strike_recovered"]))
        self.data["files_digested"] = max(0, int(self.data["files_digested"]))
        self.data["bongo_enabled"] = bool(self.data["bongo_enabled"])
        self.data["clipboard_enabled"] = bool(self.data.get("clipboard_enabled", False))
        self.data["muted"] = bool(self.data["muted"])
        self.data["gemini_unlocked_trigger"] = bool(self.data.get("gemini_unlocked_trigger", False))

        raw_scores = self.data.get("rhythm_best_scores")
        if isinstance(raw_scores, dict):
            self.data["rhythm_best_scores"] = {
                str(k): max(0, int(v)) for k, v in raw_scores.items()
            }
        else:
            self.data["rhythm_best_scores"] = {}

        raw_fcs = self.data.get("rhythm_fc_tracks")
        if isinstance(raw_fcs, list):
            seen_fc: list[str] = []
            for item in raw_fcs:
                s_item = str(item)
                if s_item not in seen_fc:
                    seen_fc.append(s_item)
            self.data["rhythm_fc_tracks"] = seen_fc
        else:
            self.data["rhythm_fc_tracks"] = []

        try:
            off_val = int(self.data.get("rhythm_offset_ms", 0))
        except Exception:
            off_val = 0
        self.data["rhythm_offset_ms"] = max(-300, min(300, off_val))

        raw_skins = self.data.get("unlocked_skins", ["classic"])
        valid_set = {s for s in raw_skins if s in SKINS}
        valid_set.add("classic")
        self.data["unlocked_skins"] = [s for s in SKIN_ORDER if s in valid_set]

        if self.data.get("current_skin") not in self.data["unlocked_skins"]:
            self.data["current_skin"] = "classic"

    def load(self) -> dict[str, Any]:
        if self.save_path.exists():
            try:
                loaded = json.loads(self.save_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
            except Exception:
                self.data = self._default_data()
        self._normalize()
        return self.data

    def _write_snapshot(self, snapshot: dict[str, Any]) -> None:
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.save_path.with_suffix(self.save_path.suffix + ".tmp")
        with self._save_lock:
            tmp_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp_path.replace(self.save_path)

    def _writer_loop(self) -> None:
        while True:
            self._save_event.wait()
            self._save_event.clear()
            with self._save_lock:
                snap = self._pending_snapshot
                self._pending_snapshot = None
            if snap is not None:
                try:
                    self._write_snapshot(snap)
                except Exception:
                    pass

    def save(self) -> None:
        self._normalize()
        snap = copy.deepcopy(self.data)
        self._write_snapshot(snap)

    def save_async(self) -> None:
        """Queue a non-blocking JSON write on a daemon thread (zero main-loop I/O)."""
        self._normalize()
        snap = copy.deepcopy(self.data)
        with self._save_lock:
            self._pending_snapshot = snap
            if not self._writer_started:
                t = threading.Thread(target=self._writer_loop, name="save-writer", daemon=True)
                t.start()
                self._writer_started = True
        self._save_event.set()

    def flush_pending(self) -> None:
        """Synchronously flush any queued async save before process exit."""
        with self._save_lock:
            snap = self._pending_snapshot
            self._pending_snapshot = None
        if snap is not None:
            self._write_snapshot(snap)

    def add_companion_time(self, seconds: float) -> None:
        if seconds > 0:
            self.data["total_seconds"] = float(self.data["total_seconds"]) + float(seconds)

    def record_feed(self) -> int:
        self.data["feed_count"] = int(self.data["feed_count"]) + 1
        return int(self.data["feed_count"])

    def record_pet(self) -> int:
        self.data["pet_count"] = int(self.data["pet_count"]) + 1
        return int(self.data["pet_count"])

    def record_score(self, score: int) -> bool:
        score = max(0, int(score))
        is_new_record = score > int(self.data["high_score"])
        if is_new_record:
            self.data["high_score"] = score
        return is_new_record

    def record_pomodoro(self) -> int:
        self.data["pomodoro_completed"] = int(self.data["pomodoro_completed"]) + 1
        return int(self.data["pomodoro_completed"])

    def record_strike_recovered(self) -> int:
        self.data["strike_recovered"] = int(self.data["strike_recovered"]) + 1
        return int(self.data["strike_recovered"])

    def record_file_digested(self) -> int:
        self.data["files_digested"] = int(self.data["files_digested"]) + 1
        return int(self.data["files_digested"])

    def get_rhythm_offset(self) -> int:
        return int(self.data.get("rhythm_offset_ms", 0))

    def set_rhythm_offset(self, offset_ms: int) -> int:
        clamped = max(-300, min(300, int(offset_ms)))
        self.data["rhythm_offset_ms"] = clamped
        return clamped

    def unlock_gemini_skin(self) -> bool:
        """Unlock the 6th skin '哈吉米-双子星' and return True if newly unlocked."""
        self.data["gemini_unlocked_trigger"] = True
        unlocked = set(self.data["unlocked_skins"])
        newly = "gemini" not in unlocked
        unlocked.add("gemini")
        self.data["unlocked_skins"] = [s for s in SKIN_ORDER if s in unlocked]
        return newly

    def record_rhythm_result(self, track_id: str, score: int, full_combo: bool) -> dict[str, bool]:
        score = max(0, int(score))
        best_map: dict[str, int] = dict(self.data.get("rhythm_best_scores", {}))
        prev_best = int(best_map.get(track_id, 0))
        is_new_record = score > prev_best
        if is_new_record:
            best_map[track_id] = score
            self.data["rhythm_best_scores"] = best_map

        fcs: list[str] = list(self.data.get("rhythm_fc_tracks", []))
        had_any_fc = len(fcs) > 0
        is_track_new_fc = False
        if full_combo and track_id not in fcs:
            fcs.append(track_id)
            self.data["rhythm_fc_tracks"] = fcs
            is_track_new_fc = True

        return {
            "is_new_record": is_new_record,
            "is_first_fc": (not had_any_fc) and is_track_new_fc,
            "is_track_new_fc": is_track_new_fc,
        }

    def check_unlocks(self, hour: int | None = None) -> list[str]:
        """Evaluate skin unlock rules and return newly unlocked skin IDs."""
        if hour is None:
            hour = datetime.datetime.now().hour

        unlocked = set(self.data["unlocked_skins"])
        newly_unlocked: list[str] = []

        rules = {
            "hacker": (
                int(self.data["feed_count"]) >= 5 and int(self.data["pet_count"]) >= 5
            ),
            "cultivator": (
                float(self.data["total_seconds"]) >= 600.0
                or int(self.data["pomodoro_completed"]) >= 1
                or (0 <= hour < 6)
            ),
            "cyborg": int(self.data["high_score"]) >= 150,
            "wraith": int(self.data["strike_recovered"]) >= 1,
            "gemini": bool(self.data.get("gemini_unlocked_trigger", False)),
        }

        for skin_id in SKIN_ORDER:
            if skin_id == "classic":
                continue
            if skin_id not in unlocked and rules.get(skin_id, False):
                unlocked.add(skin_id)
                newly_unlocked.append(skin_id)

        self.data["unlocked_skins"] = [s for s in SKIN_ORDER if s in unlocked]
        return newly_unlocked

    def cycle_skin(self) -> str:
        unlocked = self.data["unlocked_skins"]
        if not unlocked:
            unlocked = ["classic"]
        cur = self.data["current_skin"]
        idx = unlocked.index(cur) if cur in unlocked else 0
        next_skin = unlocked[(idx + 1) % len(unlocked)]
        self.data["current_skin"] = next_skin
        return next_skin

    def unlock_all(self, persist: bool = False) -> list[str]:
        before = set(self.data["unlocked_skins"])
        self.data["unlocked_skins"] = list(SKIN_ORDER)
        newly = [s for s in SKIN_ORDER if s not in before]
        if persist:
            self.save()
        return newly

    def format_companion_time(self) -> str:
        total = int(self.data["total_seconds"])
        hrs, rem = divmod(total, 3600)
        mins, secs = divmod(rem, 60)
        if hrs > 0:
            return f"{hrs}h{mins:02d}m"
        if mins > 0:
            return f"{mins}m{secs:02d}s"
        return f"{secs}s"


class StrikeManager:
    """Manages high-load neglect strike state (rejects F, needs 3x P to recover)."""

    def __init__(self, trigger_seconds: float = 45.0, required_pets: int = 3) -> None:
        self.trigger_seconds = float(trigger_seconds)
        self.required_pets = int(required_pets)
        self.on_strike = False
        self.strike_pets = 0
        self.overload_idle_seconds = 0.0

    def update(
        self,
        dt: float,
        is_overload: bool,
        seconds_since_interact: float,
        force_strike: bool = False,
    ) -> bool:
        """Advance strike timer. Returns True on the exact tick strike starts."""
        if self.on_strike:
            return False
        if force_strike:
            self.on_strike = True
            self.strike_pets = 0
            return True
        if is_overload and seconds_since_interact >= self.trigger_seconds:
            self.overload_idle_seconds += dt
            if self.overload_idle_seconds >= 15.0:
                self.on_strike = True
                self.strike_pets = 0
                return True
        else:
            self.overload_idle_seconds = max(0.0, self.overload_idle_seconds - dt * 0.5)
        return False

    def handle_feed(self) -> tuple[bool, str]:
        """Return (allowed, message). Refuses feeding while on strike."""
        if self.on_strike:
            return False, "罢工中！休想用小鱼干收买本喵！快连按 3 次 [P] 哄好！"
        return True, ""

    def handle_pet(self) -> tuple[bool, int, str]:
        """Advance recovery on [P]. Returns (recovered_now, current_pets, message)."""
        if not self.on_strike:
            return False, 0, ""
        self.strike_pets += 1
        if self.strike_pets >= self.required_pets:
            self.on_strike = False
            self.strike_pets = 0
            self.overload_idle_seconds = 0.0
            return True, self.required_pets, "哼... 看在你连撸 3 次这么诚恳的份上，本喵勉强复工！"
        remain = self.required_pets - self.strike_pets
        return False, self.strike_pets, f"罢工安抚中 ({self.strike_pets}/{self.required_pets})，再撸 {remain} 次才复工！"
