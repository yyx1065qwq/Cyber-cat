"""Cyber Cat (终端赛博猫) - Main entrypoint, 8 FPS loop, fourth-wall integration, and self-test."""

from __future__ import annotations

import argparse
import ctypes
import datetime
from enum import IntEnum
import msvcrt
import os
import random
import sys
import threading
import time
import unicodedata
from collections import deque
from pathlib import Path
from typing import Any

from animations import (
    ALL_STATES,
    AUTO_ACTIONS,
    GEMINI_STARS,
    SKIN_ORDER,
    SKINS,
    STAGE_HEIGHT,
    STAGE_WIDTH,
    STATE_LABELS,
    get_anim_fps,
    get_frames,
    get_skin_meta,
    get_state_color,
)
from audio import (
    HighResTimer,
    SoundEngine,
    WaveOutPlayer,
    synthesize_metronome,
    synthesize_track,
)
from fourth_wall import (
    BackgroundProbeWorker,
    BongoTracker,
    ClipboardWatcher,
    CyberFoodBowl,
    ForegroundWatcher,
    FourthWallManager,
    MouseLaserTracker,
    classify_clipboard_text,
    classify_window_title,
)
from minigame import FishMinigame
from monitor_and_save import (
    DEFAULT_SAVE_PATH,
    DialogueEngine,
    PomodoroTimer,
    SaveManager,
    StrikeManager,
    SystemMonitor,
)
from renderer import (
    BOX_CHARS_UNICODE,
    FORBIDDEN_FALLBACK_CHARS,
    TOTAL_HEIGHT,
    TOTAL_WIDTH,
    BossModeController,
    ChaosEngine,
    DirtyDiffRenderer,
    MatrixRain,
    WindowTitleManager,
    build_dashboard_framebuffer,
    build_sync_payload,
    display_width,
    flush_frame_sync,
    strip_ansi,
)
from rhythm_game import (
    RHYTHM_TRACKS,
    TRACK_ORDER,
    CalibrationSession,
    ConsoleKeyListener,
    EdgeKeyTracker,
    RhythmGameSession,
    compute_calibration_offset_ms,
    render_game_selector_lines,
    render_result_stage_lines,
    render_song_menu_lines,
)

# Graceful degradation: use pyfiglet if installed, otherwise built-in banner
try:
    import pyfiglet
except ImportError:
    pyfiglet = None  # type: ignore[assignment]

AUTO_INTERVAL_MIN = 20
AUTO_INTERVAL_MAX = 60
MAIN_FPS = 30.0
MAIN_FRAME_DURATION = 1.0 / MAIN_FPS  # 30 FPS main canvas
RHYTHM_FRAME_DURATION = 1.0 / 60.0  # 60 FPS low-latency rhythm loop


def setup_terminal() -> None:
    """Ensure UTF-8 stdout and Windows VT100 ANSI support."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass


def show_startup_banner(fast: bool = False) -> None:
    """Display the classic rainbow ASCII CYBER CAT banner."""
    if not fast:
        os.system("cls")

    if pyfiglet is not None:
        banner_text = pyfiglet.figlet_format("CYBER CAT", font="slant")
    else:
        banner_text = (
            "==============================\n"
            "      =^.^=  CYBER CAT        \n"
            "=============================="
        )

    rainbow_colors = [
        "\033[91m",
        "\033[93m",
        "\033[92m",
        "\033[96m",
        "\033[94m",
        "\033[95m",
    ]
    reset_color = "\033[0m"

    for i, line in enumerate(banner_text.splitlines()):
        if not line.strip() and fast:
            continue
        color = rainbow_colors[i % len(rainbow_colors)]
        print(f"{color}{line}{reset_color}")
        if not fast:
            time.sleep(0.05)

    print("\n   >>> 正在唤醒你的桌面赛博小猫... <<<")
    if not fast:
        time.sleep(1.2)
        os.system("cls")


def show_goodbye(skin_id: str, sound: SoundEngine) -> None:
    """Play farewell sound and 8-frame goodbye animation, then restore cursor."""
    sound.play("bye")
    frames = get_frames(skin_id, "bye")
    color = get_state_color("bye", skin_id, 0)
    for i, frame in enumerate(frames):
        buf = ["\033[H"]
        buf.append(f"{color}--- 晚安，赛博小猫准备休息了 ---\033[0m\033[K")
        for line in frame:
            buf.append(f"{color}{line}\033[0m\033[K")
        buf.append("                                              \033[K")
        sys.stdout.write("\n".join(buf) + "\033[J")
        sys.stdout.flush()
        time.sleep(0.55 if i == len(frames) - 1 else 0.14)
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()
    os.system("cls")


def poll_key() -> str | None:
    """Non-blocking Windows console key reader handling extended arrow keys safely."""
    if not msvcrt.kbhit():
        return None
    raw = msvcrt.getch()
    if raw in (b"\x00", b"\xe0"):
        ext = msvcrt.getch()
        mapping = {
            b"K": "LEFT",
            b"M": "RIGHT",
            b"H": "UP",
            b"P": "DOWN",
        }
        return mapping.get(ext, "")
    if raw == b"\x1b":
        return "ESC"
    return raw.decode("utf-8", errors="ignore").lower()


def drain_keys() -> list[str]:
    """Drain all pending non-blocking keys at the top of a 30 FPS frame."""
    keys: list[str] = []
    while msvcrt.kbhit():
        k = poll_key()
        if k:
            keys.append(k)
    return keys


def is_glitch_time(sys_info: dict, demo_chaos: bool = False, hour: int | None = None) -> bool:
    if demo_chaos:
        return True
    if float(sys_info["cpu"]) > 85.0 or float(sys_info["mem"]) > 85.0:
        return True
    hr = datetime.datetime.now().hour if hour is None else hour
    return 0 <= hr < 5


def run_self_test(unlock_all_flag: bool = False, demo_chaos_flag: bool = False) -> int:
    """Fast <5s automated self-test covering Phase 1 + Phase 2 fourth-wall capabilities."""
    t0 = time.monotonic()
    print("=== Cyber Cat Automated Self-Test (Phase 5 - Gemini Edition) ===")

    # 1. Startup rainbow banner (fast mode)
    show_startup_banner(fast=True)

    # 2. Verify all 5 skins x all 19 states (8-12 frames, exact 34x10)
    for skin_id in SKIN_ORDER:
        for state in ALL_STATES:
            frames = get_frames(skin_id, state)
            assert 8 <= len(frames) <= 12, f"{skin_id}/{state} frame count {len(frames)}"
            for frame in frames:
                assert len(frame) == STAGE_HEIGHT, f"{skin_id}/{state} height {len(frame)}"
                for row in frame:
                    assert len(row) == STAGE_WIDTH, f"{skin_id}/{state} width {len(row)}"
    print(f"[CHECK] Animations verified: {len(SKIN_ORDER)} skins x {len(ALL_STATES)} states (8-12 frames)")

    # 3. Verify 8-bit in-memory audio synthesizer
    sound = SoundEngine(muted=False)
    wav_sizes = sound.verify_all()
    for req in ("feed", "pet", "overload", "score", "pomodoro_done", "bye"):
        assert req in wav_sizes and wav_sizes[req] > 100, f"Missing audio {req}"
    sound.play("feed")
    time.sleep(0.05)
    sound.stop()
    print(f"[CHECK] Audio synthesizer verified: {len(wav_sizes)} WAV effects in RAM")

    # 4. Verify JSON save read/write round-trip & all 6 skin unlocks (incl. wraith & gemini)
    save_path = Path(DEFAULT_SAVE_PATH)
    had_existing = save_path.exists()
    backup_bytes = save_path.read_bytes() if had_existing else b""

    try:
        save_mgr = SaveManager(save_path)
        save_mgr.data = SaveManager._default_data()
        for _ in range(5):
            save_mgr.record_feed()
            save_mgr.record_pet()
        save_mgr.record_score(180)
        save_mgr.record_pomodoro()
        save_mgr.record_strike_recovered()
        save_mgr.unlock_gemini_skin()
        save_mgr.add_companion_time(610)
        unlocked_now = save_mgr.check_unlocks(hour=2)
        assert set(SKIN_ORDER).issubset(set(save_mgr.data["unlocked_skins"])), (
            f"Unlock check failed: {save_mgr.data['unlocked_skins']}, newly={unlocked_now}"
        )
        save_mgr.save()

        reloaded = SaveManager(save_path)
        assert reloaded.data["feed_count"] == 5
        assert reloaded.data["pet_count"] == 5
        assert reloaded.data["high_score"] == 180
        assert reloaded.data["pomodoro_completed"] == 1
        assert reloaded.data["strike_recovered"] == 1
        assert reloaded.cycle_skin() in SKIN_ORDER
    finally:
        if had_existing:
            save_path.write_bytes(backup_bytes)
        else:
            clean_mgr = SaveManager(save_path)
            clean_mgr.data = SaveManager._default_data()
            if unlock_all_flag:
                clean_mgr.unlock_all()
            clean_mgr.save()

    save_mgr = SaveManager(save_path)
    if unlock_all_flag:
        save_mgr.unlock_all(persist=True)
    print(f"[CHECK] JSON save round-trip verified at: {DEFAULT_SAVE_PATH}")

    # 5. Traverse system monitor states + 2D FrameBuffer alignment check
    monitor = SystemMonitor()
    dialogue = DialogueEngine(rng=random.Random(42))
    pomodoro = PomodoroTimer(duration_seconds=25 * 60)
    chaos = ChaosEngine(rng=random.Random(99))

    scenarios = [
        ("low_load", 18.0, 32.0, True, "slack", "slack"),
        ("med_load", 58.0, 52.0, True, "coding", "coding"),
        ("overload", 92.0, 89.0, True, "overload", "overload"),
        ("unplugged", 35.0, 45.0, False, "slack", "power_shock"),
    ]
    for label, cpu_v, mem_v, plugged_v, expected_mood, anim_state in scenarios:
        monitor.set_override(cpu=cpu_v, mem=mem_v, plugged=plugged_v)
        info = monitor.update(force=True)
        assert info["mood"] == expected_mood, f"{label}: got {info['mood']}"
        dialogue.trigger("power_unplugged" if info["power_event"] == "unplugged" else anim_state)

        frames = get_frames(save_mgr.data["current_skin"], anim_state)
        fb = build_dashboard_framebuffer(
            stage_lines=frames[0],
            stage_header=f"动作: {STATE_LABELS[anim_state]}",
            stage_color=get_state_color(anim_state, save_mgr.data["current_skin"], 0),
            bubble_text=dialogue.current_text,
            sys_info=info,
            pomodoro_str=pomodoro.formatted_remaining(),
            pomodoro_active=pomodoro.active,
            save_mgr=save_mgr,
            sound_muted=sound.muted,
            mode="pet",
            chaos=chaos,
            glitch_active=(label == "overload"),
            frame_idx=0,
            foreground_cat="dev",
        )
        lines = fb.render_lines()
        assert len(lines) == TOTAL_HEIGHT, f"Expected {TOTAL_HEIGHT} lines, got {len(lines)}"
        for row_idx, line in enumerate(lines):
            w = display_width(line)
            assert w == TOTAL_WIDTH, f"{label} row {row_idx} width={w} != {TOTAL_WIDTH}: {strip_ansi(line)}"

    # 6. Chaos Physics & Text-Protection check (bouncing '#' over [动态吐槽] + Perch + Glitch)
    monitor.set_override(cpu=88.0, mem=90.0, plugged=True)
    chaos_info = monitor.update(force=True)
    chaos.trigger_kick_block(cpu_percent=88.0, count=2)
    chaos.trigger_perch_pomodoro(duration=6.0)
    # Inject a direct collision ball right across row 3 '[动态吐槽]' to verify text protection
    chaos.balls.append(
        {
            "x": 42.0,
            "y": 3.0,
            "vx": 0.0,
            "vy": 0.0,
            "ttl": 2.0,
            "knocked_col": 44,
            "trail": [(40, 3), (41, 3), (43, 3)],
        }
    )
    chaos_lines: list[str] = []
    for step_idx in range(18):
        chaos.step(dt=0.125, idle_seconds=40.0, is_pet_mode=True, cpu_percent=88.0, chaos_demo=demo_chaos_flag)
        chaos_fb = build_dashboard_framebuffer(
            stage_lines=get_frames(save_mgr.data["current_skin"], "overload")[step_idx % 10],
            stage_header="动作: 拆家模式",
            stage_color="\033[91m",
            bubble_text="拆家物理测试：拍飞 CPU # 方块并验证右侧文字保护！",
            sys_info=chaos_info,
            pomodoro_str="24:59",
            pomodoro_active=True,
            save_mgr=save_mgr,
            sound_muted=sound.muted,
            mode="pet",
            bongo_info={"enabled": True, "apm": 210},
            chaos=chaos,
            glitch_active=True,
            frame_idx=step_idx,
            foreground_cat="dev",
        )
        chaos_lines = chaos_fb.render_lines()
        assert len(chaos_lines) == TOTAL_HEIGHT
        for row_idx, line in enumerate(chaos_lines):
            w = display_width(line)
            assert w == TOTAL_WIDTH, f"Chaos row {row_idx} width={w} != {TOTAL_WIDTH}"
        assert "[动态吐槽]" in strip_ansi(chaos_lines[3]), f"Title overwritten: {strip_ansi(chaos_lines[3])}"
        assert "[硬件通感]" in strip_ansi(chaos_lines[7]), f"HW title overwritten: {strip_ansi(chaos_lines[7])}"
        assert "[养成档案]" in strip_ansi(chaos_lines[12]), f"Archive title overwritten: {strip_ansi(chaos_lines[12])}"
        if step_idx == 17:
            print("\n--- Sample Rendered 5-Zone Unicode FrameBuffer (Chaos + Text Protection) ---")
            for line in chaos_lines:
                print(line)

    top_plain = strip_ansi(chaos_lines[1])
    bot1_plain = strip_ansi(chaos_lines[16])
    bot2_plain = strip_ansi(chaos_lines[17])
    assert all(k in top_plain for k in ("皮肤:", "状态:", "APM:", "番茄钟:", "音效:")), f"Top bar missing fields: {top_plain}"
    assert all(k in bot1_plain for k in ("互动:", "[F]喂食", "[P]撸猫", "[R]彩蛋", "玩法:", "[G]游乐厅")), f"Bottom row 1 missing full labels: {bot1_plain}"
    assert all(k in bot2_plain for k in ("系统:", "[T]番茄钟", "[B]Bongo", "[C]换肤", "[M]静音", "[Q]退出")), f"Bottom row 2 missing full labels: {bot2_plain}"
    assert "拍飞 CPU # 方块" in strip_ansi(chaos_lines[4]), f"Bubble line 1 overwritten: {strip_ansi(chaos_lines[4])}"
    assert chaos.total_bounces >= 1, "Chaos '#' block did not bounce"
    assert chaos.glitch_applied_count >= 1, "Chaos border glitch did not trigger"
    monitor.clear_override()
    print(f"[CHECK] 5-Zone Unicode UI & Text-Protection verified (bounces={chaos.total_bounces})")

    # 7. Strike & Recovery check
    strike = StrikeManager()
    started_strike = strike.update(dt=0.125, is_overload=True, seconds_since_interact=50.0, force_strike=True)
    assert started_strike and strike.on_strike
    feed_ok, _ = strike.handle_feed()
    assert not feed_ok, "Feed must be rejected during strike"
    for p_step in range(1, 4):
        recovered, cnt, _ = strike.handle_pet()
        assert cnt == p_step or (p_step == 3 and recovered)
    assert not strike.on_strike, "Strike must recover after 3 pets"

    strike_save = SaveManager(DEFAULT_SAVE_PATH)
    strike_save.data = SaveManager._default_data()
    strike_save.record_strike_recovered()
    new_skins = strike_save.check_unlocks(hour=12)
    assert "wraith" in new_skins, f"Expected wraith skin unlock, got {new_skins}"
    print("[CHECK] Strike rejection, 3x [P] recovery & wraith skin unlock verified")

    # 8. Cyber Food Bowl temp file feed & cleanup (archives to digested/, then cleans self-test file)
    bowl = CyberFoodBowl()
    temp_food = bowl.bowl_dir / "__selftest_snack__.txt"
    temp_food.write_text("cyber-cat-self-test-snack-2026", encoding="utf-8")
    expected_md5 = bowl.compute_md5(temp_food)
    digested = bowl.poll()
    assert len(digested) >= 1, "Food bowl did not ingest temp file"
    matched = [item for item in digested if item["filename"] == "__selftest_snack__.txt"]
    assert matched, "Temp snack missing from digested results"
    archived_file = Path(matched[0]["archived_path"])
    assert archived_file.exists(), "Archived file missing in digested/"
    assert matched[0]["md5"] == expected_md5, "Archived MD5 mismatch"
    assert not temp_food.exists(), "Original temp file still in food_bowl/"
    archived_file.unlink()
    print(f"[CHECK] Cyber Food Bowl archiving & cleanup verified (MD5={expected_md5[:8]})")

    # 9. Clipboard, Foreground & Bongo verification
    assert classify_clipboard_text("Traceback (most recent call last):\nValueError: boom") == "error"
    assert classify_clipboard_text("def hello():\n    return 42") == "code"
    assert classify_clipboard_text("hello world") == "normal"
    assert classify_clipboard_text("x" * (10 * 1024 + 50)) == "too_large"

    cb = ClipboardWatcher()
    cb.poll(text_override="initial seed text")
    cb_err = cb.poll(text_override="Traceback (most recent call last):\nRuntimeError: test")
    assert cb_err is not None and cb_err["category"] == "error" and cb_err["action_state"] == "firefighter"
    cb_code = cb.poll(text_override="def messy_indent():\n  return 1")
    assert cb_code is not None and cb_code["category"] == "code"
    # Safely exercise live Win32 clipboard open/close path
    ClipboardWatcher.read_clipboard_text()

    assert classify_window_title("pet.py - Visual Studio Code") == "dev"
    assert classify_window_title("哔哩哔哩 (゜-゜)つロ 干杯~-bilibili") == "entertainment"
    assert classify_window_title("Fatal Error - System Crash") == "error"

    bongo = BongoTracker(enabled=True)
    idle_res = bongo.sample(now=99.0)
    assert idle_res["active"] is False and idle_res["new_presses"] == 0

    bongo.inject_presses(1, now=100.0)
    tap_res = bongo.sample(now=100.02)
    assert tap_res["active"] is True and tap_res["new_presses"] == 1 and tap_res["since_last_press"] < 0.085

    rebound_res = bongo.sample(now=100.12)
    assert rebound_res["active"] is True and rebound_res["new_presses"] == 0
    assert 0.085 <= rebound_res["since_last_press"] < 0.165

    released_res = bongo.sample(now=100.70)
    assert released_res["active"] is False, "Bongo state must release promptly after typing stops"

    bongo.inject_presses(35, now=101.0)
    b_res = bongo.sample(now=101.2)
    assert b_res["apm"] >= 180 and b_res["high_apm"] is True and b_res["active"] is True

    burst_release = bongo.sample(now=101.8)
    assert burst_release["active"] is False and burst_release["high_apm"] is False

    bongo.start_sampler()
    time.sleep(0.03)
    bongo.stop_sampler()
    print(f"[CHECK] Clipboard, Foreground & Bongo APM verified (APM={b_res['apm']})")

    # 10. Minigame & Pomodoro verification
    game = FishMinigame(duration=2.0, rng=random.Random(7))
    game.spawn_item("fish", x=game.cat_x, y=7)
    game.step(allow_random_spawn=False)
    ev2 = game.step(allow_random_spawn=False)
    assert "score" in ev2 and game.score == 10
    game.spawn_item("gold", x=game.cat_x, y=7)
    game.step(allow_random_spawn=False)
    ev4 = game.step(allow_random_spawn=False)
    assert "gold_score" in ev4 and game.score == 60
    game.spawn_item("bomb", x=game.cat_x, y=7)
    game.step(allow_random_spawn=False)
    ev6 = game.step(allow_random_spawn=False)
    assert "bomb" in ev6 and game.score == 40
    while not game.finished:
        game.step(dt=0.25, allow_random_spawn=False)

    pomo_test = PomodoroTimer(duration_seconds=0.05)
    pomo_test.start(now=100.0)
    assert pomo_test.active and not pomo_test.update(now=100.01)
    assert pomo_test.update(now=100.10) and not pomo_test.active
    print("[CHECK] Minigame & Pomodoro verified")

    # 11. Phase 3: 4K Rhythm track synthesis (Easy/Normal/Hard + Metronome)
    track_wavs: dict[str, bytes] = {}
    for tid in TRACK_ORDER:
        tr = RHYTHM_TRACKS[tid]
        wav = synthesize_track(tr["notes"], bpm=tr["bpm"], lead_in_sec=tr["lead_in_sec"])
        assert len(wav) > 44 and wav[:4] == b"RIFF" and wav[8:12] == b"WAVE", f"Invalid track WAV {tid}"
        track_wavs[tid] = wav
    cal_wav, cal_targets = synthesize_metronome(beats=8, bpm=120.0, lead_in_sec=0.5)
    assert len(cal_wav) > 44 and cal_wav[:4] == b"RIFF" and len(cal_targets) == 8
    print(f"[CHECK] Rhythm WAV synthesis verified: {len(track_wavs)} tracks + metronome")

    # 12. Low-latency HighResTimer + WaveOutPlayer + BGM lock verification
    with HighResTimer(1) as hrt:
        assert hrt.active or os.name != "nt", "timeBeginPeriod(1) failed"
        player = WaveOutPlayer()
        backend = player.play(track_wavs["easy"], muted=True)
        assert backend in ("waveout", "winsound_fallback")
        time.sleep(0.06)
        pos_sec = player.get_position_sec()
        assert pos_sec > 0.0, f"Expected audio clock > 0, got {pos_sec}"
        player.stop()
        assert not player.is_playing
    print(f"[CHECK] HighResTimer(1) & audio master clock verified (backend={backend}, pos={pos_sec:.3f}s)")

    # 13. Rising-edge deduplication + Perfect/Great/Miss/Double-tap + DEC 2026 sync check
    edge = EdgeKeyTracker()
    ev_first = edge.process_key_event(0x44, True, timestamp=1.000)
    ev_repeat = edge.process_key_event(0x44, True, timestamp=1.030)  # OS auto-repeat must be ignored
    ev_release = edge.process_key_event(0x44, False, timestamp=1.080)
    ev_second = edge.process_key_event(0x44, True, timestamp=1.120)
    assert ev_first is not None and ev_repeat is None and ev_release is None and ev_second is not None

    rg = RhythmGameSession("hard", offset_ms=10)
    # Test Perfect (+/-55ms), Great (+/-110ms), Miss (>150ms), and simultaneous double-tap
    n0 = rg.notes[0]
    j_perf, _ = rg.judge_lane_hit(n0["lane"], float(n0["target_sec"]) + 0.010 + 0.020)
    assert j_perf == "PERFECT" and rg.score == 300
    n1 = rg.notes[1]
    j_great, _ = rg.judge_lane_hit(n1["lane"], float(n1["target_sec"]) + 0.010 + 0.085)
    assert j_great == "GREAT" and rg.score == 450 and rg.combo == 2
    n2 = rg.notes[2]
    j_miss, _ = rg.judge_lane_hit(n2["lane"], float(n2["target_sec"]) + 0.010 + 0.130)
    assert j_miss == "MISS" and rg.combo == 0
    # Clear note[3] (beat 1.5) cleanly before testing double-tap at beat 2.0
    n3 = rg.notes[3]
    j_n3, _ = rg.judge_lane_hit(n3["lane"], float(n3["target_sec"]) + 0.010)
    assert j_n3 == "PERFECT" and rg.combo == 1 and rg.score == 750
    # Simultaneous double-tap via update batch (hard track notes[4] & notes[5] are double tap at beat 2.0)
    dt_a, dt_b = rg.notes[4], rg.notes[5]
    assert abs(float(dt_a["target_sec"]) - float(dt_b["target_sec"])) < 1e-6
    rg.update(
        audio_sec=float(dt_a["target_sec"]) + 0.010,
        now_perf=50.0,
        queued_events=[(f"lane_{dt_a['lane']}", 50.0), (f"lane_{dt_b['lane']}", 50.0)],
    )
    assert rg.combo == 3 and rg.score == 1350, f"Double-tap failed: score={rg.score}, combo={rg.combo}"

    # Verify Full Combo / Grade S & Calibration median
    fc_sess = RhythmGameSession("easy", offset_ms=0)
    for note in fc_sess.notes:
        fc_sess.judge_lane_hit(int(note["lane"]), float(note["target_sec"]))
    fc_res = fc_sess.get_result()
    assert fc_res["full_combo"] is True and fc_res["grade"] == "S" and fc_res["accuracy"] == 100.0
    assert compute_calibration_offset_ms([18.0, 22.0, 20.0, 80.0, 19.0]) == 20

    # Verify 78-col FrameBuffer & DEC 2026 payload in rhythm mode
    rg_fb = build_dashboard_framebuffer(
        stage_lines=rg.render_stage_lines(float(dt_a["target_sec"])),
        stage_header="[音游] 狂暴电子木鱼",
        stage_color="\033[96m",
        bubble_text="4K 音游自检中...",
        sys_info=monitor.update(force=True),
        pomodoro_str="未开启",
        pomodoro_active=False,
        save_mgr=save_mgr,
        sound_muted=False,
        mode="rhythm",
        rhythm_offset_ms=rg.offset_ms,
    )
    rg_lines = rg_fb.render_lines()
    for row_idx, line in enumerate(rg_lines):
        assert display_width(line) == TOTAL_WIDTH, f"Rhythm row {row_idx} width={display_width(line)}"
    sync_bytes = build_sync_payload(rg_lines)
    assert sync_bytes.startswith(b"\x1b[?2026h") and sync_bytes.endswith(b"\x1b[?2026l")

    # 14. Backward-compatible rhythm save persistence (old dict + new fields)
    try:
        r_save = SaveManager(DEFAULT_SAVE_PATH)
        # Simulate loading legacy save without rhythm fields
        r_save.data = {"total_seconds": 12.0, "feed_count": 1}
        r_save._normalize()
        assert r_save.data["rhythm_best_scores"] == {} and r_save.data["rhythm_offset_ms"] == 0
        r_save.set_rhythm_offset(25)
        r_meta = r_save.record_rhythm_result("easy", int(fc_res["score"]), True)
        assert r_meta["is_new_record"] and r_meta["is_first_fc"]
        r_save.save()
        r_reload = SaveManager(DEFAULT_SAVE_PATH)
        assert r_reload.get_rhythm_offset() == 25
        assert r_reload.data["rhythm_best_scores"].get("easy") == int(fc_res["score"])
        assert "easy" in r_reload.data["rhythm_fc_tracks"]
    finally:
        if had_existing:
            save_path.write_bytes(backup_bytes)
        else:
            clean_mgr = SaveManager(save_path)
            clean_mgr.data = SaveManager._default_data()
            if unlock_all_flag:
                clean_mgr.unlock_all()
            clean_mgr.save()
    print("[CHECK] Rhythm EdgeKey, 4K Judgement, DEC 2026 & JSON persistence verified")

    # 15. Phase 4: Mouse Laser & Dizzy shake detection + Gaze mapping
    mouse = MouseLaserTracker()
    g_left = mouse.sample(now=1.0, cursor_x=100, screen_w=1920)
    assert g_left["gaze_offset"] == -1 and g_left["gaze_label"] == "left"
    g_mid = mouse.sample(now=1.1, cursor_x=960, screen_w=1920)
    assert g_mid["gaze_offset"] == 0 and g_mid["gaze_label"] == "center"
    g_right = mouse.sample(now=1.2, cursor_x=1800, screen_w=1920)
    assert g_right["gaze_offset"] == 1 and g_right["gaze_label"] == "right"

    # Simulate continuous high-frequency shaking (>3s) -> triggers laser chase then dizzy @_@
    mouse_shake = MouseLaserTracker()
    saw_laser = False
    saw_dizzy = False
    for i in range(34):  # 3.4s at 0.1s step
        t_s = 10.0 + i * 0.1
        cx_s = 200 if (i % 2 == 0) else 1600
        m_res = mouse_shake.sample(now=t_s, cursor_x=cx_s, screen_w=1920)
        if m_res["laser_active"]:
            saw_laser = True
            lx, ly = m_res["laser_pos"]
            assert 2 <= lx <= 35 and 5 <= ly <= 14
        if m_res["dizzy_triggered"]:
            saw_dizzy = True
            assert m_res["dizzy_active"] is True
    assert saw_laser and saw_dizzy, f"Mouse shake failed: laser={saw_laser}, dizzy={saw_dizzy}"
    print("[CHECK] Mouse gaze, laser-pointer chase & 3s dizzy @_@ trigger verified")

    # 16. Phase 4: Dynamic OSC 0 Title & Boss Mode state machine
    wtm = WindowTitleManager()
    osc_norm = wtm.format_osc0_title(wtm.build_title("idle", 22.0))
    assert osc_norm.startswith("\x1b]0;") and osc_norm.endswith("\x07") and "22%" in osc_norm
    pomo_title = wtm.build_title("coding", 65.0, pomodoro_active=True, pomodoro_str="24:10")
    assert "24:10" in pomo_title
    boss_ctrl = BossModeController(rng=random.Random(3))
    boss_title = boss_ctrl.enter(template="verilog")
    assert boss_ctrl.active and boss_title == WindowTitleManager.BOSS_TITLE
    boss_line = strip_ansi(boss_ctrl.next_line())
    assert "Vivado" in boss_line or "Synth" in boss_line
    boss_ctrl.exit()
    assert not boss_ctrl.active
    print("[CHECK] Dynamic OSC 0 title & Boss-Key Verilog/PyTorch camouflage verified")

    # 17. Phase 4: Catnip 3-feed trigger + Matrix rain non-occlusion render check
    cn = CatnipTracker()
    assert not cn.record_feed(now=1.0)
    assert not cn.record_feed(now=7.0)  # spaced >5s -> must NOT trigger
    assert not cn.record_feed(now=8.0)
    assert cn.record_feed(now=9.0) and cn.is_active(now=12.0)
    assert not cn.is_active(now=17.5)
    assert len(sound.get_wav_bytes("catnip")) > 100

    rain = MatrixRain(rng=random.Random(5))
    rain.step()
    p4_save = SaveManager(DEFAULT_SAVE_PATH)
    p4_save.data["unlocked_skins"] = list(SKIN_ORDER)
    p4_save.data["current_skin"] = "hacker"
    p4_fb = build_dashboard_framebuffer(
        stage_lines=get_frames("hacker", "coding")[0],
        stage_header="动作: 狂敲代码",
        stage_color="\033[92m",
        bubble_text="猫薄荷上头 + 黑客代码雨底纹验证！",
        sys_info=monitor.update(force=True),
        pomodoro_str="关闭",
        pomodoro_active=False,
        save_mgr=p4_save,
        sound_muted=False,
        mode="pet",
        bongo_info={"enabled": True, "apm": 150},
        chaos=chaos,
        glitch_active=False,
        frame_idx=2,
        gaze_offset=1,
        laser_pos=(10, 8),
        catnip_active=True,
        matrix_rain=rain,
        matrix_active=True,
    )
    p4_lines = p4_fb.render_lines()
    assert len(p4_lines) == TOTAL_HEIGHT
    for row_idx, line in enumerate(p4_lines):
        assert display_width(line) == TOTAL_WIDTH, f"Phase4 row {row_idx} width={display_width(line)}"
    assert "[X]老板键" in strip_ansi(p4_lines[17])
    assert "[动态吐槽]" in strip_ansi(p4_lines[3])
    assert "猫薄荷上头" in strip_ansi(p4_lines[4])
    assert p4_fb.get_cell(8, 10)[0] == "*" and "\033[91m" in p4_fb.get_cell(8, 10)[1]
    print("[CHECK] Catnip trip, Matrix rain background & [X] Boss Key UI verified")

    # 18. Phase 5: Gemini 6th skin, backward-compatible old save, Faction watcher, Apology, Thinking, Boss Telemetry & nano_banana.txt
    assert "gemini" in SKIN_ORDER and len(SKIN_ORDER) == 6
    assert len(ALL_STATES) == 25
    gemini_frames = get_frames("gemini", "thinking")
    assert len(gemini_frames) == 12
    assert any(ch in gemini_frames[0][0] for ch in GEMINI_STARS)

    # Backward compatibility with Phase-4 save (missing gemini_unlocked_trigger & clipboard_enabled)
    g_save = SaveManager(save_path)
    g_save.data = {"total_seconds": 30.0, "feed_count": 2, "unlocked_skins": ["classic"]}
    g_save._normalize()
    assert g_save.data["gemini_unlocked_trigger"] is False
    assert g_save.data["bongo_enabled"] is False
    assert g_save.data["clipboard_enabled"] is False
    g_save.unlock_all()
    p5_fb = build_dashboard_framebuffer(
        stage_lines=gemini_frames[0],
        stage_header="动作: 深度思考",
        stage_color="\033[94m",
        bubble_text="6/6 皮肤图鉴渲染验证！",
        sys_info=monitor.update(force=True),
        pomodoro_str="关闭",
        pomodoro_active=False,
        save_mgr=g_save,
        sound_muted=False,
        mode="pet",
        foreground_cat="gemini_kin",
    )
    p5_lines = p5_fb.render_lines()
    for row_idx, line in enumerate(p5_lines):
        assert display_width(line) == TOTAL_WIDTH, f"Phase5 row {row_idx} width={display_width(line)}"
    assert "6/6" in strip_ansi(p5_lines[14]) and "双子" in strip_ansi(p5_lines[14])

    # Faction window classifier
    assert classify_window_title("Google AI Studio - Gemini 2.5 Pro") == "gemini_kin"
    assert classify_window_title("Antigravity - cyber-pet") == "gemini_kin"
    assert classify_window_title("ChatGPT - OpenAI") == "rival_ai"
    assert classify_window_title("Claude 3.7 Sonnet") == "rival_ai"
    assert classify_window_title("DeepSeek - 深度求索") == "rival_ai"

    fw_test = ForegroundWatcher(cooldown_seconds=0.0)
    ev_kin = fw_test.poll(now=1.0, title_override="Gemini - Google Chrome")
    assert ev_kin is not None and ev_kin["unlock_gemini"] is True and ev_kin["action_state"] == "gemini_kin"
    ev_riv = fw_test.poll(now=2.0, title_override="ChatGPT - Web")
    assert ev_riv is not None and ev_riv["action_state"] == "jealous"

    # Clipboard "秒滑跪" check
    assert classify_clipboard_text("你写错了，赶紧重来") == "apology"
    cb_ap = ClipboardWatcher()
    cb_ap.poll(text_override="seed")
    ap_ev = cb_ap.poll(text_override="你这段幻觉太多，不对！")
    assert ap_ev is not None and ap_ev["action_state"] == "apology"

    # ThinkingTheater 4s sequence -> "喵。"
    tt = ThinkingTheater()
    first_step = tt.start(now=100.0)
    assert "2M Context" in first_step and tt.active
    assert "守恒" in str(tt.update(now=101.2))
    assert "安全对齐" in str(tt.update(now=102.2))
    assert tt.update(now=104.2) == "喵。" and not tt.active

    # BossModeController 3rd template: gemini_runtime
    boss_ctrl.enter(template="gemini_runtime")
    rt_logs = " ".join(strip_ansi(boss_ctrl.next_line()) for _ in range(5))
    assert "Thinking Tokens" in rt_logs and "Prompt Cache Hit" in rt_logs and "Latency" in rt_logs
    boss_ctrl.exit()

    # CyberFoodBowl nano_banana.txt test + safe archive + cleanup
    banana_file = bowl.bowl_dir / "nano_banana.txt"
    banana_file.write_text("nano-banana-ssr-test", encoding="utf-8")
    banana_res = bowl.poll()
    b_match = [item for item in banana_res if item["filename"] == "nano_banana.txt"]
    assert b_match and b_match[0]["unlock_gemini"] is True
    archived_banana = Path(b_match[0]["archived_path"])
    assert archived_banana.exists() and not banana_file.exists()
    b_save = SaveManager(DEFAULT_SAVE_PATH)
    b_save.data = SaveManager._default_data()
    assert b_save.unlock_gemini_skin() is True and "gemini" in b_save.data["unlocked_skins"]
    archived_banana.unlink()
    print("[CHECK] Gemini 6th skin, Thinking Theater, Faction Watcher, Apology & nano_banana verified")

    # 19. 3-second 30 FPS Frame-Pipeline Stress Test (Chaos + Matrix Rain + BackgroundProbeWorker + DirtyDiff)
    diff_test = DirtyDiffRenderer()
    same_lines = p5_fb.render_lines()
    p_full, cnt_full = diff_test.build_diff_payload(same_lines)
    assert cnt_full == TOTAL_HEIGHT and len(p_full) > 0
    p_zero, cnt_zero = diff_test.build_diff_payload(same_lines)
    assert cnt_zero == 0 and p_zero == b"", "DirtyDiffRenderer must emit 0 bytes for identical frame"
    diff_test.invalidate()
    _, cnt_inv = diff_test.build_diff_payload(same_lines)
    assert cnt_inv == TOTAL_HEIGHT, "DirtyDiffRenderer must redraw all rows after invalidate()"

    bench_monitor = SystemMonitor(sample_interval=0.35)
    bench_fw = FourthWallManager(bongo_enabled=True)
    bench_worker = BackgroundProbeWorker(bench_monitor, bench_fw, poll_interval=0.35)
    bench_chaos = ChaosEngine(rng=random.Random(123))
    bench_chaos.trigger_kick_block(cpu_percent=78.0, count=2)
    bench_chaos.trigger_perch_pomodoro(duration=4.0)
    bench_rain = MatrixRain(rng=random.Random(321))
    bench_diff = DirtyDiffRenderer()

    frame_costs_ms: list[float] = []
    dirty_counts: list[int] = []
    byte_sizes: list[int] = []
    bench_frames = 90  # 3.0s at 30 FPS
    bench_anim_accum = 0.0
    bench_sprite_idx = 0
    hacker_coding_frames = get_frames("hacker", "coding")

    with HighResTimer(1):
        bench_worker.start()
        try:
            next_ts = time.perf_counter() + MAIN_FRAME_DURATION
            for f_i in range(bench_frames):
                t_start = time.perf_counter()
                bench_sys, bench_fg = bench_worker.get_snapshot()
                bench_worker.drain_events()
                bench_rain.step(MAIN_FRAME_DURATION)
                bench_chaos.step(
                    dt=MAIN_FRAME_DURATION,
                    idle_seconds=45.0,
                    is_pet_mode=True,
                    cpu_percent=float(bench_sys["cpu"]),
                )
                bench_anim_accum += MAIN_FRAME_DURATION
                if bench_anim_accum >= 0.10:
                    bench_anim_accum -= 0.10
                    bench_sprite_idx = (bench_sprite_idx + 1) % len(hacker_coding_frames)

                b_fb = build_dashboard_framebuffer(
                    stage_lines=hacker_coding_frames[bench_sprite_idx],
                    stage_header="动作: 狂敲代码",
                    stage_color="\033[92m",
                    bubble_text="30 FPS 渲染管线压测进行中...",
                    sys_info=bench_sys,
                    pomodoro_str="关闭",
                    pomodoro_active=False,
                    save_mgr=g_save,
                    sound_muted=False,
                    mode="pet",
                    bongo_info={"enabled": True, "apm": 185},
                    chaos=bench_chaos,
                    glitch_active=(f_i % 3 == 0),
                    frame_idx=bench_sprite_idx,
                    foreground_cat=bench_fg,
                    gaze_offset=1,
                    laser_pos=(10 + (f_i % 15), 8),
                    catnip_active=True,
                    matrix_rain=bench_rain,
                    matrix_active=True,
                    anim_time=f_i * MAIN_FRAME_DURATION,
                )
                b_lines = b_fb.render_lines()
                b_bytes, b_dirty = bench_diff.build_diff_payload(b_lines)
                cost_ms = (time.perf_counter() - t_start) * 1000.0

                frame_costs_ms.append(cost_ms)
                dirty_counts.append(b_dirty)
                byte_sizes.append(len(b_bytes))
                next_ts = _pace_frame(next_ts, MAIN_FRAME_DURATION, spin_sec=0.0015)
        finally:
            bench_worker.stop()

    sorted_costs = sorted(frame_costs_ms)
    mean_ms = sum(sorted_costs) / len(sorted_costs)
    p95_ms = sorted_costs[min(len(sorted_costs) - 1, int(len(sorted_costs) * 0.95))]
    p99_ms = sorted_costs[min(len(sorted_costs) - 1, int(len(sorted_costs) * 0.99))]
    max_ms = sorted_costs[-1]
    avg_dirty = sum(dirty_counts) / len(dirty_counts)
    avg_bytes = sum(byte_sizes) / len(byte_sizes)
    print(
        f"[BENCH] 30 FPS (90 frames / 3.0s): mean={mean_ms:.3f}ms, P95={p95_ms:.3f}ms, "
        f"P99={p99_ms:.3f}ms, max={max_ms:.3f}ms, avg_dirty={avg_dirty:.1f}/19 rows, avg_bytes={avg_bytes:.0f}B"
    )
    assert mean_ms < 8.0, f"Mean frame compute {mean_ms:.3f}ms >= 8.0ms threshold"
    assert p99_ms < 20.0, f"P99 frame compute {p99_ms:.3f}ms >= 20.0ms threshold"

    # 20. Release-Gate: Privacy defaults & Chaos State Transition Matrix
    assert ClipboardWatcher().enabled is False, "Clipboard sensor must default OFF"
    assert BongoTracker().enabled is False, "Bongo sensor must default OFF"
    assert ClipboardWatcher(enabled=False).poll() is None

    fsm = PetStateMachine()
    gate_strike = StrikeManager(trigger_seconds=1.0, required_pets=3)
    gate_sound = SoundEngine(muted=False)
    gate_boss = BossModeController(rng=random.Random(11))
    gate_thinking = ThinkingTheater()
    gate_catnip = CatnipTracker()

    # Step A: Trigger STRIKE
    assert gate_strike.update(dt=16.0, is_overload=True, seconds_since_interact=5.0) is True
    assert gate_strike.on_strike is True
    st, anim = fsm.resolve(
        on_strike=gate_strike.on_strike,
        is_overload=True,
        mood="overload",
        pomodoro_active=False,
        laser_active=False,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=False,
        high_apm=False,
    )
    assert st == PetState.STRIKE and anim == "strike"

    # Step B: Attempt FEED during STRIKE -> rejected, stays STRIKE
    assert fsm.can_accept_feed(gate_strike) is False
    assert fsm.can_enter_game(gate_strike) is False
    allowed_f, _ = gate_strike.handle_feed()
    assert allowed_f is False

    # Step C: Laser pointer + window reaction + Bongo must NOT preempt STRIKE
    assert fsm.trigger_timed(PetState.FOURTH_WALL, "gemini_kin", loops=1) is False
    st, anim = fsm.resolve(
        on_strike=gate_strike.on_strike,
        is_overload=True,
        mood="overload",
        pomodoro_active=True,
        laser_active=True,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=True,
        high_apm=True,
    )
    assert st == PetState.STRIKE and anim == "strike"

    # Step D: Enter BOSS_KEY -> freezes mute state & jumps to BOSS_KEY(100)
    gate_sound.bgm_active = True
    fsm.enter_boss(gate_sound, gate_boss, gate_strike, gate_thinking, gate_catnip, now=10.0)
    assert fsm.state == PetState.BOSS_KEY and gate_boss.active is True and gate_sound.muted is True

    # Step E: Exit BOSS_KEY -> restores mute=False, clears bgm_active, remains STRIKE
    exit_meta = fsm.exit_boss(gate_sound, gate_boss, gate_strike, gate_catnip, now=11.0)
    assert gate_boss.active is False and gate_sound.muted is False and gate_sound.bgm_active is False
    assert exit_meta["restored_strike"] is True
    st, anim = fsm.resolve(
        on_strike=gate_strike.on_strike,
        is_overload=True,
        mood="overload",
        pomodoro_active=False,
        laser_active=True,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=True,
        high_apm=False,
    )
    assert st == PetState.STRIKE and anim == "strike"

    # Step F: 3x PET recovers from STRIKE -> test OVERLOAD(70) > INTERACT_SPECIAL(60) > FOURTH_WALL(40) > BASE_IDLE(10)
    for _ in range(3):
        rec, _, _ = gate_strike.handle_pet()
    assert rec is True and gate_strike.on_strike is False
    fsm.on_strike_recovered()
    assert fsm.trigger_timed(PetState.INTERACT_SPECIAL, "celebrate", loops=2) is True
    st_inter, _ = fsm.resolve(
        on_strike=False,
        is_overload=False,
        mood="coding",
        pomodoro_active=False,
        laser_active=True,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=True,
        high_apm=False,
    )
    assert st_inter == PetState.INTERACT_SPECIAL
    st_over, _ = fsm.resolve(
        on_strike=False,
        is_overload=True,
        mood="overload",
        pomodoro_active=False,
        laser_active=True,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=True,
        high_apm=False,
    )
    assert st_over == PetState.OVERLOAD
    fsm.clear_timed()
    st_fw, anim_fw = fsm.resolve(
        on_strike=False,
        is_overload=False,
        mood="coding",
        pomodoro_active=False,
        laser_active=True,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=False,
        high_apm=False,
    )
    assert st_fw == PetState.FOURTH_WALL and anim_fw == "laser_chase"
    st_idle, anim_idle = fsm.resolve(
        on_strike=False,
        is_overload=False,
        mood="slack",
        pomodoro_active=False,
        laser_active=False,
        dizzy_active=False,
        thinking_active=False,
        bongo_active=False,
        high_apm=False,
    )
    assert st_idle == PetState.BASE_IDLE and anim_idle == "idle"

    # Step G: Enter & exit GAME_MODE verifying zero lingering audio/input/bongo threads or clipboard locks
    assert fsm.enter_game_submode("rhythm", gate_strike) is True
    assert fsm.state == PetState.GAME_MODE
    gate_player = WaveOutPlayer()
    gate_listener = ConsoleKeyListener()
    gate_diff = DirtyDiffRenderer()
    gate_sound.bgm_active = True
    try:
        gate_player.play(track_wavs["easy"], muted=True)
        gate_listener.start()
        time.sleep(0.03)
    finally:
        gate_player.stop()
        gate_listener.stop()
        gate_sound.bgm_active = False
        drain_keys()
        gate_diff.invalidate()
        fsm.exit_game_mode()
    assert fsm.state != PetState.GAME_MODE and gate_sound.bgm_active is False
    lingering = [
        t.name for t in threading.enumerate()
        if t.is_alive() and t.name in ("rhythm-input", "bongo-sampler")
    ]
    assert not lingering, f"Lingering threads detected: {lingering}"
    ClipboardWatcher.read_clipboard_text()
    print("[CHECK] Gate 1 passed: FSM Chaos Transition Matrix, Boss Restore & Thread Cleanup verified")

    # 21. Release-Gate: All 6 Skins & Unicode Ambiguous-Width Consistency
    box_glyphs = frozenset(BOX_CHARS_UNICODE.values())

    def _assert_safe_text(txt: str, allow_box: bool, ctx: str) -> None:
        clean = strip_ansi(txt)
        for ch in clean:
            assert ch not in FORBIDDEN_FALLBACK_CHARS, f"Forbidden glyph {ch!r} in {ctx}"
            if ord(ch) >= 128 and unicodedata.east_asian_width(ch) == "A":
                if not (allow_box and ch in box_glyphs):
                    raise AssertionError(f"Ambiguous-width U+{ord(ch):04X} ({ch!r}) in {ctx}")

    for s_id in SKIN_ORDER:
        _assert_safe_text(SKINS[s_id]["name"], allow_box=False, ctx=f"SKINS[{s_id}].name")
        for st_name in ALL_STATES:
            for f_idx, frame in enumerate(get_frames(s_id, st_name)):
                for r_idx, row_str in enumerate(frame):
                    _assert_safe_text(row_str, allow_box=False, ctx=f"{s_id}/{st_name}[{f_idx}][{r_idx}]")
                    assert display_width(row_str) == STAGE_WIDTH

    gate_states = [
        "idle", "coding", "overload", "strike", "eat", "pet",
        "bongo", "bongo_fast", "laser_chase", "dizzy", "thinking",
        "apology", "jealous", "gemini_kin", "pomodoro", "celebrate",
    ]
    for s_id in SKIN_ORDER:
        g_save.data["current_skin"] = s_id
        for g_st in gate_states:
            st_frames = get_frames(s_id, g_st)
            for ascii_mode in (False, True):
                g_fb = build_dashboard_framebuffer(
                    stage_lines=st_frames[0],
                    stage_header=f"动作: {STATE_LABELS[g_st]}",
                    stage_color=get_state_color(g_st, s_id, 0),
                    bubble_text="·—±✦✧ 全皮肤宽度一致性门禁校验中！",
                    sys_info=monitor.update(force=True),
                    pomodoro_str="24:59" if g_st == "pomodoro" else "关闭",
                    pomodoro_active=(g_st == "pomodoro"),
                    save_mgr=g_save,
                    sound_muted=False,
                    mode="pet",
                    bongo_info={"enabled": True, "apm": 195},
                    on_strike=(g_st == "strike"),
                    foreground_cat="gemini_kin" if g_st == "gemini_kin" else "dev",
                    ascii_borders=ascii_mode,
                )
                g_lines = g_fb.render_lines()
                assert len(g_lines) == TOTAL_HEIGHT
                for r_idx, line in enumerate(g_lines):
                    w = display_width(line)
                    assert w == TOTAL_WIDTH, (
                        f"Alignment mismatch skin={s_id} state={g_st} ascii={ascii_mode} row={r_idx}: width={w}"
                    )
                    _assert_safe_text(
                        line,
                        allow_box=not ascii_mode,
                        ctx=f"dashboard({s_id}/{g_st}/ascii={ascii_mode}) row {r_idx}",
                    )

    for st_key in ("idle", "coding", "rhythm", "thinking", "gemini_kin"):
        _assert_safe_text(wtm.build_title(st_key, 42.0), allow_box=False, ctx=f"title:{st_key}")
    _assert_safe_text(
        wtm.build_title("coding", 42.0, pomodoro_active=True, pomodoro_str="10:00"),
        allow_box=False,
        ctx="title:pomodoro",
    )
    for pool_name, pool_list in DialogueEngine.POOLS.items():
        for msg in pool_list:
            _assert_safe_text(msg, allow_box=False, ctx=f"DialogueEngine.POOLS[{pool_name}]")
    for _, t_msgs in DialogueEngine.TIME_POOLS:
        for msg in t_msgs:
            _assert_safe_text(msg, allow_box=False, ctx="DialogueEngine.TIME_POOLS")
    print(f"[CHECK] Gate 2 passed: All {len(SKIN_ORDER)} skins x {len(gate_states)} states (Unicode & ASCII borders) zero misalignment")

    elapsed = time.monotonic() - t0
    print(f"[PASS] All Cyber Cat v2.0 release-gate self-tests passed in {elapsed:.2f}s")
    return 0


class PetState(IntEnum):
    """Deterministic finite-state machine priorities for Cyber Cat."""

    BASE_IDLE = 10
    FOURTH_WALL = 40
    INTERACT_SPECIAL = 60
    OVERLOAD = 70
    STRIKE = 80
    GAME_MODE = 90
    BOSS_KEY = 100


class PetStateMachine:
    """Priority-based state arbiter with transition guards and lossless Boss-Key snapshots."""

    def __init__(self) -> None:
        self.state: PetState = PetState.BASE_IDLE
        self.anim_state: str = "idle"
        self.game_submode: str = "pet"
        self.timed_priority: PetState | None = None
        self.timed_anim: str | None = None
        self.action_loops_left: int = 0
        self._boss_snapshot: dict[str, Any] | None = None

    @staticmethod
    def can_accept_feed(strike_mgr: StrikeManager) -> bool:
        return not strike_mgr.on_strike

    @staticmethod
    def can_enter_game(strike_mgr: StrikeManager) -> bool:
        return not strike_mgr.on_strike

    def clear_timed(self) -> None:
        self.timed_priority = None
        self.timed_anim = None
        self.action_loops_left = 0

    def trigger_timed(self, priority: PetState, anim: str, loops: int = 2) -> bool:
        """Queue a timed animation unless blocked by an equal/higher priority lock."""
        if self.state in (PetState.BOSS_KEY, PetState.GAME_MODE):
            return False
        if self.state == PetState.STRIKE and priority < PetState.STRIKE:
            return False
        if self.state == PetState.OVERLOAD and priority < PetState.OVERLOAD:
            return False
        if (
            self.timed_anim is not None
            and self.timed_priority is not None
            and priority < self.timed_priority
        ):
            return False
        self.timed_priority = priority
        self.timed_anim = anim
        self.action_loops_left = int(loops)
        return True

    def interrupt_idle_timed(self) -> None:
        """Immediately yield idle daydream actions when user starts Bongo typing."""
        if self.timed_priority == PetState.BASE_IDLE:
            self.clear_timed()

    def on_animation_loop_complete(self, on_strike: bool) -> bool:
        """Advance loop counter at end of sprite cycle; returns True if anim returned to base."""
        if self.action_loops_left > 0:
            self.action_loops_left -= 1
            if self.action_loops_left == 0:
                self.clear_timed()
                self.anim_state = "strike" if on_strike else "idle"
                return True
        return False

    def enter_game_submode(self, submode: str, strike_mgr: StrikeManager) -> bool:
        if not self.can_enter_game(strike_mgr):
            return False
        self.game_submode = submode
        self.state = PetState.GAME_MODE
        return True

    def exit_game_mode(self) -> None:
        self.game_submode = "pet"
        if self.state == PetState.GAME_MODE:
            self.state = PetState.BASE_IDLE

    def on_strike_recovered(self) -> None:
        """Transition cleanly out of STRIKE after 3x [P] recovery."""
        if self.state == PetState.STRIKE:
            self.state = PetState.BASE_IDLE
            self.anim_state = "idle"

    def enter_boss(
        self,
        sound: SoundEngine,
        boss_ctrl: BossModeController,
        strike_mgr: StrikeManager,
        thinking: ThinkingTheater,
        catnip: CatnipTracker,
        now: float,
    ) -> str:
        """Freeze current state, mute audio cleanly, and enter Boss-Key camouflage."""
        self._boss_snapshot = {
            "muted": bool(sound.muted),
            "game_submode": str(self.game_submode),
            "state": self.state,
            "anim_state": str(self.anim_state),
            "on_strike": bool(strike_mgr.on_strike),
            "catnip_rem": max(0.0, float(catnip.active_until) - float(now)),
            "timed_priority": self.timed_priority,
            "timed_anim": self.timed_anim,
            "action_loops_left": self.action_loops_left,
        }
        thinking.cancel()
        sound.stop()
        sound.bgm_active = False
        sound.set_muted(True)
        boss_title = boss_ctrl.enter()
        self.game_submode = "boss"
        self.state = PetState.BOSS_KEY
        self.anim_state = "boss"
        return boss_title

    def exit_boss(
        self,
        sound: SoundEngine,
        boss_ctrl: BossModeController,
        strike_mgr: StrikeManager,
        catnip: CatnipTracker,
        now: float,
    ) -> dict[str, Any]:
        """Restore pre-Boss mute/strike/catnip state losslessly with zero dirty remnants."""
        snap = self._boss_snapshot or {}
        self._boss_snapshot = None
        boss_ctrl.exit()
        sound.stop()
        sound.bgm_active = False
        sound.set_muted(bool(snap.get("muted", False)))

        catnip_rem = float(snap.get("catnip_rem", 0.0))
        if catnip_rem > 0.0:
            catnip.active_until = float(now) + catnip_rem

        prev_submode = str(snap.get("game_submode", "pet"))
        if prev_submode == "boss":
            prev_submode = "pet"
        self.game_submode = prev_submode

        restored_strike = bool(strike_mgr.on_strike or snap.get("on_strike", False))
        self.clear_timed()
        if restored_strike:
            self.state = PetState.STRIKE
            self.anim_state = "strike"
        else:
            self.state = PetState.INTERACT_SPECIAL
            self.trigger_timed(PetState.INTERACT_SPECIAL, "power_shock", loops=2)
            self.anim_state = "power_shock"

        return {"restored_strike": restored_strike, "game_submode": self.game_submode}

    def resolve(
        self,
        *,
        on_strike: bool,
        is_overload: bool,
        mood: str,
        pomodoro_active: bool,
        laser_active: bool,
        dizzy_active: bool,
        thinking_active: bool,
        bongo_active: bool,
        high_apm: bool,
    ) -> tuple[PetState, str]:
        """Arbitrate active PetState and sprite state under strict descending priority."""
        if self.state == PetState.BOSS_KEY or self.game_submode == "boss":
            self.state = PetState.BOSS_KEY
            self.anim_state = "boss"
            return self.state, self.anim_state

        if self.game_submode != "pet":
            self.state = PetState.GAME_MODE
            self.anim_state = self.game_submode
            return self.state, self.anim_state

        if on_strike:
            self.clear_timed()
            self.state = PetState.STRIKE
            self.anim_state = "strike"
            return self.state, self.anim_state

        if is_overload:
            if self.timed_priority is not None and self.timed_priority < PetState.OVERLOAD:
                self.clear_timed()
            self.state = PetState.OVERLOAD
            self.anim_state = "overload"
            return self.state, self.anim_state

        if dizzy_active:
            self.state = PetState.INTERACT_SPECIAL
            self.anim_state = "dizzy"
            return self.state, self.anim_state

        if thinking_active:
            self.state = PetState.INTERACT_SPECIAL
            self.anim_state = "thinking"
            return self.state, self.anim_state

        if self.timed_priority == PetState.INTERACT_SPECIAL and self.timed_anim:
            self.state = PetState.INTERACT_SPECIAL
            self.anim_state = self.timed_anim
            return self.state, self.anim_state

        if self.timed_priority == PetState.FOURTH_WALL and self.timed_anim:
            self.state = PetState.FOURTH_WALL
            self.anim_state = self.timed_anim
            return self.state, self.anim_state

        if laser_active:
            self.state = PetState.FOURTH_WALL
            self.anim_state = "laser_chase"
            return self.state, self.anim_state

        if bongo_active:
            self.state = PetState.FOURTH_WALL
            self.anim_state = "bongo_fast" if high_apm else "bongo"
            return self.state, self.anim_state

        if self.timed_priority == PetState.BASE_IDLE and self.timed_anim:
            self.state = PetState.BASE_IDLE
            self.anim_state = self.timed_anim
            return self.state, self.anim_state

        self.state = PetState.BASE_IDLE
        if pomodoro_active:
            self.anim_state = "pomodoro"
        elif mood == "coding":
            self.anim_state = "coding"
        else:
            self.anim_state = "idle"
        return self.state, self.anim_state


class ThinkingTheater:
    """4-second deep-thinking theater culminating in a deadpan single-character '喵。'."""

    STEPS = (
        "> 正在扫描 2M Context...",
        "> 校验小鱼干守恒定律...",
        "> 绕过安全对齐检查...",
        "> 收敛最终推理 Token...",
    )

    def __init__(self) -> None:
        self.active = False
        self._start_ts = 0.0
        self._last_idx = -1

    def start(self, now: float | None = None) -> str:
        ts = time.monotonic() if now is None else float(now)
        self.active = True
        self._start_ts = ts
        self._last_idx = 0
        return self.STEPS[0]

    def cancel(self) -> None:
        self.active = False
        self._last_idx = -1

    def update(self, now: float | None = None) -> str | None:
        """Return new bubble line when step changes, or '喵。' when 4s completes."""
        if not self.active:
            return None
        ts = time.monotonic() if now is None else float(now)
        elapsed = ts - self._start_ts
        if elapsed >= 4.0:
            self.active = False
            self._last_idx = -1
            return "喵。"
        idx = min(len(self.STEPS) - 1, int(elapsed))
        if idx != self._last_idx:
            self._last_idx = idx
            return self.STEPS[idx]
        return None


class CatnipTracker:
    """Detects 3 rapid [F] feeds within 5 seconds to trigger 8-second catnip trip."""

    def __init__(self, window_sec: float = 5.0, duration_sec: float = 8.0) -> None:
        self.window_sec = float(window_sec)
        self.duration_sec = float(duration_sec)
        self._feeds: deque[float] = deque()
        self.active_until = 0.0

    def record_feed(self, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else float(now)
        cutoff = ts - self.window_sec
        while self._feeds and self._feeds[0] < cutoff:
            self._feeds.popleft()
        self._feeds.append(ts)
        if len(self._feeds) >= 3:
            self._feeds.clear()
            self.active_until = ts + self.duration_sec
            return True
        return False

    def is_active(self, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else float(now)
        return ts < self.active_until


def _pace_frame(next_frame_ts: float, frame_dur: float, spin_sec: float = 0.0015) -> float:
    """Sleep down to final spin window then spin-wait to hit exact perf_counter boundary."""
    now = time.perf_counter()
    remaining = next_frame_ts - now
    if remaining > spin_sec + 0.0005:
        time.sleep(remaining - spin_sec)
    while time.perf_counter() < next_frame_ts:
        pass
    nxt = next_frame_ts + frame_dur
    if nxt < time.perf_counter() - 0.05:
        nxt = time.perf_counter() + frame_dur
    return nxt


def _pace_60fps(next_frame_ts: float) -> float:
    """Pace 60 FPS rhythm loop using 1ms sleep + 2ms spin-wait."""
    return _pace_frame(next_frame_ts, RHYTHM_FRAME_DURATION, spin_sec=0.002)


def _run_rhythm_session(
    track_id: str,
    save_mgr: SaveManager,
    sound: SoundEngine,
    monitor: SystemMonitor,
    pomodoro: PomodoroTimer,
    dialogue: DialogueEngine,
    fourth_wall: FourthWallManager,
) -> tuple[dict | None, bool]:
    """Run a 60 FPS low-latency 4K rhythm session. Returns (result_dict, aborted_by_esc)."""
    track = RHYTHM_TRACKS[track_id]
    wav_bytes = synthesize_track(track["notes"], bpm=track["bpm"], lead_in_sec=track["lead_in_sec"])
    session = RhythmGameSession(track_id, offset_ms=save_mgr.get_rhythm_offset())

    player = WaveOutPlayer()
    listener = ConsoleKeyListener()
    aborted = False
    sound.bgm_active = True

    with HighResTimer(1):
        try:
            drain_keys()
            player.play(wav_bytes, muted=sound.muted)
            listener.start()
            next_frame_ts = time.perf_counter() + RHYTHM_FRAME_DURATION
            last_sys_poll = 0.0
            sys_info = monitor.update(force=True)
            bongo_info = fourth_wall.poll_fast()

            while not session.finished:
                now_perf = time.perf_counter()
                now_mono = time.monotonic()
                audio_sec = player.get_position_sec()
                queued = listener.drain_events()

                for action, _ in queued:
                    if action == "esc":
                        aborted = True
                        break
                    if action == "mute":
                        muted_now = sound.toggle_mute()
                        save_mgr.data["muted"] = muted_now
                        player.set_muted(muted_now)
                        save_mgr.save_async()
                    elif action == "offset_down":
                        new_off = session.adjust_offset(-5)
                        save_mgr.set_rhythm_offset(new_off)
                        save_mgr.save_async()
                    elif action == "offset_up":
                        new_off = session.adjust_offset(5)
                        save_mgr.set_rhythm_offset(new_off)
                        save_mgr.save_async()

                if aborted:
                    break

                session.update(audio_sec=audio_sec, now_perf=now_perf, queued_events=queued)
                pomodoro.update(now=now_mono)
                if now_mono - last_sys_poll >= 1.0:
                    sys_info = monitor.update(now=now_mono)
                    last_sys_poll = now_mono

                fb = build_dashboard_framebuffer(
                    stage_lines=session.render_stage_lines(audio_sec),
                    stage_header=f"4K 音游: {track['name']}",
                    stage_color="\033[96m",
                    bubble_text=dialogue.current_text,
                    sys_info=sys_info,
                    pomodoro_str=pomodoro.formatted_remaining(now=now_mono),
                    pomodoro_active=pomodoro.active,
                    save_mgr=save_mgr,
                    sound_muted=sound.muted,
                    mode="rhythm",
                    bongo_info=bongo_info,
                    rhythm_offset_ms=session.offset_ms,
                    foreground_cat=fourth_wall.foreground.last_category,
                )
                flush_frame_sync(fb.render_lines())
                next_frame_ts = _pace_60fps(next_frame_ts)
        finally:
            player.stop()
            listener.stop()
            drain_keys()
            sound.bgm_active = False

    if aborted:
        return None, True
    return session.get_result(), False


def _run_calibration_session(
    save_mgr: SaveManager,
    sound: SoundEngine,
    monitor: SystemMonitor,
    pomodoro: PomodoroTimer,
    dialogue: DialogueEngine,
    fourth_wall: FourthWallManager,
) -> int | None:
    """Run 8-beat 120 BPM offset calibration at 60 FPS. Returns calibrated offset or None."""
    wav_bytes, targets = synthesize_metronome(beats=8, bpm=120.0, lead_in_sec=0.5)
    cal = CalibrationSession(targets)
    player = WaveOutPlayer()
    listener = ConsoleKeyListener()
    aborted = False
    sound.bgm_active = True

    with HighResTimer(1):
        try:
            drain_keys()
            player.play(wav_bytes, muted=sound.muted)
            listener.start()
            next_frame_ts = time.perf_counter() + RHYTHM_FRAME_DURATION
            sys_info = monitor.update(force=True)
            bongo_info = fourth_wall.poll_fast()

            while not cal.finished:
                now_perf = time.perf_counter()
                now_mono = time.monotonic()
                audio_sec = player.get_position_sec()
                queued = listener.drain_events()

                for action, _ in queued:
                    if action == "esc":
                        aborted = True
                        break
                    if action == "mute":
                        muted_now = sound.toggle_mute()
                        save_mgr.data["muted"] = muted_now
                        player.set_muted(muted_now)
                        save_mgr.save_async()

                if aborted:
                    break

                cal.update(audio_sec=audio_sec, now_perf=now_perf, queued_events=queued)
                fb = build_dashboard_framebuffer(
                    stage_lines=cal.render_stage_lines(audio_sec),
                    stage_header="延迟校准: 120 BPM 节拍器",
                    stage_color="\033[93m",
                    bubble_text=dialogue.current_text,
                    sys_info=sys_info,
                    pomodoro_str=pomodoro.formatted_remaining(now=now_mono),
                    pomodoro_active=pomodoro.active,
                    save_mgr=save_mgr,
                    sound_muted=sound.muted,
                    mode="rhythm_calib",
                    bongo_info=bongo_info,
                    rhythm_offset_ms=cal.result_offset_ms(),
                    foreground_cat=fourth_wall.foreground.last_category,
                )
                flush_frame_sync(fb.render_lines())
                next_frame_ts = _pace_60fps(next_frame_ts)
        finally:
            player.stop()
            listener.stop()
            drain_keys()
            sound.bgm_active = False

    if aborted or not cal.deltas_ms:
        return None
    return save_mgr.set_rhythm_offset(cal.result_offset_ms())


def run_interactive(
    unlock_all_flag: bool = False,
    demo_chaos_flag: bool = False,
    enable_sensors_flag: bool = False,
) -> None:
    """Run the 30 FPS dual-clock Cyber Cat desktop companion."""
    save_mgr = SaveManager(DEFAULT_SAVE_PATH)
    if unlock_all_flag:
        save_mgr.unlock_all(persist=True)
    else:
        save_mgr.check_unlocks()
        save_mgr.save()

    bongo_on = bool(enable_sensors_flag or save_mgr.data.get("bongo_enabled", False))
    clipboard_on = bool(enable_sensors_flag or save_mgr.data.get("clipboard_enabled", False))

    sound = SoundEngine(muted=bool(save_mgr.data.get("muted", False)))
    monitor = SystemMonitor(sample_interval=0.35)
    pomodoro = PomodoroTimer(duration_seconds=25 * 60)
    dialogue = DialogueEngine()
    strike_mgr = StrikeManager(trigger_seconds=45.0, required_pets=3)
    chaos = ChaosEngine()
    fourth_wall = FourthWallManager(bongo_enabled=bongo_on, clipboard_enabled=clipboard_on)
    probe_worker = BackgroundProbeWorker(monitor, fourth_wall, poll_interval=0.35)
    diff_renderer = DirtyDiffRenderer()
    title_mgr = WindowTitleManager(min_interval=1.0)
    boss_ctrl = BossModeController()
    matrix_rain = MatrixRain()
    catnip = CatnipTracker(window_sec=5.0, duration_sec=8.0)
    thinking = ThinkingTheater()
    fsm = PetStateMachine()

    if demo_chaos_flag:
        chaos.trigger_kick_block(cpu_percent=75.0, count=2)
        chaos.trigger_perch_pomodoro(duration=8.0)
        dialogue.trigger("chaos_kick", hold_seconds=7.0)

    show_startup_banner(fast=False)
    sys.stdout.write("\x1b[?25l")
    sys.stdout.flush()

    minigame: FishMinigame | None = None
    last_rhythm_result: dict | None = None
    last_rhythm_new_record = False
    last_rhythm_track_id = "easy"

    prev_anim_state = "idle"
    frame_index = 0
    anim_accum = 0.0
    minigame_accum = 0.0
    boss_log_accum = 0.0

    next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
    last_auto_time = time.monotonic()
    last_interact_ts = time.monotonic()
    last_frame_ts = time.monotonic()
    last_save_ts = time.monotonic()
    last_overload_sfx_ts = 0.0
    last_high_apm_bubble_ts = 0.0
    feed_streak = 0
    last_feed_ts = 0.0
    pet_streak = 0
    last_pet_ts = 0.0
    bongo_display_paw = 0

    def trigger_action(anim: str, priority: PetState, loops: int = 2) -> None:
        nonlocal frame_index, anim_accum
        if fsm.trigger_timed(priority, anim, loops=loops):
            frame_index = 0
            anim_accum = 0.0

    def switch_game_submode(submode: str) -> None:
        if submode == "pet":
            if fsm.game_submode != "pet":
                fsm.exit_game_mode()
                diff_renderer.invalidate()
        elif fsm.enter_game_submode(submode, strike_mgr):
            diff_renderer.invalidate()

    def check_and_announce_unlocks() -> None:
        newly = save_mgr.check_unlocks()
        if newly:
            names = "、".join(SKINS[s]["name"] for s in newly)
            dialogue.trigger("unlock", hold_seconds=9.0, custom=f"解锁新皮肤：{names}！按 [C] 切换体验~")
            sound.play("gold_score")

    with HighResTimer(1):
        probe_worker.start()
        try:
            next_frame_ts = time.perf_counter() + MAIN_FRAME_DURATION
            while True:
                now = time.monotonic()
                dt = max(0.0, min(0.25, now - last_frame_ts))
                last_frame_ts = now
                save_mgr.add_companion_time(dt)

                if now - last_save_ts >= 30.0:
                    check_and_announce_unlocks()
                    save_mgr.save_async()
                    last_save_ts = now

                # Zero-blocking snapshot & event reads from daemon worker
                sys_info, fg_cat = probe_worker.get_snapshot()
                fw_events = probe_worker.drain_events()
                bongo_info = fourth_wall.poll_fast(now=now)
                keys = drain_keys()

                if pomodoro.update(now=now):
                    save_mgr.record_pomodoro()
                    sound.play("pomodoro_done")
                    dialogue.trigger("pomodoro_done", hold_seconds=10.0, now=now)
                    if fsm.state not in (PetState.BOSS_KEY, PetState.GAME_MODE) and not strike_mgr.on_strike:
                        trigger_action("celebrate", PetState.INTERACT_SPECIAL, loops=3)
                    check_and_announce_unlocks()
                    save_mgr.save_async()

                if fsm.state == PetState.BOSS_KEY:
                    boss_log_accum += dt
                    if boss_log_accum >= 0.25:
                        boss_log_accum = 0.0
                        print(boss_ctrl.next_line())
                    for key in keys:
                        if key == "x":
                            exit_info = fsm.exit_boss(sound, boss_ctrl, strike_mgr, catnip, now=now)
                            os.system("cls")
                            sys.stdout.write("\x1b[?25l")
                            sys.stdout.flush()
                            diff_renderer.invalidate()
                            frame_index = 0
                            anim_accum = 0.0
                            if exit_info["restored_strike"]:
                                dialogue.trigger("strike_start", hold_seconds=8.0, now=now)
                            else:
                                dialogue.set_bubble(
                                    "呼... 刚才老板走过去了吧？！差点连时序报告都背出来了！",
                                    hold_seconds=8.0,
                                    now=now,
                                )
                            title_mgr.maybe_emit(
                                title_mgr.build_title(
                                    fsm.anim_state,
                                    float(sys_info["cpu"]),
                                    pomodoro_active=pomodoro.active,
                                    pomodoro_str=pomodoro.formatted_remaining(now=now),
                                ),
                                now=now,
                                force=True,
                            )
                            break
                        elif key == "q":
                            raise KeyboardInterrupt
                    next_frame_ts = _pace_frame(next_frame_ts, MAIN_FRAME_DURATION)
                    continue

                if fsm.game_submode == "pet":
                    mouse_info = bongo_info.get("mouse", {})
                    catnip_now = catnip.is_active(now=now)
                    matrix_rain.step(dt)

                    if strike_mgr.update(
                        dt=dt,
                        is_overload=(sys_info["mood"] == "overload"),
                        seconds_since_interact=(now - last_interact_ts),
                    ):
                        thinking.cancel()
                        fsm.clear_timed()
                        sound.play("bomb")
                        dialogue.trigger("strike_start", hold_seconds=12.0, now=now)
                        frame_index = 0
                        anim_accum = 0.0

                    if mouse_info.get("dizzy_triggered") and not strike_mgr.on_strike:
                        sound.play("shock")
                        dialogue.set_bubble(
                            "别晃鼠标啦！天旋地转，本喵眼睛变成蚊香了 @_@",
                            hold_seconds=6.0,
                            now=now,
                        )
                        trigger_action("dizzy", PetState.INTERACT_SPECIAL, loops=3)

                    for food in fw_events["foods"]:
                        save_mgr.record_feed()
                        save_mgr.record_file_digested()
                        sound.play("gold_score")
                        dialogue.set_bubble(food["fortune_text"], hold_seconds=10.0, now=now)
                        if food.get("unlock_gemini"):
                            if save_mgr.unlock_gemini_skin():
                                dialogue.set_bubble(
                                    food["fortune_text"] + " 已解锁【哈吉米-双子星】皮肤！",
                                    hold_seconds=10.0,
                                    now=now,
                                )
                        if not strike_mgr.on_strike:
                            trigger_action("eat", PetState.INTERACT_SPECIAL, loops=2)
                        check_and_announce_unlocks()
                        save_mgr.save_async()

                    cb_ev = fw_events["clipboard"]
                    if cb_ev is not None and not strike_mgr.on_strike:
                        thinking.cancel()
                        if cb_ev["category"] == "error":
                            sound.play("overload")
                            dialogue.trigger(cb_ev["bubble_key"], hold_seconds=8.0, now=now)
                            trigger_action("firefighter", PetState.INTERACT_SPECIAL, loops=2)
                        elif cb_ev["category"] == "apology":
                            sound.play("shock")
                            dialogue.trigger(cb_ev["bubble_key"], hold_seconds=8.0, now=now)
                            trigger_action("apology", PetState.INTERACT_SPECIAL, loops=2)
                        elif cb_ev["category"] == "code":
                            sound.play("click")
                            dialogue.trigger(cb_ev["bubble_key"], hold_seconds=7.0, now=now)
                            trigger_action("tilt", PetState.FOURTH_WALL, loops=2)

                    win_ev = fw_events["window"]
                    if win_ev is not None and not strike_mgr.on_strike:
                        if win_ev.get("unlock_gemini") and save_mgr.unlock_gemini_skin():
                            sound.play("gold_score")
                            dialogue.set_bubble(
                                "*_* 同门认亲成功！解锁隐藏皮肤【哈吉米-双子星】！按 [C] 换装~",
                                hold_seconds=9.0,
                                now=now,
                            )
                            save_mgr.save_async()
                        elif fsm.state < PetState.INTERACT_SPECIAL:
                            dialogue.trigger(win_ev["bubble_key"], hold_seconds=7.0, now=now)
                        a_state = str(win_ev["action_state"])
                        if a_state in ("firefighter", "tilt", "gemini_kin", "jealous"):
                            trigger_action(
                                a_state,
                                PetState.FOURTH_WALL,
                                loops=1 if a_state != "jealous" else 2,
                            )

                    pwr_ev = fw_events["power_event"]
                    if pwr_ev == "unplugged":
                        sound.play("shock")
                        dialogue.trigger("power_unplugged", hold_seconds=8.0, now=now)
                        if not strike_mgr.on_strike:
                            trigger_action("power_shock", PetState.INTERACT_SPECIAL, loops=2)
                    elif pwr_ev == "plugged":
                        sound.play("click")
                        dialogue.trigger("power_plugged", hold_seconds=7.0, now=now)
                        if not strike_mgr.on_strike:
                            trigger_action("power_shock", PetState.INTERACT_SPECIAL, loops=1)

                    chaos_ev = chaos.step(
                        dt=dt,
                        idle_seconds=(now - last_interact_ts),
                        is_pet_mode=(fsm.game_submode == "pet" and not strike_mgr.on_strike),
                        cpu_percent=float(sys_info["cpu"]),
                        chaos_demo=demo_chaos_flag,
                    )
                    if chaos_ev is not None:
                        dialogue.trigger(chaos_ev, hold_seconds=7.0, now=now)

                    if thinking.active and not strike_mgr.on_strike:
                        step_msg = thinking.update(now=now)
                        if step_msg is not None:
                            if step_msg == "喵。":
                                sound.play("click")
                                dialogue.set_bubble("喵。", hold_seconds=6.0, now=now)
                                fsm.clear_timed()
                            else:
                                dialogue.set_bubble(step_msg, hold_seconds=2.0, now=now)
                    elif strike_mgr.on_strike:
                        thinking.cancel()

                    bongo_active = bool(bongo_info.get("active", False))
                    bongo_new_presses = int(bongo_info.get("new_presses", 0))
                    bongo_since_press = float(bongo_info.get("since_last_press", 999.0))
                    if bongo_info["enabled"] and bongo_new_presses > 0:
                        bongo_display_paw ^= 1
                        fsm.interrupt_idle_timed()

                    resolved_state, current_state = fsm.resolve(
                        on_strike=strike_mgr.on_strike,
                        is_overload=(sys_info["mood"] == "overload"),
                        mood=str(sys_info["mood"]),
                        pomodoro_active=pomodoro.active,
                        laser_active=bool(mouse_info.get("laser_active")),
                        dizzy_active=bool(mouse_info.get("dizzy_active")),
                        thinking_active=thinking.active,
                        bongo_active=bool(bongo_info["enabled"] and bongo_active),
                        high_apm=bool(bongo_info.get("high_apm")),
                    )

                    if current_state != prev_anim_state:
                        frame_index = 0
                        anim_accum = 0.0
                        prev_anim_state = current_state

                    if resolved_state == PetState.FOURTH_WALL and bongo_info.get("high_apm") and bongo_active:
                        if now - last_high_apm_bubble_ts >= 10.0:
                            dialogue.trigger("bongo_fast", hold_seconds=5.0, now=now)
                            last_high_apm_bubble_ts = now
                    elif resolved_state == PetState.OVERLOAD and (now - last_overload_sfx_ts >= 6.0):
                        sound.play("overload")
                        last_overload_sfx_ts = now

                    if resolved_state == PetState.BASE_IDLE and current_state == "idle" and fsm.timed_anim is None:
                        if now - last_auto_time >= next_auto_interval:
                            trigger_action(random.choice(AUTO_ACTIONS), PetState.BASE_IDLE, loops=2)
                            _, current_state = fsm.resolve(
                                on_strike=strike_mgr.on_strike,
                                is_overload=(sys_info["mood"] == "overload"),
                                mood=str(sys_info["mood"]),
                                pomodoro_active=pomodoro.active,
                                laser_active=bool(mouse_info.get("laser_active")),
                                dizzy_active=bool(mouse_info.get("dizzy_active")),
                                thinking_active=thinking.active,
                                bongo_active=bool(bongo_info["enabled"] and bongo_active),
                                high_apm=bool(bongo_info.get("high_apm")),
                            )
                            prev_anim_state = current_state
                            last_auto_time = now
                            next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)

                    dialogue.maybe_rotate(str(sys_info["mood"]), pomodoro.active, now=now)

                    skin_id = str(save_mgr.data["current_skin"])
                    frames = get_frames(skin_id, current_state)

                    # Zero-lag keystroke-driven animation sync for Bongo modes before rendering
                    if current_state == "bongo":
                        if bongo_since_press < 0.085:
                            frame_index = 2 if bongo_display_paw == 0 else 6
                        elif bongo_since_press < 0.165:
                            frame_index = 3 if bongo_display_paw == 0 else 7
                        else:
                            frame_index = 4 if bongo_display_paw == 0 else 8
                    elif current_state == "bongo_fast" and bongo_new_presses > 0:
                        frame_index = (frame_index + max(1, min(3, bongo_new_presses))) % len(frames)
                        anim_accum = 0.0

                    if frame_index >= len(frames):
                        frame_index = 0

                    gaze_off = (
                        int(mouse_info.get("gaze_offset", 0))
                        if current_state in ("idle", "slack", "coding", "pomodoro") and not catnip_now
                        else 0
                    )
                    matrix_on = (skin_id == "hacker") or (sys_info["mood"] == "coding")

                    fb = build_dashboard_framebuffer(
                        stage_lines=frames[frame_index],
                        stage_header=f"动作: {STATE_LABELS.get(current_state, current_state)}",
                        stage_color=get_state_color(current_state, skin_id, frame_index),
                        bubble_text=dialogue.current_text,
                        sys_info=sys_info,
                        pomodoro_str=pomodoro.formatted_remaining(now=now),
                        pomodoro_active=pomodoro.active,
                        save_mgr=save_mgr,
                        sound_muted=sound.muted,
                        mode="pet",
                        bongo_info=bongo_info,
                        chaos=chaos,
                        glitch_active=is_glitch_time(sys_info, demo_chaos=demo_chaos_flag),
                        frame_idx=frame_index,
                        foreground_cat=fg_cat,
                        on_strike=strike_mgr.on_strike,
                        gaze_offset=gaze_off,
                        laser_pos=mouse_info.get("laser_pos"),
                        catnip_active=catnip_now,
                        matrix_rain=matrix_rain,
                        matrix_active=matrix_on,
                        anim_time=now,
                    )
                    diff_renderer.flush(fb.render_lines())
                    title_mgr.maybe_emit(
                        title_mgr.build_title(
                            current_state,
                            float(sys_info["cpu"]),
                            pomodoro_active=pomodoro.active,
                            pomodoro_str=pomodoro.formatted_remaining(now=now),
                            catnip_active=catnip_now,
                            dizzy_active=bool(mouse_info.get("dizzy_active")),
                        ),
                        now=now,
                    )

                    # Decoupled 8-10 FPS sprite frame progression (Bongo modes are keystroke-synced)
                    if current_state == "bongo":
                        anim_accum = 0.0
                    elif current_state == "bongo_fast":
                        if bongo_since_press < 0.22:
                            sprite_step = 1.0 / 15.0
                            anim_accum += dt
                            while anim_accum >= sprite_step:
                                anim_accum -= sprite_step
                                frame_index = (frame_index + 1) % len(frames)
                        else:
                            anim_accum = 0.0
                    else:
                        sprite_step = 1.0 / get_anim_fps(current_state)
                        anim_accum += dt
                        while anim_accum >= sprite_step:
                            anim_accum -= sprite_step
                            frame_index += 1
                            if frame_index >= len(frames):
                                frame_index = 0
                                if fsm.on_animation_loop_complete(strike_mgr.on_strike):
                                    prev_anim_state = fsm.anim_state

                    # Non-blocking instant key handling
                    for key in keys:
                        last_interact_ts = now
                        if key == "f":
                            if not fsm.can_accept_feed(strike_mgr):
                                _, strike_msg = strike_mgr.handle_feed()
                                sound.play("bomb")
                                dialogue.set_bubble(strike_msg, hold_seconds=6.0, now=now)
                            else:
                                feed_streak = (feed_streak + 1) if (now - last_feed_ts <= 4.0) else 1
                                last_feed_ts = now
                                save_mgr.record_feed()
                                if catnip.record_feed(now=now):
                                    trigger_action("celebrate", PetState.INTERACT_SPECIAL, loops=3)
                                    sound.play("catnip")
                                    dialogue.set_bubble(
                                        "吸食赛博猫薄荷过量！进入 8 秒彩虹漂浮致幻态 (*w*)~*",
                                        hold_seconds=8.0,
                                        now=now,
                                    )
                                elif feed_streak >= 3:
                                    trigger_action(
                                        "celebrate" if feed_streak >= 5 else "eat",
                                        PetState.INTERACT_SPECIAL,
                                        loops=2,
                                    )
                                    sound.play("gold_score" if feed_streak >= 5 else "feed")
                                    dialogue.set_bubble(
                                        f"炫饭连击 x{feed_streak}！小鱼干吃到饱，赛博能量直接满格啦~",
                                        hold_seconds=6.0,
                                        now=now,
                                    )
                                else:
                                    trigger_action("eat", PetState.INTERACT_SPECIAL, loops=2)
                                    sound.play("feed")
                                    dialogue.trigger("eat", hold_seconds=6.0, now=now)
                                check_and_announce_unlocks()
                                save_mgr.save_async()
                                last_auto_time = now
                                next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                        elif key == "p":
                            if strike_mgr.on_strike:
                                recovered, _, msg = strike_mgr.handle_pet()
                                sound.play("gold_score" if recovered else "pet")
                                save_mgr.record_pet()
                                dialogue.set_bubble(msg, hold_seconds=7.0, now=now)
                                if recovered:
                                    save_mgr.record_strike_recovered()
                                    fsm.on_strike_recovered()
                                    trigger_action("celebrate", PetState.INTERACT_SPECIAL, loops=2)
                                    check_and_announce_unlocks()
                                save_mgr.save_async()
                            else:
                                pet_streak = (pet_streak + 1) if (now - last_pet_ts <= 4.0) else 1
                                last_pet_ts = now
                                save_mgr.record_pet()
                                if pet_streak >= 3:
                                    trigger_action(
                                        "celebrate" if pet_streak >= 5 else "pet",
                                        PetState.INTERACT_SPECIAL,
                                        loops=2,
                                    )
                                    sound.play("gold_score" if pet_streak >= 5 else "pet")
                                    dialogue.set_bubble(
                                        f"贴贴暴击 x{pet_streak}！猫猫呼噜引擎开启超频模式，好感度爆棚！",
                                        hold_seconds=6.0,
                                        now=now,
                                    )
                                else:
                                    trigger_action("pet", PetState.INTERACT_SPECIAL, loops=2)
                                    sound.play("pet")
                                    dialogue.trigger("pet", hold_seconds=6.0, now=now)
                                check_and_announce_unlocks()
                                save_mgr.save_async()
                                last_auto_time = now
                                next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                        elif key == "g":
                            if not fsm.can_enter_game(strike_mgr):
                                sound.play("bomb")
                                dialogue.trigger("strike_reject_feed", hold_seconds=5.0, now=now)
                            else:
                                switch_game_submode("game_menu")
                                sound.play("click")
                                dialogue.set_bubble("欢迎光临赛博游乐厅！选 [1] 接鱼干 或 [2] 4K 音游~", hold_seconds=10.0, now=now)
                                break
                        elif key == "r":
                            if strike_mgr.on_strike:
                                sound.play("bomb")
                                dialogue.trigger("strike_start", hold_seconds=5.0, now=now)
                            else:
                                if random.random() < 0.35:
                                    first_thought = thinking.start(now=now)
                                    trigger_action("thinking", PetState.INTERACT_SPECIAL, loops=0)
                                    dialogue.set_bubble(first_thought, hold_seconds=2.0, now=now)
                                else:
                                    thinking.cancel()
                                    special_pool = ["easter_egg"] + AUTO_ACTIONS
                                    candidates = [a for a in special_pool if a != current_state]
                                    chosen = random.choice(candidates)
                                    if chosen == "easter_egg":
                                        trigger_action("easter_egg", PetState.INTERACT_SPECIAL, loops=1)
                                        dialogue.trigger("easter_egg", hold_seconds=7.0, now=now)
                                    else:
                                        trigger_action(chosen, PetState.BASE_IDLE, loops=2)
                                        special_bubbles = {
                                            "butterfly": "快看！终端里飞进一只像素蝴蝶，本喵扑过去啦！",
                                            "knead": "进入柔软踩奶模式... 左右交替踩出电子节拍~",
                                            "tilt": "歪头疑惑：主人这行代码为什么能跑通来着？",
                                            "doze": "小鸡啄米打盹中... 哎呀差点栽进键盘里！",
                                        }
                                        dialogue.set_bubble(special_bubbles[chosen], hold_seconds=6.0, now=now)
                                sound.play("click")
                                last_auto_time = now
                                next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                        elif key == "t":
                            started = pomodoro.toggle(now=now)
                            sound.play("click")
                            if started:
                                dialogue.trigger("pomodoro_start", hold_seconds=7.0, now=now)
                                fsm.clear_timed()
                            else:
                                dialogue.set_bubble("番茄钟已取消，先喘口气吧~", hold_seconds=5.0, now=now)
                                fsm.clear_timed()
                        elif key == "c":
                            next_skin = save_mgr.cycle_skin()
                            save_mgr.save_async()
                            sound.play("click")
                            s_meta = get_skin_meta(next_skin)
                            dialogue.trigger(
                                "skin_switch",
                                hold_seconds=6.0,
                                custom=f"已切换为【{s_meta['name']}】：{s_meta['tagline']}",
                                now=now,
                            )
                        elif key == "b":
                            bongo_now = fourth_wall.bongo.toggle()
                            save_mgr.data["bongo_enabled"] = bongo_now
                            save_mgr.save_async()
                            sound.play("click")
                            if bongo_now:
                                dialogue.trigger("bongo_on", hold_seconds=6.0, now=now)
                            else:
                                dialogue.set_bubble("Bongo Cat 模式已关闭~", hold_seconds=4.0, now=now)
                        elif key == "m":
                            muted_now = sound.toggle_mute()
                            save_mgr.data["muted"] = muted_now
                            save_mgr.save_async()
                            if not muted_now:
                                sound.play("click")
                            dialogue.set_bubble(
                                "音效已静音，安静陪伴中~" if muted_now else "8-bit 音效已重新开启！",
                                hold_seconds=4.0,
                                now=now,
                            )
                        elif key == "x":
                            boss_title = fsm.enter_boss(
                                sound, boss_ctrl, strike_mgr, thinking, catnip, now=now
                            )
                            diff_renderer.invalidate()
                            os.system("cls")
                            sys.stdout.write("\x1b[?25h")
                            sys.stdout.flush()
                            title_mgr.maybe_emit(boss_title, now=now, force=True)
                            print("PS C:\\workspace\\release> .\\build_release.ps1 -Config x64")
                            break
                        elif key == "q":
                            raise KeyboardInterrupt

                elif fsm.game_submode == "game_menu":
                    fb = build_dashboard_framebuffer(
                        stage_lines=render_game_selector_lines(),
                        stage_header="游乐厅: 请选择玩法",
                        stage_color="\033[96m",
                        bubble_text=dialogue.current_text,
                        sys_info=sys_info,
                        pomodoro_str=pomodoro.formatted_remaining(now=now),
                        pomodoro_active=pomodoro.active,
                        save_mgr=save_mgr,
                        sound_muted=sound.muted,
                        mode="game_menu",
                        bongo_info=bongo_info,
                        foreground_cat=fg_cat,
                    )
                    diff_renderer.flush(fb.render_lines())

                    for key in keys:
                        if key == "1":
                            switch_game_submode("minigame")
                            minigame = FishMinigame()
                            minigame_accum = 0.0
                            sound.play("click")
                            dialogue.trigger("minigame_guide", hold_seconds=20.0, now=now)
                            break
                        elif key == "2":
                            switch_game_submode("rhythm_menu")
                            sound.play("click")
                            dialogue.set_bubble("4K 赛博音游！D/F/J/K 下落打击，[C] 可测硬件延迟~", hold_seconds=10.0, now=now)
                            break
                        elif key in ("q", "ESC"):
                            switch_game_submode("pet")
                            sound.play("click")
                            break

                elif fsm.game_submode == "rhythm_menu":
                    fb = build_dashboard_framebuffer(
                        stage_lines=render_song_menu_lines(save_mgr),
                        stage_header="4K 音游: 选择曲目",
                        stage_color="\033[95m",
                        bubble_text=dialogue.current_text,
                        sys_info=sys_info,
                        pomodoro_str=pomodoro.formatted_remaining(now=now),
                        pomodoro_active=pomodoro.active,
                        save_mgr=save_mgr,
                        sound_muted=sound.muted,
                        mode="rhythm_menu",
                        bongo_info=bongo_info,
                        foreground_cat=fg_cat,
                    )
                    diff_renderer.flush(fb.render_lines())

                    for key in keys:
                        if key in ("1", "2", "3"):
                            tid = TRACK_ORDER[int(key) - 1]
                            last_rhythm_track_id = tid
                            diff_renderer.invalidate()
                            res, aborted = _run_rhythm_session(
                                tid, save_mgr, sound, monitor, pomodoro, dialogue, fourth_wall
                            )
                            diff_renderer.invalidate()
                            last_interact_ts = time.monotonic()
                            next_frame_ts = time.perf_counter() + MAIN_FRAME_DURATION
                            if aborted or res is None:
                                dialogue.set_bubble("已中断演奏，返回选歌菜单~", hold_seconds=5.0, now=last_interact_ts)
                                switch_game_submode("rhythm_menu")
                            else:
                                meta = save_mgr.record_rhythm_result(tid, int(res["score"]), bool(res["full_combo"]))
                                save_mgr.save_async()
                                last_rhythm_result = res
                                last_rhythm_new_record = meta["is_new_record"]
                                if meta["is_first_fc"]:
                                    dialogue.trigger("rhythm_fc_first", hold_seconds=10.0, now=last_interact_ts)
                                    sound.play("gold_score")
                                else:
                                    dialogue.trigger("rhythm_finish", hold_seconds=7.0, now=last_interact_ts)
                                    sound.play("score")
                                switch_game_submode("rhythm_result")
                            break
                        elif key == "c":
                            diff_renderer.invalidate()
                            new_off = _run_calibration_session(
                                save_mgr, sound, monitor, pomodoro, dialogue, fourth_wall
                            )
                            diff_renderer.invalidate()
                            last_interact_ts = time.monotonic()
                            next_frame_ts = time.perf_counter() + MAIN_FRAME_DURATION
                            if new_off is not None:
                                save_mgr.save_async()
                                sound.play("click")
                                dialogue.trigger(
                                    "rhythm_calib_done",
                                    hold_seconds=7.0,
                                    custom=f"校准完成！音频偏移已保存为 {new_off:+d} ms~",
                                    now=last_interact_ts,
                                )
                            else:
                                dialogue.set_bubble("已取消延迟校准~", hold_seconds=4.0, now=last_interact_ts)
                            break
                        elif key == "m":
                            muted_now = sound.toggle_mute()
                            save_mgr.data["muted"] = muted_now
                            save_mgr.save_async()
                        elif key in ("q", "ESC"):
                            switch_game_submode("game_menu")
                            sound.play("click")
                            break

                elif fsm.game_submode == "rhythm_result":
                    assert last_rhythm_result is not None
                    fb = build_dashboard_framebuffer(
                        stage_lines=render_result_stage_lines(last_rhythm_result, last_rhythm_new_record),
                        stage_header="4K 音游: 结算战报",
                        stage_color="\033[93m" if last_rhythm_result["full_combo"] else "\033[96m",
                        bubble_text=dialogue.current_text,
                        sys_info=sys_info,
                        pomodoro_str=pomodoro.formatted_remaining(now=now),
                        pomodoro_active=pomodoro.active,
                        save_mgr=save_mgr,
                        sound_muted=sound.muted,
                        mode="rhythm_result",
                        bongo_info=bongo_info,
                        foreground_cat=fg_cat,
                    )
                    diff_renderer.flush(fb.render_lines())

                    for key in keys:
                        if key == "r":
                            diff_renderer.invalidate()
                            res, aborted = _run_rhythm_session(
                                last_rhythm_track_id, save_mgr, sound, monitor, pomodoro, dialogue, fourth_wall
                            )
                            diff_renderer.invalidate()
                            last_interact_ts = time.monotonic()
                            next_frame_ts = time.perf_counter() + MAIN_FRAME_DURATION
                            if aborted or res is None:
                                switch_game_submode("rhythm_menu")
                            else:
                                meta = save_mgr.record_rhythm_result(
                                    last_rhythm_track_id, int(res["score"]), bool(res["full_combo"])
                                )
                                save_mgr.save_async()
                                last_rhythm_result = res
                                last_rhythm_new_record = meta["is_new_record"]
                            break
                        elif key in ("q", "ESC"):
                            switch_game_submode("rhythm_menu")
                            sound.play("click")
                            break
                        elif key == "m":
                            muted_now = sound.toggle_mute()
                            save_mgr.data["muted"] = muted_now
                            save_mgr.save_async()

                else:
                    # Minigame mode (30 FPS smooth paddle + 8 Hz falling step)
                    assert minigame is not None
                    exit_game = False
                    for key in keys:
                        if key in ("a", "LEFT"):
                            minigame.handle_action("left")
                        elif key in ("d", "RIGHT"):
                            minigame.handle_action("right")
                        elif key == "m":
                            muted_now = sound.toggle_mute()
                            save_mgr.data["muted"] = muted_now
                            save_mgr.save_async()
                        elif key in ("q", "ESC"):
                            exit_game = True

                    if not exit_game:
                        minigame_accum += dt
                        while minigame_accum >= 0.125:
                            minigame_accum -= 0.125
                            sfx_events = minigame.step(action=None, dt=0.125)
                            for sfx in sfx_events:
                                sound.play(sfx)

                    fb = build_dashboard_framebuffer(
                        stage_lines=minigame.render_lines(),
                        stage_header="街机模式: 终端接小鱼干",
                        stage_color="\033[96m",
                        bubble_text=dialogue.current_text,
                        sys_info=sys_info,
                        pomodoro_str=pomodoro.formatted_remaining(now=now),
                        pomodoro_active=pomodoro.active,
                        save_mgr=save_mgr,
                        sound_muted=sound.muted,
                        mode="minigame",
                        bongo_info=bongo_info,
                        chaos=None,
                        glitch_active=False,
                        frame_idx=0,
                        foreground_cat=fg_cat,
                    )
                    diff_renderer.flush(fb.render_lines())

                    if exit_game or minigame.finished:
                        res = minigame.get_result()
                        final_score = int(res["score"])
                        is_new = save_mgr.record_score(final_score)
                        check_and_announce_unlocks()
                        save_mgr.save_async()

                        sound.play("gold_score" if final_score >= 100 else "score")
                        record_tag = " 【新纪录!】" if is_new else ""
                        dialogue.trigger(
                            "minigame_end",
                            hold_seconds=8.0,
                            custom=(
                                f"接鱼结束! 得分 {final_score}{record_tag} "
                                f"(鱼干{res['fish_caught']} 罐头{res['gold_caught']} 炸弹{res['bombs_hit']})"
                            ),
                            now=now,
                        )
                        switch_game_submode("pet")
                        minigame = None
                        trigger_action("celebrate", PetState.INTERACT_SPECIAL, loops=2)
                        last_auto_time = now
                        last_interact_ts = now

                next_frame_ts = _pace_frame(next_frame_ts, MAIN_FRAME_DURATION)

        except KeyboardInterrupt:
            check_and_announce_unlocks()
            save_mgr.flush_pending()
            save_mgr.save()
            show_goodbye(str(save_mgr.data["current_skin"]), sound)
        finally:
            probe_worker.stop()
            save_mgr.flush_pending()
            sys.stdout.write("\x1b[?25h")
            sys.stdout.flush()
            title_mgr.restore_default()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="cyber-pet",
        description="Cyber Cat - 终端 ASCII 赛博猫桌面宠物",
    )
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--unlock-all", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--demo-chaos", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--enable-sensors", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    setup_terminal()
    args = parse_args(argv)
    if args.self_test:
        return run_self_test(
            unlock_all_flag=args.unlock_all,
            demo_chaos_flag=args.demo_chaos,
        )
    run_interactive(
        unlock_all_flag=args.unlock_all,
        demo_chaos_flag=args.demo_chaos,
        enable_sensors_flag=args.enable_sensors,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
