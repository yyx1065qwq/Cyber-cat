"""Zero-dependency 8-bit chiptune sound synthesizer & winmm waveOut low-latency player."""

from __future__ import annotations

import ctypes
import io
import math
import os
import struct
import time
import wave
from typing import Any

try:
    import winsound
except ImportError:  # Non-Windows fallback
    winsound = None  # type: ignore[assignment]

SAMPLE_RATE = 22050
MAX_AMP = 28000
WAVE_MAPPER = 0xFFFFFFFF
WAVE_FORMAT_PCM = 1
TIME_BYTES = 0x0004
CALLBACK_NULL = 0x00000000

NoteSpec = tuple[float, float, str, float]
ChartNote = tuple[float, int, float]  # (beat, lane, freq_hz)

# ---------------------------------------------------------------------------
# 64-bit safe Win32 winmm.dll bindings
# ---------------------------------------------------------------------------
if os.name == "nt":
    _winmm = ctypes.WinDLL("winmm", use_last_error=True)

    class WAVEFORMATEX(ctypes.Structure):
        _fields_ = [
            ("wFormatTag", ctypes.c_uint16),
            ("nChannels", ctypes.c_uint16),
            ("nSamplesPerSec", ctypes.c_uint32),
            ("nAvgBytesPerSec", ctypes.c_uint32),
            ("nBlockAlign", ctypes.c_uint16),
            ("wBitsPerSample", ctypes.c_uint16),
            ("cbSize", ctypes.c_uint16),
        ]

    class WAVEHDR(ctypes.Structure):
        _fields_ = [
            ("lpData", ctypes.c_void_p),
            ("dwBufferLength", ctypes.c_uint32),
            ("dwBytesRecorded", ctypes.c_uint32),
            ("dwUser", ctypes.c_size_t),
            ("dwFlags", ctypes.c_uint32),
            ("dwLoops", ctypes.c_uint32),
            ("lpNext", ctypes.c_void_p),
            ("reserved", ctypes.c_size_t),
        ]

    class _MMTIME_U(ctypes.Union):
        _fields_ = [
            ("ms", ctypes.c_uint32),
            ("sample", ctypes.c_uint32),
            ("cb", ctypes.c_uint32),
            ("ticks", ctypes.c_uint32),
            ("raw", ctypes.c_uint8 * 8),
        ]

    class MMTIME(ctypes.Structure):
        _fields_ = [
            ("wType", ctypes.c_uint32),
            ("u", _MMTIME_U),
        ]

    _winmm.timeBeginPeriod.argtypes = [ctypes.c_uint32]
    _winmm.timeBeginPeriod.restype = ctypes.c_uint32

    _winmm.timeEndPeriod.argtypes = [ctypes.c_uint32]
    _winmm.timeEndPeriod.restype = ctypes.c_uint32

    _winmm.waveOutOpen.argtypes = [
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_uint32,
        ctypes.POINTER(WAVEFORMATEX),
        ctypes.c_size_t,
        ctypes.c_size_t,
        ctypes.c_uint32,
    ]
    _winmm.waveOutOpen.restype = ctypes.c_uint32

    _winmm.waveOutPrepareHeader.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(WAVEHDR),
        ctypes.c_uint32,
    ]
    _winmm.waveOutPrepareHeader.restype = ctypes.c_uint32

    _winmm.waveOutWrite.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(WAVEHDR),
        ctypes.c_uint32,
    ]
    _winmm.waveOutWrite.restype = ctypes.c_uint32

    _winmm.waveOutGetPosition.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(MMTIME),
        ctypes.c_uint32,
    ]
    _winmm.waveOutGetPosition.restype = ctypes.c_uint32

    _winmm.waveOutReset.argtypes = [ctypes.c_void_p]
    _winmm.waveOutReset.restype = ctypes.c_uint32

    _winmm.waveOutUnprepareHeader.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(WAVEHDR),
        ctypes.c_uint32,
    ]
    _winmm.waveOutUnprepareHeader.restype = ctypes.c_uint32

    _winmm.waveOutClose.argtypes = [ctypes.c_void_p]
    _winmm.waveOutClose.restype = ctypes.c_uint32

    _winmm.waveOutSetVolume.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _winmm.waveOutSetVolume.restype = ctypes.c_uint32
else:
    _winmm = None


class HighResTimer:
    """Context manager pairing winmm.timeBeginPeriod(1) and timeEndPeriod(1)."""

    def __init__(self, period_ms: int = 1) -> None:
        self.period_ms = max(1, int(period_ms))
        self.active = False

    def __enter__(self) -> HighResTimer:
        if _winmm is not None:
            try:
                if _winmm.timeBeginPeriod(self.period_ms) == 0:
                    self.active = True
            except Exception:
                self.active = False
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.active and _winmm is not None:
            try:
                _winmm.timeEndPeriod(self.period_ms)
            except Exception:
                pass
            self.active = False


def beat_to_sec(beat: float, bpm: float, lead_in_sec: float = 1.5) -> float:
    """Shared beat-to-second conversion used by both chart rendering and WAV synthesis."""
    return float(lead_in_sec) + float(beat) * (60.0 / float(bpm))


def _render_sample(phase: float, waveform: str) -> float:
    """Return normalized sample in [-1.0, 1.0] for phase in [0.0, 1.0)."""
    if waveform == "square":
        return 1.0 if phase < 0.5 else -1.0
    if waveform == "pulse25":
        return 1.0 if phase < 0.25 else -1.0
    if waveform == "triangle":
        return 1.0 - 4.0 * abs(phase - 0.5)
    return 0.0


def synthesize_sequence(notes: list[NoteSpec], sample_rate: int = SAMPLE_RATE) -> bytes:
    """Synthesize a sequence of (freq_hz, duration_s, waveform, volume) into WAV bytes."""
    pcm_samples: list[int] = []
    attack_samples = max(1, int(0.005 * sample_rate))
    release_samples = max(1, int(0.015 * sample_rate))

    for freq, duration, waveform, volume in notes:
        total = max(1, int(duration * sample_rate))
        vol = max(0.0, min(1.0, volume))
        for i in range(total):
            if freq <= 0.0 or waveform == "silence":
                pcm_samples.append(0)
                continue

            phase = (i * freq / sample_rate) % 1.0
            raw = _render_sample(phase, waveform)

            env = 1.0
            if i < attack_samples:
                env = i / attack_samples
            elif total - i <= release_samples:
                env = (total - i) / release_samples

            val = int(raw * env * vol * MAX_AMP)
            if val > 32767:
                val = 32767
            elif val < -32768:
                val = -32768
            pcm_samples.append(val)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(pcm_samples)}h", *pcm_samples))
    return buf.getvalue()


def _mix_tone(
    mix: list[float],
    start_sample: int,
    length_samples: int,
    freq: float,
    waveform: str,
    volume: float,
    sample_rate: int,
    attack_s: float = 0.006,
    release_s: float = 0.035,
) -> None:
    """Additively mix a shaped 8-bit tone into `mix` in-place."""
    if freq <= 0.0 or length_samples <= 0:
        return
    total_len = len(mix)
    end_sample = min(total_len, start_sample + length_samples)
    if start_sample >= total_len or end_sample <= 0:
        return

    att = max(1, int(attack_s * sample_rate))
    rel = max(1, int(release_s * sample_rate))
    step = freq / sample_rate
    begin = max(0, start_sample)

    if waveform == "square":
        for idx in range(begin, end_sample):
            local = idx - start_sample
            phase = (local * step) % 1.0
            raw = 1.0 if phase < 0.5 else -1.0
            env = 1.0
            if local < att:
                env = local / att
            elif length_samples - local <= rel:
                env = max(0.0, (length_samples - local) / rel)
            mix[idx] += raw * env * volume
    elif waveform == "pulse25":
        for idx in range(begin, end_sample):
            local = idx - start_sample
            phase = (local * step) % 1.0
            raw = 1.0 if phase < 0.25 else -1.0
            env = 1.0
            if local < att:
                env = local / att
            elif length_samples - local <= rel:
                env = max(0.0, (length_samples - local) / rel)
            mix[idx] += raw * env * volume
    else:  # triangle
        for idx in range(begin, end_sample):
            local = idx - start_sample
            phase = (local * step) % 1.0
            raw = 1.0 - 4.0 * abs(phase - 0.5)
            env = 1.0
            if local < att:
                env = local / att
            elif length_samples - local <= rel:
                env = max(0.0, (length_samples - local) / rel)
            mix[idx] += raw * env * volume


def synthesize_track(
    notes: list[ChartNote],
    bpm: float,
    lead_in_sec: float = 1.5,
    tail_sec: float = 1.2,
    sample_rate: int = SAMPLE_RATE,
) -> bytes:
    """Synthesize a complete 4K chart into WAV bytes with square lead + triangle bass."""
    if not notes:
        return synthesize_sequence([(0.0, 1.0, "silence", 0.0)], sample_rate=sample_rate)

    max_beat = max(float(n[0]) for n in notes)
    total_sec = beat_to_sec(max_beat, bpm, lead_in_sec) + tail_sec
    total_samples = max(1, int(total_sec * sample_rate))
    mix = [0.0] * total_samples

    beat_dur = 60.0 / float(bpm)
    note_dur = min(0.24, max(0.11, beat_dur * 0.48))
    note_samples = int(note_dur * sample_rate)
    bass_samples = int(min(0.32, beat_dur * 0.72) * sample_rate)
    kick_samples = int(0.055 * sample_rate)

    # 1. Lead melody (pulse25 / square) for every chart note
    for beat, lane, freq_hz in notes:
        t_sec = beat_to_sec(beat, bpm, lead_in_sec)
        s_idx = int(round(t_sec * sample_rate))
        wf = "pulse25" if (lane % 2 == 0) else "square"
        _mix_tone(mix, s_idx, note_samples, float(freq_hz), wf, 0.28, sample_rate)

    # 2. Triangle bass accompaniment anchored to beat grid
    notes_by_beat: dict[int, float] = {}
    for beat, _, freq_hz in notes:
        b_int = int(round(beat))
        if b_int not in notes_by_beat and freq_hz > 0:
            notes_by_beat[b_int] = float(freq_hz)

    last_bass = 130.81  # C3
    for b_int in range(0, int(math.ceil(max_beat)) + 1):
        t_sec = beat_to_sec(float(b_int), bpm, lead_in_sec)
        s_idx = int(round(t_sec * sample_rate))
        if b_int in notes_by_beat:
            bass_freq = max(73.42, notes_by_beat[b_int] * 0.25)
            last_bass = bass_freq
        else:
            bass_freq = last_bass
        _mix_tone(mix, s_idx, bass_samples, bass_freq, "triangle", 0.26, sample_rate, attack_s=0.008, release_s=0.06)

        # Subtle low pulse click on every beat (stronger on lead-in & downbeats)
        tick_freq = 160.0 if (b_int % 4 == 0) else 110.0
        _mix_tone(mix, s_idx, kick_samples, tick_freq, "triangle", 0.14, sample_rate, attack_s=0.002, release_s=0.03)

    # Lead-in countdown ticks at -2, -1 beats (if lead_in_sec >= 1.0)
    for pre_beat in (-2.0, -1.0):
        t_sec = beat_to_sec(pre_beat, bpm, lead_in_sec)
        if t_sec >= 0.05:
            _mix_tone(mix, int(round(t_sec * sample_rate)), int(0.04 * sample_rate), 660.0, "square", 0.20, sample_rate)

    pcm_vals = [
        int(max(-1.0, min(1.0, sample)) * MAX_AMP)
        for sample in mix
    ]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(pcm_vals)}h", *pcm_vals))
    return buf.getvalue()


def synthesize_metronome(
    beats: int = 8,
    bpm: float = 120.0,
    lead_in_sec: float = 0.5,
    sample_rate: int = SAMPLE_RATE,
) -> tuple[bytes, list[float]]:
    """Synthesize an 8-beat metronome WAV and return (wav_bytes, target_beat_secs)."""
    beat_dur = 60.0 / float(bpm)
    total_sec = lead_in_sec + beats * beat_dur + 0.8
    mix = [0.0] * max(1, int(total_sec * sample_rate))
    targets: list[float] = []
    click_len = int(0.055 * sample_rate)

    for idx in range(beats):
        t_sec = lead_in_sec + idx * beat_dur
        targets.append(t_sec)
        freq = 1046.5 if (idx % 4 == 0) else 783.99
        _mix_tone(
            mix,
            int(round(t_sec * sample_rate)),
            click_len,
            freq,
            "square",
            0.38,
            sample_rate,
            attack_s=0.002,
            release_s=0.03,
        )

    pcm_vals = [int(max(-1.0, min(1.0, s)) * MAX_AMP) for s in mix]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(pcm_vals)}h", *pcm_vals))
    return buf.getvalue(), targets


EFFECT_RECIPES: dict[str, list[NoteSpec]] = {
    # 喂食上升音 (C5 - E5 - G5 - C6)
    "feed": [
        (523.25, 0.06, "square", 0.35),
        (659.25, 0.06, "square", 0.35),
        (783.99, 0.06, "square", 0.38),
        (1046.50, 0.12, "square", 0.40),
    ],
    # 抚摸呼噜低频脉冲 (低频三角波脉冲)
    "pet": [
        (95.0, 0.09, "triangle", 0.48),
        (0.0, 0.03, "silence", 0.0),
        (110.0, 0.09, "triangle", 0.48),
        (0.0, 0.03, "silence", 0.0),
        (98.0, 0.11, "triangle", 0.45),
    ],
    # 过载警报双音
    "overload": [
        (880.0, 0.08, "square", 0.36),
        (660.0, 0.08, "square", 0.36),
        (880.0, 0.08, "square", 0.36),
        (660.0, 0.08, "square", 0.36),
    ],
    # 接鱼得分音
    "score": [
        (987.77, 0.05, "square", 0.34),
        (1318.51, 0.09, "square", 0.38),
    ],
    # 黄金罐头高分音
    "gold_score": [
        (659.25, 0.05, "square", 0.35),
        (783.99, 0.05, "square", 0.35),
        (987.77, 0.05, "square", 0.38),
        (1318.51, 0.12, "square", 0.42),
    ],
    # 炸弹扣分音
    "bomb": [
        (220.0, 0.07, "square", 0.38),
        (146.83, 0.08, "square", 0.36),
        (98.0, 0.12, "triangle", 0.45),
    ],
    # 番茄钟结束旋律
    "pomodoro_done": [
        (523.25, 0.08, "square", 0.35),
        (659.25, 0.08, "square", 0.35),
        (783.99, 0.08, "square", 0.35),
        (1046.50, 0.14, "square", 0.40),
        (783.99, 0.08, "triangle", 0.38),
        (1046.50, 0.22, "square", 0.42),
    ],
    # 告别下行音
    "bye": [
        (783.99, 0.09, "triangle", 0.36),
        (659.25, 0.09, "triangle", 0.36),
        (587.33, 0.09, "triangle", 0.34),
        (523.25, 0.18, "triangle", 0.32),
    ],
    # 电源插拔炸毛电火花音
    "shock": [
        (1200.0, 0.04, "pulse25", 0.32),
        (420.0, 0.05, "square", 0.35),
        (960.0, 0.06, "pulse25", 0.32),
    ],
    # 轻量 UI 切换音
    "click": [
        (880.0, 0.035, "triangle", 0.28),
    ],
    # 赛博猫薄荷致幻迷幻琶音 (梦境扫频)
    "catnip": [
        (523.25, 0.06, "triangle", 0.36),
        (659.25, 0.06, "square", 0.30),
        (830.61, 0.06, "triangle", 0.38),
        (987.77, 0.06, "square", 0.32),
        (1174.66, 0.08, "triangle", 0.40),
        (987.77, 0.06, "pulse25", 0.30),
        (830.61, 0.06, "triangle", 0.36),
        (1046.50, 0.16, "triangle", 0.42),
    ],
}


class SoundEngine:
    """In-memory 8-bit chiptune audio player with mute & BGM-lock support."""

    def __init__(self, muted: bool = False) -> None:
        self._muted = bool(muted)
        self.bgm_active = False
        # Keep strong references to all synthesized WAV buffers for SND_MEMORY | SND_ASYNC.
        self._cache: dict[str, bytes] = {
            name: synthesize_sequence(recipe)
            for name, recipe in EFFECT_RECIPES.items()
        }

    @property
    def muted(self) -> bool:
        return self._muted

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        if self._muted and not self.bgm_active:
            self.stop()

    def toggle_mute(self) -> bool:
        self.set_muted(not self._muted)
        return self._muted

    def get_wav_bytes(self, effect_name: str) -> bytes:
        return self._cache.get(effect_name, b"")

    def stop(self) -> None:
        if winsound is None:
            return
        try:
            winsound.PlaySound(None, 0)
        except Exception:
            pass

    def play(self, effect_name: str, sync: bool = False) -> bool:
        """Play a pre-synthesized in-memory WAV sound asynchronously (or sync)."""
        if self._muted or self.bgm_active or winsound is None:
            return False
        data = self._cache.get(effect_name)
        if not data:
            return False
        flags = winsound.SND_MEMORY | (winsound.SND_SYNC if sync else winsound.SND_ASYNC)
        try:
            winsound.PlaySound(data, flags)
            return True
        except Exception:
            return False

    def verify_all(self) -> dict[str, int]:
        """Validate all generated WAV buffers and return {effect: byte_length}."""
        summary: dict[str, int] = {}
        for name, data in self._cache.items():
            if len(data) <= 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
                raise ValueError(f"Invalid WAV buffer generated for effect '{name}'")
            summary[name] = len(data)
        return summary


class WaveOutPlayer:
    """Low-latency winmm.dll waveOut player using TIME_BYTES as master audio clock."""

    def __init__(self) -> None:
        self.backend = "none"
        self._hwo: ctypes.c_void_p | None = None
        self._hdr: Any = None
        self._pcm_buf: Any = None
        self._prepared = False
        self._avg_bytes_per_sec = float(SAMPLE_RATE * 2)
        self._total_duration_sec = 0.0
        self._muted = False
        self._start_perf = 0.0
        self._max_reported_sec = 0.0
        self._wav_bytes = b""

    @property
    def is_playing(self) -> bool:
        return self.backend != "none"

    @property
    def total_duration_sec(self) -> float:
        return self._total_duration_sec

    @staticmethod
    def _parse_wav(wav_bytes: bytes) -> tuple[int, int, int, bytes]:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            pcm = wf.readframes(wf.getnframes())
        return channels, sampwidth, framerate, pcm

    def play(self, wav_bytes: bytes, muted: bool = False) -> str:
        """Start playback via winmm waveOut, falling back to winsound + perf_counter."""
        self.stop()
        self._muted = bool(muted)
        self._wav_bytes = wav_bytes
        self._max_reported_sec = 0.0

        channels, sampwidth, framerate, pcm = self._parse_wav(wav_bytes)
        block_align = channels * sampwidth
        avg_bytes = framerate * block_align
        self._avg_bytes_per_sec = float(max(1, avg_bytes))
        self._total_duration_sec = len(pcm) / self._avg_bytes_per_sec

        if _winmm is not None and len(pcm) > 0:
            try:
                wfx = WAVEFORMATEX(
                    wFormatTag=WAVE_FORMAT_PCM,
                    nChannels=channels,
                    nSamplesPerSec=framerate,
                    nAvgBytesPerSec=avg_bytes,
                    nBlockAlign=block_align,
                    wBitsPerSample=sampwidth * 8,
                    cbSize=0,
                )
                hwo = ctypes.c_void_p()
                res = _winmm.waveOutOpen(
                    ctypes.byref(hwo),
                    WAVE_MAPPER,
                    ctypes.byref(wfx),
                    0,
                    0,
                    CALLBACK_NULL,
                )
                if res != 0 or not hwo.value:
                    raise RuntimeError(f"waveOutOpen failed: {res}")

                self._hwo = hwo
                self._pcm_buf = ctypes.create_string_buffer(pcm, len(pcm))
                self._hdr = WAVEHDR(
                    lpData=ctypes.cast(self._pcm_buf, ctypes.c_void_p),
                    dwBufferLength=len(pcm),
                    dwBytesRecorded=0,
                    dwUser=0,
                    dwFlags=0,
                    dwLoops=0,
                    lpNext=None,
                    reserved=0,
                )

                _winmm.waveOutSetVolume(self._hwo, 0x00000000 if self._muted else 0xFFFFFFFF)

                res = _winmm.waveOutPrepareHeader(
                    self._hwo,
                    ctypes.byref(self._hdr),
                    ctypes.sizeof(WAVEHDR),
                )
                if res != 0:
                    raise RuntimeError(f"waveOutPrepareHeader failed: {res}")
                self._prepared = True

                res = _winmm.waveOutWrite(
                    self._hwo,
                    ctypes.byref(self._hdr),
                    ctypes.sizeof(WAVEHDR),
                )
                if res != 0:
                    raise RuntimeError(f"waveOutWrite failed: {res}")

                self.backend = "waveout"
                self._start_perf = time.perf_counter()
                return self.backend
            except Exception:
                self.stop()

        # Graceful fallback: winsound + perf_counter
        self.backend = "winsound_fallback"
        self._start_perf = time.perf_counter()
        if not self._muted and winsound is not None:
            try:
                winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
            except Exception:
                pass
        return self.backend

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        if self.backend == "waveout" and _winmm is not None and self._hwo:
            try:
                _winmm.waveOutSetVolume(self._hwo, 0x00000000 if self._muted else 0xFFFFFFFF)
            except Exception:
                pass
        elif self.backend == "winsound_fallback" and winsound is not None:
            if self._muted:
                try:
                    winsound.PlaySound(None, 0)
                except Exception:
                    pass

    def get_position_sec(self) -> float:
        """Return authoritative elapsed audio playback position in seconds."""
        if self.backend == "waveout" and _winmm is not None and self._hwo:
            mmt = MMTIME()
            mmt.wType = TIME_BYTES
            try:
                res = _winmm.waveOutGetPosition(self._hwo, ctypes.byref(mmt), ctypes.sizeof(MMTIME))
                if res == 0 and mmt.wType == TIME_BYTES:
                    pos_sec = float(mmt.u.cb) / self._avg_bytes_per_sec
                    if pos_sec > self._max_reported_sec:
                        self._max_reported_sec = pos_sec
                    return self._max_reported_sec
            except Exception:
                pass
        if self.backend != "none":
            pos_sec = max(0.0, time.perf_counter() - self._start_perf)
            if pos_sec > self._max_reported_sec:
                self._max_reported_sec = pos_sec
            return self._max_reported_sec
        return 0.0

    def stop(self) -> None:
        """Immediately halt playback and release all WinMM handles & headers."""
        if _winmm is not None and self._hwo:
            try:
                _winmm.waveOutReset(self._hwo)
            except Exception:
                pass
            if self._prepared and self._hdr is not None:
                try:
                    _winmm.waveOutUnprepareHeader(
                        self._hwo,
                        ctypes.byref(self._hdr),
                        ctypes.sizeof(WAVEHDR),
                    )
                except Exception:
                    pass
            try:
                _winmm.waveOutClose(self._hwo)
            except Exception:
                pass
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                pass
        self._hwo = None
        self._hdr = None
        self._pcm_buf = None
        self._prepared = False
        self.backend = "none"
        self._max_reported_sec = 0.0
