import os
import sys
import time
import traceback
import platform
import faulthandler
import argparse
import random
import math
import json
import array
import socket
import uuid

try:
    faulthandler.enable()
except Exception:
    pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR) == "src" else SCRIPT_DIR
SETTINGS_DIR = os.path.join(BASE_DIR, "settings") if os.path.basename(SCRIPT_DIR) == "src" else BASE_DIR
DATA_DIR = os.path.join(BASE_DIR, "data") if os.path.basename(SCRIPT_DIR) == "src" else BASE_DIR
LOGS_DIR = os.path.join(BASE_DIR, "logs") if os.path.basename(SCRIPT_DIR) == "src" else BASE_DIR
ASSETS_DIR = os.path.join(BASE_DIR, "assets") if os.path.basename(SCRIPT_DIR) == "src" else BASE_DIR
SOUND_DIR = os.path.join(BASE_DIR, "sound") if os.path.basename(SCRIPT_DIR) == "src" else BASE_DIR
CRASH_LOG_FILE = os.path.join(LOGS_DIR, "crash.log")
_CRASH_REPORTED = False

def format_crash_report(exc_type, exc_val, exc_tb):
    lines = [
        "=== FINSPÅNG - 1925 - UNRECOVERABLE ERROR ===",
        f"Timestamp : {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Python    : {sys.version.splitlines()[0]} ({sys.executable})",
        f"Platform  : {platform.platform()}",
        f"Args      : {sys.argv}",
    ]
    pg = sys.modules.get("pygame")
    if pg is not None:
        try:
            sdl_ver = pg.get_sdl_version() if hasattr(pg, "get_sdl_version") else "unknown"
            disp_init = pg.display.get_init() if hasattr(pg, "display") else False
            driver = pg.display.get_driver() if disp_init else "not-initialized"
            surf = pg.display.get_surface() if disp_init else None
            surf_info = f"{surf.get_size()}" if surf is not None else "none"
            mix_info = pg.mixer.get_init() if hasattr(pg, "mixer") else None
            lines.append(
                f"Pygame    : {getattr(pg, '__version__', 'unknown')} | SDL {sdl_ver} | "
                f"driver={driver} | surface={surf_info} | mixer={mix_info}"
            )
        except Exception as pg_err:
            lines.append(f"Pygame    : loaded (status query failed: {pg_err})")
    else:
        lines.append("Pygame    : not loaded")
    lines.append(f"Exception : {exc_type.__name__}: {exc_val}")
    lines.append("Traceback :")
    tb_text = "".join(traceback.format_exception(exc_type, exc_val, exc_tb)).rstrip()
    lines.append(tb_text)
    lines.append("==========================================")
    return "\n".join(lines) + "\n"

def _show_crash_screen(exc_summary, tb_lines):
    if os.environ.get("SDL_VIDEODRIVER") == "dummy":
        return
    pg = sys.modules.get("pygame")
    if pg is None:
        return
    try:
        if not pg.display.get_init():
            return
        surf = pg.display.get_surface()
        if surf is None:
            return
        if not pg.font.get_init():
            pg.font.init()
        w, h = surf.get_size()
        title_f = pg.font.SysFont("monospace", 22, bold=True)
        body_f = pg.font.SysFont("monospace", 14)

        wrapped = []
        max_chars = max(40, (w - 80) // 9)
        for raw_line in tb_lines:
            line = raw_line.rstrip("\r\n")
            while len(line) > max_chars:
                wrapped.append(line[:max_chars])
                line = "  " + line[max_chars:]
            wrapped.append(line)
        visible_tb = wrapped[-14:]

        pg.mouse.set_visible(True)
        pg.event.clear(pg.KEYDOWN)
        clk = pg.time.Clock()
        deadline = time.time() + 60.0
        while time.time() < deadline:
            clk.tick(30)
            for ev in pg.event.get():
                if ev.type == pg.QUIT:
                    return
                if ev.type == pg.KEYDOWN:
                    if ev.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE):
                        return
                    if ev.key == pg.K_d and (ev.mod & pg.KMOD_CTRL):
                        return
                    ctrl_cfg = globals().get("controls")
                    if ctrl_cfg is not None and ctrl_cfg.is_action(ev):
                        return

            surf.fill((12, 12, 14))
            pg.draw.rect(surf, (175, 175, 182), (24, 24, w - 48, h - 48), 2)
            surf.blit(title_f.render("FATAL ERROR - FINSPÅNG - 1925", True, (242, 242, 245)), (44, 44))
            surf.blit(body_f.render(exc_summary[:max_chars], True, (235, 160, 160)), (44, 84))
            pg.draw.line(surf, (90, 90, 98), (44, 112), (w - 44, 112), 1)

            y = 128
            for ln in visible_tb:
                surf.blit(body_f.render(ln, True, (200, 200, 206)), (44, y))
                y += 22

            log_msg = f"Crash log: {CRASH_LOG_FILE}"
            surf.blit(body_f.render(log_msg[:max_chars], True, (175, 175, 182)), (44, h - 88))
            surf.blit(body_f.render("PRESS ENTER, ESC, OR CLOSE WINDOW TO EXIT", True, (242, 242, 245)), (44, h - 60))
            pg.display.flip()
    except Exception:
        pass

def handle_fatal_exception(exc_type, exc_val, exc_tb):
    global _CRASH_REPORTED
    if issubclass(exc_type, KeyboardInterrupt):
        pg = sys.modules.get("pygame")
        if pg is not None:
            try:
                pg.quit()
            except Exception:
                pass
        return
    if _CRASH_REPORTED:
        return
    _CRASH_REPORTED = True

    report = format_crash_report(exc_type, exc_val, exc_tb)
    try:
        log_dir = os.path.dirname(CRASH_LOG_FILE)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        with open(CRASH_LOG_FILE, "a", encoding="utf-8") as cf:
            cf.write("\n" + report)
    except Exception as io_err:
        print(f"[crash.log write failed: {io_err}]", file=sys.stderr)

    try:
        sys.stderr.write("\n" + report)
        sys.stderr.flush()
    except Exception:
        pass

    tb_lines = traceback.format_exception(exc_type, exc_val, exc_tb)
    _show_crash_screen(f"{exc_type.__name__}: {exc_val}", tb_lines)

    pg = sys.modules.get("pygame")
    if pg is not None:
        try:
            pg.quit()
        except Exception:
            pass

sys.excepthook = handle_fatal_exception

import pygame

parser = argparse.ArgumentParser(description="FINSPÅNG - 1925 - Noir Gauntlet LAN")
parser.add_argument("--windowed", action="store_true", help="Kör i fönsterläge istället för helskärm")
parser.add_argument("--resolution", type=str, default=None, help="Skärmupplösning B×H, t.ex. 1024x576 eller 1920x1080")
parser.add_argument("--keypad6", action="store_true", help="Aktivera 6-knappars keypad-läge (2=upp, 4=vänster, 5=ner, 6=höger, 1/3=skjut/välj)")
parser.add_argument("--controls", type=str, default=None, help="Sökväg till anpassad JSON-fil för knappar (standard: controls.json om den finns)")
args, _ = parser.parse_known_args()
WINDOWED = args.windowed

# Initiera ljud och Pygame
pygame.mixer.pre_init(frequency=22050, size=-16, channels=1, buffer=512)
pygame.init()

# Intern spelupplösning (skalas till valfri målskärm: 1024x576, 1080p, 1440p m.fl.)
WIDTH, HEIGHT = 800, 640
SCALE_MODES = ("ANPASSA", "FYLL SKÄRM", "HELTAL")


def parse_resolution(res_str):
    if not res_str or not isinstance(res_str, str):
        return None
    parts = res_str.lower().strip().split("x")
    if len(parts) != 2:
        return None
    try:
        w, h = int(parts[0]), int(parts[1])
        if w > 0 and h > 0:
            return (w, h)
    except ValueError:
        return None
    return None


def compute_scale_rect(disp_w, disp_h, scale_mode="ANPASSA"):
    if disp_w <= 0 or disp_h <= 0:
        return (0, 0, WIDTH, HEIGHT)
    if scale_mode == "FYLL SKÄRM":
        return (0, 0, disp_w, disp_h)
    if scale_mode == "HELTAL":
        k = min(disp_w // WIDTH, disp_h // HEIGHT)
        if k >= 1:
            dst_w, dst_h = WIDTH * k, HEIGHT * k
            return ((disp_w - dst_w) // 2, (disp_h - dst_h) // 2, dst_w, dst_h)
    # Standard ("ANPASSA") samt fallback för "HELTAL" om skärmen är mindre än 800x640 (t.ex. 1024x576)
    scale = min(disp_w / WIDTH, disp_h / HEIGHT)
    dst_w = max(1, int(round(WIDTH * scale)))
    dst_h = max(1, int(round(HEIGHT * scale)))
    return ((disp_w - dst_w) // 2, (disp_h - dst_h) // 2, dst_w, dst_h)


def init_display(windowed, resolution=None):
    global WINDOWED
    WINDOWED = bool(windowed)
    if WINDOWED:
        target = resolution or (WIDTH, HEIGHT)
        disp = pygame.display.set_mode(target, pygame.RESIZABLE)
    else:
        target = resolution or (0, 0)
        try:
            disp = pygame.display.set_mode(target, pygame.FULLSCREEN)
            dw, dh = disp.get_size()
            if dw <= 0 or dh <= 0:
                raise pygame.error("Ogiltig skärmstorlek")
        except Exception:
            try:
                disp = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
            except Exception:
                disp = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("FINSPÅNG - 1925 - Noir Gauntlet LAN")
    pygame.mouse.set_visible(WINDOWED)
    return disp


init_display(WINDOWED, parse_resolution(args.resolution))
screen = pygame.Surface((WIDTH, HEIGHT)).convert()
clock = pygame.time.Clock()


def present_frame():
    disp = pygame.display.get_surface()
    if disp is None:
        return
    disp_w, disp_h = disp.get_size()
    if (disp_w, disp_h) == (WIDTH, HEIGHT):
        disp.blit(screen, (0, 0))
    else:
        mode = game_settings.get("scale_mode", "ANPASSA") if "game_settings" in globals() else "ANPASSA"
        dst_x, dst_y, dst_w, dst_h = compute_scale_rect(disp_w, disp_h, mode)
        if dst_w < disp_w or dst_h < disp_h:
            disp.fill((0, 0, 0))
        if (dst_w, dst_h) == (WIDTH, HEIGHT):
            disp.blit(screen, (dst_x, dst_y))
        elif dst_w < WIDTH or dst_h < HEIGHT:
            scaled = pygame.transform.smoothscale(screen, (dst_w, dst_h))
            disp.blit(scaled, (dst_x, dst_y))
        else:
            scaled = pygame.transform.scale(screen, (dst_w, dst_h))
            disp.blit(scaled, (dst_x, dst_y))
    pygame.display.flip()

# Nätverkskonstanter
GAME_ID = "FINSPANG_1925_V1"
DISCOVERY_PORT = 47777
GAME_PORT = 47778
MAX_PLAYERS = 4

# --- INBYGGD RETRO-LJUDSYNTES ---
class SoundBank:
    def __init__(self):
        self.enabled = False
        self.sounds = {}
        self.variants = {}
        self.music_sound = None
        self.music_channel = None
        self.music_muted = False
        self.music_volume = 0.34
        self.sfx_volume = 0.70
        self.last_scream_time = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self.music_channel = pygame.mixer.Channel(0)
            self.sample_rate = 22050
            self._build_sounds()
            self.enabled = True
        except Exception:
            pass

    def _make_sound(self, samples):
        buf = array.array("h", samples)
        return pygame.mixer.Sound(buffer=buf)

    @staticmethod
    def _midi_hz(midi_note):
        return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))

    @staticmethod
    def _biquad_bp_coeffs(fc, q, sr):
        w0 = 2.0 * math.pi * fc / sr
        alpha = math.sin(w0) / (2.0 * q)
        b0 = alpha
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * math.cos(w0)
        a2 = 1.0 - alpha
        return b0 / a0, b2 / a0, a1 / a0, a2 / a0

    def _build_subtle_tommy(self, pitch_mult=1.0):
        sr = self.sample_rate
        length = int(sr * 0.055)
        s = []
        phase = 0.0
        lp = 0.0
        prev_in = 0.0
        hp = 0.0
        twopi = 2.0 * math.pi
        for i in range(length):
            t = i / sr
            freq = (62.0 + 148.0 * math.exp(-t / 0.008)) * pitch_mult
            phase += twopi * freq / sr
            body = math.sin(phase) * math.exp(-t / 0.015) * 0.65

            raw = random.uniform(-1.0, 1.0)
            hp = 0.72 * (hp + raw - prev_in)
            prev_in = raw
            lp = lp * 0.62 + hp * 0.38
            pop = lp * math.exp(-t / 0.009) * 0.55

            bolt = 0.0
            if 0.012 <= t <= 0.018:
                bolt = math.sin(twopi * 1850.0 * pitch_mult * t) * 0.18 * (1.0 - (t - 0.012) / 0.006)

            env = min(1.0, i / 18.0) * (1.0 - i / length) ** 1.2
            val = max(-1.0, min(1.0, (body + pop + bolt) * env))
            s.append(int(val * 7400))
        return self._make_sound(s)

    def _build_downsampled_wilhelm(self, pitch_mult=1.0):
        low_sr = self.sample_rate // 3  # 7350 Hz äkta nedsamplad röst
        dur = 0.92
        n_low = int(low_sr * dur)
        twopi = 2.0 * math.pi
        phase = 0.0
        jitter_lp = 0.0

        # Tre parallella vokalformant-filter (F1, F2, F3)
        f_specs = [(760.0, 4.5, 0.58), (1340.0, 5.5, 0.38), (2480.0, 6.5, 0.18)]
        states = [[0.0, 0.0, 0.0, 0.0] for _ in f_specs]

        raw_low = []
        for i in range(n_low):
            t = i / low_sr
            # Klassisk tvåstavig Wilhelm-kontur: "AAAaa-AAH-gh!"
            if t < 0.08:
                u = t / 0.08
                f0 = 420.0 + 280.0 * u
                amp = 0.25 + 0.75 * u
            elif t < 0.23:
                u = (t - 0.08) / 0.15
                f0 = 700.0 + 40.0 * u + 18.0 * math.sin(twopi * 6.5 * t)
                amp = 0.95
            elif t < 0.33:
                u = (t - 0.23) / 0.10
                f0 = 740.0 - 270.0 * math.sin(math.pi * u)
                amp = 0.95 - 0.42 * math.sin(math.pi * u)
            elif t < 0.51:
                u = (t - 0.33) / 0.18
                f0 = 620.0 + 220.0 * math.sin(0.5 * math.pi * u) + 22.0 * math.sin(twopi * 7.5 * t)
                amp = 0.82 + 0.18 * u
            else:
                u = (t - 0.51) / (dur - 0.51)
                f0 = 840.0 * ((240.0 / 840.0) ** u)
                amp = max(0.0, (1.0 - u) ** 1.35)

            jitter_lp = jitter_lp * 0.75 + random.uniform(-1.0, 1.0) * 0.25
            f0 = max(140.0, (f0 + jitter_lp * 28.0) * pitch_mult)
            phase = (phase + f0 / low_sr) % 1.0

            # Glottispuls + raspig utandning
            glottis = (2.0 * phase - 1.0) - 0.55 * (1.0 if phase > 0.38 else -1.0)
            src = (glottis * 0.72 + random.uniform(-1.0, 1.0) * 0.22) * amp

            # Uppdatera formanter
            vowel_shift = 1.0 - 0.18 * max(0.0, (t - 0.50) / 0.42)
            y_sum = 0.0
            for idx, (base_fc, q, gain) in enumerate(f_specs):
                fc = min(low_sr * 0.40, base_fc * vowel_shift * (0.96 + 0.04 * pitch_mult))
                b0, b2, a1, a2 = self._biquad_bp_coeffs(fc, q, low_sr)
                x1, x2, y1, y2 = states[idx]
                y0 = b0 * src + b2 * x2 - a1 * y1 - a2 * y2
                states[idx] = [src, x1, y0, y1]
                y_sum += y0 * gain
            raw_low.append(y_sum)

        # Normalisera, 8-bitars vintage film-kvantisering + sample-and-hold x3 till 22050 Hz
        peak = max((abs(v) for v in raw_low), default=1.0) or 1.0
        out = []
        for v in raw_low:
            val = math.tanh((v / peak) * 1.4)
            quant = round(val * 96.0) / 96.0
            sample_int = int(max(-1.0, min(1.0, quant)) * 15500)
            out.extend((sample_int, sample_int, sample_int))

        return self._make_sound(out)

    def _build_lounge_jazz(self):
        sr_low = 11025
        bpm = 116.0
        beat_sec = 60.0 / bpm
        bars = 8
        total_beats = bars * 4
        n_low = int(sr_low * total_beats * beat_sec)
        buf = [0.0] * n_low
        twopi = 2.0 * math.pi
        sin = math.sin
        exp = math.exp

        def add_bass(start_b, dur_b, midi_note, gain=0.42):
            i0 = int(start_b * beat_sec * sr_low)
            length = int(dur_b * beat_sec * sr_low)
            freq = self._midi_hz(midi_note)
            w = twopi * freq / sr_low
            limit = min(n_low - i0, length)
            for k in range(max(0, limit)):
                t = k / sr_low
                env = min(1.0, k / 55.0) * exp(-t * 3.8)
                sig = sin(w * k) * 0.78 + sin(2.0 * w * k) * 0.22
                buf[i0 + k] += sig * env * gain

        def add_piano(start_b, dur_b, midi_notes, gain=0.14):
            i0 = int(start_b * beat_sec * sr_low)
            length = int(dur_b * beat_sec * sr_low)
            limit = min(n_low - i0, length)
            ws = [twopi * self._midi_hz(m) / sr_low for m in midi_notes]
            n_notes = len(ws)
            for k in range(max(0, limit)):
                t = k / sr_low
                env = min(1.0, k / 70.0) * exp(-t * 2.9)
                acc = 0.0
                for w in ws:
                    acc += sin(w * k) * 0.72 + sin(2.0 * w * k) * 0.20 + sin(3.0 * w * k) * 0.08
                buf[i0 + k] += (acc / n_notes) * env * gain

        def add_lead(start_b, dur_b, midi_note, gain=0.25):
            i0 = int(start_b * beat_sec * sr_low)
            length = int(dur_b * beat_sec * sr_low)
            limit = min(n_low - i0, length)
            base_hz = self._midi_hz(midi_note)
            phase = 0.0
            for k in range(max(0, limit)):
                t = k / sr_low
                vib = 1.0 + (0.0045 * sin(twopi * 5.2 * t) if t > 0.09 else 0.0)
                phase += twopi * (base_hz * vib) / sr_low
                # Mjuk sordinerad trumpet / klarinett-klang
                tone = sin(phase) * 0.62 + sin(2.0 * phase) * 0.25 + sin(3.0 * phase) * 0.13
                atk = min(1.0, k / 180.0)
                rel = min(1.0, (limit - k) / 220.0)
                env = atk * rel * (0.72 + 0.28 * exp(-t * 2.2))
                buf[i0 + k] += tone * env * gain

        def add_brush(start_b, is_hat=False):
            i0 = int(start_b * beat_sec * sr_low)
            length = int((0.045 if is_hat else 0.085) * sr_low)
            limit = min(n_low - i0, length)
            prev = 0.0
            hp = 0.0
            gain = 0.055 if is_hat else 0.045
            decay = 0.014 if is_hat else 0.028
            for k in range(max(0, limit)):
                t = k / sr_low
                r = random.uniform(-1.0, 1.0)
                hp = 0.68 * (hp + r - prev)
                prev = r
                buf[i0 + k] += hp * exp(-t / decay) * gain

        # 8-takters 1925 D-moll Lounge Jazz progression & walking bass
        # Dm9 -> Gm7 -> Dm9 -> A7b9 -> Gm9 -> Bb7 -> Em7b5/A7b13 -> Dm9/A7alt
        bass_bars = [
            [38, 41, 43, 44],   # D2 F2 G2 G#2
            [43, 41, 40, 39],   # G2 F2 E2 Eb2
            [38, 41, 43, 44],   # D2 F2 G2 G#2
            [45, 43, 41, 42],   # A2 G2 F2 F#2
            [43, 45, 46, 45],   # G2 A2 Bb2 A2
            [46, 41, 38, 39],   # Bb2 F2 D2 Eb2
            [40, 46, 45, 40],   # E2 Bb2 A2 E2
            [38, 41, 45, 39],   # D2 F2 A2 Eb2 (turnaround till D2)
        ]

        comp_bars = [
            [(0.0, 1.4, [57, 60, 64, 65]), (1.67, 0.85, [57, 60, 64, 65]), (3.67, 0.55, [57, 60, 64, 65])],
            [(0.0, 1.4, [58, 62, 65, 67]), (1.67, 0.85, [58, 62, 65, 67]), (3.67, 0.55, [58, 62, 65, 67])],
            [(0.0, 1.4, [57, 60, 64, 65]), (1.67, 0.85, [57, 60, 64, 65]), (3.67, 0.55, [57, 60, 64, 65])],
            [(0.0, 1.4, [55, 58, 61, 64]), (1.67, 0.85, [55, 58, 61, 64]), (3.67, 0.55, [55, 58, 61, 64])],
            [(0.0, 1.4, [58, 60, 62, 65]), (1.67, 0.85, [58, 60, 62, 65]), (3.67, 0.55, [58, 60, 62, 65])],
            [(0.0, 1.4, [56, 60, 62, 65]), (1.67, 0.85, [56, 60, 62, 65]), (3.67, 0.55, [56, 60, 62, 65])],
            [(0.0, 1.4, [55, 58, 62, 64]), (2.0, 1.4, [55, 61, 65, 69]), (3.67, 0.55, [55, 61, 65, 69])],
            [(0.0, 1.5, [57, 60, 64, 65]), (2.0, 1.3, [55, 58, 61, 65]), (3.67, 0.50, [55, 58, 61, 65])],
        ]

        # Smittande noir-melodi med swing-frasering (takt, slag, längd, MIDI-ton)
        melody = [
            # Takt 0 (Dm9)
            (0, 0.00, 0.62, 69), (0, 0.67, 0.30, 72), (0, 1.00, 0.88, 74), (0, 2.00, 0.62, 77), (0, 2.67, 0.90, 76),
            # Takt 1 (Gm7)
            (1, 0.00, 0.62, 74), (1, 0.67, 0.30, 72), (1, 1.00, 1.35, 70), (1, 2.67, 0.88, 69),
            # Takt 2 (Dm9)
            (2, 0.00, 0.62, 67), (2, 0.67, 0.30, 68), (2, 1.00, 0.88, 69), (2, 2.00, 0.62, 74), (2, 2.67, 0.88, 72),
            # Takt 3 (A7b9)
            (3, 0.00, 0.62, 70), (3, 0.67, 0.95, 69), (3, 2.00, 0.58, 67), (3, 2.67, 0.88, 64),
            # Takt 4 (Gm9)
            (4, 0.00, 0.62, 70), (4, 0.67, 0.30, 74), (4, 1.00, 0.88, 77), (4, 2.00, 0.62, 76), (4, 2.67, 0.88, 74),
            # Takt 5 (Bb7)
            (5, 0.00, 0.62, 74), (5, 0.67, 0.30, 72), (5, 1.00, 0.88, 70), (5, 2.00, 0.62, 68), (5, 2.67, 0.88, 67),
            # Takt 6 (Em7b5 -> A7b13)
            (6, 0.00, 0.62, 67), (6, 0.67, 0.30, 70), (6, 1.00, 0.88, 69), (6, 2.00, 0.62, 65), (6, 2.67, 0.88, 64),
            # Takt 7 (Dm9 -> A7alt pickup tillbaka till takt 0)
            (7, 0.00, 1.85, 62), (7, 3.00, 0.30, 64), (7, 3.33, 0.30, 65), (7, 3.67, 0.30, 67),
        ]

        for bar in range(bars):
            b0 = bar * 4.0
            for beat_i, note in enumerate(bass_bars[bar]):
                add_bass(b0 + beat_i, 0.92, note)
            for off_b, dur_b, chord in comp_bars[bar]:
                add_piano(b0 + off_b, dur_b, chord)
            for rb in (0.0, 1.0, 1.67, 2.0, 3.0, 3.67):
                add_brush(b0 + rb, is_hat=False)
            for hb in (1.0, 3.0):
                add_brush(b0 + hb, is_hat=True)

        for bar, off_b, dur_b, note in melody:
            add_lead(bar * 4.0 + off_b, dur_b, note)

        # Mjuk sömlös övergång vid loop-gränsen & normalisering
        fade = int(sr_low * 0.015)
        for k in range(fade):
            w = k / fade
            buf[k] *= w
            buf[-1 - k] *= w

        peak = max((abs(v) for v in buf), default=1.0) or 1.0
        scale = 18000.0 / peak

        # Linjär uppsampling 2x till 22050 Hz
        out = []
        for idx in range(n_low - 1):
            s0 = int(buf[idx] * scale)
            s1 = int(((buf[idx] + buf[idx + 1]) * 0.5) * scale)
            out.extend((s0, s1))
        s_last = int(buf[-1] * scale)
        out.extend((s_last, s_last))
        return self._make_sound(out)

    def _build_sounds(self):
        sr = self.sample_rate
        # 1. Subtil Tommy Gun (3 varianter)
        self.variants["shoot"] = [self._build_subtle_tommy(m) for m in (0.94, 1.0, 1.07)]
        self.sounds["shoot"] = self.variants["shoot"][1]

        # 2. Nedsamplad Wilhelm-skrik (3 varianter)
        self.variants["scream"] = [self._build_downsampled_wilhelm(m) for m in (0.95, 1.0, 1.06)]
        self.sounds["scream"] = self.variants["scream"][1]

        # 3. Träff (dörrar/generatorer & fallback)
        s = []
        length = int(sr * 0.075)
        for i in range(length):
            t = i / sr
            env = (1.0 - i / length) ** 1.4
            wave = math.sin(2 * math.pi * (120 - 500 * t) * t)
            s.append(int(max(-1, min(1, (wave + random.uniform(-0.3, 0.3)) * env)) * 12000))
        self.sounds["hit"] = self._make_sound(s)

        # 4. Explosion
        s = []
        length = int(sr * 0.35)
        last = 0.0
        for i in range(length):
            env = (1.0 - i / length) ** 1.4
            last = last * 0.75 + random.uniform(-1, 1) * 0.25
            s.append(int(max(-1, min(1, last * 2.2 * env)) * 18500))
        self.sounds["boom"] = self._make_sound(s)

        # 5. Kaffe
        s = []
        for freq in [440, 554.37, 659.25]:
            step = int(sr * 0.055)
            for i in range(step):
                s.append(int(math.sin(2 * math.pi * freq * (i / sr)) * (1.0 - (i / step) * 0.4) * 12000))
        self.sounds["coffee"] = self._make_sound(s)

        # 6. Mynt / Start
        s = []
        for freq, dur in zip([987.77, 1318.51], [0.045, 0.14]):
            n_len = int(sr * dur)
            for i in range(n_len):
                wave = (1.0 if math.sin(2 * math.pi * freq * (i / sr)) > 0 else -1.0) * 0.5
                s.append(int(wave * (1.0 - (i / n_len)) * 10500))
        self.sounds["coin"] = self._make_sound(s)

        # 7. Nyckel
        s = []
        for freq in [523.25, 659.25, 783.99, 1046.50]:
            step = int(sr * 0.06)
            for i in range(step):
                s.append(int(math.sin(2 * math.pi * freq * (i / sr)) * (1.0 - (i / step) * 0.3) * 12000))
        self.sounds["key"] = self._make_sound(s)

        # 8. Sköt kaffe
        s = []
        length = int(sr * 0.25)
        for i in range(length):
            t = i / sr
            wave = (1.0 if math.sin(2 * math.pi * (380 - t * 900) * t) > 0 else -1.0) * 0.5
            s.append(int(wave * (1.0 - (i / length)) * 11500))
        self.sounds["oops"] = self._make_sound(s)

        # 8b. Skada / Träffduns (kort dämpad stöt)
        s = []
        length = int(sr * 0.085)
        phase = 0.0
        lp = 0.0
        for i in range(length):
            t = i / sr
            u = i / length
            freq = 96.0 - 58.0 * u
            phase += 2 * math.pi * freq / sr
            thump = math.sin(phase) * (1.0 - u) ** 1.3
            lp = lp * 0.72 + random.uniform(-1.0, 1.0) * 0.28
            pop = lp * math.exp(-t / 0.014) * 0.45
            val = max(-1.0, min(1.0, thump * 0.8 + pop))
            s.append(int(val * 9500))
        self.sounds["hurt"] = self._make_sound(s)

        # 9. Lågt liv
        s = []
        length = int(sr * 0.12)
        for i in range(length):
            s.append(int(math.sin(2 * math.pi * 110 * (i / sr)) * (1.0 - (i / length)) * 12000))
        self.sounds["low_hp"] = self._make_sound(s)

        # 10. Klick
        s = []
        length = int(sr * 0.022)
        for i in range(length):
            s.append(int(random.uniform(-1, 1) * (1.0 - (i / length)) * 8500))
        self.sounds["click"] = self._make_sound(s)

        # 11. Nästa kvarter
        s = []
        for freq in [330, 440, 554.37, 659.25, 880]:
            step = int(sr * 0.075)
            for i in range(step):
                s.append(int(math.sin(2 * math.pi * freq * (i / sr)) * (1.0 - (i / step) * 0.2) * 13000))
        self.sounds["level_up"] = self._make_sound(s)

        # 12. Game Over
        s = []
        for freq, dur in zip([293.66, 277.18, 261.63, 246.94], [0.18, 0.18, 0.18, 0.45]):
            n_len = int(sr * dur)
            for i in range(n_len):
                s.append(int(math.sin(2 * math.pi * freq * (i / sr)) * (1.0 - (i / n_len) * 0.6) * 14000))
        self.sounds["game_over"] = self._make_sound(s)

        # 13. 1925 Speakeasy Lounge Jazz Loop
        self.music_sound = self._build_lounge_jazz()
        self.set_sfx_volume(self.sfx_volume)

    def set_sfx_volume(self, volume):
        self.sfx_volume = max(0.0, min(1.0, float(volume)))
        if not self.enabled:
            return
        for snd in self.sounds.values():
            snd.set_volume(self.sfx_volume)
        for v_list in self.variants.values():
            for snd in v_list:
                snd.set_volume(self.sfx_volume)

    def start_music(self, volume=0.34):
        self.music_volume = volume
        if not self.enabled or not self.music_sound or not self.music_channel:
            return
        if not self.music_channel.get_busy():
            self.music_channel.play(self.music_sound, loops=-1)
        self.music_channel.set_volume(0.0 if self.music_muted else volume)

    def set_music_volume(self, volume):
        self.music_volume = volume
        if self.enabled and self.music_channel:
            self.music_channel.set_volume(0.0 if self.music_muted else volume)

    def set_music_enabled(self, enabled):
        self.music_muted = not bool(enabled)
        if self.enabled and self.music_channel:
            self.music_channel.set_volume(0.0 if self.music_muted else self.music_volume)

    def toggle_music(self):
        self.set_music_enabled(self.music_muted)

    def get_duration(self, name):
        if not self.enabled:
            return 0.0
        if name in self.variants and self.variants[name]:
            return max(s.get_length() for s in self.variants[name])
        if name in self.sounds:
            return self.sounds[name].get_length()
        return 0.0

    def play(self, name):
        if not self.enabled or self.sfx_volume <= 0.0:
            return
        if name == "scream":
            now = time.time()
            if (now - self.last_scream_time) < 0.22:
                if "hit" in self.sounds:
                    self.sounds["hit"].play()
                return
            self.last_scream_time = now
        if name in self.variants and self.variants[name]:
            random.choice(self.variants[name]).play()
        elif name in self.sounds:
            self.sounds[name].play()

sfx = SoundBank()

# Gråskala-palett
BLACK = (12, 12, 14)
DARK_GRAY = (38, 38, 42)
MID_GRAY = (90, 90, 98)
SILVER = (175, 175, 182)
WHITE = (242, 242, 245)

# Filvägar
FONT_FILE = os.path.join(ASSETS_DIR, "Limelight-Regular.ttf")
HIGHSCORE_FILE = os.path.join(DATA_DIR, "highscores.json")
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")

SFX_VOLUME_STEPS = [("AV", 0.0), ("LÅG", 0.35), ("NORMAL", 0.70), ("HÖG", 1.0)]
SFX_VOLUME_MAP = dict(SFX_VOLUME_STEPS)
DEFAULT_SETTINGS = {"music_enabled": True, "sfx_level": "NORMAL", "film_grain": True, "scale_mode": "ANPASSA"}
HIGHSCORE_RESET_CODE = ("UP", "UP", "DOWN", "DOWN", "LEFT", "RIGHT", "ACTION")


def load_settings():
    cfg = dict(DEFAULT_SETTINGS)
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if isinstance(data.get("music_enabled"), bool):
                    cfg["music_enabled"] = data["music_enabled"]
                if data.get("sfx_level") in SFX_VOLUME_MAP:
                    cfg["sfx_level"] = data["sfx_level"]
                if isinstance(data.get("film_grain"), bool):
                    cfg["film_grain"] = data["film_grain"]
                if data.get("scale_mode") in SCALE_MODES:
                    cfg["scale_mode"] = data["scale_mode"]
        except Exception:
            pass
    return cfg


def save_settings(settings_dict):
    clean = {
        "music_enabled": bool(settings_dict.get("music_enabled", True)),
        "sfx_level": settings_dict.get("sfx_level") if settings_dict.get("sfx_level") in SFX_VOLUME_MAP else "NORMAL",
        "film_grain": bool(settings_dict.get("film_grain", True)),
        "scale_mode": settings_dict.get("scale_mode") if settings_dict.get("scale_mode") in SCALE_MODES else "ANPASSA",
    }
    try:
        cfg_dir = os.path.dirname(SETTINGS_FILE)
        if cfg_dir:
            os.makedirs(cfg_dir, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    return clean


def apply_settings(settings_dict):
    sfx.set_music_enabled(settings_dict.get("music_enabled", True))
    sfx_lvl = settings_dict.get("sfx_level", "NORMAL")
    sfx.set_sfx_volume(SFX_VOLUME_MAP.get(sfx_lvl, 0.70))


game_settings = load_settings()
apply_settings(game_settings)

# --- PIXELART SPRITE-MOTOR ---
PALETTE_MAP = {
    ".": None,
    "K": (6, 6, 8),        # Djupbläck (ögon, slips, konturer)
    "B": BLACK,            # (12, 12, 14)
    "D": DARK_GRAY,        # (38, 38, 42)
    "M": (74, 74, 82),     # Mörk skiffer
    "G": MID_GRAY,         # (90, 90, 98)
    "L": (150, 150, 160),  # Ljus skiffer
    "S": SILVER,           # (175, 175, 182)
    "P": (226, 224, 218),  # Film-elfenben (ansikte, krage)
    "W": WHITE,            # (242, 242, 245)
}

def make_sprite(grid, size=None, hat_shade=WHITE, band_shade=(28, 28, 34)):
    h = len(grid)
    w = len(grid[0])
    if any(len(row) != w for row in grid):
        raise ValueError("Alla rader i sprite-rutnätet måste ha samma bredd")
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == "H":
                col = hat_shade
            elif ch == "R":
                col = band_shade
            else:
                col = PALETTE_MAP.get(ch)
            if col:
                surf.set_at((x, y), col)
    if size is None or (w, h) == (size, size):
        return surf.convert_alpha()
    return pygame.transform.scale(surf, (size, size)).convert_alpha()

# 32x32 Bogart-detektiv (proportionerlig fedora med mittveck, uppfälld trenchkrage, mörk väst & bälte)
PLAYER_GRID = [
    "................................",
    "................................",
    "................................",
    "................................",
    "................................",
    "............KKK..KKK............",
    "...........KHHHMMHHHK...........",
    "..........KHHHHMMHHHHK..........",
    "..........KRRRRRRRRRRK..........",
    ".......KLLHHHHHHHHHHHHLLK.......",
    "........KKHHHHHHHHHHHHHHKK......",
    "..........KDSPKPPPKPDK..........",
    "..........KSSPKPPPKPPK..........",
    "..........KKSSPPPPSSKK..........",
    ".........KMMDDDDDDDDMMK.........",
    "........KLLLDDWWKKWWDDLLK.......",
    ".......KLLLDDWWKKWWDDLLK........",
    "......KLLDDDKWKKWKDDDLLK........",
    "......KSSDDDKDDKKDDKDDLK........",
    "......KSSDDDDDDKKDDDDDLK........",
    "......KSSLLLLLDDDDLLLLSK........",
    "......KMMDDDDDDWWDDDDMMK........",
    ".......KSSLLDDDKKDDDLLSK........",
    ".......KSSLLDDDKKDDDLLSK........",
    ".......KDDLLDDDKKDDDLLDK........",
    "........KDDDDDDKKDDDDDDK........",
    "..........KDDDDK..KDDDDK........",
    "..........KDDMDK..KDMDDK........",
    "..........KDDMDK..KDMDDK........",
    "..........KDDDDK..KDDDDK........",
    ".........KLLDDKK.KKDDLLK........",
    ".........KKKKKKK.KKKKKKK........",
]

# 32x32 Syndikat-gangster (keps, mörka solglasögon, cigarr, kritstrecksrandig ljusgrå kostym)
ENEMY_GRID = [
    ".........WWWWWWWW...............",
    "........WSSSSSSSSSW.............",
    ".......SSLLLLLLLLLSS............",
    "......SSLLLLLLLLLLLSS...........",
    "......DDDDDDDDDDDDDDDDWW........",
    ".......SSPPPPPPPPPPDDD..........",
    "......SSPPPPPPPPPPPP............",
    "......SPPKKKKPPKKKKWP...........",
    "......SPPKWKKPPKWKKKP...........",
    "......SSPPPPSSPPPPPP............",
    ".......SSPPKKKKKKPPWWW..........",
    "......WWSSPPPPPPPPSS............",
    ".....WSSLLLLLLLLLLLSSW..........",
    "....WSLLWLLWKKKKWLLWLLS.........",
    "...WSLLGWLLWDKKDWLLWGLLS........",
    "...WSLLGWLLWDKKDWLLWGLLS........",
    "...WSLLGWLLWDKKDWLLWGLLS........",
    "...WSSMGWLLWDKKDWLLWGMSS........",
    "...WSSMGWLLWKKKKWLLWGMSS........",
    "....WSMGWLLWDDDDWLLWGMS.........",
    ".....SSMGWLLWDDWLLWGMS..........",
    "......LLGWLLW..WLLWGL...........",
    "......LLGWLLW..WLLWGL...........",
    "......LLGLLLG..GLLLGL...........",
    "......LLGLLLG..GLLLGL...........",
    "......SSGLLLG..GLLGSS...........",
    "......SSGLLLG..GLLGSS...........",
    "......WWWWDDD..WWWWDDD..........",
    "......SSSSKKK..SSSSKKK..........",
    "......KKKKKKKK.KKKKKKKK.........",
    "................................",
    "................................",
]

# 32x32 Lönnkrogsdörr (välvd metallram, brädor, tittglugg med galler, handtag)
DOOR_GRID = [
    "..........WWWWWWWWWWWW..........",
    ".......WWWSSSSSSSSSSSSWWW.......",
    ".....WWSSDDDDDDDDDDDDDDSSWW.....",
    "....WSSDDGGGGGGGGGGGGGGDDSSW....",
    "...WSDDGGMMMMMMMMMMMMMMGGDDSW...",
    "..WSDDGMMDDDDMMMMMMDDDDMMGDDSW..",
    "..WSDGMMMSSSSSSSSSSSSSSMMMGDWS..",
    ".WSDGMSSSKKKSSKKKKSSKKKSSSMGDSW.",
    ".WSDGMSSSKKKSSKKKKSSKKKSSSMGDSW.",
    ".WSDGMSSSSSSSSSSSSSSSSSSSSMGDSW.",
    ".WSDGMDDDDDDDDDDDDDDDDDDDDMGDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGSWWGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGSWWGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGSWKGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMDDDDDDDDDDDDDDDDDDDDMGDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMGGGGDGGGGGGDGGGGDGGGGMDSW.",
    ".WSDGMDDDDDDDDDDDDDDDDDDDDMGDSW.",
    ".WSDDDDDDDDDDDDDDDDDDDDDDDDDSW..",
    ".WSSSSSSSSSSSSSSSSSSSSSSSSSSSW..",
    ".WLLLLLLLLLLLLLLLLLLLLLLLLLLLW..",
    ".DDDDDDDDDDDDDDDDDDDDDDDDDDDDD..",
    "................................",
]

# 24x24 Ångande kaffekopp
COFFEE_GRID = [
    "........S.......S.......",
    ".......W.......W........",
    "........S.......S.......",
    ".......S.......S........",
    "........................",
    "....WWWWWWWWWWWWWW......",
    "...WSSDDDDDDDDDDSSW.....",
    "...WSDDDDDDDDDDDDSWWWW..",
    "...WSSSSSSSSSSSSSSW..WW.",
    "...WSSPPPPPPPPPPSSW...W.",
    "...WSSPPPPPPPPPPSSW...W.",
    "...WSSPPPPPPPPPPSSW..WW.",
    "....WSPPPPPPPPPPSWWWWW..",
    "....WSSPPPPPPPPSSW......",
    ".....WSSSSSSSSSSW.......",
    "......WWWWWWWWWW........",
    "..WWWWWWWWWWWWWWWWWW....",
    "..SSSSSSSSSSSSSSSSSS....",
    "...DDDDDDDDDDDDDDDD.....",
    "........................",
    "........................",
    "........................",
    "........................",
    "........................",
]

# 26x26 1925 Dollarsedel (tydlig sedelbunt med graverad ram och svart $-tecken)
MONEY_GRID = [
    "..........................",
    "..........................",
    "..........................",
    "..........................",
    "..........................",
    "..........................",
    ".WWWWWWWWWWWWWWWWWWWWWWWW.",
    ".WKKKKKKKKKKKKKKKKKKKKKKW.",
    ".WKDDSSPPWWWWWWWWPPSSDDKW.",
    ".WKSSSPWWWWKKWWWWWPSSSSKW.",
    ".WKSSSPWWWKKKKWWWWPSSSSKW.",
    ".WKSSSPWWKKWKWWWWWPSSSSKW.",
    ".WKSSSPWWWKKKKWWWWPSSSSKW.",
    ".WKSSSPWWWWKWKKWWWPSSSSKW.",
    ".WKSSSPWWWKKKKWWWWPSSSSKW.",
    ".WKSSSPWWWWKKWWWWWPSSSSKW.",
    ".WKDDSSPPWWWWWWWWPPSSDDKW.",
    ".WKKKKKKKKKKKKKKKKKKKKKKW.",
    ".WWWWWWWWWWWWWWWWWWWWWWWW.",
    ".DDDDDDDDDDDDDDDDDDDDDDDD.",
    ".SSSSSSSSSSSSSSSSSSSSSSSS.",
    ".DDDDDDDDDDDDDDDDDDDDDDDD.",
    "..........................",
    "..........................",
    "..........................",
    "..........................",
]

# 26x26 Skelettnyckel
KEY_GRID = [
    "..........................",
    "..........................",
    ".........WWWWWWWW.........",
    ".......WWPPPPPPPPWW.......",
    "......WPPSSKKKKSSPPW......",
    "......WPSKK....KKSPW......",
    "......WPSKK....KKSPW......",
    "......WPPSSKKKKSSPPW......",
    ".......WWPPPPPPPPWW.......",
    ".........WWWWWWWW.........",
    "...........WPPW...........",
    "..........WWPPWW..........",
    "...........WPPW...........",
    "...........WPPW...........",
    "...........WPPWWWWW.......",
    "...........WPPWSSSW.......",
    "...........WPPW...........",
    "...........WPPWWWWWW......",
    "...........WPPWSSSSW......",
    "...........WPPW...........",
    "...........WPPWWW.........",
    "............WW............",
    "..........................",
    "..........................",
    "..........................",
    "..........................",
]

def create_brick_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((66, 66, 74))
    bh, bw = size // 4, size // 2
    for row in range(4):
        offset = (bw // 2) if row % 2 == 1 else 0
        for col in range(-1, 3):
            rx, ry = col * bw + offset + 1, row * bh + 1
            tone = (44, 44, 50) if (row + col) % 2 == 0 else (36, 36, 42)
            pygame.draw.rect(surf, tone, (rx, ry, bw - 2, bh - 2))
            pygame.draw.line(surf, (84, 84, 94), (rx, ry), (rx + bw - 3, ry), 1)
            pygame.draw.line(surf, (22, 22, 26), (rx, ry + bh - 3), (rx + bw - 3, ry + bh - 3), 1)
    pygame.draw.rect(surf, BLACK, (0, 0, size, size), 1)
    return surf

def create_floor_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((14, 14, 18))
    half = size // 2
    pygame.draw.rect(surf, (21, 21, 26), (1, 1, half - 2, half - 2), 1)
    pygame.draw.rect(surf, (21, 21, 26), (half + 1, 1, size - half - 2, half - 2), 1)
    pygame.draw.rect(surf, (21, 21, 26), (1, half + 1, half - 2, size - half - 2), 1)
    pygame.draw.rect(surf, (21, 21, 26), (half + 1, half + 1, size - half - 2, size - half - 2), 1)
    surf.set_at((5, 5), (26, 26, 32))
    surf.set_at((half + 6, half + 5), (26, 26, 32))
    return surf

TILE_SIZE = 38
# Fyra unika hatt- och bandnyanser för spelare 1-4 i Co-op (skarp 1:1 32x32 pixelart)
PLAYER_SPRITES = [
    make_sprite(PLAYER_GRID, 32, hat_shade=(54, 54, 62), band_shade=(205, 205, 212)),
    make_sprite(PLAYER_GRID, 32, hat_shade=(88, 88, 98), band_shade=(205, 205, 212)),
    make_sprite(PLAYER_GRID, 32, hat_shade=(120, 104, 88), band_shade=(24, 24, 30)),
    make_sprite(PLAYER_GRID, 32, hat_shade=(36, 36, 42), band_shade=(170, 150, 120)),
]
PLAYER_SPRITES_LEFT = [pygame.transform.flip(s, True, False).convert_alpha() for s in PLAYER_SPRITES]


def make_hurt_sprite(surf):
    """Förbaka högkontrast vit/silver-blinkning för skadeindikation."""
    flash = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    w, h = surf.get_size()
    for y in range(h):
        for x in range(w):
            r, g_c, b, a = surf.get_at((x, y))
            if a > 0:
                flash.set_at(
                    (x, y),
                    (
                        min(255, int(r * 0.30 + 185)),
                        min(255, int(g_c * 0.30 + 185)),
                        min(255, int(b * 0.30 + 185)),
                        a,
                    ),
                )
    return flash.convert_alpha()


def create_hurt_vignette(max_alpha, border_alpha):
    """Förbaka svartvit noir-vinjett längs skärmkanterna för noll CPU-kostnad i 60 FPS."""
    vig = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    steps = 18
    for i in range(steps):
        alpha = int(max_alpha * ((1.0 - i / steps) ** 1.7))
        if alpha <= 0:
            continue
        inset = i * 2
        rect = pygame.Rect(inset, inset, WIDTH - inset * 2, HEIGHT - inset * 2)
        if rect.width > 0 and rect.height > 0:
            pygame.draw.rect(vig, (225, 225, 232, alpha), rect, 2)
    pygame.draw.rect(vig, (242, 242, 245, border_alpha), (0, 0, WIDTH, HEIGHT), 2)
    return vig.convert_alpha()


PLAYER_SPRITES_HURT = [make_hurt_sprite(s) for s in PLAYER_SPRITES]
PLAYER_SPRITES_HURT_LEFT = [pygame.transform.flip(s, True, False).convert_alpha() for s in PLAYER_SPRITES_HURT]
HURT_VIGNETTE_STRONG = create_hurt_vignette(105, 195)
HURT_VIGNETTE_SOFT = create_hurt_vignette(52, 95)
SPRITE_ENEMY = make_sprite(ENEMY_GRID, 32)
SPRITE_ENEMY_LEFT = pygame.transform.flip(SPRITE_ENEMY, True, False).convert_alpha()
SPRITE_DOOR = make_sprite(DOOR_GRID, 34)
SPRITE_COFFEE = make_sprite(COFFEE_GRID, 24)
SPRITE_MONEY = make_sprite(MONEY_GRID, 26)
SPRITE_KEY = make_sprite(KEY_GRID, 26)
TILE_WALL = create_brick_tile(TILE_SIZE).convert()
TILE_FLOOR = create_floor_tile(TILE_SIZE).convert()

# --- HJÄLPFUNKTIONER ---
def is_service_exit(event):
    if WINDOWED and event.type == pygame.QUIT:
        return True
    if event.type == pygame.KEYDOWN and event.key in (pygame.K_q, pygame.K_d):
        return bool(event.mod & pygame.KMOD_CTRL) or bool(pygame.key.get_mods() & pygame.KMOD_CTRL)
    return False

CONTROLS_FILE = os.path.join(SETTINGS_DIR, "controls.json")

KEY_PRESETS = {
    "default": {},
    "keypad6": {
        "up": ["2", "kp2"],
        "down": ["5", "kp5"],
        "left": ["4", "kp4"],
        "right": ["6", "kp6"],
        "action": ["1", "3", "kp1", "kp3"],
    },
}

_FRIENDLY_KEY_ALIASES = {
    "enter": pygame.K_RETURN,
    "return": pygame.K_RETURN,
    "kp_enter": pygame.K_KP_ENTER,
    "space": pygame.K_SPACE,
    "up": pygame.K_UP,
    "down": pygame.K_DOWN,
    "left": pygame.K_LEFT,
    "right": pygame.K_RIGHT,
    "esc": pygame.K_ESCAPE,
    "escape": pygame.K_ESCAPE,
}

def _resolve_key_name(name):
    if isinstance(name, int):
        return name
    if not isinstance(name, str):
        return None
    raw = name.strip().lower()
    if not raw:
        return None
    if raw in _FRIENDLY_KEY_ALIASES:
        return _FRIENDLY_KEY_ALIASES[raw]
    if raw.startswith("kp") and len(raw) == 3 and raw[2].isdigit():
        return getattr(pygame, f"K_KP{raw[2]}", None)
    attr = getattr(pygame, f"K_{raw}", None)
    if attr is None:
        attr = getattr(pygame, f"K_{raw.upper()}", None)
    if attr is not None:
        return attr
    try:
        return pygame.key.key_code(raw)
    except Exception:
        return None

class InputConfig:
    def __init__(self, preset=None, config_path=None):
        # Alltid aktiva standardknappar (pilar, WASD i spel, Enter & Space)
        self.base_up = {pygame.K_UP}
        self.base_down = {pygame.K_DOWN}
        self.base_left = {pygame.K_LEFT}
        self.base_right = {pygame.K_RIGHT}
        self.base_menu_action = {pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE}

        self.custom_up = set()
        self.custom_down = set()
        self.custom_left = set()
        self.custom_right = set()
        self.custom_action = set()
        self.active_preset = "default"
        self.custom_label = ""

        cfg = {}
        target_path = config_path if config_path else (CONTROLS_FILE if os.path.exists(CONTROLS_FILE) else None)
        if target_path and os.path.exists(target_path):
            try:
                with open(target_path, "r", encoding="utf-8") as cf:
                    loaded = json.load(cf)
                    if isinstance(loaded, dict):
                        cfg = loaded
            except Exception:
                pass

        chosen_preset = preset or cfg.get("preset") or "default"
        if chosen_preset in KEY_PRESETS:
            self.active_preset = chosen_preset
            self._apply_mapping(KEY_PRESETS[chosen_preset])

        extra = cfg.get("extra_keys")
        if isinstance(extra, dict):
            self._apply_mapping(extra)

        self.menu_up = self.base_up | self.custom_up
        self.menu_down = self.base_down | self.custom_down
        self.menu_left = self.base_left | self.custom_left
        self.menu_right = self.base_right | self.custom_right
        self.menu_action = self.base_menu_action | self.custom_action

        if self.active_preset == "keypad6":
            self.custom_label = "KEYPAD 1-6"
        elif any((self.custom_up, self.custom_down, self.custom_left, self.custom_right, self.custom_action)):
            self.custom_label = "ANPASSAD STYRNING"
        self.action_label = "SKJUT" if self.custom_label else "ENTER"

    def _apply_mapping(self, mapping):
        buckets = {
            "up": self.custom_up,
            "down": self.custom_down,
            "left": self.custom_left,
            "right": self.custom_right,
            "action": self.custom_action,
            "shoot": self.custom_action,
        }
        for action_name, target_set in buckets.items():
            items = mapping.get(action_name, [])
            if isinstance(items, (list, tuple)):
                for item in items:
                    code = _resolve_key_name(item)
                    if code is not None:
                        target_set.add(code)

    def is_up(self, event):
        return event.type == pygame.KEYDOWN and event.key in self.menu_up

    def is_down(self, event):
        return event.type == pygame.KEYDOWN and event.key in self.menu_down

    def is_left(self, event):
        return event.type == pygame.KEYDOWN and event.key in self.menu_left

    def is_right(self, event):
        return event.type == pygame.KEYDOWN and event.key in self.menu_right

    def is_action(self, event):
        return event.type == pygame.KEYDOWN and event.key in self.menu_action

    def get_gameplay_input(self, keys, ctrl_held=False):
        go_left = keys[pygame.K_LEFT] or keys[pygame.K_a] or any(keys[k] for k in self.custom_left)
        go_right = keys[pygame.K_RIGHT] or (keys[pygame.K_d] and not ctrl_held) or any(keys[k] for k in self.custom_right)
        go_up = keys[pygame.K_UP] or keys[pygame.K_w] or any(keys[k] for k in self.custom_up)
        go_down = keys[pygame.K_DOWN] or keys[pygame.K_s] or any(keys[k] for k in self.custom_down)
        want_shoot = bool(
            keys[pygame.K_RETURN]
            or keys[pygame.K_KP_ENTER]
            or keys[pygame.K_SPACE]
            or any(keys[k] for k in self.custom_action)
        )
        dx = (-1 if go_left else 0) + (1 if go_right else 0)
        dy = (-1 if go_up else 0) + (1 if go_down else 0)
        return dx, dy, want_shoot

controls = InputConfig(preset="keypad6" if args.keypad6 else None, config_path=args.controls)

_FONT_CACHE = {}

def get_font(size):
    font = _FONT_CACHE.get(size)
    if font is None:
        if os.path.exists(FONT_FILE):
            font = pygame.font.Font(FONT_FILE, size)
        else:
            font = pygame.font.SysFont("georgia", size, bold=True)
        _FONT_CACHE[size] = font
    return font

def render_deco_text(text, font, color, letter_spacing=4):
    chars = [font.render(c, True, color) for c in text]
    if not chars:
        return pygame.Surface((1, 1), pygame.SRCALPHA)
    total_width = sum(c.get_width() for c in chars) + letter_spacing * (len(chars) - 1)
    max_height = max(c.get_height() for c in chars)
    surf = pygame.Surface((total_width, max_height), pygame.SRCALPHA)
    x = 0
    for c in chars:
        surf.blit(c, (x, 0))
        x += c.get_width() + letter_spacing
    return surf

title_font = get_font(44)
banner_font = get_font(30)
lobby_font = get_font(28)
sub_font = get_font(18)
hud_font = get_font(14)
letter_font = get_font(42)
PLAYER_TAGS = {
    slot: (
        hud_font.render(f"P{slot + 1}", True, WHITE),
        hud_font.render(f"P{slot + 1}", True, SILVER),
    )
    for slot in range(MAX_PLAYERS)
}

# --- HIGHSCORE ---
DEFAULT_SCORES = [
    {"name": "AL CAPONE", "score": 1500, "level": 4},
    {"name": "BUGS MORAN", "score": 1100, "level": 3},
    {"name": "LUCKY LUCIANO", "score": 800,  "level": 3},
    {"name": "JOHN DILLINGER", "score": 500,  "level": 2},
    {"name": "ELIOT NESS", "score": 250,  "level": 1},
]

LEGACY_DEFAULT_MAP = {
    ("CAP", 1500, 4): "AL CAPONE",
    ("BUG", 1100, 3): "BUGS MORAN",
    ("LUC", 800, 3): "LUCKY LUCIANO",
    ("DIL", 500, 2): "JOHN DILLINGER",
    ("ELI", 250, 1): "ELIOT NESS",
}

def load_highscores():
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    migrated = False
                    for entry in data:
                        key = (entry.get("name"), entry.get("score"), entry.get("level", 1))
                        if key in LEGACY_DEFAULT_MAP:
                            entry["name"] = LEGACY_DEFAULT_MAP[key]
                            migrated = True
                    scores = sorted(data, key=lambda x: x["score"], reverse=True)[:5]
                    if migrated:
                        save_highscores(scores)
                    return scores
        except Exception:
            pass
    save_highscores(DEFAULT_SCORES)
    return [dict(e) for e in DEFAULT_SCORES]

def save_highscores(scores):
    scores = sorted(scores, key=lambda x: x["score"], reverse=True)[:5]
    try:
        data_dir = os.path.dirname(HIGHSCORE_FILE)
        if data_dir:
            os.makedirs(data_dir, exist_ok=True)
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            json.dump(scores, f, indent=2)
    except Exception:
        pass
    return scores

def qualifies_for_highscore(score, scores):
    return score > 0 and (len(scores) < 5 or score > scores[-1]["score"])

def get_local_player_name(client_id):
    scores = load_highscores()
    prefix = scores[0]["name"] if scores else "DET"
    return f"{prefix}-{client_id[:3].upper()}"

# --- ART DECO GRAFIK ---
def draw_deco_corner(surface, x, y, flip_x=1, flip_y=1, size=40):
    pygame.draw.lines(surface, SILVER, False, [(x, y + size * flip_y), (x, y), (x + size * flip_x, y)], 3)
    ix, iy = x + 7 * flip_x, y + 7 * flip_y
    isize = size - 13
    pygame.draw.lines(surface, WHITE, False, [(ix, iy + isize * flip_y), (ix, iy), (ix + isize * flip_x, iy)], 1)
    pygame.draw.line(surface, SILVER, (x, y), (x + 20 * flip_x, y + 20 * flip_y), 2)
    pygame.draw.rect(surface, WHITE, (x + 11 * flip_x - 3, y + 11 * flip_y - 3, 6, 6))

def draw_deco_frame(surface, rect, double=True):
    pygame.draw.rect(surface, SILVER, rect, 2)
    if double:
        pygame.draw.rect(surface, MID_GRAY, rect.inflate(-10, -10), 1)
    draw_deco_corner(surface, rect.left, rect.top, 1, 1)
    draw_deco_corner(surface, rect.right, rect.top, -1, 1)
    draw_deco_corner(surface, rect.left, rect.bottom, 1, -1)
    draw_deco_corner(surface, rect.right, rect.bottom, -1, -1)

def draw_sunburst(surface, center_x, center_y, radius):
    for i in range(16):
        angle = math.radians(180 + (180 / 15) * i)
        color = DARK_GRAY if i % 2 == 0 else (22, 22, 26)
        pygame.draw.line(surface, color, (center_x, center_y),
                         (center_x + math.cos(angle) * radius, center_y + math.sin(angle) * radius), 2)
    for r in [radius * 0.4, radius * 0.7, radius]:
        pygame.draw.circle(surface, DARK_GRAY, (center_x, center_y), int(r), 1)

def draw_film_grain(surface):
    if not game_settings.get("film_grain", True):
        return
    for _ in range(18):
        pygame.draw.circle(surface, SILVER, (random.randint(0, WIDTH), random.randint(0, HEIGHT)), 1)
    if random.random() < 0.18:
        x = random.randint(0, WIDTH)
        pygame.draw.line(surface, DARK_GRAY, (x, 0), (x, HEIGHT), 1)

# --- NÄTVERKSHANTERARE (LAN DISCOVERY, GAME UDP & HOST MIGRATION) ---
def get_broadcast_addresses():
    addrs = {"255.255.255.255"}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        parts = local_ip.split(".")
        if len(parts) == 4:
            addrs.add(f"{parts[0]}.{parts[1]}.{parts[2]}.255")
    except Exception:
        pass
    return list(addrs)

class LanSessionManager:
    def __init__(self, client_id, player_name):
        self.client_id = client_id
        self.player_name = player_name
        self.session_id = None
        self.host_id = None
        self.host_addr = None  # (ip, port)
        self.is_host = False
        self.game_port = GAME_PORT
        self.last_beacon_time = 0.0
        self.last_host_packet_time = 0.0
        self.last_input_send_time = 0.0
        self.net_error = ""

        # Host-specifikt: anslutna klienter {client_id: {"addr": (ip, port), "name": str, "last_seen": float, "slot": int}}
        self.peers = {}
        # Alla deltagare synkade för Host Migration: {client_id: {"ip": str, "port": int, "name": str, "slot": int}}
        self.roster = {}

        self.disc_sock = None
        self.game_sock = None
        self.broadcast_addrs = get_broadcast_addresses()

    def _create_udp_socket(self, bind_port=0, broadcast=False):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except Exception:
                pass
        if broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setblocking(False)
        sock.bind(("0.0.0.0", bind_port))
        return sock

    def start_as_host(self):
        self.close()
        self.session_id = str(uuid.uuid4())
        self.host_id = self.client_id
        self.is_host = True
        self.peers = {}
        self.roster = {
            self.client_id: {"ip": "127.0.0.1", "port": GAME_PORT, "name": self.player_name, "slot": 0}
        }
        try:
            self.disc_sock = self._create_udp_socket(bind_port=0, broadcast=True)
            self.game_sock = self._create_udp_socket(bind_port=GAME_PORT, broadcast=False)
            self.last_beacon_time = 0.0  # Skicka beacon direkt
            return True
        except Exception as e:
            self.net_error = f"NÄTVERKSFEL (HOST): {e}"
            return False

    def join_session(self, session_info):
        self.close()
        self.session_id = session_info["sessionId"]
        self.host_id = session_info["hostId"]
        self.host_addr = (session_info["ip"], session_info["gamePort"])
        self.is_host = False
        try:
            self.game_sock = self._create_udp_socket(bind_port=0, broadcast=False)
            self.last_host_packet_time = time.time()
            # Skicka JOIN-begäran
            join_pkt = {
                "type": "JOIN",
                "sessionId": self.session_id,
                "clientId": self.client_id,
                "name": self.player_name,
            }
            self._send_json(self.game_sock, join_pkt, self.host_addr)
            return True
        except Exception as e:
            self.net_error = f"ANSLUTNINGSFEL: {e}"
            return False

    def _send_json(self, sock, payload, addr):
        if not sock or not addr:
            return
        try:
            data = json.dumps(payload).encode("utf-8")
            sock.sendto(data, addr)
        except Exception as e:
            self.net_error = f"SÄNDNINGSFEL: {e}"

    def broadcast_beacon(self, current_players):
        now = time.time()
        if not self.is_host or (now - self.last_beacon_time) < 1.0:
            return
        self.last_beacon_time = now
        beacon = {
            "gameId": GAME_ID,
            "sessionId": self.session_id,
            "hostId": self.client_id,
            "hostName": self.player_name,
            "currentPlayers": current_players,
            "maxPlayers": MAX_PLAYERS,
            "state": "IN_GAME",
            "gamePort": GAME_PORT,
        }
        for b_addr in self.broadcast_addrs:
            self._send_json(self.disc_sock, beacon, (b_addr, DISCOVERY_PORT))

    def promote_to_host(self):
        """Host Migration: Den kvarvarande klienten med lägst clientId tar över som Host"""
        self.is_host = True
        self.host_id = self.client_id
        self.host_addr = None
        self.peers = {}
        now = time.time()

        # Bygg upp peers från den senast synkade deltagarlistan (roster)
        for cid, info in self.roster.items():
            if cid != self.client_id:
                self.peers[cid] = {
                    "addr": (info["ip"], info["port"]),
                    "name": info["name"],
                    "last_seen": now,
                    "slot": info["slot"],
                }

        # Stäng gammal klient-socket och bind den fasta spelporten
        if self.game_sock:
            try:
                self.game_sock.close()
            except Exception:
                pass
        try:
            self.disc_sock = self._create_udp_socket(bind_port=0, broadcast=True)
            self.game_sock = self._create_udp_socket(bind_port=GAME_PORT, broadcast=False)
            self.last_beacon_time = 0.0
            # Meddela alla andra klienter att jag är den nya Hosten
            announce = {
                "type": "NEW_HOST",
                "sessionId": self.session_id,
                "newHostId": self.client_id,
                "gamePort": GAME_PORT,
            }
            for peer in self.peers.values():
                self._send_json(self.game_sock, announce, peer["addr"])
        except Exception as e:
            self.net_error = f"MIGRATIONSFEL: {e}"

    def close(self):
        for s in (self.disc_sock, self.game_sock):
            if s:
                try:
                    s.close()
                except Exception:
                    pass
        self.disc_sock = None
        self.game_sock = None
        self.broadcast_addrs = get_broadcast_addresses()

# --- LOBBY-VY ("GÅ MED I SPEL") ---
def show_lobby_screen(client_id, player_name):
    sessions = {}  # {sessionId: {"data": dict, "ip": str, "last_seen": float}}
    selected_idx = 0
    status_msg = "SÖKER EFTER PÅGÅENDE MATCHER PÅ LAN..."
    disc_sock = None

    try:
        disc_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        disc_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                disc_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except Exception:
                pass
        disc_sock.setblocking(False)
        disc_sock.bind(("0.0.0.0", DISCOVERY_PORT))
    except Exception as e:
        status_msg = f"NÄTVERKSFEL (PORT {DISCOVERY_PORT}): {e}"

    def cleanup():
        if disc_sock:
            try:
                disc_sock.close()
            except Exception:
                pass

    while True:
        clock.tick(60)
        now = time.time()

        # Läs inkommande beacons på UDP 47777
        if disc_sock:
            while True:
                try:
                    data, addr = disc_sock.recvfrom(2048)
                    pkt = json.loads(data.decode("utf-8"))
                    if (
                        pkt.get("gameId") == GAME_ID
                        and pkt.get("hostId") != client_id
                        and pkt.get("currentPlayers", 0) < pkt.get("maxPlayers", MAX_PLAYERS)
                    ):
                        sid = pkt["sessionId"]
                        sessions[sid] = {
                            "sessionId": sid,
                            "hostId": pkt["hostId"],
                            "hostName": pkt.get("hostName", "OKÄND"),
                            "currentPlayers": pkt.get("currentPlayers", 1),
                            "maxPlayers": pkt.get("maxPlayers", MAX_PLAYERS),
                            "gamePort": pkt.get("gamePort", GAME_PORT),
                            "ip": addr[0],
                            "last_seen": now,
                        }
                except BlockingIOError:
                    break
                except Exception:
                    break

        # Rensa bort sessioner som inte hört av sig på 3.5 sekunder
        expired = [sid for sid, info in sessions.items() if (now - info["last_seen"]) > 3.5]
        for sid in expired:
            del sessions[sid]

        active_list = list(sessions.values())
        if active_list:
            selected_idx = max(0, min(selected_idx, len(active_list) - 1))
        else:
            selected_idx = 0

        for event in pygame.event.get():
            if is_service_exit(event):
                cleanup()
                return "QUIT", None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    sfx.toggle_music()
                    game_settings["music_enabled"] = not sfx.music_muted
                    save_settings(game_settings)
                elif controls.is_up(event) and active_list:
                    selected_idx = (selected_idx - 1) % len(active_list)
                    sfx.play("click")
                elif controls.is_down(event) and active_list:
                    selected_idx = (selected_idx + 1) % len(active_list)
                    sfx.play("click")
                elif controls.is_left(event):
                    # Tillbaka till huvudmenyn med Vänsterpil
                    sfx.play("click")
                    cleanup()
                    return "BACK", None
                elif controls.is_action(event):
                    if active_list:
                        chosen = active_list[selected_idx]
                        net = LanSessionManager(client_id, player_name)
                        if net.join_session(chosen):
                            sfx.play("coin")
                            cleanup()
                            return "JOINED", net
                        else:
                            status_msg = net.net_error
                            sfx.play("oops")
                    else:
                        # Om listan är tom, låt Enter gå tillbaka till menyn
                        sfx.play("click")
                        cleanup()
                        return "BACK", None

        # --- RITA LOBBYN ---
        screen.fill(BLACK)
        frame_rect = pygame.Rect(30, 30, WIDTH - 60, HEIGHT - 60)
        draw_deco_frame(screen, frame_rect)

        header = render_deco_text("PÅGÅENDE MATCHER (LAN)", lobby_font, WHITE, letter_spacing=4)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 75))

        list_box = pygame.Rect(WIDTH // 2 - 280, 145, 560, 320)
        pygame.draw.rect(screen, (18, 18, 22), list_box)
        pygame.draw.rect(screen, SILVER, list_box, 1)

        if not active_list:
            empty_txt = hud_font.render(status_msg, True, SILVER)
            screen.blit(empty_txt, (WIDTH // 2 - empty_txt.get_width() // 2, 290))
        else:
            for idx, sess in enumerate(active_list[:6]):
                row_y = 165 + idx * 48
                row_rect = pygame.Rect(list_box.left + 15, row_y, list_box.width - 30, 40)
                is_sel = (idx == selected_idx)

                if is_sel:
                    pygame.draw.rect(screen, DARK_GRAY, row_rect)
                    pygame.draw.rect(screen, WHITE, row_rect, 2)
                else:
                    pygame.draw.rect(screen, (24, 24, 28), row_rect)
                    pygame.draw.rect(screen, MID_GRAY, row_rect, 1)

                name_s = hud_font.render(f"VÄRD: {sess['hostName']}  ({sess['ip']})", True, WHITE if is_sel else SILVER)
                cnt_s = hud_font.render(f"{sess['currentPlayers']}/{sess['maxPlayers']}  [ ANSLUT ]", True, WHITE if is_sel else SILVER)
                screen.blit(name_s, (row_rect.left + 15, row_y + 11))
                screen.blit(cnt_s, (row_rect.right - cnt_s.get_width() - 15, row_y + 11))

        footer = hud_font.render(f"UPP/NER: VÄLJ   |   {controls.action_label}: ANSLUT (ELLER TILLBAKA OM TOM)   |   VÄNSTER: MENY", True, MID_GRAY)
        screen.blit(footer, (WIDTH // 2 - footer.get_width() // 2, 515))

        draw_film_grain(screen)
        present_frame()

# --- INSTÄLLNINGAR, KONTROLLER & HIGH SCORE-ÅTERSTÄLLNING ---
def _event_to_code_token(event):
    if event.type != pygame.KEYDOWN:
        return None
    if event.mod & pygame.KMOD_CTRL:
        return None
    if event.key in (
        pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
        pygame.K_LALT, pygame.K_RALT, pygame.K_ESCAPE, pygame.K_m,
    ):
        return None
    if controls.is_up(event) or event.key == pygame.K_w:
        return "UP"
    if controls.is_down(event) or event.key == pygame.K_s:
        return "DOWN"
    if controls.is_left(event) or event.key == pygame.K_a:
        return "LEFT"
    if controls.is_right(event) or event.key == pygame.K_d:
        return "RIGHT"
    if controls.is_action(event) or event.key == pygame.K_SPACE:
        return "ACTION"
    return "OTHER"


def _fmt_keys(key_set):
    names = sorted({pygame.key.name(k).upper() for k in key_set})
    return " / ".join(names) if names else "-"


def show_controls_screen():
    pygame.event.clear(pygame.KEYDOWN)
    while True:
        clock.tick(60)
        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    sfx.toggle_music()
                    game_settings["music_enabled"] = not sfx.music_muted
                    save_settings(game_settings)
                elif controls.is_action(event) or controls.is_left(event) or event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "BACK"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        hdr = render_deco_text("KONTROLLER", sub_font, WHITE, letter_spacing=6)
        screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 58))
        active_mode = controls.custom_label if controls.custom_label else "STANDARD TANGENTBORD"
        mode_s = hud_font.render(f"AKTIVT LÄGE: {active_mode}", True, SILVER)
        screen.blit(mode_s, (WIDTH // 2 - mode_s.get_width() // 2, 102))

        box = pygame.Rect(85, 138, WIDTH - 170, 358)
        pygame.draw.rect(screen, (18, 18, 22), box)
        pygame.draw.rect(screen, SILVER, box, 1)

        if controls.active_preset == "keypad6":
            sub_hdr = hud_font.render("6-KNAPPARS KEYPAD", True, WHITE)
            screen.blit(sub_hdr, (WIDTH // 2 - sub_hdr.get_width() // 2, box.top + 26))

            keypad_cells = [
                [("1", "SKJUT"), ("2", "UPP"), ("3", "SKJUT")],
                [("4", "VÄNSTER"), ("5", "NER"), ("6", "HÖGER")],
            ]
            kw, kh, gx, gy = 108, 68, 24, 18
            sx0 = WIDTH // 2 - (3 * kw + 2 * gx) // 2
            sy0 = box.top + 72
            for r_i, row_cells in enumerate(keypad_cells):
                for c_i, (num_txt, fn_txt) in enumerate(row_cells):
                    kr = pygame.Rect(sx0 + c_i * (kw + gx), sy0 + r_i * (kh + gy), kw, kh)
                    pygame.draw.rect(screen, DARK_GRAY, kr)
                    pygame.draw.rect(screen, WHITE, kr, 1)
                    ns = sub_font.render(num_txt, True, WHITE)
                    fs = hud_font.render(fn_txt, True, SILVER)
                    screen.blit(ns, (kr.centerx - ns.get_width() // 2, kr.top + 10))
                    screen.blit(fs, (kr.centerx - fs.get_width() // 2, kr.top + 42))

            s1 = hud_font.render("2 = Upp   |   4 = Vänster   |   5 = Ner   |   6 = Höger", True, SILVER)
            s2 = hud_font.render("1 eller 3 = Skjut / Bekräfta", True, WHITE)
            screen.blit(s1, (WIDTH // 2 - s1.get_width() // 2, box.top + 256))
            screen.blit(s2, (WIDTH // 2 - s2.get_width() // 2, box.top + 292))
            foot_str = "SKJUT / VÄNSTER: TILLBAKA TILL INSTÄLLNINGAR"

        elif controls.custom_label:
            rows = [
                ("ANPASSAD STYRNING", WHITE),
                (f"  Upp             : {_fmt_keys(controls.custom_up)}", SILVER),
                (f"  Ner             : {_fmt_keys(controls.custom_down)}", SILVER),
                (f"  Vänster         : {_fmt_keys(controls.custom_left)}", SILVER),
                (f"  Höger           : {_fmt_keys(controls.custom_right)}", SILVER),
                (f"  Skjut / Bekräfta: {_fmt_keys(controls.custom_action)}", SILVER),
            ]
            for idx, (line, col) in enumerate(rows):
                txt = hud_font.render(line, True, col)
                screen.blit(txt, (box.left + 38, box.top + 56 + idx * 42))
            foot_str = "SKJUT / VÄNSTER: TILLBAKA TILL INSTÄLLNINGAR"

        else:
            rows = [
                ("STANDARD (TANGENTBORD)", WHITE),
                ("  Rörelse         : PILTANGENTER eller W / A / S / D", SILVER),
                ("  Skjut / Bekräfta: SPACE eller ENTER", SILVER),
                ("  Musik på / av   : M", SILVER),
                ("  Avsluta spelet  : CTRL + Q", SILVER),
            ]
            for idx, (line, col) in enumerate(rows):
                txt = hud_font.render(line, True, col)
                screen.blit(txt, (box.left + 38, box.top + 68 + idx * 46))
            foot_str = "SKJUT / VÄNSTER / ESC: TILLBAKA TILL INSTÄLLNINGAR"

        foot = hud_font.render(foot_str, True, SILVER)
        screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 535))

        draw_film_grain(screen)
        present_frame()


def show_reset_highscore_modal():
    pygame.event.clear(pygame.KEYDOWN)
    progress = 0
    status_msg = ""
    status_col = SILVER
    result_state = None
    result_until = 0

    while True:
        clock.tick(60)
        now_ms = pygame.time.get_ticks()
        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if result_state is not None:
                if event.type == pygame.KEYDOWN:
                    return result_state
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "CANCELLED"
                token = _event_to_code_token(event)
                if token is None:
                    continue
                if token == HIGHSCORE_RESET_CODE[progress]:
                    progress += 1
                    sfx.play("click")
                    if progress >= len(HIGHSCORE_RESET_CODE):
                        save_highscores(DEFAULT_SCORES)
                        sfx.play("boom")
                        status_msg = "ORDNINGEN ÄR ÅTERSTÄLLD!"
                        status_col = WHITE
                        result_state = "RESET"
                        result_until = now_ms + 1100
                else:
                    sfx.play("oops")
                    status_msg = "FEL KOD - AVBRUTEN"
                    status_col = SILVER
                    result_state = "CANCELLED"
                    result_until = now_ms + 800

        if result_state is not None and now_ms >= result_until:
            return result_state

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        modal = pygame.Rect(110, 145, WIDTH - 220, 330)
        pygame.draw.rect(screen, (18, 18, 22), modal)
        pygame.draw.rect(screen, WHITE, modal, 2)
        pygame.draw.rect(screen, SILVER, modal.inflate(-10, -10), 1)

        title_s = render_deco_text("ÅTERSTÄLL ORDNINGEN I FINSPÅNG", sub_font, WHITE, letter_spacing=2)
        if title_s.get_width() > modal.width - 36:
            title_s = render_deco_text("ÅTERSTÄLL ORDNINGEN I FINSPÅNG", hud_font, WHITE, letter_spacing=2)
        screen.blit(title_s, (WIDTH // 2 - title_s.get_width() // 2, modal.top + 34))

        sub_s = hud_font.render("MATA IN BEKRÄFTELSEKOD (SE README.MD)", True, SILVER)
        screen.blit(sub_s, (WIDTH // 2 - sub_s.get_width() // 2, modal.top + 88))

        n_steps = len(HIGHSCORE_RESET_CODE)
        box_w, gap = 36, 12
        total_w = n_steps * box_w + (n_steps - 1) * gap
        start_x = WIDTH // 2 - total_w // 2
        box_y = modal.top + 150
        for i in range(n_steps):
            r = pygame.Rect(start_x + i * (box_w + gap), box_y, box_w, box_w)
            filled = i < progress
            pygame.draw.rect(screen, DARK_GRAY if filled else (24, 24, 28), r)
            pygame.draw.rect(screen, WHITE if filled else MID_GRAY, r, 2 if filled else 1)
            if filled:
                pygame.draw.circle(screen, WHITE, r.center, 6)

        if status_msg:
            st = sub_font.render(status_msg, True, status_col)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, modal.top + 225))
        else:
            cancel_hint = "FEL KNAPP AVBRYTER" if controls.custom_label else "ESC: AVBRYT"
            hint = hud_font.render(f"STEG {progress}/{n_steps}   |   {cancel_hint}", True, MID_GRAY)
            screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, modal.top + 235))

        draw_film_grain(screen)
        present_frame()


def show_settings_screen():
    global game_settings
    pygame.event.clear(pygame.KEYDOWN)
    rows = [
        ("MUSIK", "toggle_music"),
        ("LJUDEFFEKTER", "step_sfx"),
        ("FILMKORN", "toggle_grain"),
        ("SKALNING", "step_scale"),
        ("VISA KONTROLLER", "controls"),
        ("ÅTERSTÄLL ORDNINGEN I FINSPÅNG", "reset_hs"),
        ("TILLBAKA", "back"),
    ]
    selected_idx = 0
    status_banner = ""
    status_until = 0

    def step_setting(kind, direction):
        if kind == "toggle_music":
            game_settings["music_enabled"] = not game_settings.get("music_enabled", True)
        elif kind == "step_sfx":
            labels = [lbl for lbl, _ in SFX_VOLUME_STEPS]
            cur = game_settings.get("sfx_level", "NORMAL")
            cur_i = labels.index(cur) if cur in labels else 2
            game_settings["sfx_level"] = labels[(cur_i + direction) % len(labels)]
        elif kind == "toggle_grain":
            game_settings["film_grain"] = not game_settings.get("film_grain", True)
        elif kind == "step_scale":
            cur = game_settings.get("scale_mode", "ANPASSA")
            cur_i = SCALE_MODES.index(cur) if cur in SCALE_MODES else 0
            game_settings["scale_mode"] = SCALE_MODES[(cur_i + direction) % len(SCALE_MODES)]
        apply_settings(game_settings)
        save_settings(game_settings)
        sfx.play("click")

    while True:
        clock.tick(60)
        now_ms = pygame.time.get_ticks()
        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    sfx.toggle_music()
                    game_settings["music_enabled"] = not sfx.music_muted
                    save_settings(game_settings)
                elif event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "MENU"
                elif controls.is_up(event):
                    selected_idx = (selected_idx - 1) % len(rows)
                    sfx.play("click")
                elif controls.is_down(event):
                    selected_idx = (selected_idx + 1) % len(rows)
                    sfx.play("click")
                else:
                    _, kind = rows[selected_idx]
                    if controls.is_left(event) and kind in ("toggle_music", "step_sfx", "toggle_grain", "step_scale"):
                        step_setting(kind, -1)
                    elif controls.is_right(event) and kind in ("toggle_music", "step_sfx", "toggle_grain", "step_scale"):
                        step_setting(kind, 1)
                    elif controls.is_action(event):
                        if kind in ("toggle_music", "step_sfx", "toggle_grain", "step_scale"):
                            step_setting(kind, 1)
                        elif kind == "controls":
                            sfx.play("click")
                            if show_controls_screen() == "QUIT":
                                return "QUIT"
                        elif kind == "reset_hs":
                            sfx.play("click")
                            res = show_reset_highscore_modal()
                            if res == "QUIT":
                                return "QUIT"
                            if res == "RESET":
                                status_banner = "ORDNINGEN I FINSPÅNG ÄR ÅTERSTÄLLD"
                                status_until = pygame.time.get_ticks() + 2000
                        elif kind == "back":
                            sfx.play("click")
                            return "MENU"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        hdr = render_deco_text("INSTÄLLNINGAR", title_font, WHITE, letter_spacing=4)
        screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 42))

        disp = pygame.display.get_surface()
        if disp is not None:
            dw, dh = disp.get_size()
            res_s = hud_font.render(f"AKTIV SKÄRM: {dw}x{dh}", True, MID_GRAY)
            screen.blit(res_s, (WIDTH // 2 - res_s.get_width() // 2, 92))

        panel = pygame.Rect(110, 118, WIDTH - 220, 392)
        pygame.draw.rect(screen, (18, 18, 22), panel)
        pygame.draw.rect(screen, SILVER, panel, 1)

        for idx, (label, kind) in enumerate(rows):
            ry = panel.top + 14 + idx * 52
            r_rect = pygame.Rect(panel.left + 20, ry, panel.width - 40, 42)
            is_sel = (idx == selected_idx)
            pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
            pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)

            lbl_s = hud_font.render(label, True, WHITE if is_sel else SILVER)
            screen.blit(lbl_s, (r_rect.left + 18, ry + 12))

            val_str = ""
            if kind == "toggle_music":
                val_str = "< PÅ >" if game_settings.get("music_enabled", True) else "< AV >"
            elif kind == "step_sfx":
                val_str = f"< {game_settings.get('sfx_level', 'NORMAL')} >"
            elif kind == "toggle_grain":
                val_str = "< PÅ >" if game_settings.get("film_grain", True) else "< AV >"
            elif kind == "step_scale":
                val_str = f"< {game_settings.get('scale_mode', 'ANPASSA')} >"
            elif kind in ("controls", "reset_hs"):
                val_str = "[ ÖPPNA ]"
            elif kind == "back":
                val_str = "[ MENY ]"

            val_s = hud_font.render(val_str, True, WHITE if is_sel else SILVER)
            screen.blit(val_s, (r_rect.right - val_s.get_width() - 18, ry + 12))

        if status_banner and now_ms < status_until:
            st = hud_font.render(status_banner, True, WHITE)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, 532))
        else:
            foot = hud_font.render(f"UPP/NER: VÄLJ   |   VÄNSTER/HÖGER: ÄNDRA   |   {controls.action_label}: VÄLJ", True, MID_GRAY)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 532))

        draw_film_grain(screen)
        present_frame()


# --- HUVUDMENY (SPLASH SCREEN) ---
def show_splash_screen():
    highscores = load_highscores()
    menu_options = [
        ("STARTA SPEL", "HOST", True),
        ("GÅ MED I SPEL", "LOBBY", False),
        ("INSTÄLLNINGAR", "SETTINGS", True),
    ]
    selected_option = 0
    blink_timer = 0

    while True:
        clock.tick(60)
        blink_timer += 1

        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    sfx.toggle_music()
                    game_settings["music_enabled"] = not sfx.music_muted
                    save_settings(game_settings)
                elif controls.is_up(event):
                    for _ in range(len(menu_options)):
                        selected_option = (selected_option - 1) % len(menu_options)
                        if menu_options[selected_option][2]:
                            break
                    sfx.play("click")
                elif controls.is_down(event):
                    for _ in range(len(menu_options)):
                        selected_option = (selected_option + 1) % len(menu_options)
                        if menu_options[selected_option][2]:
                            break
                    sfx.play("click")
                elif controls.is_action(event):
                    _, action_code, enabled = menu_options[selected_option]
                    if enabled:
                        sfx.play("coin")
                        return action_code

        screen.fill(BLACK)
        draw_sunburst(screen, WIDTH // 2, 210, 310)
        pygame.draw.rect(screen, BLACK, (0, 210, WIDTH, HEIGHT - 210))

        frame_rect = pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44)
        draw_deco_frame(screen, frame_rect)

        title_surf = render_deco_text("FINSPÅNG", title_font, WHITE, letter_spacing=6)
        screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 52))

        year_surf = render_deco_text("1925", sub_font, SILVER, letter_spacing=8)
        yx = WIDTH // 2 - year_surf.get_width() // 2
        yy = 118
        screen.blit(year_surf, (yx, yy))
        pygame.draw.line(screen, SILVER, (yx - 85, yy + 10), (yx - 15, yy + 10), 2)
        pygame.draw.line(screen, SILVER, (yx + year_surf.get_width() + 15, yy + 10), (yx + year_surf.get_width() + 85, yy + 10), 2)

        screen.blit(pygame.transform.scale(PLAYER_SPRITES[0], (64, 64)), (105, 64))
        screen.blit(pygame.transform.scale(SPRITE_ENEMY, (64, 64)), (WIDTH - 169, 64))

        # Topp 5 Tavla
        board_rect = pygame.Rect(WIDTH // 2 - 210, 168, 420, 205)
        pygame.draw.rect(screen, (18, 18, 22), board_rect)
        pygame.draw.rect(screen, SILVER, board_rect, 1)

        header = render_deco_text("MEST FRUKTADE I STAN", hud_font, WHITE, letter_spacing=3)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 180))
        pygame.draw.line(screen, MID_GRAY, (board_rect.left + 30, 206), (board_rect.right - 30, 206), 1)

        for idx, entry in enumerate(highscores[:5]):
            y_pos = 218 + idx * 29
            rank_str = f"{idx + 1}.  {entry['name']}"
            val_str = f"KV.{entry.get('level', 1)}   ${entry['score']}"
            color = WHITE if idx == 0 else SILVER
            r_surf = hud_font.render(rank_str, True, color)
            v_surf = hud_font.render(val_str, True, color)
            screen.blit(r_surf, (board_rect.left + 45, y_pos))
            screen.blit(v_surf, (board_rect.right - v_surf.get_width() - 45, y_pos))

        # Menyval: STARTA SPEL / GÅ MED I SPEL (gråad i arkadläge) / INSTÄLLNINGAR
        for idx, (opt, _, enabled) in enumerate(menu_options):
            oy = 390 + idx * 44
            is_sel = enabled and (idx == selected_option)
            btn_rect = pygame.Rect(WIDTH // 2 - 170, oy, 340, 36)
            if not enabled:
                pygame.draw.rect(screen, (16, 16, 20), btn_rect)
                pygame.draw.rect(screen, (48, 48, 56), btn_rect, 1)
                label_text = opt
                txt_col = (74, 74, 82)
            elif is_sel:
                pygame.draw.rect(screen, DARK_GRAY, btn_rect)
                pygame.draw.rect(screen, WHITE, btn_rect, 2)
                label_text = f"►  {opt}  ◄" if (blink_timer // 20) % 2 == 0 else opt
                txt_col = WHITE
            else:
                pygame.draw.rect(screen, (18, 18, 22), btn_rect)
                pygame.draw.rect(screen, MID_GRAY, btn_rect, 1)
                label_text = opt
                txt_col = SILVER

            opt_surf = render_deco_text(label_text, sub_font, txt_col, letter_spacing=3)
            screen.blit(opt_surf, (WIDTH // 2 - opt_surf.get_width() // 2, oy + 8))

        ctrl_text = f"UPP/NER: VÄLJ   |   {controls.action_label}: BEKRÄFTA   |   ARKADLÄGE"
        if controls.custom_label:
            ctrl_text += f"   |   {controls.custom_label}"
        ctrl = hud_font.render(ctrl_text, True, MID_GRAY)
        screen.blit(ctrl, (WIDTH // 2 - ctrl.get_width() // 2, 548))

        draw_film_grain(screen)
        present_frame()

# --- INMATNING AV 3 INITIALER ---
def enter_initials_screen(score, level):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    indices = [0, 0, 0]
    cursor = 0
    pygame.event.clear(pygame.KEYDOWN)
    opened_at = time.time()

    while True:
        clock.tick(60)
        for event in pygame.event.get():
            if is_service_exit(event):
                return None
            if event.type == pygame.KEYDOWN:
                if controls.is_up(event):
                    indices[cursor] = (indices[cursor] + 1) % len(alphabet)
                    sfx.play("click")
                elif controls.is_down(event):
                    indices[cursor] = (indices[cursor] - 1) % len(alphabet)
                    sfx.play("click")
                elif controls.is_right(event):
                    cursor = (cursor + 1) % 3
                    sfx.play("click")
                elif controls.is_left(event):
                    cursor = (cursor - 1) % 3
                    sfx.play("click")
                elif event.key == pygame.K_BACKSPACE:
                    cursor = max(0, cursor - 1)
                    sfx.play("click")
                elif controls.is_action(event):
                    if (time.time() - opened_at) >= 0.35:
                        sfx.play("key")
                        return "".join(alphabet[i] for i in indices)
                elif not (event.mod & pygame.KMOD_CTRL):
                    ch = getattr(event, "unicode", "").upper()
                    if len(ch) == 1 and ch in alphabet:
                        indices[cursor] = alphabet.index(ch)
                        cursor = min(2, cursor + 1)
                        sfx.play("click")

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(40, 40, WIDTH - 80, HEIGHT - 80))

        t1 = render_deco_text("NYTT REKORD I FINSPÅNG!", sub_font, WHITE, letter_spacing=4)
        t2 = hud_font.render(f"SLUTGILTIGT BYTE: ${score}  (KVARTER {level} - {get_level_name(level)})", True, SILVER)
        t3 = hud_font.render("SIGNERA DITT NAMN MED 3 INITIALER", True, MID_GRAY)
        screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, 110))
        screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 160))
        screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, 200))

        box_w, box_h, gap = 75, 95, 30
        start_x = WIDTH // 2 - (box_w * 3 + gap * 2) // 2
        box_y = 270

        for i in range(3):
            bx = start_x + i * (box_w + gap)
            rect = pygame.Rect(bx, box_y, box_w, box_h)
            is_active = (i == cursor)
            pygame.draw.rect(screen, (22, 22, 26), rect)
            pygame.draw.rect(screen, WHITE if is_active else MID_GRAY, rect, 3 if is_active else 1)

            if is_active:
                cx = bx + box_w // 2
                pygame.draw.polygon(screen, WHITE, [(cx, box_y - 18), (cx - 10, box_y - 6), (cx + 10, box_y - 6)])
                pygame.draw.polygon(screen, WHITE, [(cx, box_y + box_h + 18), (cx - 10, box_y + box_h + 6), (cx + 10, box_y + box_h + 6)])

            char_surf = letter_font.render(alphabet[indices[i]], True, WHITE if is_active else SILVER)
            screen.blit(char_surf, (bx + box_w // 2 - char_surf.get_width() // 2, box_y + box_h // 2 - char_surf.get_height() // 2))

        if controls.custom_label:
            instr_txt = f"UPP/NER/VÄNSTER/HÖGER: VÄLJ BOKSTAV   |   {controls.action_label}: SPARA"
        else:
            instr_txt = "A-Z / PILAR: VÄLJ BOKSTAV   |   ENTER: SPARA"
        instr = hud_font.render(instr_txt, True, SILVER)
        screen.blit(instr, (WIDTH // 2 - instr.get_width() // 2, 450))
        draw_film_grain(screen)
        present_frame()

# --- DÖDSSKÄRM (FRYST BILD UNDER DÖDSLJUDET) ---
DEATH_MESSAGES = [
    "NU SOVER DU MED FISKARNA",
    "BETONGSKORNA ÄR SNÖRDA",
    "NU HAR DU DRUCKIT DIN SISTA KOPP KAFFE",
    "NU HAR DU SATT DIN SISTA POTATIS",
    "DINA DAGAR ÄR RÄKNADE",
    "OCH DÄR GICK RIDÅN NER",
    "TACK OCH GODNATT",
    "DIN SISTA TÄRNING ÄR KASTAD",
    "DIN DÖDSRUNA ÄR SKRIVEN",
    "NU HAR DU KNAPRAT DIN SISTA MOROT",
    "DET KOKTA FLÄSKET ÄR STEKT",
    "ENKELBILJETT NER I PLURRET",
    "KISTAN ÄR SNICKRAD",
]

def show_death_overlay(frozen_frame, score, level):
    sfx.set_music_volume(0.16)
    sfx.play("scream")
    min_wait = max(1.0, sfx.get_duration("scream") + 0.08)

    backdrop = frozen_frame.copy()
    veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    veil.fill((10, 10, 14, 155))
    backdrop.blit(veil, (0, 0))

    box_rect = pygame.Rect(46, HEIGHT // 2 - 110, WIDTH - 92, 220)
    pygame.draw.rect(backdrop, (14, 14, 18), box_rect)
    draw_deco_frame(backdrop, box_rect)

    headline = random.choice(DEATH_MESSAGES)
    msg_surf = None
    for fsize, spacing in ((20, 2), (18, 1), (16, 1)):
        candidate = render_deco_text(headline, get_font(fsize), WHITE, letter_spacing=spacing)
        msg_surf = candidate
        if candidate.get_width() <= box_rect.width - 40:
            break
    backdrop.blit(msg_surf, (WIDTH // 2 - msg_surf.get_width() // 2, box_rect.top + 52))

    sub_text = f"KVARTER {level}: {get_level_name(level)}   •   DITT BYTE: ${score}"
    sub_surf = sub_font.render(sub_text, True, SILVER)
    if sub_surf.get_width() > box_rect.width - 40:
        sub_surf = hud_font.render(sub_text, True, SILVER)
    backdrop.blit(sub_surf, (WIDTH // 2 - sub_surf.get_width() // 2, box_rect.top + 104))

    opened_at = time.time()
    unlocked = False
    blink_timer = 0
    prompt_surf = render_deco_text(f"TRYCK {controls.action_label} FÖR ATT FORTSÄTTA", hud_font, WHITE, letter_spacing=2)

    while True:
        clock.tick(60)
        blink_timer += 1
        if not unlocked and (time.time() - opened_at) >= min_wait:
            unlocked = True
            pygame.event.clear(pygame.KEYDOWN)

        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if unlocked and controls.is_action(event):
                sfx.play("click")
                return "CONTINUE"

        screen.blit(backdrop, (0, 0))
        if unlocked and (blink_timer // 25) % 2 == 0:
            screen.blit(prompt_surf, (WIDTH // 2 - prompt_surf.get_width() // 2, box_rect.bottom - 52))
        draw_film_grain(screen)
        present_frame()

# --- SLUTSKÄRM ---
def show_game_over_screen(score, level, title_msg="SLUT PÅ TUREN", play_death_sfx=True):
    sfx.set_music_volume(0.16)
    if play_death_sfx:
        sfx.play("scream" if title_msg == "SLUT PÅ TUREN" else "game_over")
    scores = load_highscores()
    is_new_record = qualifies_for_highscore(score, scores)

    if is_new_record:
        initials = enter_initials_screen(score, level)
        if initials is None:
            return "QUIT"
        scores.append({"name": initials, "score": score, "level": level})
        scores = save_highscores(scores)

    blink_timer = 0
    pygame.event.clear(pygame.KEYDOWN)
    opened_at = time.time()
    while True:
        clock.tick(60)
        blink_timer += 1
        for event in pygame.event.get():
            if is_service_exit(event):
                return "QUIT"
            if controls.is_action(event):
                if (time.time() - opened_at) >= 0.35:
                    sfx.play("click")
                    sfx.set_music_volume(0.34)
                    return "SPLASH"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(60, 45, WIDTH - 120, HEIGHT - 90))

        msg = render_deco_text(title_msg, banner_font, WHITE, letter_spacing=5)
        sub_text = f"DITT BYTE: ${score}  (KVARTER {level} - {get_level_name(level)})"
        sub_score = sub_font.render(sub_text, True, SILVER)
        if sub_score.get_width() > WIDTH - 160:
            sub_score = hud_font.render(sub_text, True, SILVER)
        screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, 85))
        screen.blit(sub_score, (WIDTH // 2 - sub_score.get_width() // 2, 138))

        board_rect = pygame.Rect(WIDTH // 2 - 210, 195, 420, 235)
        pygame.draw.rect(screen, (18, 18, 22), board_rect)
        pygame.draw.rect(screen, MID_GRAY, board_rect, 1)

        header = render_deco_text("TOPP 5 - FINSPÅNG 1925", hud_font, WHITE, letter_spacing=3)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 210))
        pygame.draw.line(screen, MID_GRAY, (board_rect.left + 30, 238), (board_rect.right - 30, 238), 1)

        for idx, entry in enumerate(scores[:5]):
            y_pos = 252 + idx * 32
            rank_str = f"{idx + 1}.  {entry['name']}"
            val_str = f"KV.{entry.get('level', 1)}   ${entry['score']}"
            color = WHITE if (entry["score"] == score and is_new_record) else SILVER
            screen.blit(hud_font.render(rank_str, True, color), (board_rect.left + 45, y_pos))
            v_surf = hud_font.render(val_str, True, color)
            screen.blit(v_surf, (board_rect.right - v_surf.get_width() - 45, y_pos))

        if (blink_timer // 30) % 2 == 0:
            prompt = render_deco_text(f"TRYCK {controls.action_label} FÖR MENYN", sub_font, WHITE, letter_spacing=3)
            screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, 485))

        draw_film_grain(screen)
        present_frame()

# --- BANOR ---
LEVEL_MAPS = [
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP.......W.........W",
        "W..G.....W...C.....W",
        "W........W.........W",
        "WWWW.WWWWW...WWWW..W",
        "W............W..G..W",
        "W...C........W.....W",
        "W........WWWWW.....W",
        "W..G.....W...M.....W",
        "W........W.........W",
        "WWWW.WWWWW...WWWW..W",
        "W............W.....W",
        "W....M.......W..E..W",
        "W............W.....W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP...W.......G.....W",
        "W....W...M.........W",
        "W..WWWWWW.WWWWWW...W",
        "W........C.........W",
        "WWWW..WWWWWWW..WWWWW",
        "W..G..W.....W..G...W",
        "W.....W..K..W......W",
        "W.....W.....W..C...W",
        "WWWW..WWWW.WWWW..WWW",
        "W........W.........W",
        "W...M....W....G....W",
        "W........W.......E.W",
        "W........W.........W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP..C....W....G...KW",
        "W........W.........W",
        "W..WWWW..W..WWWWW..W",
        "W..W..G........W...W",
        "W..W.....M.....W...W",
        "W..WWWW.....WWWW...W",
        "W........C.........W",
        "WWWW..WWWWWWW..WWWWW",
        "W..G.....W.....G...W",
        "W........W.........W",
        "W..WWWW..W..WWWWW..W",
        "W....M...W......E..W",
        "W........W.........W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 4: Korsningen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP....W......W....GW",
        "W..G..W..C...W..K..W",
        "W........W.........W",
        "WWWW.WWWWWWWWWW.WWWW",
        "W........M.........W",
        "W..C..........C....W",
        "W....WW..WW..WW....W",
        "W........M.........W",
        "W..G..........G....W",
        "WWWW.WWWWWWWWWW.WWWW",
        "W........W.........W",
        "W..M.....W.....C...W",
        "W........W.......E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 5: Lagerhuset
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP..W...M..W...G..KW",
        "W...W......W.......W",
        "W...W..WW..W..WW...W",
        "W.G....W.......W...W",
        "W......W...C...W...W",
        "WWW..WWWWW..WWWW..WW",
        "W..................W",
        "W...C.........M....W",
        "WWW..WWWWW..WWWW..WW",
        "W......W.......W...W",
        "W..G...W...G...W...W",
        "W...M..W.......W...W",
        "W......W..C.......EW",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 6: Spiralkvarteret
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP......C..........W",
        "W..WWWWWWWWWWWWWW..W",
        "W..W....G.......W..W",
        "W..W..WWWWWWWW..W..W",
        "W..W..W..K...W..W..W",
        "W..W..W......W..W..W",
        "W..W..W..M...W..W.GW",
        "W..W..WWWW..WW..W..W",
        "W..W......C.....W..W",
        "W..WWWWWW..WWWWWW..W",
        "W....G........M....W",
        "W..WWWWWWWWWWWWWW..W",
        "W.......C........E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 7: Hotellkorridoren
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP.W...G.W..C..W.GKW",
        "W..W.....W.....W...W",
        "W..W..M..W.....W...W",
        "WW.WWW.WWWWW.WWW.WWW",
        "W..................W",
        "W....WWWW..WWWW....W",
        "W.C..W...M....W..G.W",
        "W....WWWW..WWWW....W",
        "W..................W",
        "WW.WWW.WWWWW.WWW.WWW",
        "W..W.....W..C..W...W",
        "W.GW..M..W.....W...W",
        "W..W.....W....GW..EW",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 8: Hamnkajen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP...W...C..W..G..KW",
        "W..G.W......W......W",
        "W....W..M...W......W",
        "WW..WWW..WWWWWW..WWW",
        "W..................W",
        "W......C.....M.....W",
        "WWWW..WWWWWWWW..WWWW",
        "W..................W",
        "W...G..........C...W",
        "WW..WWW..WWWWWW..WWW",
        "W....W......W......W",
        "W..M.W..G...W......W",
        "W....W......W....E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 9: Pelarsalen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP.......C.........W",
        "W..WW..........WW..W",
        "W..WG..........GW..W",
        "W..................W",
        "W....WW......WW....W",
        "W..M.WW..K...WW.C..W",
        "W........M.........W",
        "W....WW......WW....W",
        "W..................W",
        "W..WG..........GW..W",
        "W..WW..........WW..W",
        "W........C.........W",
        "W...............E..W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 10: Syndikatets Högkvarter
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP...W..G..C..W...KW",
        "W....W........W....W",
        "W.WW.W..WWWW..W.WW.W",
        "W....W........W....W",
        "WWWW.WWW....WWW.WWWW",
        "W........M.........W",
        "W..G..WWW..WWW..G..W",
        "W.....W..C...W.....W",
        "W..M..W......W..C..W",
        "WWWW.WWW....WWW.WWWW",
        "W....W........W....W",
        "W.WW.W..G..M..W.WW.W",
        "W.............W..E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
]

LEVEL_NAMES = [
    "BRUKSGRÄNDEN",
    "LÖNNKROGEN",
    "BAKGATAN",
    "KORSNINGEN",
    "LAGERHUSET",
    "SPIRALKVARTERET",
    "HOTELLKORRIDOREN",
    "HAMNKAJEN",
    "PELARSALEN",
    "SYNDIKATETS HÖGKVARTER",
]

def get_level_name(level_num):
    return LEVEL_NAMES[(level_num - 1) % len(LEVEL_NAMES)]

OFFSET_X = (WIDTH - (20 * TILE_SIZE)) // 2
OFFSET_Y = 55

# --- SPELENTITETER ---
class Player:
    CORNER_NUDGE_PX = 13

    def __init__(self, cid, name, x, y, slot=0, health=500.0, score=0):
        self.cid = cid
        self.name = name
        self.slot = slot
        self.rect = pygame.Rect(x + 9, y + 9, 20, 20)
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)
        self.speed = 2.35
        self.dir = (1, 0)
        self.health = health
        self.score = score
        self.shoot_cooldown = 0
        self.muzzle_flash = 0
        self.walk_tick = 0.0
        self.hurt_timer = 0.0
        self.hurt_sfx_cd = 0.0
        self.hurt_spark_cd = 0.0

    def reset_position(self, x, y):
        offset = self.slot * 4
        self.rect.topleft = (x + 7 + (offset % 6), y + 7 + (offset % 6))
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)

    def _nudge_around_corner(self, axis, move_dir, step, hit_walls, walls):
        if len(hit_walls) != 1:
            return
        w = hit_walls[0]
        nudge_limit = self.CORNER_NUDGE_PX

        if axis == "y":
            right_overlap = w.right - self.rect.left
            left_overlap = self.rect.right - w.left
            if 0 < right_overlap <= nudge_limit:
                probe = self.rect.copy()
                probe.left = w.right
                probe.y += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    nudge = min(float(right_overlap), step * 0.95)
                    prev_fx = self.fx
                    self.fx += nudge
                    self.rect.x = round(self.fx)
                    if any(self.rect.colliderect(other) for other in walls):
                        self.fx = prev_fx
                        self.rect.x = round(self.fx)
            elif 0 < left_overlap <= nudge_limit:
                probe = self.rect.copy()
                probe.right = w.left
                probe.y += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    nudge = min(float(left_overlap), step * 0.95)
                    prev_fx = self.fx
                    self.fx -= nudge
                    self.rect.x = round(self.fx)
                    if any(self.rect.colliderect(other) for other in walls):
                        self.fx = prev_fx
                        self.rect.x = round(self.fx)

        elif axis == "x":
            bottom_overlap = w.bottom - self.rect.top
            top_overlap = self.rect.bottom - w.top
            if 0 < bottom_overlap <= nudge_limit:
                probe = self.rect.copy()
                probe.top = w.bottom
                probe.x += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    nudge = min(float(bottom_overlap), step * 0.95)
                    prev_fy = self.fy
                    self.fy += nudge
                    self.rect.y = round(self.fy)
                    if any(self.rect.colliderect(other) for other in walls):
                        self.fy = prev_fy
                        self.rect.y = round(self.fy)
            elif 0 < top_overlap <= nudge_limit:
                probe = self.rect.copy()
                probe.bottom = w.top
                probe.x += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    nudge = min(float(top_overlap), step * 0.95)
                    prev_fy = self.fy
                    self.fy -= nudge
                    self.rect.y = round(self.fy)
                    if any(self.rect.colliderect(other) for other in walls):
                        self.fy = prev_fy
                        self.rect.y = round(self.fy)

    def move_with_input(self, dx, dy, walls, dt_scale=1.0):
        if dx != 0 or dy != 0:
            self.dir = (dx, dy)
            self.walk_tick += dt_scale
            length = math.hypot(dx, dy)
            step = self.speed * dt_scale
            move_x = (dx / length) * step
            move_y = (dy / length) * step

            self.fx += move_x
            self.rect.x = round(self.fx)
            hit_x = [w for w in walls if self.rect.colliderect(w)]
            if hit_x:
                for wall in hit_x:
                    if move_x > 0: self.rect.right = wall.left
                    if move_x < 0: self.rect.left = wall.right
                self.fx = float(self.rect.x)
                if dy == 0 and dx != 0:
                    self._nudge_around_corner("x", dx, step, hit_x, walls)

            self.fy += move_y
            self.rect.y = round(self.fy)
            hit_y = [w for w in walls if self.rect.colliderect(w)]
            if hit_y:
                for wall in hit_y:
                    if move_y > 0: self.rect.bottom = wall.top
                    if move_y < 0: self.rect.top = wall.bottom
                self.fy = float(self.rect.y)
                if dx == 0 and dy != 0:
                    self._nudge_around_corner("y", dy, step, hit_y, walls)

        self.health -= 0.055 * dt_scale
        if self.shoot_cooldown > 0:
            self.shoot_cooldown = max(0, self.shoot_cooldown - 1)
        if self.muzzle_flash > 0:
            self.muzzle_flash = max(0, self.muzzle_flash - 1)
        if self.hurt_timer > 0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt_scale)
        if self.hurt_sfx_cd > 0:
            self.hurt_sfx_cd = max(0.0, self.hurt_sfx_cd - dt_scale)
        if self.hurt_spark_cd > 0:
            self.hurt_spark_cd = max(0.0, self.hurt_spark_cd - dt_scale)

    def draw(self, surface, is_local=False):
        idx = self.slot % len(PLAYER_SPRITES)
        is_hurt = self.hurt_timer > 0
        now_ms = pygame.time.get_ticks()
        hurt_flash = is_hurt and ((now_ms // 75) % 2 == 0)
        jitter_x = (-1 if (now_ms // 45) % 2 == 0 else 1) if is_hurt else 0
        if hurt_flash:
            img = PLAYER_SPRITES_HURT_LEFT[idx] if self.dir[0] < 0 else PLAYER_SPRITES_HURT[idx]
        else:
            img = PLAYER_SPRITES_LEFT[idx] if self.dir[0] < 0 else PLAYER_SPRITES[idx]
        bob = -1 if (int(self.walk_tick) // 10) % 2 == 1 else 0
        sprite_pos = (self.rect.centerx - img.get_width() // 2 + jitter_x,
                      self.rect.centery - img.get_height() // 2 + bob)

        surface.blit(img, sprite_pos)

        length = math.hypot(self.dir[0], self.dir[1])
        if length > 0:
            nx, ny = self.dir[0] / length, self.dir[1] / length
            if abs(nx) >= 0.25:
                dx_p, dy_p = 0.0, 1.0
            else:
                dx_p, dy_p = -ny, nx
            cx = self.rect.centerx + jitter_x
            by = self.rect.centery + 2 + bob

            # Träkolv bakom lådan
            stock_a = (cx - nx * 4, by - ny * 4 + dy_p * 1)
            stock_b = (cx + nx * 3, by + ny * 3)
            pygame.draw.line(surface, MID_GRAY, stock_a, stock_b, 3)
            pygame.draw.line(surface, BLACK, stock_a, stock_b, 1)

            # Låda med ljus överkant
            rec_a = (cx + nx * 2, by + ny * 2)
            rec_b = (cx + nx * 12, by + ny * 12)
            pygame.draw.line(surface, BLACK, rec_a, rec_b, 5)
            pygame.draw.line(surface, DARK_GRAY, rec_a, rec_b, 3)
            pygame.draw.line(
                surface,
                SILVER,
                (rec_a[0] - dx_p * 1.5, rec_a[1] - dy_p * 1.5),
                (rec_b[0] - dx_p * 1.5, rec_b[1] - dy_p * 1.5),
                1,
            )

            # Stålpipa + vit Cutts-mynningsbroms
            bar_a = (cx + nx * 12, by + ny * 12)
            bar_b = (cx + nx * 21, by + ny * 21)
            comp_a = (cx + nx * 19, by + ny * 19)
            comp_b = (cx + nx * 22, by + ny * 22)
            pygame.draw.line(surface, BLACK, bar_a, bar_b, 4)
            pygame.draw.line(surface, SILVER, bar_a, bar_b, 2)
            pygame.draw.line(surface, WHITE, comp_a, comp_b, 3)

            # Vertikalt framgrepp framför magasinet
            grip_top = (cx + nx * 16.5 + dx_p * 1, by + ny * 16.5 + dy_p * 1)
            grip_bot = (cx + nx * 16.5 + dx_p * 5, by + ny * 16.5 + dy_p * 5)
            pygame.draw.line(surface, BLACK, grip_top, grip_bot, 3)
            pygame.draw.line(surface, MID_GRAY, grip_top, grip_bot, 2)

            # Trummagasin med silverring och centrumnit
            drum_x = int(round(cx + nx * 9.5 + dx_p * 4.5))
            drum_y = int(round(by + ny * 9.5 + dy_p * 4.5))
            pygame.draw.circle(surface, BLACK, (drum_x, drum_y), 5)
            pygame.draw.circle(surface, DARK_GRAY, (drum_x, drum_y), 4)
            pygame.draw.circle(surface, SILVER, (drum_x, drum_y), 4, 1)
            pygame.draw.circle(surface, WHITE, (drum_x, drum_y), 1)

            if self.muzzle_flash > 0:
                fx, fy = int(round(comp_b[0] + nx * 3)), int(round(comp_b[1] + ny * 3))
                pygame.draw.circle(surface, SILVER, (fx, fy), 5)
                pygame.draw.circle(surface, WHITE, (fx, fy), 3)
                pygame.draw.line(surface, WHITE, (fx - 5, fy), (fx + 5, fy), 1)
                pygame.draw.line(surface, WHITE, (fx, fy - 5), (fx, fy + 5), 1)
                pygame.draw.line(surface, SILVER, (fx - 4, fy - 4), (fx + 4, fy + 4), 1)
                pygame.draw.line(surface, SILVER, (fx - 4, fy + 4), (fx + 4, fy - 4), 1)

        # Rita spelarnummer (P1-P4) ovanför hatten i Co-op
        tag = PLAYER_TAGS[idx][0 if is_local else 1]
        surface.blit(tag, (self.rect.centerx - tag.get_width() // 2, self.rect.top - 22))

class Bullet:
    def __init__(self, x, y, direction, owner_id):
        self.x = float(x)
        self.y = float(y)
        self.prev_x = self.x
        self.prev_y = self.y
        self.rect = pygame.Rect(0, 0, 6, 6)
        self.rect.center = (round(self.x), round(self.y))
        length = math.hypot(direction[0], direction[1]) or 1
        self.vx = (direction[0] / length) * 9.5
        self.vy = (direction[1] / length) * 9.5
        self.owner_id = owner_id

    def update(self, dt_scale=1.0):
        self.prev_x = self.x
        self.prev_y = self.y
        self.x += self.vx * dt_scale
        self.y += self.vy * dt_scale
        self.rect.center = (round(self.x), round(self.y))

    def draw(self, surface):
        tail = (round(self.x - self.vx * 0.75), round(self.y - self.vy * 0.75))
        head = (round(self.x), round(self.y))
        pygame.draw.line(surface, SILVER, tail, head, 2)
        pygame.draw.circle(surface, WHITE, head, 3)

class Enemy:
    def __init__(self, x, y, speed_bonus=0):
        self.rect = pygame.Rect(x + 8, y + 8, 22, 22)
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)
        self.speed = min(1.85, 1.05 + speed_bonus)
        self.facing_left = False
        self.walk_tick = float(random.randint(0, 10))
        self.slide_dir = random.choice((-1, 1))
        self.wall_axis = None

    def _try_move_axis(self, axis, delta, walls):
        if axis == "x":
            prev = self.fx
            self.fx += delta
            self.rect.x = round(self.fx)
            hits = [w for w in walls if self.rect.colliderect(w)]
            if hits:
                for wall in hits:
                    if delta > 0:
                        self.rect.right = wall.left
                    elif delta < 0:
                        self.rect.left = wall.right
                self.fx = float(self.rect.x)
            return self.fx - prev, hits
        else:
            prev = self.fy
            self.fy += delta
            self.rect.y = round(self.fy)
            hits = [w for w in walls if self.rect.colliderect(w)]
            if hits:
                for wall in hits:
                    if delta > 0:
                        self.rect.bottom = wall.top
                    elif delta < 0:
                        self.rect.top = wall.bottom
                self.fy = float(self.rect.y)
            return self.fy - prev, hits

    def _corner_slide_dir(self, axis, move_dir, hit_walls, walls):
        if len(hit_walls) != 1:
            return None
        w = hit_walls[0]
        limit = 14
        if axis == "x":
            top_ov = self.rect.bottom - w.top
            bot_ov = w.bottom - self.rect.top
            if 0 < top_ov <= limit:
                probe = self.rect.copy()
                probe.bottom = w.top
                probe.x += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    return -1
            if 0 < bot_ov <= limit:
                probe = self.rect.copy()
                probe.top = w.bottom
                probe.x += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    return 1
        else:
            left_ov = self.rect.right - w.left
            right_ov = w.right - self.rect.left
            if 0 < left_ov <= limit:
                probe = self.rect.copy()
                probe.right = w.left
                probe.y += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    return -1
            if 0 < right_ov <= limit:
                probe = self.rect.copy()
                probe.left = w.right
                probe.y += 2 if move_dir > 0 else -2
                if not any(probe.colliderect(other) for other in walls):
                    return 1
        return None

    def update(self, players_dict, walls, dt_scale=1.0):
        if not players_dict:
            return
        # Sikta på närmaste levande spelare
        target = min(
            players_dict.values(),
            key=lambda p: math.hypot(p.rect.centerx - self.rect.centerx, p.rect.centery - self.rect.centery)
        )
        dx = target.rect.centerx - self.rect.centerx
        dy = target.rect.centery - self.rect.centery
        dist = math.hypot(dx, dy)
        if dist <= 0:
            return

        self.walk_tick += dt_scale
        step = self.speed * dt_scale
        mx = (dx / dist) * step
        my = (dy / dist) * step
        start_x = self.fx

        moved_x, hit_x = self._try_move_axis("x", mx, walls)
        moved_y, hit_y = self._try_move_axis("y", my, walls)

        if hit_x and not hit_y:
            corner_sy = self._corner_slide_dir("x", mx, hit_x, walls)
            if corner_sy is not None:
                self.slide_dir = corner_sy
                self.wall_axis = "x"
            elif self.wall_axis != "x":
                self.wall_axis = "x"
                if abs(dy) >= 6:
                    self.slide_dir = 1 if dy > 0 else -1
            sy = self.slide_dir
            extra_y = sy * step - moved_y
            em, eh = self._try_move_axis("y", extra_y, walls)
            if eh and abs(moved_y + em) < 0.1:
                self.slide_dir = -sy
        elif hit_y and not hit_x:
            corner_sx = self._corner_slide_dir("y", my, hit_y, walls)
            if corner_sx is not None:
                self.slide_dir = corner_sx
                self.wall_axis = "y"
            elif self.wall_axis != "y":
                self.wall_axis = "y"
                if abs(dx) >= 6:
                    self.slide_dir = 1 if dx > 0 else -1
            sx = self.slide_dir
            extra_x = sx * step - moved_x
            em, eh = self._try_move_axis("x", extra_x, walls)
            if eh and abs(moved_x + em) < 0.1:
                self.slide_dir = -sx
        elif hit_x and hit_y:
            self.wall_axis = None
            self.slide_dir = -self.slide_dir
            em_x, _ = self._try_move_axis("x", self.slide_dir * step, walls)
            if abs(em_x) < 0.1:
                self._try_move_axis("y", self.slide_dir * step, walls)
        else:
            self.wall_axis = None

        net_x = self.fx - start_x
        if net_x < -0.2:
            self.facing_left = True
        elif net_x > 0.2:
            self.facing_left = False
        elif not hit_x:
            if dx < -6:
                self.facing_left = True
            elif dx > 6:
                self.facing_left = False

    def draw(self, surface):
        bob = -1 if (int(self.walk_tick) // 11) % 2 == 1 else 0
        shadow_rect = pygame.Rect(self.rect.centerx - 10, self.rect.bottom - 5, 20, 7)
        pygame.draw.ellipse(surface, (28, 28, 34), shadow_rect)
        img = SPRITE_ENEMY_LEFT if self.facing_left else SPRITE_ENEMY
        surface.blit(img, (self.rect.centerx - img.get_width() // 2, self.rect.centery - img.get_height() // 2 + bob))

class Generator:
    def __init__(self, x, y, level):
        self.rect = pygame.Rect(x + 2, y + 2, 34, 34)
        self.hp = 3 + (level // 3)
        self.level = level
        self.spawn_delay = max(105, 225 - (level * 15))
        self.spawn_timer = random.randint(45, self.spawn_delay)

    def update(self, enemies):
        self.spawn_timer -= 1
        if self.spawn_timer <= 0:
            self.spawn_timer = self.spawn_delay
            if len(enemies) < 32:
                enemies.append(Enemy(self.rect.x, self.rect.y, speed_bonus=(self.level - 1) * 0.10))

    def draw(self, surface):
        surface.blit(SPRITE_DOOR, self.rect.topleft)
        if self.spawn_timer < 25:
            pygame.draw.rect(surface, WHITE, (self.rect.centerx - 5, self.rect.top + 9, 10, 4))

def build_level_geometry(level_num):
    layout = LEVEL_MAPS[(level_num - 1) % len(LEVEL_MAPS)]
    walls, floor_tiles = [], []
    generators, coffees, money, keys_items = [], [], [], []
    spawn_pos = (OFFSET_X + TILE_SIZE, OFFSET_Y + TILE_SIZE)
    exit_rect = None

    for row_idx, row in enumerate(layout):
        for col_idx, cell in enumerate(row):
            x = OFFSET_X + col_idx * TILE_SIZE
            y = OFFSET_Y + row_idx * TILE_SIZE
            if cell == "W":
                walls.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            else:
                floor_tiles.append((x, y))
                if cell == "P":
                    spawn_pos = (x, y)
                elif cell == "G":
                    generators.append(Generator(x, y, level_num))
                elif cell == "C":
                    coffees.append(pygame.Rect(x + 7, y + 7, 24, 24))
                elif cell == "M":
                    money.append(pygame.Rect(x + 6, y + 6, 26, 26))
                elif cell == "K":
                    keys_items.append(pygame.Rect(x + 6, y + 6, 26, 26))
                elif cell == "E":
                    exit_rect = pygame.Rect(x + 3, y + 3, 32, 32)

    has_key = (len(keys_items) == 0)
    level_bg = pygame.Surface((WIDTH, HEIGHT)).convert()
    level_bg.fill(BLACK)
    for pos in floor_tiles:
        level_bg.blit(TILE_FLOOR, pos)
    for w in walls:
        level_bg.blit(TILE_WALL, w.topleft)
    return spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, exit_rect, has_key, level_bg

# --- HUVUDLOOP FÖR SPEL (STÖDER BÅDE HOST & KLIENT + HOST MIGRATION) ---
def play_game(net: LanSessionManager):
    level = 1
    spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, exit_rect, has_key, level_bg = build_level_geometry(level)
    enemies, bullets, hit_sparks = [], [], []

    # Alla aktiva spelare i sessionen {client_id: Player}
    players = {
        net.client_id: Player(net.client_id, net.player_name, spawn_pos[0], spawn_pos[1], slot=0)
    }
    peer_inputs = {}  # {client_id: {"dx": int, "dy": int, "shoot": bool}}
    pending_sfx = []  # Ljudeffekter att skicka till klienter
    pending_fx = []   # Träffgnistor att skicka till klienter

    level_banner_timer = 90
    banner_text = f"KVARTER {level} - {get_level_name(level)}"
    pulse_timer = 0
    low_hp_timer = 0
    state_sync_timer = 0
    last_known_score = 0
    last_known_level = 1

    def trigger_banner(text, duration=90):
        nonlocal banner_text, level_banner_timer
        banner_text = text
        level_banner_timer = duration

    while True:
        dt_ms = clock.tick(60)
        dt_scale = min(dt_ms / (1000.0 / 60.0), 1.5)
        pulse_timer += 1
        now = time.time()

        for event in pygame.event.get():
            if is_service_exit(event):
                net.close()
                return "QUIT"
            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                sfx.toggle_music()
                game_settings["music_enabled"] = not sfx.music_muted
                save_settings(game_settings)

        keys = pygame.key.get_pressed()
        mods = pygame.key.get_mods()
        ctrl_held = bool(mods & pygame.KMOD_CTRL)
        dx, dy, want_shoot = controls.get_gameplay_input(keys, ctrl_held)

        # =====================================================================
        # LÄGE A: JAG ÄR HOST (AUKTORITATIV SIMULERING + BEACONS)
        # =====================================================================
        if net.is_host:
            net.broadcast_beacon(len(players))

            # 1. Läs inkommande paket från klienter (JOIN, INPUT, LEAVE)
            while True:
                try:
                    data, addr = net.game_sock.recvfrom(4096)
                    pkt = json.loads(data.decode("utf-8"))
                    if pkt.get("sessionId") != net.session_id:
                        continue
                    cid = pkt.get("clientId")
                    ptype = pkt.get("type")

                    if ptype == "JOIN":
                        if cid in players:
                            net.peers[cid]["addr"] = addr
                            net.peers[cid]["last_seen"] = now
                        elif len(players) >= MAX_PLAYERS:
                            net._send_json(net.game_sock, {"type": "SESSION_FULL"}, addr)
                        else:
                            used_slots = {p.slot for p in players.values()}
                            free_slot = next((s for s in range(MAX_PLAYERS) if s not in used_slots), len(players))
                            pname = pkt.get("name", f"P{free_slot + 1}")
                            net.peers[cid] = {"addr": addr, "name": pname, "last_seen": now, "slot": free_slot}
                            new_p = Player(cid, pname, spawn_pos[0], spawn_pos[1], slot=free_slot)
                            new_p.reset_position(spawn_pos[0], spawn_pos[1])
                            players[cid] = new_p
                            sfx.play("key")
                            pending_sfx.append("key")
                            trigger_banner(f"{pname} ANSLÖT!", 75)

                    elif ptype == "INPUT" and cid in players:
                        net.peers[cid]["last_seen"] = now
                        net.peers[cid]["addr"] = addr
                        peer_inputs[cid] = {
                            "dx": int(pkt.get("dx", 0)),
                            "dy": int(pkt.get("dy", 0)),
                            "shoot": bool(pkt.get("shoot", False)),
                        }
                except BlockingIOError:
                    break
                except Exception:
                    break

            # 2. Rensa klienter som tappat kontakten (> 3.5 sek)
            for cid in list(net.peers.keys()):
                if (now - net.peers[cid]["last_seen"]) > 3.5:
                    del net.peers[cid]
                    players.pop(cid, None)
                    peer_inputs.pop(cid, None)

            # 3. Uppdatera samtliga spelare
            for cid, p in list(players.items()):
                if cid == net.client_id:
                    p_dx, p_dy, p_shoot = dx, dy, want_shoot
                else:
                    inp = peer_inputs.get(cid, {"dx": 0, "dy": 0, "shoot": False})
                    p_dx, p_dy, p_shoot = inp["dx"], inp["dy"], inp["shoot"]

                p.move_with_input(p_dx, p_dy, walls, dt_scale)
                if p_shoot and p.shoot_cooldown == 0:
                    dlen = math.hypot(p.dir[0], p.dir[1]) or 1
                    nx, ny = p.dir[0] / dlen, p.dir[1] / dlen
                    mx = p.rect.centerx + nx * 10
                    my = p.rect.centery + 2 + ny * 10
                    m_probe = pygame.Rect(round(mx) - 3, round(my) - 3, 6, 6)
                    if any(m_probe.colliderect(w) for w in walls):
                        mx, my = p.rect.centerx, p.rect.centery + 2
                    bullets.append(Bullet(mx, my, p.dir, cid))
                    p.shoot_cooldown = 12
                    p.muzzle_flash = 3
                    sfx.play("shoot")
                    pending_sfx.append("shoot")

            # 4. Uppdatera kulor (svepande träffkontroll + generös fiende-hitbox)
            for b in bullets[:]:
                b.update(dt_scale)
                if any(b.rect.colliderect(w) for w in walls):
                    bullets.remove(b)
                    continue
                seg = ((b.prev_x, b.prev_y), (b.x, b.y))
                hit = False
                for e in enemies[:]:
                    hit_box = e.rect.inflate(14, 14)
                    if b.rect.colliderect(hit_box) or bool(hit_box.clipline(seg)):
                        enemies.remove(e)
                        if b.owner_id in players:
                            players[b.owner_id].score += 10
                        sfx.play("hit")
                        pending_sfx.append("hit")
                        hit_sparks.append([e.rect.centerx, e.rect.centery, 5])
                        pending_fx.append([e.rect.centerx, e.rect.centery])
                        hit = True
                        break
                if hit:
                    bullets.remove(b)
                    continue
                for g in generators[:]:
                    gen_box = g.rect.inflate(4, 4)
                    if b.rect.colliderect(gen_box) or bool(gen_box.clipline(seg)):
                        g.hp -= 1
                        hit_sparks.append([g.rect.centerx, g.rect.centery, 5])
                        pending_fx.append([g.rect.centerx, g.rect.centery])
                        if g.hp <= 0:
                            generators.remove(g)
                            if b.owner_id in players:
                                players[b.owner_id].score += 50
                            sfx.play("boom")
                            pending_sfx.append("boom")
                        else:
                            sfx.play("hit")
                            pending_sfx.append("hit")
                        bullets.remove(b)
                        break
                for c in coffees[:]:
                    if b.rect.colliderect(c):
                        coffees.remove(c)
                        sfx.play("oops")
                        pending_sfx.append("oops")
                        if b in bullets: bullets.remove(b)
                        break

            # 5. Uppdatera generatorer & fiender
            for g in generators:
                g.update(enemies)
            for e in enemies:
                e.update(players, walls, dt_scale)
                for p in players.values():
                    if e.rect.colliderect(p.rect):
                        p.health -= 0.55 * dt_scale
                        p.hurt_timer = 14.0
                        if p.hurt_sfx_cd <= 0:
                            p.hurt_sfx_cd = 16.0
                            sfx.play("hurt")
                            pending_sfx.append("hurt")
                        if p.hurt_spark_cd <= 0:
                            p.hurt_spark_cd = 7.0
                            sx = int((p.rect.centerx + e.rect.centerx) * 0.5 + random.randint(-4, 4))
                            sy = int((p.rect.centery + e.rect.centery) * 0.5 + random.randint(-4, 4))
                            hit_sparks.append([sx, sy, 5])
                            pending_fx.append([sx, sy])

            # 6. Föremål (Kaffe, Pengar, Nyckel)
            for p in players.values():
                for c in coffees[:]:
                    if p.rect.colliderect(c):
                        coffees.remove(c)
                        p.health = min(999, p.health + 100)
                        sfx.play("coffee")
                        pending_sfx.append("coffee")
                for m in money[:]:
                    if p.rect.colliderect(m):
                        money.remove(m)
                        p.score += 100
                        sfx.play("coin")
                        pending_sfx.append("coin")
                for k in keys_items[:]:
                    if p.rect.colliderect(k):
                        keys_items.remove(k)
                        has_key = True
                        p.score += 50
                        sfx.play("key")
                        pending_sfx.append("key")

            # 7. Nästa kvarter om någon når upplåst utgång
            if exit_rect and has_key and any(p.rect.colliderect(exit_rect) for p in players.values()):
                for p in players.values():
                    p.score += 200 * level
                level += 1
                spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, exit_rect, has_key, level_bg = build_level_geometry(level)
                enemies, bullets, hit_sparks = [], [], []
                for p in players.values():
                    p.reset_position(spawn_pos[0], spawn_pos[1])
                sfx.play("level_up")
                pending_sfx.append("level_up")
                trigger_banner(f"KVARTER {level} - {get_level_name(level)}", 90)

            # 8. Ta bort utslagna spelare (om lokal spelare dör -> Game Over, Hosten migreras automatiskt till kvarvarande!)
            dead_ids = [cid for cid, p in players.items() if p.health <= 0]
            for cid in dead_ids:
                if cid == net.client_id:
                    my_p = players[cid]
                    net.close()
                    frozen = screen.copy()
                    if show_death_overlay(frozen, my_p.score, level) == "QUIT":
                        return "QUIT"
                    return show_game_over_screen(my_p.score, level, play_death_sfx=False)
                else:
                    players.pop(cid, None)
                    net.peers.pop(cid, None)

            # 9. Synka deltagarlistan (roster) & skicka världstillstånd (20 Hz)
            roster_sync = {
                net.client_id: {"ip": "127.0.0.1", "port": GAME_PORT, "name": net.player_name, "slot": players[net.client_id].slot}
            }
            for cid, peer in net.peers.items():
                if cid in players:
                    roster_sync[cid] = {
                        "ip": peer["addr"][0],
                        "port": peer["addr"][1],
                        "name": peer["name"],
                        "slot": players[cid].slot,
                    }
            net.roster = roster_sync

            state_sync_timer += 1
            if state_sync_timer >= 3 and net.peers:
                state_sync_timer = 0
                state_pkt = {
                    "type": "STATE",
                    "sessionId": net.session_id,
                    "hostId": net.client_id,
                    "level": level,
                    "hasKey": has_key,
                    "roster": roster_sync,
                    "sfx": list(set(pending_sfx)),
                    "players": {
                        cid: {
                            "name": p.name, "slot": p.slot,
                            "x": p.rect.x, "y": p.rect.y,
                            "dx": p.dir[0], "dy": p.dir[1],
                            "hp": round(p.health, 1), "score": p.score,
                            "flash": p.muzzle_flash, "walk": int(p.walk_tick),
                            "hurt": int(round(p.hurt_timer)),
                        } for cid, p in players.items()
                    },
                    "enemies": [[e.rect.x, e.rect.y, int(e.facing_left), int(e.walk_tick)] for e in enemies],
                    "generators": [[g.rect.x, g.rect.y, g.hp, g.spawn_timer] for g in generators],
                    "bullets": [[round(b.x), round(b.y), round(b.vx, 1), round(b.vy, 1)] for b in bullets],
                    "fx": pending_fx,
                    "coffees": [[c.x, c.y] for c in coffees],
                    "money": [[m.x, m.y] for m in money],
                    "keys": [[k.x, k.y] for k in keys_items],
                }
                pending_sfx.clear()
                pending_fx.clear()
                for peer in net.peers.values():
                    net._send_json(net.game_sock, state_pkt, peer["addr"])

        # =====================================================================
        # LÄGE B: JAG ÄR KLIENT (SKICKA INPUT + LYSSNA PÅ HOST + HOST MIGRATION)
        # =====================================================================
        else:
            # Skicka knapptryckningar till nuvarande Host (30 Hz)
            if (now - net.last_input_send_time) >= 0.033:
                net.last_input_send_time = now
                inp_pkt = {
                    "type": "INPUT",
                    "sessionId": net.session_id,
                    "clientId": net.client_id,
                    "dx": dx,
                    "dy": dy,
                    "shoot": want_shoot,
                }
                net._send_json(net.game_sock, inp_pkt, net.host_addr)

            # Läs paket från Host
            while True:
                try:
                    data, addr = net.game_sock.recvfrom(16384)
                    pkt = json.loads(data.decode("utf-8"))
                    ptype = pkt.get("type")

                    if ptype == "SESSION_FULL":
                        net.close()
                        return show_game_over_screen(0, 1, title_msg="MATCHEN ÄR FULL (4/4)")

                    if pkt.get("sessionId") != net.session_id:
                        continue

                    if ptype == "NEW_HOST":
                        # En annan klient vann värdvalet – peka om till nya Hostens IP
                        net.host_id = pkt["newHostId"]
                        net.host_addr = (addr[0], pkt.get("gamePort", GAME_PORT))
                        net.last_host_packet_time = now
                        trigger_banner("NY VÄRD ANSLUTEN", 60)

                    elif ptype == "STATE":
                        net.last_host_packet_time = now
                        net.host_addr = addr
                        net.host_id = pkt.get("hostId", net.host_id)
                        net.roster = pkt.get("roster", net.roster)

                        new_lvl = pkt.get("level", level)
                        if new_lvl != level:
                            level = new_lvl
                            spawn_pos, walls, floor_tiles, _, _, _, _, exit_rect, _, level_bg = build_level_geometry(level)
                            hit_sparks = []
                            trigger_banner(f"KVARTER {level} - {get_level_name(level)}", 90)

                        has_key = pkt.get("hasKey", has_key)
                        for s_name in pkt.get("sfx", []):
                            sfx.play(s_name)

                        # Uppdatera spelare från Hostens världsbild
                        new_players = {}
                        for cid, pd in pkt.get("players", {}).items():
                            pl = Player(cid, pd["name"], pd["x"] - 9, pd["y"] - 9, slot=pd["slot"], health=pd["hp"], score=pd["score"])
                            pl.rect.topleft = (pd["x"], pd["y"])
                            pl.fx = float(pl.rect.x)
                            pl.fy = float(pl.rect.y)
                            pl.dir = (pd["dx"], pd["dy"])
                            pl.muzzle_flash = pd["flash"]
                            pl.walk_tick = pd["walk"]
                            pl.hurt_timer = float(pd.get("hurt", 0))
                            new_players[cid] = pl
                        players = new_players

                        if net.client_id in players:
                            last_known_score = players[net.client_id].score
                            last_known_level = level
                        elif len(players) > 0:
                            # Jag stupade på Hostens server -> Game Over
                            net.close()
                            frozen = screen.copy()
                            if show_death_overlay(frozen, last_known_score, last_known_level) == "QUIT":
                                return "QUIT"
                            return show_game_over_screen(last_known_score, last_known_level, play_death_sfx=False)

                        # Återskapa fiender, generatorer, kulor och föremål
                        enemies = []
                        for ed in pkt.get("enemies", []):
                            en = Enemy(ed[0] - 8, ed[1] - 8)
                            en.rect.topleft = (ed[0], ed[1])
                            en.fx = float(en.rect.x)
                            en.fy = float(en.rect.y)
                            en.facing_left = bool(ed[2])
                            en.walk_tick = ed[3]
                            enemies.append(en)

                        generators = []
                        for gd in pkt.get("generators", []):
                            gen = Generator(gd[0] - 2, gd[1] - 2, level)
                            gen.rect.topleft = (gd[0], gd[1])
                            gen.hp = gd[2]
                            gen.spawn_timer = gd[3]
                            generators.append(gen)

                        bullets = []
                        for bd in pkt.get("bullets", []):
                            b_dir = (bd[2], bd[3]) if len(bd) >= 4 else (1, 0)
                            bul = Bullet(bd[0], bd[1], b_dir, "")
                            bullets.append(bul)
                        for fx in pkt.get("fx", []):
                            hit_sparks.append([fx[0], fx[1], 5])

                        coffees = [pygame.Rect(c[0], c[1], 24, 24) for c in pkt.get("coffees", [])]
                        money = [pygame.Rect(m[0], m[1], 26, 26) for m in pkt.get("money", [])]
                        keys_items = [pygame.Rect(k[0], k[1], 26, 26) for k in pkt.get("keys", [])]

                except BlockingIOError:
                    break
                except Exception:
                    break

            # --- HOST MIGRATION (FAILOVER EFTER 3.0 SEKUNDERS TYSTNAD) ---
            if (now - net.last_host_packet_time) > 3.0:
                # Ta bort gamla Hosten ur aktiva spelare och deltagarlista
                players.pop(net.host_id, None)
                net.roster.pop(net.host_id, None)

                # Alla kvarvarande klienter sorterar aktiva clientId i bokstavsordning (lägst UUID vinner)
                candidates = sorted(list(net.roster.keys()) if net.roster else [net.client_id])
                winner_id = candidates[0]

                if winner_id == net.client_id:
                    # Jag vann valet! Befordra mig själv till ny Host med samma sessionId
                    net.promote_to_host()
                    trigger_banner("DU ÄR NU NY VÄRD!", 90)
                else:
                    # En annan klient med lägre UUID vann – rikta om mot dennes IP
                    winner_info = net.roster.get(winner_id)
                    if winner_info:
                        net.host_id = winner_id
                        net.host_addr = (winner_info["ip"], GAME_PORT)
                        net.last_host_packet_time = now
                        trigger_banner("BYTER VÄRD...", 75)

        # =====================================================================
        # GEMENSAM RENDERING (ART DECO HUD + SPELVÄRLD)
        # =====================================================================
        my_player = players.get(net.client_id)
        if my_player and my_player.health < 100:
            low_hp_timer += 1
            if low_hp_timer >= 45:
                low_hp_timer = 0
                sfx.play("low_hp")

        screen.blit(level_bg, (0, 0))

        my_hurt = bool(my_player and my_player.hurt_timer > 0)
        hurt_pulse = my_hurt and ((pygame.time.get_ticks() // 90) % 2 == 0)

        hud_rect = pygame.Rect(OFFSET_X, 10, 20 * TILE_SIZE, 38)
        pygame.draw.rect(screen, (20, 20, 24), hud_rect)
        pygame.draw.rect(screen, WHITE if hurt_pulse else SILVER, hud_rect, 2 if hurt_pulse else 1)

        lvl_name = get_level_name(level)
        kv_txt = hud_font.render(f"KV.{level} {lvl_name}", True, SILVER)

        my_hp = int(my_player.health) if my_player else 0
        my_cash = my_player.score if my_player else last_known_score
        if hurt_pulse:
            liv_txt = hud_font.render(f"LIV : {my_hp}", True, BLACK)
        else:
            liv_col = WHITE if (my_hp >= 100 or (pulse_timer // 12) % 2 == 0) else MID_GRAY
            liv_txt = hud_font.render(f"LIV : {my_hp}", True, liv_col)

        key_str = "NYCKEL: JA" if has_key else "NYCKEL: NEJ"
        key_txt = hud_font.render(key_str, True, WHITE if has_key else MID_GRAY)
        cash_txt = hud_font.render(f"STÅLAR : ${my_cash}", True, WHITE)

        cash_x = hud_rect.right - cash_txt.get_width() - 10
        key_x = cash_x - key_txt.get_width() - 22
        liv_x = key_x - liv_txt.get_width() - 22
        if hud_rect.left + 10 + kv_txt.get_width() + 12 > liv_x:
            kv_txt = hud_font.render(f"KV.{level}", True, SILVER)

        screen.blit(kv_txt, (hud_rect.left + 10, 21))
        if hurt_pulse:
            liv_bg = pygame.Rect(liv_x - 6, 17, liv_txt.get_width() + 12, liv_txt.get_height() + 6)
            pygame.draw.rect(screen, WHITE, liv_bg)
        screen.blit(liv_txt, (liv_x, 21))
        screen.blit(key_txt, (key_x, 21))
        screen.blit(cash_txt, (cash_x, 21))

        if exit_rect:
            if has_key:
                pygame.draw.rect(screen, WHITE, exit_rect, 2)
                inset = 5 + int(math.sin(pulse_timer * 0.15) * 2)
                pygame.draw.rect(screen, SILVER, exit_rect.inflate(-inset * 2, -inset * 2), 1)
            else:
                pygame.draw.rect(screen, MID_GRAY, exit_rect, 2)
                for gx in range(exit_rect.left + 6, exit_rect.right, 6):
                    pygame.draw.line(screen, MID_GRAY, (gx, exit_rect.top), (gx, exit_rect.bottom), 1)

        for c in coffees:
            screen.blit(SPRITE_COFFEE, c.topleft)
        for m in money:
            screen.blit(SPRITE_MONEY, m.topleft)
        for k in keys_items:
            screen.blit(SPRITE_KEY, k.topleft)

        for g in generators:
            g.draw(screen)
        for e in enemies:
            e.draw(screen)
        for b in bullets:
            b.draw(screen)
        for sp in hit_sparks[:]:
            sx, sy, ttl = sp
            r = (6 - ttl) * 2
            pygame.draw.line(screen, WHITE, (sx - r, sy - r), (sx + r, sy + r), 2)
            pygame.draw.line(screen, WHITE, (sx - r, sy + r), (sx + r, sy - r), 2)
            pygame.draw.circle(screen, SILVER, (sx, sy), max(1, r // 2), 1)
            sp[2] -= 1
            if sp[2] <= 0:
                hit_sparks.remove(sp)

        for cid, p in players.items():
            p.draw(screen, is_local=(cid == net.client_id))

        if my_hurt:
            screen.blit(HURT_VIGNETTE_STRONG if hurt_pulse else HURT_VIGNETTE_SOFT, (0, 0))

        if level_banner_timer > 0:
            level_banner_timer -= 1
            banner = render_deco_text(banner_text, banner_font, WHITE, letter_spacing=5)
            if banner.get_width() > WIDTH - 90:
                banner = render_deco_text(banner_text, sub_font, WHITE, letter_spacing=2)
            bg = pygame.Rect(WIDTH // 2 - banner.get_width() // 2 - 25, HEIGHT // 2 - 30, banner.get_width() + 50, 60)
            pygame.draw.rect(screen, BLACK, bg)
            pygame.draw.rect(screen, SILVER, bg, 2)
            screen.blit(banner, (WIDTH // 2 - banner.get_width() // 2, HEIGHT // 2 - banner.get_height() // 2))

        draw_film_grain(screen)
        present_frame()

def main():
    client_id = str(uuid.uuid4())
    player_name = get_local_player_name(client_id)
    sfx.start_music(volume=0.34)

    while True:
        choice = show_splash_screen()
        if choice == "QUIT":
            break

        elif choice == "HOST":
            net = LanSessionManager(client_id, player_name)
            if net.start_as_host():
                res = play_game(net)
                if res == "QUIT":
                    break
            else:
                res = show_game_over_screen(0, 1, title_msg="NÄTVERKSFEL")
                if res == "QUIT":
                    break

        elif choice == "LOBBY":
            lobby_res, net = show_lobby_screen(client_id, player_name)
            if lobby_res == "QUIT":
                break
            elif lobby_res == "JOINED" and net:
                res = play_game(net)
                if res == "QUIT":
                    break

        elif choice == "SETTINGS":
            if show_settings_screen() == "QUIT":
                break

    pygame.quit()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        try:
            pygame.quit()
        except Exception:
            pass
        sys.exit(0)
    except Exception:
        handle_fatal_exception(*sys.exc_info())
        sys.exit(1)
