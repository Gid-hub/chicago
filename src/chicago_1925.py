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

parser = argparse.ArgumentParser(description="FULAST I FINSPÅNG - 1925 - Noir Arkad")
parser.add_argument("--windowed", action="store_true", help="Kör i fönsterläge istället för helskärm")
parser.add_argument("--resolution", type=str, default=None, help="Skärmupplösning B×H, t.ex. 1024x576 eller 1920x1080")
parser.add_argument("--keypad6", action="store_true", help="Aktivera 6-knappars keypad-läge (2=upp, 4=vänster, 5=ner, 6=höger, 1/3=skjut/välj)")
parser.add_argument("--arcade", action="store_true", help="Aktivera arkadkabinett-läge (DragonRise K1-K8)")
parser.add_argument("--controls", type=str, default=None, help="Sökväg till anpassad JSON-fil för knappar (standard: settings/controls.json om den finns)")
parser.add_argument("--boss", action="store_true", help="Hoppa direkt till bossfajten mot BARON BRÄNNVIN")
args, _ = parser.parse_known_args()
WINDOWED = args.windowed
START_BOSS = args.boss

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
    pygame.display.set_caption("FULAST I FINSPÅNG - 1925")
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

# Nätverkskonstanter & Semantisk Versionshantering (SemVer)
GAME_ID = "FINSPANG_1925_V1"
GAME_VERSION = "v2.1.2"
DISCOVERY_PORT = 47777
GAME_PORT = 47778
MAX_PLAYERS = 4


def parse_semver(ver_str):
    if not isinstance(ver_str, str):
        return None
    s = ver_str.strip().lstrip("vV")
    parts = s.split(".")
    if len(parts) < 2:
        return None
    try:
        maj = int(parts[0])
        mino = int(parts[1])
        pat = int(parts[2]) if len(parts) >= 3 else 0
        return (maj, mino, pat)
    except Exception:
        return None


NET_PROTOCOL_MAJOR = (parse_semver(GAME_VERSION) or (2, 0, 0))[0]


def check_version_compatibility(remote_version, remote_major=None):
    maj = remote_major if isinstance(remote_major, int) else None
    if maj is None:
        parsed = parse_semver(remote_version)
        maj = parsed[0] if parsed is not None else None
    if maj is None:
        return False, f"OKÄND VERSION • KRÄVER v{NET_PROTOCOL_MAJOR}.x"
    if maj == NET_PROTOCOL_MAJOR:
        return True, "KOMPATIBEL"
    if maj < NET_PROTOCOL_MAJOR:
        return False, f"ÄLDRE VÄRD • KRÄVER v{NET_PROTOCOL_MAJOR}.x"
    return False, f"NYARE VÄRD • UPPDATERA TILL v{maj}.x"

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
        self.music_scale = 1.0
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

        # 2. Dödsskrik: ladda sound/scream.mp3 (eller .ogg/.wav) om den finns, annars syntetiserad Wilhelm
        loaded_scream = None
        for scream_path in (
            os.path.join(SOUND_DIR, "scream.mp3"),
            os.path.join(BASE_DIR, "sounds", "scream.mp3"),
            os.path.join(SOUND_DIR, "scream.ogg"),
            os.path.join(SOUND_DIR, "scream.wav"),
        ):
            if os.path.exists(scream_path):
                try:
                    loaded_scream = pygame.mixer.Sound(scream_path)
                    break
                except Exception:
                    loaded_scream = None
        if loaded_scream is not None:
            self.variants["scream"] = [loaded_scream]
            self.sounds["scream"] = loaded_scream
        else:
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

        # 12b. Boss-vissling (skarp tvåtonig gangstersignal med drill)
        s = []
        length = int(sr * 0.35)
        phase = 0.0
        for i in range(length):
            t = i / sr
            u = i / length
            trill = 140.0 * math.sin(2 * math.pi * 24.0 * t)
            freq = (1650.0 + 380.0 * math.sin(math.pi * min(1.0, u * 1.4))) + trill
            phase += 2 * math.pi * freq / sr
            env = min(1.0, u * 8.0) * (1.0 - max(0.0, (u - 0.65) / 0.35))
            s.append(int(math.sin(phase) * env * 12500))
        self.sounds["whistle"] = self._make_sound(s)

        # 12c. Molotov-glaskrasch + eldfräs
        s = []
        length = int(sr * 0.24)
        hp = 0.0
        prev_r = 0.0
        for i in range(length):
            t = i / sr
            u = i / length
            r = random.uniform(-1.0, 1.0)
            hp = 0.78 * (hp + r - prev_r)
            prev_r = r
            clink = math.sin(2 * math.pi * 2800.0 * t) * math.exp(-t / 0.025) * 0.5
            whoosh = hp * math.exp(-t / 0.085) * 0.85
            s.append(int(max(-1.0, min(1.0, clink + whoosh)) * 14500))
        self.sounds["glass"] = self._make_sound(s)

        # 12d. Whisky-kluck (svajig yrsel)
        s = []
        length = int(sr * 0.26)
        phase = 0.0
        for i in range(length):
            t = i / sr
            u = i / length
            freq = 320.0 - 140.0 * u + 75.0 * math.sin(2 * math.pi * 13.0 * t)
            phase += 2 * math.pi * freq / sr
            env = min(1.0, u * 10.0) * (1.0 - u) ** 0.8
            s.append(int(math.sin(phase) * env * 12000))
        self.sounds["whisky"] = self._make_sound(s)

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

    def _effective_music_volume(self):
        if self.music_muted or self.music_scale <= 0.0:
            return 0.0
        return min(1.0, self.music_volume * self.music_scale)

    def start_music(self, volume=0.34):
        self.music_volume = volume
        if not self.enabled or not self.music_sound or not self.music_channel:
            return
        if not self.music_channel.get_busy():
            self.music_channel.play(self.music_sound, loops=-1)
        self.music_channel.set_volume(self._effective_music_volume())

    def set_music_volume(self, volume):
        self.music_volume = volume
        if self.enabled and self.music_channel:
            self.music_channel.set_volume(self._effective_music_volume())

    def set_music_enabled(self, enabled):
        self.music_muted = not bool(enabled)
        if self.enabled and self.music_channel:
            self.music_channel.set_volume(self._effective_music_volume())

    def set_music_scale(self, scale):
        self.music_scale = max(0.0, float(scale))
        self.music_muted = self.music_scale <= 0.0
        if self.enabled and self.music_channel:
            self.music_channel.set_volume(self._effective_music_volume())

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
FIRE_RED = (210, 38, 22)
FIRE_ORANGE = (255, 118, 24)
FIRE_YELLOW = (255, 220, 75)

# Filvägar
FONT_FILE = os.path.join(ASSETS_DIR, "Limelight-Regular.ttf")
HIGHSCORE_FILE = os.path.join(DATA_DIR, "highscores.json")
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")

MUSIC_VOLUME_STEPS = [("AV", 0.0), ("LÅG", 0.45), ("NORMAL", 1.0), ("HÖG", 1.55)]
MUSIC_VOLUME_MAP = dict(MUSIC_VOLUME_STEPS)
SFX_VOLUME_STEPS = [("AV", 0.0), ("LÅG", 0.35), ("NORMAL", 0.70), ("HÖG", 1.0)]
SFX_VOLUME_MAP = dict(SFX_VOLUME_STEPS)
DIFFICULTY_STEPS = [("0.75x", 0.75), ("1.0x", 1.0), ("1.25x", 1.25), ("1.5x", 1.5), ("2.0x", 2.0)]
DIFFICULTY_VALUES = [v for _, v in DIFFICULTY_STEPS]
START_HP_STEPS = [("300", 300), ("500", 500), ("750", 750)]
START_HP_VALUES = [v for _, v in START_HP_STEPS]
DRAIN_STEPS = [("AV", 0.0), ("LÅG", 0.04), ("NORMAL", 0.072), ("HÖG", 0.105)]
DRAIN_MAP = dict(DRAIN_STEPS)
LOOP_STEP_OPTIONS = [("+10%", 0.10), ("+20%", 0.20), ("+35%", 0.35)]
LOOP_STEP_VALUES = [v for _, v in LOOP_STEP_OPTIONS]
DRUNK_DURATION_STEPS = [("1.0s", 1.0), ("2.0s", 2.0), ("3.0s", 3.0), ("4.0s", 4.0)]
DRUNK_DURATION_VALUES = [v for _, v in DRUNK_DURATION_STEPS]
DEFAULT_SETTINGS = {
    "music_level": "NORMAL",
    "sfx_level": "NORMAL",
    "film_grain": True,
    "scale_mode": "ANPASSA",
    "difficulty_scale": 1.0,
    "start_hp": 500,
    "drain_level": "NORMAL",
    "loop_step": 0.20,
    "whisky_drunk_sec": 2.0,
}
HIGHSCORE_RESET_CODE = ("UP", "UP", "DOWN", "DOWN", "LEFT", "RIGHT", "ACTION")


def load_settings():
    cfg = dict(DEFAULT_SETTINGS)
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if data.get("music_level") in MUSIC_VOLUME_MAP:
                    cfg["music_level"] = data["music_level"]
                elif isinstance(data.get("music_enabled"), bool):
                    cfg["music_level"] = "NORMAL" if data["music_enabled"] else "AV"
                if data.get("sfx_level") in SFX_VOLUME_MAP:
                    cfg["sfx_level"] = data["sfx_level"]
                if isinstance(data.get("film_grain"), bool):
                    cfg["film_grain"] = data["film_grain"]
                if data.get("scale_mode") in SCALE_MODES:
                    cfg["scale_mode"] = data["scale_mode"]
                if data.get("difficulty_scale") in DIFFICULTY_VALUES:
                    cfg["difficulty_scale"] = float(data["difficulty_scale"])
                if data.get("start_hp") in START_HP_VALUES:
                    cfg["start_hp"] = int(data["start_hp"])
                if data.get("drain_level") in DRAIN_MAP:
                    cfg["drain_level"] = data["drain_level"]
                if data.get("loop_step") in LOOP_STEP_VALUES:
                    cfg["loop_step"] = float(data["loop_step"])
                if data.get("whisky_drunk_sec") in DRUNK_DURATION_VALUES:
                    cfg["whisky_drunk_sec"] = float(data["whisky_drunk_sec"])
        except Exception:
            pass
    return cfg


def save_settings(settings_dict):
    diff_val = settings_dict.get("difficulty_scale", 1.0)
    hp_val = settings_dict.get("start_hp", 500)
    drain_val = settings_dict.get("drain_level", "NORMAL")
    loop_val = settings_dict.get("loop_step", 0.20)
    drunk_val = settings_dict.get("whisky_drunk_sec", 2.0)
    clean = {
        "music_level": settings_dict.get("music_level") if settings_dict.get("music_level") in MUSIC_VOLUME_MAP else "NORMAL",
        "sfx_level": settings_dict.get("sfx_level") if settings_dict.get("sfx_level") in SFX_VOLUME_MAP else "NORMAL",
        "film_grain": bool(settings_dict.get("film_grain", True)),
        "scale_mode": settings_dict.get("scale_mode") if settings_dict.get("scale_mode") in SCALE_MODES else "ANPASSA",
        "difficulty_scale": float(diff_val) if diff_val in DIFFICULTY_VALUES else 1.0,
        "start_hp": int(hp_val) if hp_val in START_HP_VALUES else 500,
        "drain_level": drain_val if drain_val in DRAIN_MAP else "NORMAL",
        "loop_step": float(loop_val) if loop_val in LOOP_STEP_VALUES else 0.20,
        "whisky_drunk_sec": float(drunk_val) if drunk_val in DRUNK_DURATION_VALUES else 2.0,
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


_last_nonzero_music_level = "NORMAL"


def apply_settings(settings_dict):
    global _last_nonzero_music_level
    music_lvl = settings_dict.get("music_level", "NORMAL")
    if music_lvl not in MUSIC_VOLUME_MAP:
        music_lvl = "NORMAL"
    if music_lvl != "AV":
        _last_nonzero_music_level = music_lvl
    sfx.set_music_scale(MUSIC_VOLUME_MAP.get(music_lvl, 1.0))
    sfx_lvl = settings_dict.get("sfx_level", "NORMAL")
    sfx.set_sfx_volume(SFX_VOLUME_MAP.get(sfx_lvl, 0.70))


def toggle_music_hotkey():
    global _last_nonzero_music_level
    cur = game_settings.get("music_level", "NORMAL")
    if cur == "AV":
        game_settings["music_level"] = (
            _last_nonzero_music_level
            if _last_nonzero_music_level in MUSIC_VOLUME_MAP and _last_nonzero_music_level != "AV"
            else "NORMAL"
        )
    else:
        _last_nonzero_music_level = cur
        game_settings["music_level"] = "AV"
    apply_settings(game_settings)
    save_settings(game_settings)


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
SPRITE_ENEMY_HURT = make_hurt_sprite(SPRITE_ENEMY)
SPRITE_ENEMY_HURT_LEFT = pygame.transform.flip(SPRITE_ENEMY_HURT, True, False).convert_alpha()
SPRITE_DOOR = make_sprite(DOOR_GRID, 34)
SPRITE_COFFEE = make_sprite(COFFEE_GRID, 24)
SPRITE_MONEY = make_sprite(MONEY_GRID, 26)
SPRITE_KEY = make_sprite(KEY_GRID, 26)

# 24x24 Smuggelsprit / Whiskyflaska med smal hals och XXX-etikett
WHISKY_GRID = [
    "........................",
    "........................",
    ".........WWWWWW.........",
    ".........WKKKKW.........",
    ".........WPPPPW.........",
    ".........WKDDKW.........",
    ".........WKDDKW.........",
    "........WWKDDKWW........",
    ".......WPSSDDSSPW.......",
    "......WPSSDDDDSSPW......",
    "......WKDDDDDDDDKW......",
    "......WKWWWWWWWWKW......",
    "......WKWKKWWKKWKW......",
    "......WKWKWKKWKWKW......",
    "......WKWKKWWKKWKW......",
    "......WKWWWWWWWWKW......",
    "......WKDDDDDDDDKW......",
    "......WKDDMMMMDDKW......",
    "......WKDDMMMMDDKW......",
    "......WKDDDDDDDDKW......",
    "......WWKKKKKKKKWW......",
    ".......WWWWWWWWWW.......",
    "........................",
    "........................",
]

# 32x32 BARON BRÄNNVIN (skalas till 64x64: hög hatt, mustasch, pälskrage & tung rock)
BOSS_GRID = [
    "...........KKKKKKKKKK...........",
    "..........KHHHHHHHHHHK..........",
    "..........KHHHMHHHHHHK..........",
    "..........KHHHMHHHHHHK..........",
    "..........KRRRRRRRRRRK..........",
    "......KKKKHHHHHHHHHHHHKKKK......",
    ".....KLLHHHHHHHHHHHHHHHHLLK.....",
    "......KKDDDDDDDDDDDDDDDDKK......",
    ".........KDDDDDDDDDDDDK.........",
    "........KSPPPPPPPPPPPPSK........",
    "........KSPKKKSPPKKKPPSK........",
    "........KSPPPPPPPPPPPPSK........",
    "........KSSPPDDDDDDPPSSK........",
    "........KSSDDDDKKDDDDSSK........",
    ".......KKLLSSPPPPPPSSLLKK.......",
    ".....KKLLLLDDDWWKKWDDDLLLLKK....",
    "....KLLLLDDDDDWWKKWDDDDDLLLLK...",
    "...KLLLDDDDDDDDDKKDDDDDDDDLLLK..",
    "...KLLSDDDDDDDWWKKWWDDDDDDSLLK..",
    "...KSSSDDDDDDDDDDDDDDDDDDDSSSK..",
    "...KSSDDDDDWDDDDDDDDWDDDDDDSSK..",
    "...KSSDDDDDWWDDDDDDWWDDDDDDSSK..",
    "...KMMDDDDDDDDDDDDDDDDDDDDDMMK..",
    "....KMDDDDDDDDDDDDDDDDDDDDDMK...",
    "....KMDDDDDDDDDDKKDDDDDDDDDMK...",
    ".....KDDDDDDDDDDKKDDDDDDDDDK....",
    "......KDDDDDDDDDKKDDDDDDDDK.....",
    ".......KDDDDDDDK..KDDDDDDDK.....",
    ".......KDDDDDDDK..KDDDDDDDK.....",
    "......KKLLDDDDK....KDDDDLLKK....",
    "......KKKKKKKK......KKKKKKKK....",
    "................................",
]

SPRITE_WHISKY = make_sprite(WHISKY_GRID, 24)
SPRITE_BOSS = make_sprite(BOSS_GRID, 64, hat_shade=(42, 42, 48), band_shade=(225, 225, 232))
SPRITE_BOSS_LEFT = pygame.transform.flip(SPRITE_BOSS, True, False).convert_alpha()
SPRITE_BOSS_HURT = make_hurt_sprite(SPRITE_BOSS)
SPRITE_BOSS_HURT_LEFT = pygame.transform.flip(SPRITE_BOSS_HURT, True, False).convert_alpha()

def create_cobble_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((18, 18, 22))
    rows = 3
    cols = 3
    bh = size // rows
    bw = size // cols
    for r in range(rows):
        off = (bw // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            rx = c * bw + off
            ry = r * bh
            shade = (26, 26, 32) if (r + c) % 2 == 0 else (22, 22, 28)
            rect = pygame.Rect(rx + 1, ry + 1, bw - 2, bh - 2)
            pygame.draw.rect(surf, shade, rect)
            pygame.draw.line(surf, (36, 36, 42), (rect.left, rect.top), (rect.right - 1, rect.top), 1)
    return surf


def create_marble_tile(size):
    surf = pygame.Surface((size, size))
    half = size // 2
    for r in range(2):
        for c in range(2):
            col = (28, 28, 34) if (r + c) % 2 == 0 else (18, 18, 22)
            pygame.draw.rect(surf, col, (c * half, r * half, half, half))
    pygame.draw.rect(surf, (38, 38, 46), (0, 0, size, size), 1)
    return surf


def create_planks_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((14, 14, 14))
    plank_h = size // 4
    for p in range(4):
        py = p * plank_h
        col = (24, 24, 24) if p % 2 == 0 else (19, 19, 19)
        pygame.draw.rect(surf, col, (0, py + 1, size, plank_h - 1))
        pygame.draw.line(surf, (10, 10, 10), (0, py), (size, py), 1)
        nx = 6 if p % 2 == 0 else size - 7
        pygame.draw.circle(surf, (46, 46, 46), (nx, py + plank_h // 2), 1)
    return surf


def create_dock_planks_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((21, 21, 21))
    plank_h = size // 4
    for p in range(4):
        py = p * plank_h
        col = (54, 54, 54) if p % 2 == 0 else (46, 46, 46)
        pygame.draw.rect(surf, col, (0, py + 1, size, plank_h - 1))
        pygame.draw.line(surf, (17, 17, 17), (0, py), (size, py), 1)
        nx = 6 if p % 2 == 0 else size - 7
        pygame.draw.circle(surf, (104, 104, 104), (nx, py + plank_h // 2), 1)
    return surf


def create_water_tile(size, phase=0):
    surf = pygame.Surface((size, size))
    surf.fill((10, 10, 15))
    shift = 6 if phase else 0
    for wy in (7, 17, 27, 34):
        x0 = (4 + shift + (wy % 5)) % (size - 12)
        pygame.draw.line(surf, (62, 62, 74), (x0, wy), (x0 + 10, wy), 1)
        if x0 + 14 < size:
            pygame.draw.line(surf, (38, 38, 46), (x0 + 12, wy + 1), (x0 + 16, wy + 1), 1)
    pygame.draw.rect(surf, (22, 22, 30), (0, 0, size, size), 1)
    return surf


def create_grate_tile(size):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(surf, (12, 12, 14, 90), (0, 0, size, size))
    for bx in (6, 15, 24, 32):
        pygame.draw.line(surf, SILVER, (bx, 0), (bx, size), 2)
        pygame.draw.line(surf, DARK_GRAY, (bx + 2, 0), (bx + 2, size), 1)
    for by in (8, size - 9):
        pygame.draw.line(surf, MID_GRAY, (0, by), (size, by), 2)
    pygame.draw.rect(surf, DARK_GRAY, (0, 0, size, size), 1)
    return surf


def create_crate_tile(size, cracked=False):
    surf = pygame.Surface((size, size))
    surf.fill((38, 38, 38))
    pygame.draw.rect(surf, WHITE, (2, 2, size - 4, size - 4), 2)
    pygame.draw.rect(surf, (24, 24, 28), (6, 6, size - 12, size - 12), 1)
    pygame.draw.line(surf, SILVER, (6, 6), (size - 7, size - 7), 2)
    pygame.draw.line(surf, SILVER, (size - 7, 6), (6, size - 7), 2)
    if cracked:
        pygame.draw.line(surf, BLACK, (8, 4), (size // 2, size // 2), 3)
        pygame.draw.line(surf, BLACK, (size // 2, size // 2), (size - 9, size - 5), 3)
        pygame.draw.line(surf, BLACK, (size // 2, size // 2), (10, size - 8), 2)
    return surf


def create_barrel_tile(size, cracked=False):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = size // 2
    # Mjuk skugga under ekfatet
    pygame.draw.ellipse(surf, (10, 10, 14, 150), (cx - 13, size - 9, 26, 7))
    # Buktande ekfat i sidovy (större bredd på mitten)
    for dy, w_half in ((7, 10), (9, 11), (12, 12), (15, 13), (19, 13), (23, 12), (26, 11), (29, 10)):
        pygame.draw.rect(surf, (58, 58, 58), (cx - w_half, dy, w_half * 2, 3))
    # Vertikala ekstavar med ljus/skuggning för 3D-rundning
    pygame.draw.rect(surf, (84, 84, 84), (cx - 6, 8, 12, 22))
    pygame.draw.rect(surf, (96, 96, 96), (cx - 3, 8, 5, 22))
    for sx in (cx - 8, cx - 4, cx, cx + 4, cx + 8):
        pygame.draw.line(surf, (32, 32, 32), (sx, 8), (sx, 30), 1)
    # Tydligt topplock (oval)
    pygame.draw.ellipse(surf, (76, 76, 76), (cx - 10, 4, 20, 7))
    pygame.draw.ellipse(surf, SILVER, (cx - 10, 4, 20, 7), 1)
    # Två kraftiga järnband med nitar
    for hy in (12, 24):
        pygame.draw.rect(surf, (24, 24, 26), (cx - 13, hy, 26, 4))
        pygame.draw.line(surf, WHITE, (cx - 12, hy), (cx + 12, hy), 1)
        for rx in (cx - 8, cx, cx + 8):
            pygame.draw.circle(surf, SILVER, (rx, hy + 2), 1)
    # Yttre kontur i botten
    pygame.draw.arc(surf, SILVER, (cx - 10, 27, 20, 6), math.pi, 2 * math.pi, 1)
    if cracked:
        pygame.draw.line(surf, BLACK, (cx + 2, 10), (cx - 2, 19), 2)
        pygame.draw.line(surf, BLACK, (cx - 2, 19), (cx + 3, 28), 2)
        pygame.draw.circle(surf, (18, 18, 22, 230), (cx + 3, 32), 3)
    return surf


def create_spill_tile(size):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    blob = [
        (7, 15), (12, 9), (20, 8), (27, 11),
        (33, 17), (31, 24), (25, 29), (18, 26),
        (13, 30), (6, 26), (4, 20),
    ]
    pygame.draw.polygon(surf, (12, 12, 14, 240), blob)
    pygame.draw.polygon(surf, (145, 145, 152, 220), blob, 1)
    # Små stänkdroppar runt fläcken
    for dx, dy, dr in ((32, 9, 2), (5, 10, 2), (28, 32, 2)):
        pygame.draw.circle(surf, (12, 12, 14, 240), (dx, dy), dr)
        pygame.draw.circle(surf, (145, 145, 152, 210), (dx, dy), dr, 1)
    # Blanka vätskereflexer
    pygame.draw.arc(surf, (220, 220, 228, 230), (10, 11, 13, 8), 0.3, 2.7, 2)
    pygame.draw.circle(surf, WHITE, (25, 21), 2)
    return surf


def create_storeroom_door_tile(size, cracked=False):
    surf = pygame.Surface((size, size)).convert()
    surf.fill((18, 18, 22))
    door = pygame.Rect(2, 2, size - 4, size - 4)
    pygame.draw.rect(surf, (46, 46, 52), door)
    pygame.draw.rect(surf, SILVER, door, 2)
    for px in range(7, size - 5, 6):
        pygame.draw.line(surf, (26, 26, 30), (px, 4), (px, size - 5), 1)
    # Två tunga järnbeslag med nitar
    for hy in (9, size - 13):
        pygame.draw.rect(surf, (22, 22, 26), (3, hy, size - 6, 4))
        pygame.draw.line(surf, SILVER, (3, hy), (size - 4, hy), 1)
        for rx in (7, 15, 23):
            pygame.draw.circle(surf, SILVER, (rx, hy + 2), 1)
    # Järnhandtag / hänglås på höger sida
    pygame.draw.rect(surf, SILVER, (size - 10, size // 2 - 4, 4, 8))
    pygame.draw.circle(surf, WHITE, (size - 8, size // 2 - 2), 2)
    if cracked:
        pygame.draw.line(surf, BLACK, (8, 6), (19, 18), 2)
        pygame.draw.line(surf, BLACK, (19, 18), (13, 31), 2)
        pygame.draw.line(surf, BLACK, (19, 18), (29, 25), 2)
    return surf


TILE_WALL = create_brick_tile(TILE_SIZE).convert()
TILE_FLOOR = create_floor_tile(TILE_SIZE).convert()
TILE_FLOOR_COBBLE = create_cobble_tile(TILE_SIZE).convert()
TILE_FLOOR_MARBLE = create_marble_tile(TILE_SIZE).convert()
TILE_FLOOR_PLANKS = create_planks_tile(TILE_SIZE).convert()
TILE_FLOOR_DOCK = create_dock_planks_tile(TILE_SIZE).convert()
TILE_WATER_FRAMES = (create_water_tile(TILE_SIZE, 0).convert(), create_water_tile(TILE_SIZE, 1).convert())
TILE_GRATE = create_grate_tile(TILE_SIZE).convert_alpha()
TILE_CRATE = create_crate_tile(TILE_SIZE, False).convert()
TILE_CRATE_CRACKED = create_crate_tile(TILE_SIZE, True).convert()
TILE_STOREROOM_DOOR = create_storeroom_door_tile(TILE_SIZE, False)
TILE_STOREROOM_DOOR_CRACKED = create_storeroom_door_tile(TILE_SIZE, True)
TILE_BARREL = create_barrel_tile(TILE_SIZE, False).convert_alpha()
TILE_BARREL_CRACKED = create_barrel_tile(TILE_SIZE, True).convert_alpha()
TILE_SPILL = create_spill_tile(TILE_SIZE).convert_alpha()
LEVEL_FLOOR_STYLES = {
    1: TILE_FLOOR_COBBLE,
    2: TILE_FLOOR_COBBLE,
    3: TILE_FLOOR_PLANKS,
    4: TILE_FLOOR_COBBLE,
    5: TILE_FLOOR,
    6: TILE_FLOOR_DOCK,
    7: TILE_FLOOR,
    8: TILE_FLOOR_MARBLE,
    9: TILE_FLOOR_MARBLE,
    10: TILE_FLOOR,
}


def create_wood_wall_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((64, 64, 64))
    pygame.draw.rect(surf, (116, 116, 116), (0, 0, size, size), 1)
    pygame.draw.line(surf, SILVER, (1, 1), (size - 2, 1), 2)
    pygame.draw.line(surf, (22, 22, 22), (1, size - 2), (size - 2, size - 2), 2)
    pygame.draw.rect(surf, (38, 38, 38), (5, 6, size - 10, size - 12))
    pygame.draw.rect(surf, (132, 132, 132), (5, 6, size - 10, size - 12), 1)
    pygame.draw.rect(surf, (20, 20, 20), (8, 9, size - 16, size - 18), 1)
    for vx in (13, size // 2, size - 14):
        pygame.draw.line(surf, (50, 50, 50), (vx, 10), (vx, size - 11), 1)
    return surf


def create_deco_wall_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((46, 46, 52))
    pygame.draw.rect(surf, (24, 24, 28), (0, 0, size, size), 1)
    pygame.draw.line(surf, SILVER, (1, 1), (size - 2, 1), 2)
    pygame.draw.line(surf, (22, 22, 26), (1, size - 2), (size - 2, size - 2), 2)
    for fx in range(6, size - 5, 5):
        pygame.draw.line(surf, (30, 30, 36), (fx, 5), (fx, size - 5), 1)
        pygame.draw.line(surf, (78, 78, 88), (fx + 1, 5), (fx + 1, size - 5), 1)
    pygame.draw.rect(surf, (96, 96, 106), (3, 3, size - 6, size - 6), 1)
    return surf


def create_metal_wall_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((36, 38, 42))
    pygame.draw.rect(surf, (20, 20, 24), (0, 0, size, size), 1)
    pygame.draw.line(surf, (82, 86, 94), (1, 1), (size - 2, 1), 1)
    pygame.draw.line(surf, (22, 24, 28), (2, size // 2), (size - 3, size // 2), 2)
    pygame.draw.line(surf, (64, 68, 74), (2, size // 2 + 2), (size - 3, size // 2 + 2), 1)
    for rx, ry in ((5, 5), (size - 6, 5), (5, size - 6), (size - 6, size - 6)):
        pygame.draw.circle(surf, (18, 18, 22), (rx + 1, ry + 1), 2)
        pygame.draw.circle(surf, SILVER, (rx, ry), 2)
    return surf


def create_harbor_wall_tile(size):
    surf = pygame.Surface((size, size))
    surf.fill((22, 22, 26))
    blocks = [
        (1, 1, size // 2 - 2, size // 2 - 2, (48, 48, 54)),
        (size // 2 + 1, 1, size // 2 - 2, size // 2 - 2, (42, 42, 48)),
        (1, size // 2 + 1, size - 2, size // 2 - 2, (38, 38, 44)),
    ]
    for bx, by, bw, bh, col in blocks:
        pygame.draw.rect(surf, col, (bx, by, bw, bh))
        pygame.draw.line(surf, (76, 76, 84), (bx, by), (bx + bw - 1, by), 1)
        pygame.draw.line(surf, (16, 16, 20), (bx, by + bh - 1), (bx + bw - 1, by + bh - 1), 1)
    return surf


TILE_WALL_WOOD = create_wood_wall_tile(TILE_SIZE).convert()
TILE_WALL_DECO = create_deco_wall_tile(TILE_SIZE).convert()
TILE_WALL_METAL = create_metal_wall_tile(TILE_SIZE).convert()
TILE_WALL_HARBOR = create_harbor_wall_tile(TILE_SIZE).convert()
LEVEL_WALL_STYLES = {
    1: TILE_WALL,
    2: TILE_WALL_DECO,
    3: TILE_WALL_WOOD,
    4: TILE_WALL_HARBOR,
    5: TILE_WALL_METAL,
    6: TILE_WALL_HARBOR,
    7: TILE_WALL,
    8: TILE_WALL_WOOD,
    9: TILE_WALL_DECO,
    10: TILE_WALL_METAL,
}
WALL_SHADOW_STRIP = pygame.Surface((TILE_SIZE, 4), pygame.SRCALPHA)
WALL_SHADOW_STRIP.fill((0, 0, 0, 110))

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
    "arcade": {},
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

        if self.active_preset == "arcade":
            self.custom_label = "ARKADKABINETT (K1-K8)"
        elif self.active_preset == "keypad6":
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
        jdx, jdy, jshoot, _, _, _ = arcade_joys.get_stick_input(0)
        dx = max(-1, min(1, dx + jdx))
        dy = max(-1, min(1, dy + jdy))
        want_shoot = want_shoot or jshoot
        return dx, dy, want_shoot


FIXED_ARCADE_START_BTN = 6  # K7 (fast framsida: Start / Bekräfta / P2 Gå med på Spak 2)
FIXED_ARCADE_MODE_BTN = 7   # K8 (fast framsida: Tillbaka / Musik, K7+K8 = Meny)
ARCADE_MAPPABLE_ACTIONS = ("shoot", "back", "music")

DEFAULT_ARCADE_STICK = {
    "invert_x": False,
    "invert_y": False,
    "swap_xy": False,
    "shoot": 0,      # K1 (ovansida: Skjut / Bekräfta)
    "back": 2,       # K3 (ovansida: Tillbaka i meny)
    "music": 5,      # K6 (ovansida: Musik på/av)
}
DEFAULT_ARCADE_CONFIG = {
    "swap_sticks": False,
    "sticks": [dict(DEFAULT_ARCADE_STICK), dict(DEFAULT_ARCADE_STICK)],
}


def fmt_arcade_btn(btn_idx):
    if isinstance(btn_idx, int) and btn_idx >= 0:
        return f"K{btn_idx + 1}"
    return "AV"


class ArcadeJoystickManager:
    def __init__(self, controls_path=None, enabled=True):
        self.enabled = bool(enabled)
        self.controls_path = controls_path or CONTROLS_FILE
        self.config = {
            "swap_sticks": False,
            "sticks": [dict(DEFAULT_ARCADE_STICK), dict(DEFAULT_ARCADE_STICK)],
        }
        self.joys = {}          # {instance_id: Joystick}
        self.ordered_ids = []   # [instance_id, ...]
        self.assigned_ids = [None, None]
        self._menu_dir = [0, 0]
        self._menu_next_ms = 0
        self._prev_btns = [set(), set()]
        self.last_confirm_slot = None
        self._load_config()
        self.refresh()

    def _load_config(self):
        if not self.controls_path or not os.path.exists(self.controls_path):
            return
        try:
            with open(self.controls_path, "r", encoding="utf-8") as cf:
                raw = json.load(cf)
            arc = raw.get("arcade") if isinstance(raw, dict) else None
            if not isinstance(arc, dict):
                return
            self.config["swap_sticks"] = bool(arc.get("swap_sticks", False))
            sticks_in = arc.get("sticks")
            if isinstance(sticks_in, list):
                for s_i in (0, 1):
                    if s_i < len(sticks_in) and isinstance(sticks_in[s_i], dict):
                        sc = dict(DEFAULT_ARCADE_STICK)
                        sc["invert_x"] = bool(sticks_in[s_i].get("invert_x", False))
                        sc["invert_y"] = bool(sticks_in[s_i].get("invert_y", False))
                        sc["swap_xy"] = bool(sticks_in[s_i].get("swap_xy", False))
                        for b_key in ARCADE_MAPPABLE_ACTIONS:
                            val = sticks_in[s_i].get(b_key)
                            if isinstance(val, int) and -1 <= val <= 5:
                                sc[b_key] = val
                        self.config["sticks"][s_i] = sc
        except Exception:
            pass

    def save_config(self):
        if not self.controls_path:
            return
        try:
            os.makedirs(os.path.dirname(self.controls_path), exist_ok=True)
            data = {}
            if os.path.exists(self.controls_path):
                try:
                    with open(self.controls_path, "r", encoding="utf-8") as cf:
                        loaded = json.load(cf)
                        if isinstance(loaded, dict):
                            data = loaded
                except Exception:
                    data = {}
            data["arcade"] = {
                "swap_sticks": bool(self.config.get("swap_sticks", False)),
                "sticks": [dict(self.config["sticks"][0]), dict(self.config["sticks"][1])],
            }
            with open(self.controls_path, "w", encoding="utf-8") as cf:
                json.dump(data, cf, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def refresh(self):
        if not self.enabled:
            self.joys = {}
            self.ordered_ids = []
            self.assigned_ids = [None, None]
            return
        try:
            if not pygame.joystick.get_init():
                pygame.joystick.init()
            count = pygame.joystick.get_count()
        except Exception:
            self.joys = {}
            self.ordered_ids = []
            self.assigned_ids = [None, None]
            return
        all_joys = []
        for idx in range(count):
            try:
                j = pygame.joystick.Joystick(idx)
                if not j.get_init():
                    j.init()
                iid = j.get_instance_id()
                name = (j.get_name() or "").lower()
                nb = j.get_numbuttons()
                na = j.get_numaxes()
                nh = j.get_numhats()
                is_arcade = ("dragonrise" in name) or ("zero delay" in name)
                eligible = (nb >= 6) and (na >= 2 or nh >= 1)
                all_joys.append((idx, iid, j, is_arcade, eligible, nb))
            except Exception:
                pass

        filtered = [item for item in all_joys if item[4]]
        chosen = filtered if filtered else all_joys
        chosen.sort(key=lambda item: (not item[3], -(1 if item[5] >= 8 else 0), item[0]))

        new_joys = {}
        ordered = []
        for _, iid, j, _, _, _ in chosen:
            new_joys[iid] = j
            ordered.append(iid)
        self.joys = new_joys
        self.ordered_ids = ordered

        # Behåll befintliga tilldelningar om de fortfarande är anslutna
        a0 = self.assigned_ids[0] if self.assigned_ids[0] in new_joys else None
        a1 = self.assigned_ids[1] if self.assigned_ids[1] in new_joys else None
        if a0 is None and a1 is None:
            if len(ordered) >= 2 and self.config.get("swap_sticks", False):
                a0, a1 = ordered[1], ordered[0]
            else:
                a0 = ordered[0] if len(ordered) >= 1 else None
                a1 = ordered[1] if len(ordered) >= 2 else None
        else:
            remaining = [iid for iid in ordered if iid not in (a0, a1)]
            if a0 is None and remaining:
                a0 = remaining.pop(0)
            if a1 is None and remaining:
                a1 = remaining.pop(0)
        self.assigned_ids = [a0, a1]

    def get_joy(self, slot):
        if slot not in (0, 1):
            return None
        iid = self.assigned_ids[slot]
        return self.joys.get(iid) if iid is not None else None

    def get_slot_name(self, slot):
        j = self.get_joy(slot)
        if j is None:
            return "EJ ANSLUTEN"
        try:
            return f"{j.get_name()} (ID {self.assigned_ids[slot]})"
        except Exception:
            return f"SPAK {slot + 1}"

    def assign_stick(self, slot, instance_id):
        if slot not in (0, 1) or instance_id not in self.joys:
            return
        other = 1 - slot
        if self.assigned_ids[other] == instance_id:
            self.assigned_ids[other] = self.assigned_ids[slot]
        self.assigned_ids[slot] = instance_id
        if len(self.ordered_ids) >= 2 and self.assigned_ids[0] in self.ordered_ids:
            self.config["swap_sticks"] = (self.assigned_ids[0] != self.ordered_ids[0])
        self.save_config()

    def swap_sticks(self):
        self.config["swap_sticks"] = not bool(self.config.get("swap_sticks", False))
        self.assigned_ids = [self.assigned_ids[1], self.assigned_ids[0]]
        self.save_config()

    def make_slot_primary(self, slot):
        if slot == 1 and self.get_joy(1) is not None:
            self.assigned_ids = [self.assigned_ids[1], self.assigned_ids[0]]

    def toggle_invert(self, slot, axis):
        if slot not in (0, 1):
            return
        key = "swap_xy" if axis == "swap_xy" else ("invert_x" if axis == "x" else "invert_y")
        self.config["sticks"][slot][key] = not bool(self.config["sticks"][slot].get(key, False))
        self.save_config()

    def set_button(self, slot, action_name, btn_idx):
        if slot not in (0, 1) or action_name not in ARCADE_MAPPABLE_ACTIONS:
            return
        idx = int(btn_idx)
        if not (-1 <= idx <= 5):
            return
        self.config["sticks"][slot][action_name] = idx
        self.save_config()

    def step_button(self, slot, action_name, direction=1):
        if slot not in (0, 1) or action_name not in ARCADE_MAPPABLE_ACTIONS:
            return
        choices = [-1, 0, 1, 2, 3, 4, 5]
        cur = self.config["sticks"][slot].get(action_name, -1)
        idx = choices.index(cur) if cur in choices else 0
        self.config["sticks"][slot][action_name] = choices[(idx + direction) % len(choices)]
        self.save_config()

    def reset_defaults(self):
        self.config = {
            "swap_sticks": False,
            "sticks": [dict(DEFAULT_ARCADE_STICK), dict(DEFAULT_ARCADE_STICK)],
        }
        self.assigned_ids = [None, None]
        self.refresh()
        self.save_config()

    def get_stick_axes(self, slot):
        j = self.get_joy(slot)
        if j is None:
            return 0, 0
        dx, dy = 0, 0
        try:
            n_axes = j.get_numaxes()
            if n_axes >= 1:
                ax = j.get_axis(0)
                if ax < -0.45:
                    dx = -1
                elif ax > 0.45:
                    dx = 1
            if n_axes >= 2:
                ay = j.get_axis(1)
                if ay < -0.45:
                    dy = -1
                elif ay > 0.45:
                    dy = 1
            if j.get_numhats() > 0:
                hx, hy = j.get_hat(0)
                if hx != 0:
                    dx = 1 if hx > 0 else -1
                if hy != 0:
                    dy = -1 if hy > 0 else 1
        except Exception:
            return 0, 0
        sc = self.config["sticks"][slot]
        if sc.get("swap_xy"):
            dx, dy = dy, dx
        if sc.get("invert_x"):
            dx = -dx
        if sc.get("invert_y"):
            dy = -dy
        return dx, dy

    def get_pressed_buttons(self, slot):
        j = self.get_joy(slot)
        if j is None:
            return set()
        pressed = set()
        try:
            nb = min(16, j.get_numbuttons())
            for b in range(nb):
                if j.get_button(b):
                    pressed.add(b)
        except Exception:
            pass
        return pressed

    def get_stick_input(self, slot):
        if not self.enabled or self.get_joy(slot) is None:
            return 0, 0, False, False, False, False
        dx, dy = self.get_stick_axes(slot)
        pressed = self.get_pressed_buttons(slot)
        sc = self.config["sticks"][slot]
        shoot_held = sc.get("shoot") in pressed
        start_held = FIXED_ARCADE_START_BTN in pressed
        mode_held = FIXED_ARCADE_MODE_BTN in pressed
        music_held = sc.get("music") in pressed
        return dx, dy, shoot_held, start_held, mode_held, music_held

    def translate_events(self, raw_events, menu_slot=None):
        out = list(raw_events)
        if not self.enabled:
            return out
        hotplug_ev = tuple(
            ev_t for ev_t in (getattr(pygame, "JOYDEVICEADDED", None), getattr(pygame, "JOYDEVICEREMOVED", None)) if ev_t is not None
        )
        for ev in raw_events:
            if hotplug_ev and ev.type in hotplug_ev:
                self.refresh()
                break

        if not self.joys:
            return out

        now_ms = pygame.time.get_ticks()
        if menu_slot in (0, 1) and self.get_joy(menu_slot) is not None:
            j0_dx, j0_dy, _, _, _, _ = self.get_stick_input(menu_slot)
        else:
            j0_dx, j0_dy, _, _, _, _ = self.get_stick_input(0)
            if (j0_dx, j0_dy) == (0, 0) and self.get_joy(1) is not None:
                j0_dx, j0_dy, _, _, _, _ = self.get_stick_input(1)
        cur_dir = [j0_dx, j0_dy]
        if cur_dir != [0, 0]:
            if cur_dir != self._menu_dir or now_ms >= self._menu_next_ms:
                delay = 320 if cur_dir != self._menu_dir else 110
                self._menu_dir = list(cur_dir)
                self._menu_next_ms = now_ms + delay
                if cur_dir[1] < 0:
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0))
                elif cur_dir[1] > 0:
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0))
                if cur_dir[0] < 0:
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=0))
                elif cur_dir[0] > 0:
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0))
        else:
            self._menu_dir = [0, 0]

        for slot in (0, 1):
            cur_btns = self.get_pressed_buttons(slot)
            new_btns = cur_btns - self._prev_btns[slot]
            self._prev_btns[slot] = cur_btns
            if new_btns:
                if (FIXED_ARCADE_START_BTN in cur_btns) and (FIXED_ARCADE_MODE_BTN in cur_btns):
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_CTRL))
                    continue
                sc = self.config["sticks"][slot]
                if (sc.get("shoot") in new_btns) or (FIXED_ARCADE_START_BTN in new_btns):
                    self.last_confirm_slot = slot
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
                if (sc.get("back") in new_btns) or (FIXED_ARCADE_MODE_BTN in new_btns):
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
                if sc.get("music") in new_btns:
                    out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m, mod=0))
        return out


controls = InputConfig(
    preset=("arcade" if args.arcade else ("keypad6" if args.keypad6 else None)),
    config_path=args.controls,
)
arcade_joys = ArcadeJoystickManager(controls_path=args.controls or CONTROLS_FILE, enabled=bool(args.arcade))


def get_events(menu_slot=None):
    return arcade_joys.translate_events(pygame.event.get(), menu_slot=menu_slot)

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
    if not text:
        return pygame.Surface((1, 1), pygame.SRCALPHA)
    font_ascent = font.get_ascent()
    metrics = font.metrics(text)
    rendered = []
    for idx, ch in enumerate(text):
        c_surf = font.render(ch, True, color)
        m = metrics[idx] if idx < len(metrics) else None
        char_ascent = max(font_ascent, m[3]) if m is not None else font_ascent
        rendered.append((c_surf, char_ascent))
    max_ascent = max(a for _, a in rendered)
    total_width = sum(s.get_width() for s, _ in rendered) + letter_spacing * (len(rendered) - 1)
    max_height = max((max_ascent - a) + s.get_height() for s, a in rendered)
    surf = pygame.Surface((max(1, total_width), max(1, max_height)), pygame.SRCALPHA)
    x = 0
    for c_surf, char_ascent in rendered:
        surf.blit(c_surf, (x, max_ascent - char_ascent))
        x += c_surf.get_width() + letter_spacing
    return surf


def blit_aligned_text(surface, font, text, color, x, y, right_align=False):
    surf = font.render(text, True, color)
    font_ascent = font.get_ascent()
    overhang = 0
    for m in font.metrics(text):
        if m is not None and m[3] > font_ascent:
            overhang = max(overhang, m[3] - font_ascent)
    draw_x = (x - surf.get_width()) if right_align else x
    surface.blit(surf, (draw_x, y - overhang))
    return surf

title_font = get_font(44)
banner_font = get_font(30)
lobby_font = get_font(28)
sub_font = get_font(18)
hud_font = get_font(14)
letter_font = get_font(42)
def _build_player_tag_badge(label, fg_col, border_col):
    txt = hud_font.render(label, True, fg_col)
    bw = txt.get_width() + 8
    bh = txt.get_height() + 4
    surf = pygame.Surface((bw, bh + 4), pygame.SRCALPHA)
    pygame.draw.rect(surf, (14, 14, 18), (0, 0, bw, bh))
    pygame.draw.rect(surf, border_col, (0, 0, bw, bh), 1)
    cx = bw // 2
    pygame.draw.polygon(surf, (14, 14, 18), [(cx - 3, bh - 1), (cx + 3, bh - 1), (cx, bh + 3)])
    pygame.draw.line(surf, border_col, (cx - 3, bh - 1), (cx, bh + 3), 1)
    pygame.draw.line(surf, border_col, (cx + 3, bh - 1), (cx, bh + 3), 1)
    surf.blit(txt, (4, 2))
    return surf


PLAYER_TAGS = {
    slot: (
        _build_player_tag_badge(f"P{slot + 1}", WHITE, WHITE),
        _build_player_tag_badge(f"P{slot + 1}", SILVER, SILVER),
    )
    for slot in range(MAX_PLAYERS)
}

# --- HIGHSCORE ---
DEFAULT_SCORES = [
    {"name": "KALLE KOFOT",  "score": 12900, "level": 10},
    {"name": "SVARTE FILIP", "score": 10600, "level": 9},
    {"name": "BRUKS-BERRA",  "score": 8500,  "level": 8},
    {"name": "SPRIT-SIGGE",  "score": 6600,  "level": 7},
    {"name": "TRAS-OLLE",    "score": 5000,  "level": 6},
]

DEFAULT_COOP_SCORES = [
    {"name": "KENNY / JAN",   "score": 25000, "level": 10},
    {"name": "KALLE / FILLE", "score": 20600, "level": 9},
    {"name": "BERRA / SIGGE", "score": 16500, "level": 8},
    {"name": "OLLE / GURRA",  "score": 12900, "level": 7},
    {"name": "NISSE / MALTE", "score": 9800,  "level": 6},
]

LEGACY_DEFAULT_MAP = {
    ("CAP", 1500, 4): "AL CAPONE",
    ("BUG", 1100, 3): "BUGS MORAN",
    ("LUC", 800, 3): "LUCKY LUCIANO",
    ("DIL", 500, 2): "JOHN DILLINGER",
    ("ELI", 250, 1): "ELIOT NESS",
}


def _normalize_hs_list(entries, defaults):
    if not isinstance(entries, list) or len(entries) == 0:
        return [dict(e) for e in defaults]
    cleaned = [dict(e) for e in entries if isinstance(e, dict) and "score" in e and "name" in e]
    if not cleaned:
        return [dict(e) for e in defaults]
    return sorted(cleaned, key=lambda x: x["score"], reverse=True)[:5]


def save_all_highscores(solo_scores, coop_scores):
    solo_sorted = _normalize_hs_list(solo_scores, DEFAULT_SCORES)
    coop_sorted = _normalize_hs_list(coop_scores, DEFAULT_COOP_SCORES)
    try:
        data_dir = os.path.dirname(HIGHSCORE_FILE)
        if data_dir:
            os.makedirs(data_dir, exist_ok=True)
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"solo": solo_sorted, "coop": coop_sorted}, f, indent=2)
    except Exception:
        pass
    return {"solo": solo_sorted, "coop": coop_sorted}


def load_all_highscores():
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for entry in data:
                        if isinstance(entry, dict):
                            key = (entry.get("name"), entry.get("score"), entry.get("level", 1))
                            if key in LEGACY_DEFAULT_MAP:
                                entry["name"] = LEGACY_DEFAULT_MAP[key]
                    solo = _normalize_hs_list(data, DEFAULT_SCORES)
                    coop = [dict(e) for e in DEFAULT_COOP_SCORES]
                    save_all_highscores(solo, coop)
                    return {"solo": solo, "coop": coop}
                if isinstance(data, dict):
                    solo = _normalize_hs_list(data.get("solo"), DEFAULT_SCORES)
                    coop = _normalize_hs_list(data.get("coop"), DEFAULT_COOP_SCORES)
                    return {"solo": solo, "coop": coop}
        except Exception:
            pass
    return save_all_highscores(DEFAULT_SCORES, DEFAULT_COOP_SCORES)


def load_highscores(mode="solo"):
    key = "coop" if mode == "coop" else "solo"
    return load_all_highscores()[key]


def save_highscores(scores, mode="solo"):
    all_hs = load_all_highscores()
    key = "coop" if mode == "coop" else "solo"
    if key == "coop":
        res = save_all_highscores(all_hs["solo"], scores)
    else:
        res = save_all_highscores(scores, all_hs["coop"])
    return res[key]


def reset_all_highscores():
    return save_all_highscores(DEFAULT_SCORES, DEFAULT_COOP_SCORES)

def qualifies_for_highscore(score, scores):
    return score > 0 and (len(scores) < 5 or score > scores[-1]["score"])


def format_hs_level(entry):
    lv = entry.get("level", 1)
    rnd = int(entry.get("round", 1))
    return f"R{rnd} KV.{lv}" if rnd >= 2 else f"KV.{lv}"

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
    num_wedges = 16
    for i in range(num_wedges):
        a0 = math.radians(180 + (180 / num_wedges) * i)
        a1 = math.radians(180 + (180 / num_wedges) * (i + 1))
        amid = 0.5 * (a0 + a1)
        if i % 2 == 0:
            pts = [
                (center_x, center_y),
                (center_x + math.cos(a0) * radius, center_y + math.sin(a0) * radius),
                (center_x + math.cos(amid) * radius, center_y + math.sin(amid) * radius),
                (center_x + math.cos(a1) * radius, center_y + math.sin(a1) * radius),
            ]
            pygame.draw.polygon(surface, (26, 26, 32), pts)
    for i in range(num_wedges + 1):
        angle = math.radians(180 + (180 / num_wedges) * i)
        color = (64, 64, 72) if i % 2 == 0 else (38, 38, 44)
        width = 2 if i % 2 == 0 else 1
        pygame.draw.line(surface, color, (center_x, center_y),
                         (center_x + math.cos(angle) * radius, center_y + math.sin(angle) * radius), width)
    for r in [radius * 0.38, radius * 0.68, radius]:
        rect = pygame.Rect(center_x - int(r), center_y - int(r), int(r) * 2, int(r) * 2)
        pygame.draw.arc(surface, (56, 56, 64), rect, 0, math.pi, 1)
    pygame.draw.line(surface, (48, 48, 56), (center_x - radius, center_y), (center_x + radius, center_y), 1)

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
            # Skicka JOIN-begäran med versionsinformation
            join_pkt = {
                "type": "JOIN",
                "sessionId": self.session_id,
                "clientId": self.client_id,
                "name": self.player_name,
                "version": GAME_VERSION,
                "netMajor": NET_PROTOCOL_MAJOR,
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
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            sock.sendto(data, addr)
        except Exception as e:
            self.net_error = f"SÄNDNINGSFEL: {e}"

    def broadcast_beacon(self, current_players, level=1, loop_count=0, is_boss=False):
        now = time.time()
        if not self.is_host or (now - self.last_beacon_time) < 1.0:
            return
        self.last_beacon_time = now
        beacon = {
            "gameId": GAME_ID,
            "sessionId": self.session_id,
            "hostId": self.client_id,
            "hostName": self.player_name,
            "version": GAME_VERSION,
            "netMajor": NET_PROTOCOL_MAJOR,
            "level": int(level),
            "round": int(loop_count) + 1,
            "isBoss": bool(is_boss),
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
def show_lobby_screen(client_id, player_name, initial_sessions=None):
    sessions = {}  # {sessionId: {"sessionId": ..., "compatible": bool, ...}}
    if isinstance(initial_sessions, dict):
        now0 = time.time()
        for sid, info in initial_sessions.items():
            entry = dict(info)
            entry.setdefault("sessionId", sid)
            entry.setdefault("last_seen", now0)
            ok, reason = check_version_compatibility(entry.get("version", ""), entry.get("netMajor"))
            entry["compatible"] = ok
            entry["compatReason"] = reason
            sessions[sid] = entry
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
                        r_ver = pkt.get("version", "")
                        r_maj = pkt.get("netMajor")
                        ok, reason = check_version_compatibility(r_ver, r_maj)
                        sessions[sid] = {
                            "sessionId": sid,
                            "hostId": pkt["hostId"],
                            "hostName": pkt.get("hostName", "OKÄND"),
                            "version": r_ver if r_ver else "OKÄND",
                            "netMajor": r_maj,
                            "compatible": ok,
                            "compatReason": reason,
                            "level": pkt.get("level"),
                            "round": pkt.get("round"),
                            "isBoss": bool(pkt.get("isBoss", False)),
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

        active_list = sorted(
            sessions.values(),
            key=lambda s: (0 if s.get("compatible", True) else 1, s.get("hostName", "")),
        )
        has_compat = any(s.get("compatible", True) for s in active_list)
        if active_list:
            selected_idx = max(0, min(selected_idx, len(active_list) - 1))
            if has_compat and not active_list[selected_idx].get("compatible", True):
                for i_s, s_item in enumerate(active_list):
                    if s_item.get("compatible", True):
                        selected_idx = i_s
                        break
        else:
            selected_idx = 0

        for event in get_events():
            if is_service_exit(event):
                cleanup()
                return "QUIT", None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
                elif event.key == pygame.K_ESCAPE or controls.is_left(event):
                    sfx.play("click")
                    cleanup()
                    return "BACK", None
                elif controls.is_up(event) and has_compat:
                    for _ in range(len(active_list)):
                        selected_idx = (selected_idx - 1) % len(active_list)
                        if active_list[selected_idx].get("compatible", True):
                            break
                    sfx.play("click")
                elif controls.is_down(event) and has_compat:
                    for _ in range(len(active_list)):
                        selected_idx = (selected_idx + 1) % len(active_list)
                        if active_list[selected_idx].get("compatible", True):
                            break
                    sfx.play("click")
                elif controls.is_action(event):
                    if active_list:
                        chosen = active_list[selected_idx]
                        if not chosen.get("compatible", True):
                            status_msg = "KAN EJ ANSLUTA: INKOMPATIBEL VERSION"
                            sfx.play("oops")
                            continue
                        net = LanSessionManager(client_id, player_name)
                        if net.join_session(chosen):
                            sfx.play("coin")
                            cleanup()
                            return "JOINED", net
                        else:
                            status_msg = net.net_error
                            sfx.play("oops")
                    else:
                        sfx.play("click")
                        cleanup()
                        return "BACK", None

        # --- RITA LOBBYN ---
        screen.fill(BLACK)
        frame_rect = pygame.Rect(30, 30, WIDTH - 60, HEIGHT - 60)
        draw_deco_frame(screen, frame_rect)

        header = render_deco_text("PÅGÅENDE MATCHER (LAN)", lobby_font, WHITE, letter_spacing=4)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 66))

        ver_sub = hud_font.render(
            f"DIN VERSION: {GAME_VERSION}   •   KOMPATIBEL MED v{NET_PROTOCOL_MAJOR}.x",
            True,
            SILVER,
        )
        screen.blit(ver_sub, (WIDTH // 2 - ver_sub.get_width() // 2, 108))

        list_box = pygame.Rect(WIDTH // 2 - 330, 134, 660, 344)
        pygame.draw.rect(screen, (18, 18, 22), list_box)
        pygame.draw.rect(screen, SILVER, list_box, 1)

        if not active_list:
            empty_txt = hud_font.render(status_msg, True, SILVER)
            screen.blit(empty_txt, (WIDTH // 2 - empty_txt.get_width() // 2, 290))
        else:
            for idx, sess in enumerate(active_list[:6]):
                row_y = list_box.top + 12 + idx * 54
                row_rect = pygame.Rect(list_box.left + 14, row_y, list_box.width - 28, 48)
                compat = bool(sess.get("compatible", True))
                is_sel = compat and (idx == selected_idx)

                if not compat:
                    pygame.draw.rect(screen, (16, 16, 20), row_rect)
                    pygame.draw.rect(screen, (48, 48, 56), row_rect, 1)
                    title_col = (100, 100, 110)
                    sub_col = (84, 84, 94)
                    right_str = f"{sess['currentPlayers']}/{sess['maxPlayers']}   [ EJ KOMPATIBEL ]"
                elif is_sel:
                    pygame.draw.rect(screen, DARK_GRAY, row_rect)
                    pygame.draw.rect(screen, WHITE, row_rect, 2)
                    title_col = WHITE
                    sub_col = SILVER
                    right_str = f"{sess['currentPlayers']}/{sess['maxPlayers']}   [ ANSLUT ]"
                else:
                    pygame.draw.rect(screen, (24, 24, 28), row_rect)
                    pygame.draw.rect(screen, MID_GRAY, row_rect, 1)
                    title_col = SILVER
                    sub_col = MID_GRAY
                    right_str = f"{sess['currentPlayers']}/{sess['maxPlayers']}   [ ANSLUT ]"

                ver_lbl = sess.get("version") or "OKÄND"
                if compat:
                    if sess.get("level") is not None:
                        rnd = int(sess.get("round") or 1)
                        prog_str = f"VARV {rnd} • BOSS" if sess.get("isBoss") else f"VARV {rnd} • KV.{sess['level']}"
                    else:
                        prog_str = sess.get("compatReason", "KOMPATIBEL")
                    sub_str = f"VERSION: {ver_lbl}   •   {prog_str}"
                else:
                    sub_str = f"VERSION: {ver_lbl}   •   {sess.get('compatReason', 'INKOMPATIBEL')}"
                name_s = hud_font.render(f"VÄRD: {sess['hostName']}  ({sess['ip']})", True, title_col)
                sub_s = hud_font.render(sub_str, True, sub_col)
                cnt_s = hud_font.render(right_str, True, title_col)

                max_left_w = row_rect.width - cnt_s.get_width() - 40
                if name_s.get_width() > max_left_w:
                    name_s = pygame.transform.smoothscale(name_s, (max(40, max_left_w), name_s.get_height()))
                if sub_s.get_width() > max_left_w:
                    sub_s = pygame.transform.smoothscale(sub_s, (max(40, max_left_w), sub_s.get_height()))

                screen.blit(name_s, (row_rect.left + 14, row_y + 6))
                screen.blit(sub_s, (row_rect.left + 14, row_y + 26))
                screen.blit(cnt_s, (row_rect.right - cnt_s.get_width() - 14, row_y + 15))

        footer = hud_font.render(f"UPP/NER: VÄLJ   |   {controls.action_label}: ANSLUT (ELLER TILLBAKA OM TOM)   |   VÄNSTER/ESC: MENY", True, MID_GRAY)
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
        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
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

        elif controls.active_preset == "arcade":
            s0, s1 = arcade_joys.config["sticks"][0], arcade_joys.config["sticks"][1]
            rows = [
                ("ARKADKABINETT • DRAGONRISE K1-K8", WHITE),
                ("  Rörelse           : ARKADSPAK 1 (P2: SPAK 2)", SILVER),
                (f"  Skjut / Bekräfta  : {fmt_arcade_btn(s0.get('shoot'))}  (Spak 2: {fmt_arcade_btn(s1.get('shoot'))})", SILVER),
                (f"  Tillbaka / Musik  : {fmt_arcade_btn(s0.get('back'))} / {fmt_arcade_btn(s0.get('music'))}  (Ovansida K1-K6)", SILVER),
                ("  Fasta framsida    : K7 (Start / P2 Gå med)  •  K8 (Tillbaka/Musik)  •  K7+K8 (Meny)", SILVER),
            ]
            for idx, (line, col) in enumerate(rows):
                txt = hud_font.render(line, True, col)
                if txt.get_width() > box.width - 56:
                    txt = pygame.transform.smoothscale(txt, (box.width - 56, txt.get_height()))
                screen.blit(txt, (box.left + 28, box.top + 52 + idx * 42))
            foot_str = "SKJUT / VÄNSTER / ESC: TILLBAKA TILL INSTÄLLNINGAR"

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


def show_arcade_setup_screen():
    arcade_joys.refresh()
    pygame.event.clear()

    def _capture_stick(slot_num):
        prompt = f"RÖR SPAK {slot_num} ELLER TRYCK EN KNAPP FÖR SPELARE {slot_num}"
        sub = "ESC = AVBRYT" if slot_num == 1 else "ESC = HOPPA ÖVER SPAK 2"
        pygame.event.clear()
        while True:
            clock.tick(60)
            for ev in pygame.event.get():
                if is_service_exit(ev):
                    return "QUIT"
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return None
                if ev.type == pygame.JOYBUTTONDOWN:
                    sfx.play("key")
                    return ev.instance_id
                if ev.type == pygame.JOYAXISMOTION and ev.axis in (0, 1) and abs(ev.value) > 0.65:
                    sfx.play("key")
                    return ev.instance_id
                if ev.type == pygame.JOYHATMOTION and ev.value != (0, 0):
                    sfx.play("key")
                    return ev.instance_id
            screen.fill(BLACK)
            draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))
            m_box = pygame.Rect(110, 220, WIDTH - 220, 170)
            pygame.draw.rect(screen, (18, 18, 22), m_box)
            pygame.draw.rect(screen, WHITE, m_box, 2)
            t1 = render_deco_text(f"IDENTIFIERA SPAK {slot_num}", sub_font, WHITE, letter_spacing=3)
            t2 = hud_font.render(prompt, True, SILVER)
            t3 = hud_font.render(sub, True, MID_GRAY)
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, m_box.top + 28))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, m_box.top + 82))
            screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, m_box.top + 122))
            draw_film_grain(screen)
            present_frame()

    def _capture_button(slot, label):
        target_iid = arcade_joys.assigned_ids[slot]
        pygame.event.clear()
        cap_note = "ESC = BEHÅLL NUVARANDE  •  K7/K8 ÄR FASTA"
        while True:
            clock.tick(60)
            for ev in pygame.event.get():
                if is_service_exit(ev):
                    return "QUIT"
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return None
                if ev.type == pygame.JOYBUTTONDOWN:
                    if target_iid is None or ev.instance_id == target_iid:
                        if 0 <= ev.button <= 5:
                            sfx.play("click")
                            return ev.button
                        cap_note = "K7/K8 ÄR FASTA • TRYCK K1-K6 • ESC = AVBRYT"
                        sfx.play("click")
            screen.fill(BLACK)
            draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))
            m_box = pygame.Rect(110, 220, WIDTH - 220, 170)
            pygame.draw.rect(screen, (18, 18, 22), m_box)
            pygame.draw.rect(screen, WHITE, m_box, 2)
            t1 = render_deco_text(f"MAPPA SPAK {slot + 1}", sub_font, WHITE, letter_spacing=3)
            t2 = hud_font.render(f"TRYCK KNAPP FÖR: {label}", True, SILVER)
            t3 = hud_font.render(cap_note, True, MID_GRAY)
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, m_box.top + 28))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, m_box.top + 82))
            screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, m_box.top + 122))
            draw_film_grain(screen)
            present_frame()

    def _draw_live_tester(slot_filter=None):
        live_box = pygame.Rect(76, 462, WIDTH - 152, 86)
        pygame.draw.rect(screen, (14, 14, 18), live_box)
        pygame.draw.rect(screen, MID_GRAY, live_box, 1)
        lt = hud_font.render("LIVE-TEST (EFTER INVERTERING)   •   K1-K6: OVANSIDA   •   K7-K8: FRAMSIDA", True, SILVER)
        screen.blit(lt, (live_box.centerx - lt.get_width() // 2, live_box.top + 8))
        slots = [slot_filter] if slot_filter in (0, 1) else [0, 1]
        for row_i, slot_i in enumerate(slots):
            sdx, sdy = arcade_joys.get_stick_axes(slot_i)
            btns = sorted(arcade_joys.get_pressed_buttons(slot_i))
            dir_str = f"{'↑' if sdy < 0 else '·'} {'↓' if sdy > 0 else '·'} {'←' if sdx < 0 else '·'} {'→' if sdx > 0 else '·'}"
            btn_str = " ".join(fmt_arcade_btn(b) for b in btns) if btns else "-"
            line = f"SPAK {slot_i + 1}: [{dir_str}]   KNAPPAR: {btn_str}"
            screen.blit(hud_font.render(line, True, WHITE if btns or sdx or sdy else MID_GRAY), (live_box.left + 18, live_box.top + 34 + row_i * 22))

    def _run_arcade_buttons_submenu(slot):
        b_rows = [
            ("SKJUT / BEKRÄFTA", "shoot", "SKJUT / BEKRÄFTA (K1-K6)"),
            ("TILLBAKA (MENY)", "back", "TILLBAKA I MENY (K1-K6)"),
            ("MUSIK PÅ / AV", "music", "MUSIK PÅ / AV (K1-K6)"),
            ("TILLBAKA", "close", ""),
        ]
        b_sel = 0
        b_msg, b_until = "", 0
        fixed_info = (
            "FASTA FRAMSIDA: K7 = START/BEKRÄFTA  •  K8 = TILLBAKA/MUSIK  •  K7+K8 = MENY"
            if slot == 0
            else "FASTA FRAMSIDA: K7 = START/P2 GÅ MED  •  K8 = TILLBAKA/MUSIK  •  K7+K8 = MENY"
        )
        while True:
            clock.tick(60)
            now_ms = pygame.time.get_ticks()
            for event in get_events():
                if is_service_exit(event):
                    return "QUIT"
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_m:
                        toggle_music_hotkey()
                    elif event.key == pygame.K_ESCAPE:
                        sfx.play("click")
                        return "BACK"
                    elif controls.is_up(event):
                        b_sel = (b_sel - 1) % len(b_rows)
                        sfx.play("click")
                    elif controls.is_down(event):
                        b_sel = (b_sel + 1) % len(b_rows)
                        sfx.play("click")
                    else:
                        _, b_key, b_prompt = b_rows[b_sel]
                        if b_key != "close" and (controls.is_left(event) or controls.is_right(event)):
                            arcade_joys.step_button(slot, b_key, -1 if controls.is_left(event) else 1)
                            sfx.play("click")
                        elif controls.is_action(event):
                            if b_key == "close":
                                sfx.play("click")
                                return "BACK"
                            if arcade_joys.get_joy(slot) is None:
                                b_msg = f"SPAK {slot + 1} EJ ANSLUTEN (ANVÄND VÄNSTER/HÖGER)"
                                b_until = now_ms + 2200
                                sfx.play("click")
                            else:
                                cap = _capture_button(slot, b_prompt)
                                if cap == "QUIT":
                                    return "QUIT"
                                if isinstance(cap, int):
                                    arcade_joys.set_button(slot, b_key, cap)
                                    b_msg = f"{fmt_arcade_btn(cap)} SPARAD!"
                                    b_until = now_ms + 1800

            screen.fill(BLACK)
            draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))
            hdr = render_deco_text(f"SPAK {slot + 1} • KNAPPAR (K1-K6)", sub_font, WHITE, letter_spacing=3)
            screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 46))
            sub = hud_font.render(f"ENHET: {arcade_joys.get_slot_name(slot)[:42]}", True, SILVER)
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 86))

            panel = pygame.Rect(92, 114, WIDTH - 184, 336)
            pygame.draw.rect(screen, (18, 18, 22), panel)
            pygame.draw.rect(screen, SILVER, panel, 1)
            sc = arcade_joys.config["sticks"][slot]
            for i_r, (lbl, b_key, _) in enumerate(b_rows):
                ry = panel.top + 16 + i_r * 54
                r_rect = pygame.Rect(panel.left + 16, ry, panel.width - 32, 42)
                is_sel = (i_r == b_sel)
                pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
                pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)
                col = WHITE if is_sel else SILVER
                by = ry + (42 - hud_font.get_height()) // 2
                blit_aligned_text(screen, hud_font, lbl, col, r_rect.left + 14, by)
                val = "[ SPAK ]" if b_key == "close" else f"< {fmt_arcade_btn(sc.get(b_key))} >"
                blit_aligned_text(screen, hud_font, val, col, r_rect.right - 14, by, right_align=True)

            info_rect = pygame.Rect(panel.left + 16, panel.bottom - 52, panel.width - 32, 36)
            pygame.draw.rect(screen, (14, 14, 18), info_rect)
            pygame.draw.rect(screen, MID_GRAY, info_rect, 1)
            info_s = hud_font.render(fixed_info, True, SILVER)
            if info_s.get_width() > info_rect.width - 16:
                info_s = pygame.transform.smoothscale(info_s, (info_rect.width - 16, info_s.get_height()))
            screen.blit(info_s, (info_rect.centerx - info_s.get_width() // 2, info_rect.centery - info_s.get_height() // 2))

            _draw_live_tester(slot_filter=slot)
            if b_msg and now_ms < b_until:
                st = hud_font.render(b_msg, True, WHITE)
                screen.blit(st, (WIDTH // 2 - st.get_width() // 2, 560))
            else:
                foot = hud_font.render("VÄNSTER/HÖGER: VÄLJ K1-K6/AV   •   SKJUT: TRYCK K1-K6   •   ESC: TILLBAKA", True, MID_GRAY)
                screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 560))
            draw_film_grain(screen)
            present_frame()

    def _run_arcade_stick_submenu(slot):
        s_rows = [
            ("INVERTERA X (VÄNSTER / HÖGER)", "inv_x"),
            ("INVERTERA Y (UPP / NER)", "inv_y"),
            ("BYT AXEL X <-> Y (90°)", "swap_xy"),
            ("MAPPA KNAPPAR (K1-K6)", "buttons"),
            ("TILLBAKA", "back"),
        ]
        s_sel = 0
        while True:
            clock.tick(60)
            for event in get_events():
                if is_service_exit(event):
                    return "QUIT"
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_m:
                        toggle_music_hotkey()
                    elif event.key == pygame.K_ESCAPE:
                        sfx.play("click")
                        return "BACK"
                    elif controls.is_up(event):
                        s_sel = (s_sel - 1) % len(s_rows)
                        sfx.play("click")
                    elif controls.is_down(event):
                        s_sel = (s_sel + 1) % len(s_rows)
                        sfx.play("click")
                    else:
                        _, s_kind = s_rows[s_sel]
                        if s_kind in ("inv_x", "inv_y", "swap_xy") and (controls.is_left(event) or controls.is_right(event) or controls.is_action(event)):
                            axis = "x" if s_kind == "inv_x" else ("y" if s_kind == "inv_y" else "swap_xy")
                            arcade_joys.toggle_invert(slot, axis)
                            sfx.play("click")
                        elif controls.is_action(event):
                            if s_kind == "buttons":
                                sfx.play("click")
                                if _run_arcade_buttons_submenu(slot) == "QUIT":
                                    return "QUIT"
                            elif s_kind == "back":
                                sfx.play("click")
                                return "BACK"

            screen.fill(BLACK)
            draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))
            hdr = render_deco_text(f"KONFIGURERA SPAK {slot + 1}", sub_font, WHITE, letter_spacing=3)
            screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 46))
            sub = hud_font.render(f"ENHET: {arcade_joys.get_slot_name(slot)[:42]}", True, SILVER)
            screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 86))

            panel = pygame.Rect(92, 120, WIDTH - 184, 316)
            pygame.draw.rect(screen, (18, 18, 22), panel)
            pygame.draw.rect(screen, SILVER, panel, 1)
            sc = arcade_joys.config["sticks"][slot]
            for i_r, (lbl, s_kind) in enumerate(s_rows):
                ry = panel.top + 16 + i_r * 58
                r_rect = pygame.Rect(panel.left + 16, ry, panel.width - 32, 46)
                is_sel = (i_r == s_sel)
                pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
                pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)
                col = WHITE if is_sel else SILVER
                by = ry + (46 - hud_font.get_height()) // 2
                blit_aligned_text(screen, hud_font, lbl, col, r_rect.left + 16, by)
                if s_kind == "inv_x":
                    val = "< PÅ >" if sc.get("invert_x") else "< AV >"
                elif s_kind == "inv_y":
                    val = "< PÅ >" if sc.get("invert_y") else "< AV >"
                elif s_kind == "swap_xy":
                    val = "< PÅ >" if sc.get("swap_xy") else "< AV >"
                elif s_kind == "buttons":
                    val = "[ ÖPPNA ]"
                else:
                    val = "[ ARKAD ]"
                blit_aligned_text(screen, hud_font, val, col, r_rect.right - 16, by, right_align=True)

            _draw_live_tester(slot_filter=slot)
            foot = hud_font.render("UPP/NER: VÄLJ   •   VÄNSTER/HÖGER: ÄNDRA   •   SKJUT: ÖPPNA   •   ESC: TILLBAKA", True, MID_GRAY)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 560))
            draw_film_grain(screen)
            present_frame()

    rows = [
        ("IDENTIFIERA SPAK 1 & 2", "identify"),
        ("BYT PLATS SPAK 1 <-> SPAK 2", "swap"),
        ("KONFIGURERA SPAK 1", "stick0"),
        ("KONFIGURERA SPAK 2", "stick1"),
        ("ÅTERSTÄLL STANDARD (K1-K6)", "reset"),
        ("TILLBAKA", "back"),
    ]
    selected_idx = 0
    status_msg = ""
    status_until = 0

    while True:
        clock.tick(60)
        now_ms = pygame.time.get_ticks()
        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
                elif event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "BACK"
                elif controls.is_up(event):
                    selected_idx = (selected_idx - 1) % len(rows)
                    sfx.play("click")
                elif controls.is_down(event):
                    selected_idx = (selected_idx + 1) % len(rows)
                    sfx.play("click")
                else:
                    _, kind = rows[selected_idx]
                    if kind == "swap" and (controls.is_left(event) or controls.is_right(event) or controls.is_action(event)):
                        arcade_joys.swap_sticks()
                        status_msg = "SPAK 1 OCH SPAK 2 BYTTE PLATS!"
                        status_until = now_ms + 2000
                        sfx.play("click")
                    elif controls.is_action(event):
                        if kind == "identify":
                            iid1 = _capture_stick(1)
                            if iid1 == "QUIT":
                                return "QUIT"
                            if iid1 is not None:
                                arcade_joys.assign_stick(0, iid1)
                                iid2 = _capture_stick(2)
                                if iid2 == "QUIT":
                                    return "QUIT"
                                if iid2 is not None and iid2 != iid1:
                                    arcade_joys.assign_stick(1, iid2)
                                status_msg = "SPAK 1 & 2 TILLDELADE!"
                                status_until = now_ms + 2400
                        elif kind in ("stick0", "stick1"):
                            sfx.play("click")
                            if _run_arcade_stick_submenu(0 if kind == "stick0" else 1) == "QUIT":
                                return "QUIT"
                        elif kind == "reset":
                            arcade_joys.reset_defaults()
                            status_msg = "STANDARD K1-K8 ÅTERSTÄLLD!"
                            status_until = now_ms + 2200
                            sfx.play("click")
                        elif kind == "back":
                            sfx.play("click")
                            return "BACK"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))
        hdr = render_deco_text("ARKADKONTROLLER • DRAGONRISE", sub_font, WHITE, letter_spacing=3)
        screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 42))

        n_cnt = len(arcade_joys.joys)
        det_s = hud_font.render(f"ANSLUTNA SPAKAR: {n_cnt}   |   SPAK 1: {arcade_joys.get_slot_name(0)[:22]}   |   SPAK 2: {arcade_joys.get_slot_name(1)[:22]}", True, SILVER)
        if det_s.get_width() > WIDTH - 96:
            det_s = pygame.transform.smoothscale(det_s, (WIDTH - 96, det_s.get_height()))
        screen.blit(det_s, (WIDTH // 2 - det_s.get_width() // 2, 82))

        panel = pygame.Rect(86, 112, WIDTH - 172, 336)
        pygame.draw.rect(screen, (18, 18, 22), panel)
        pygame.draw.rect(screen, SILVER, panel, 1)

        for idx, (label, kind) in enumerate(rows):
            ry = panel.top + 14 + idx * 52
            r_rect = pygame.Rect(panel.left + 16, ry, panel.width - 32, 42)
            is_sel = (idx == selected_idx)
            pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
            pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)
            col = WHITE if is_sel else SILVER
            by = ry + (42 - hud_font.get_height()) // 2
            blit_aligned_text(screen, hud_font, label, col, r_rect.left + 16, by)

            if kind == "identify":
                val = "[ STARTA GUIDE ]"
            elif kind == "swap":
                val = "< BYTT >" if arcade_joys.config.get("swap_sticks") else "< NORMAL >"
            elif kind in ("stick0", "stick1"):
                s_i = 0 if kind == "stick0" else 1
                sc = arcade_joys.config["sticks"][s_i]
                val = f"K1-K6: {fmt_arcade_btn(sc.get('shoot'))}/{fmt_arcade_btn(sc.get('back'))}/{fmt_arcade_btn(sc.get('music'))}  [ ÖPPNA ]"
            elif kind == "reset":
                val = "[ ÅTERSTÄLL ]"
            else:
                val = "[ INSTÄLLNINGAR ]"
            blit_aligned_text(screen, hud_font, val, col, r_rect.right - 16, by, right_align=True)

        _draw_live_tester(slot_filter=None)

        if status_msg and now_ms < status_until:
            st = hud_font.render(status_msg, True, WHITE)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, 560))
        else:
            foot = hud_font.render("I SPEL: K7 (P2 GÅ MED)  •  K6/K8 (MUSIK)  •  K7+K8 (MENY)  •  ESC: TILLBAKA", True, MID_GRAY)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 560))

        draw_film_grain(screen)
        present_frame()


OPERATOR_SETTING_KEYS = ("difficulty_scale", "start_hp", "drain_level", "loop_step", "whisky_drunk_sec")


def reset_operator_defaults():
    global game_settings
    for k in OPERATOR_SETTING_KEYS:
        game_settings[k] = DEFAULT_SETTINGS[k]
    save_settings(game_settings)
    return game_settings


def show_secret_society_menu():
    global game_settings
    pygame.event.clear(pygame.KEYDOWN)
    rows = [
        ("SVÅRIGHETSSKALA", "step_diff"),
        ("STARTLIV", "step_hp"),
        ("TIDPRESS", "step_drain"),
        ("LOOP-UPPTRAPPNING", "step_loop"),
        ("WHISKY-YRSEL", "step_drunk"),
        ("ÅTERSTÄLL STANDARDVÄRDEN", "reset_defaults"),
        ("ÅTERSTÄLL ORDNINGEN I FINSPÅNG", "reset_hs"),
        ("TILLBAKA", "back"),
    ]
    selected_idx = 0
    confirm_defaults = False
    confirm_reset = False
    status_msg = ""
    status_until = 0

    def step_choice(kind, direction):
        if kind == "step_diff":
            cur = float(game_settings.get("difficulty_scale", 1.0))
            cur_i = DIFFICULTY_VALUES.index(cur) if cur in DIFFICULTY_VALUES else 1
            game_settings["difficulty_scale"] = DIFFICULTY_VALUES[(cur_i + direction) % len(DIFFICULTY_VALUES)]
        elif kind == "step_hp":
            cur = int(game_settings.get("start_hp", 500))
            cur_i = START_HP_VALUES.index(cur) if cur in START_HP_VALUES else 1
            game_settings["start_hp"] = START_HP_VALUES[(cur_i + direction) % len(START_HP_VALUES)]
        elif kind == "step_drain":
            labels = [lbl for lbl, _ in DRAIN_STEPS]
            cur = game_settings.get("drain_level", "NORMAL")
            cur_i = labels.index(cur) if cur in labels else 2
            game_settings["drain_level"] = labels[(cur_i + direction) % len(labels)]
        elif kind == "step_loop":
            cur = float(game_settings.get("loop_step", 0.20))
            cur_i = LOOP_STEP_VALUES.index(cur) if cur in LOOP_STEP_VALUES else 1
            game_settings["loop_step"] = LOOP_STEP_VALUES[(cur_i + direction) % len(LOOP_STEP_VALUES)]
        elif kind == "step_drunk":
            cur = float(game_settings.get("whisky_drunk_sec", 2.0))
            cur_i = DRUNK_DURATION_VALUES.index(cur) if cur in DRUNK_DURATION_VALUES else 1
            game_settings["whisky_drunk_sec"] = DRUNK_DURATION_VALUES[(cur_i + direction) % len(DRUNK_DURATION_VALUES)]
        save_settings(game_settings)
        sfx.play("click")

    while True:
        clock.tick(60)
        now_ms = pygame.time.get_ticks()
        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
                elif event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "BACK"
                elif controls.is_up(event):
                    selected_idx = (selected_idx - 1) % len(rows)
                    confirm_defaults = False
                    confirm_reset = False
                    sfx.play("click")
                elif controls.is_down(event):
                    selected_idx = (selected_idx + 1) % len(rows)
                    confirm_defaults = False
                    confirm_reset = False
                    sfx.play("click")
                else:
                    _, kind = rows[selected_idx]
                    step_kinds = ("step_diff", "step_hp", "step_drain", "step_loop", "step_drunk")
                    if kind in step_kinds and controls.is_left(event):
                        step_choice(kind, -1)
                    elif kind in step_kinds and controls.is_right(event):
                        step_choice(kind, 1)
                    elif controls.is_action(event):
                        if kind in step_kinds:
                            step_choice(kind, 1)
                        elif kind == "reset_defaults":
                            if not confirm_defaults:
                                confirm_defaults = True
                                sfx.play("click")
                            else:
                                reset_operator_defaults()
                                sfx.play("coin")
                                confirm_defaults = False
                                status_msg = "STANDARDVÄRDEN ÅTERSTÄLLDA!"
                                status_until = now_ms + 2200
                        elif kind == "reset_hs":
                            if not confirm_reset:
                                confirm_reset = True
                                sfx.play("click")
                            else:
                                reset_all_highscores()
                                sfx.play("boom")
                                confirm_reset = False
                                status_msg = "ORDNINGEN I FINSPÅNG ÄR ÅTERSTÄLLD!"
                                status_until = now_ms + 2200
                        elif kind == "back":
                            sfx.play("click")
                            return "BACK"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        hdr = render_deco_text("DET SLUTNA SÄLLSKAPET", sub_font, WHITE, letter_spacing=4)
        screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 44))
        sub = hud_font.render(f"BAKGRUNDSRUMMET  •  ENDAST FÖR INVIGDA  •  {GAME_VERSION}", True, SILVER)
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 86))

        panel = pygame.Rect(95, 114, WIDTH - 190, 404)
        pygame.draw.rect(screen, (18, 18, 22), panel)
        pygame.draw.rect(screen, WHITE, panel, 2)
        pygame.draw.rect(screen, SILVER, panel.inflate(-10, -10), 1)

        for idx, (label, kind) in enumerate(rows):
            ry = panel.top + 14 + idx * 47
            r_rect = pygame.Rect(panel.left + 20, ry, panel.width - 40, 38)
            is_sel = (idx == selected_idx)
            pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
            pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)

            col = WHITE if is_sel else SILVER
            base_y = ry + (38 - hud_font.get_height()) // 2
            blit_aligned_text(screen, hud_font, label, col, r_rect.left + 18, base_y)

            if kind == "step_diff":
                cur = float(game_settings.get("difficulty_scale", 1.0))
                lbl = next((n for n, v in DIFFICULTY_STEPS if v == cur), f"{cur:.2f}x")
                val_str = f"< {lbl} >"
            elif kind == "step_hp":
                val_str = f"< {int(game_settings.get('start_hp', 500))} >"
            elif kind == "step_drain":
                val_str = f"< {game_settings.get('drain_level', 'NORMAL')} >"
            elif kind == "step_loop":
                cur = float(game_settings.get("loop_step", 0.20))
                lbl = next((n for n, v in LOOP_STEP_OPTIONS if v == cur), f"+{int(round(cur * 100))}%")
                val_str = f"< {lbl} >"
            elif kind == "step_drunk":
                cur = float(game_settings.get("whisky_drunk_sec", 2.0))
                lbl = next((n for n, v in DRUNK_DURATION_STEPS if v == cur), f"{cur:.1f}s")
                val_str = f"< {lbl} >"
            elif kind == "reset_defaults":
                val_str = "[ BEKRÄFTA? ]" if confirm_defaults else "[ KÖR ]"
            elif kind == "reset_hs":
                val_str = "[ BEKRÄFTA? ]" if confirm_reset else "[ KÖR ]"
            else:
                val_str = "[ TILLBAKA ]"
            blit_aligned_text(screen, hud_font, val_str, col, r_rect.right - 18, base_y, right_align=True)

        if status_msg and now_ms < status_until:
            st = hud_font.render(status_msg, True, WHITE)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, 532))
        else:
            foot = hud_font.render(f"UPP/NER: VÄLJ   |   VÄNSTER/HÖGER: ÄNDRA   |   {controls.action_label}: VÄLJ", True, MID_GRAY)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 532))

        draw_film_grain(screen)
        present_frame()


def show_secret_knock_modal():
    pygame.event.clear(pygame.KEYDOWN)
    progress = 0
    status_msg = ""
    status_col = SILVER
    result_state = None
    result_until = 0
    bouncer = pygame.transform.scale(SPRITE_ENEMY, (96, 96))

    while True:
        clock.tick(60)
        now_ms = pygame.time.get_ticks()
        for event in get_events():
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
                        sfx.play("key")
                        res = show_secret_society_menu()
                        return "QUIT" if res == "QUIT" else "UNLOCKED"
                else:
                    sfx.play("oops")
                    status_msg = "FEL KNACKNING - FÖRSVINN!"
                    status_col = SILVER
                    result_state = "CANCELLED"
                    result_until = now_ms + 850

        if result_state is not None and now_ms >= result_until:
            return result_state

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        modal = pygame.Rect(68, 128, WIDTH - 136, 376)
        pygame.draw.rect(screen, (18, 18, 22), modal)
        pygame.draw.rect(screen, WHITE, modal, 2)
        pygame.draw.rect(screen, SILVER, modal.inflate(-10, -10), 1)

        # Banditen som dörrvakt + Art Deco-pratbubbla
        bx, by = modal.left + 32, modal.top + 42
        screen.blit(bouncer, (bx, by))

        bubble = pygame.Rect(modal.left + 156, modal.top + 34, modal.width - 188, 108)
        pygame.draw.rect(screen, (26, 26, 32), bubble)
        pygame.draw.rect(screen, WHITE, bubble, 2)
        tip = [(bubble.left, bubble.top + 44), (bubble.left - 18, bubble.top + 56), (bubble.left, bubble.top + 68)]
        pygame.draw.polygon(screen, (26, 26, 32), tip)
        pygame.draw.line(screen, WHITE, tip[0], tip[1], 2)
        pygame.draw.line(screen, WHITE, tip[1], tip[2], 2)

        q1 = hud_font.render("HALT! VAD ÄR", True, WHITE)
        q2 = hud_font.render("SÄLLSKAPETS HEMLIGA KNACKNING?", True, SILVER)
        if q2.get_width() > bubble.width - 24:
            q2 = get_font(12).render("SÄLLSKAPETS HEMLIGA KNACKNING?", True, SILVER)
        screen.blit(q1, (bubble.centerx - q1.get_width() // 2, bubble.top + 24))
        screen.blit(q2, (bubble.centerx - q2.get_width() // 2, bubble.top + 60))

        n_steps = len(HIGHSCORE_RESET_CODE)
        box_w, gap = 38, 14
        total_w = n_steps * box_w + (n_steps - 1) * gap
        start_x = WIDTH // 2 - total_w // 2
        box_y = modal.top + 190
        for i in range(n_steps):
            r = pygame.Rect(start_x + i * (box_w + gap), box_y, box_w, box_w)
            filled = i < progress
            pygame.draw.rect(screen, DARK_GRAY if filled else (24, 24, 28), r)
            pygame.draw.rect(screen, WHITE if filled else MID_GRAY, r, 2 if filled else 1)
            if filled:
                pygame.draw.circle(screen, WHITE, r.center, 6)

        if status_msg:
            st = sub_font.render(status_msg, True, status_col)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, modal.top + 275))
        else:
            cancel_hint = "FEL KNAPP AVBRYTER" if controls.custom_label else "ESC: AVBRYT"
            hint = hud_font.render(f"KNACKNING {progress}/{n_steps}   |   {cancel_hint}", True, MID_GRAY)
            screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, modal.top + 285))

        draw_film_grain(screen)
        present_frame()


def show_settings_screen():
    global game_settings
    if args.arcade:
        arcade_joys.refresh()
    pygame.event.clear(pygame.KEYDOWN)
    rows = [
        ("MUSIK", "step_music"),
        ("LJUDEFFEKTER", "step_sfx"),
        ("FILMKORN", "toggle_grain"),
        ("SKALNING", "step_scale"),
        ("VISA KONTROLLER", "controls"),
    ]
    if args.arcade:
        rows.append(("ARKADKONTROLLER", "arcade_controls"))
    rows.extend([
        ("DET SLUTNA SÄLLSKAPET", "secret_society"),
        ("TILLBAKA", "back"),
    ])
    selected_idx = 0
    status_banner = ""
    status_until = 0

    def is_row_enabled(kind):
        if kind == "arcade_controls":
            return bool(arcade_joys.joys)
        return True

    def step_setting(kind, direction):
        if kind == "step_music":
            labels = [lbl for lbl, _ in MUSIC_VOLUME_STEPS]
            cur = game_settings.get("music_level", "NORMAL")
            cur_i = labels.index(cur) if cur in labels else 2
            game_settings["music_level"] = labels[(cur_i + direction) % len(labels)]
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
        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
                elif event.key == pygame.K_ESCAPE:
                    sfx.play("click")
                    return "MENU"
                elif controls.is_up(event):
                    for _ in range(len(rows)):
                        selected_idx = (selected_idx - 1) % len(rows)
                        if is_row_enabled(rows[selected_idx][1]):
                            break
                    sfx.play("click")
                elif controls.is_down(event):
                    for _ in range(len(rows)):
                        selected_idx = (selected_idx + 1) % len(rows)
                        if is_row_enabled(rows[selected_idx][1]):
                            break
                    sfx.play("click")
                else:
                    _, kind = rows[selected_idx]
                    if controls.is_left(event) and kind in ("step_music", "step_sfx", "toggle_grain", "step_scale"):
                        step_setting(kind, -1)
                    elif controls.is_right(event) and kind in ("step_music", "step_sfx", "toggle_grain", "step_scale"):
                        step_setting(kind, 1)
                    elif controls.is_action(event):
                        if kind in ("step_music", "step_sfx", "toggle_grain", "step_scale"):
                            step_setting(kind, 1)
                        elif kind == "controls":
                            sfx.play("click")
                            if show_controls_screen() == "QUIT":
                                return "QUIT"
                        elif kind == "arcade_controls" and is_row_enabled(kind):
                            sfx.play("click")
                            if show_arcade_setup_screen() == "QUIT":
                                return "QUIT"
                        elif kind == "secret_society":
                            sfx.play("click")
                            if show_secret_knock_modal() == "QUIT":
                                return "QUIT"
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

        panel = pygame.Rect(110, 118, WIDTH - 220, 24 + len(rows) * 46)
        pygame.draw.rect(screen, (18, 18, 22), panel)
        pygame.draw.rect(screen, SILVER, panel, 1)

        if not is_row_enabled(rows[selected_idx][1]):
            for i_r in range(len(rows)):
                cand = (selected_idx + i_r) % len(rows)
                if is_row_enabled(rows[cand][1]):
                    selected_idx = cand
                    break

        for idx, (label, kind) in enumerate(rows):
            ry = panel.top + 12 + idx * 46
            r_rect = pygame.Rect(panel.left + 20, ry, panel.width - 40, 38)
            enabled = is_row_enabled(kind)
            is_sel = enabled and (idx == selected_idx)
            if not enabled:
                pygame.draw.rect(screen, (16, 16, 20), r_rect)
                pygame.draw.rect(screen, (48, 48, 56), r_rect, 1)
                col = (74, 74, 82)
            else:
                pygame.draw.rect(screen, DARK_GRAY if is_sel else (24, 24, 28), r_rect)
                pygame.draw.rect(screen, WHITE if is_sel else MID_GRAY, r_rect, 2 if is_sel else 1)
                col = WHITE if is_sel else SILVER
            base_y = ry + (38 - hud_font.get_height()) // 2
            blit_aligned_text(screen, hud_font, label, col, r_rect.left + 18, base_y)

            val_str = ""
            if kind == "step_music":
                val_str = f"< {game_settings.get('music_level', 'NORMAL')} >"
            elif kind == "step_sfx":
                val_str = f"< {game_settings.get('sfx_level', 'NORMAL')} >"
            elif kind == "toggle_grain":
                val_str = "< PÅ >" if game_settings.get("film_grain", True) else "< AV >"
            elif kind == "step_scale":
                val_str = f"< {game_settings.get('scale_mode', 'ANPASSA')} >"
            elif kind == "controls":
                val_str = "[ ÖPPNA ]"
            elif kind == "arcade_controls":
                val_str = "[ KONFIG ]" if enabled else "[ EJ ANSLUTEN ]"
            elif kind == "secret_society":
                val_str = "[ KNACKA ]"
            elif kind == "back":
                val_str = "[ MENY ]"

            blit_aligned_text(screen, hud_font, val_str, col, r_rect.right - 18, base_y, right_align=True)

        if status_banner and now_ms < status_until:
            st = hud_font.render(status_banner, True, WHITE)
            screen.blit(st, (WIDTH // 2 - st.get_width() // 2, 532))
        else:
            foot = hud_font.render(f"UPP/NER: VÄLJ   |   VÄNSTER/HÖGER: ÄNDRA   |   {controls.action_label}: VÄLJ", True, MID_GRAY)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 532))

        draw_film_grain(screen)
        present_frame()


NOIR_INTRO_TAGLINE = "EN FILM NOIR  •  1925"
NOIR_BOND_TAGLINES = (
    "MOTBOKEN RÄCKER INTE TILL",
    "FINSPÅNG SER SVARTVITT",
    "TID FÖR HEMBRÄNT",
    "I DET SLUTNA SÄLLSKAPETS TJÄNST",
    "NYKTERHETEN KAN VÄNTA",
    "BARONEN MED DEN GYLLENE PLUNTAN",
    "SMUGGLAREN SOM ÄLSKADE MIG",
    "BRÄNNA OCH LÅTA DÖ",
    "LÖNNKROG ROYALE",
    "INGEN TID ATT NYKTRA TILL",
    "ISKALLT KAFFE",
    "BRÄNNVINSFEBER",
    "MAN SMUGGLAR BARA TVÅ GÅNGER",
    "EN SKVÄTT TRÖST",
    "SMUGGLINGEN DÖR ALDRIG",
    "UR EN SMUGGLARES SYNVINKEL",
    "DETEKTIVEN MED RÄTT ATT SKJUTA",
    "MOLOTOVBOLLEN",
)
_marquee_bag = []
_current_bond_tagline = None


def pick_next_marquee_tagline():
    global _marquee_bag, _current_bond_tagline
    if not _marquee_bag:
        pool = list(NOIR_BOND_TAGLINES)
        random.shuffle(pool)
        if _current_bond_tagline in pool and len(pool) > 1 and pool[-1] == _current_bond_tagline:
            pool[0], pool[-1] = pool[-1], pool[0]
        _marquee_bag = pool
    _current_bond_tagline = _marquee_bag.pop()
    return _current_bond_tagline


def get_current_marquee_tagline():
    if _current_bond_tagline is None:
        return pick_next_marquee_tagline()
    return _current_bond_tagline


def draw_cinema_marquee(surface, bond_tagline, elapsed_ms, tick_ms):
    cx = WIDTH // 2
    my = 118
    mw = 480
    mh = 36
    cy = my + mh // 2
    marquee_rect = pygame.Rect(cx - mw // 2, my, mw, mh)

    pygame.draw.rect(surface, (16, 16, 20), marquee_rect)
    pygame.draw.rect(surface, SILVER, marquee_rect, 1)
    pygame.draw.rect(surface, (72, 72, 80), marquee_rect.inflate(-8, -8), 1)

    # Art Deco-sidovingar med romber
    wing = 28
    for sign in (-1, 1):
        x0 = marquee_rect.left if sign < 0 else marquee_rect.right
        x1 = x0 + sign * wing
        pygame.draw.line(surface, SILVER, (x0, cy - 3), (x1, cy - 3), 2)
        pygame.draw.line(surface, MID_GRAY, (x0, cy + 3), (x1, cy + 3), 1)
        dx = x1 + sign * 8
        pts = [(dx, cy - 5), (dx + 5, cy), (dx, cy + 5), (dx - 5, cy)]
        pygame.draw.polygon(surface, WHITE, pts)
        pygame.draw.polygon(surface, SILVER, pts, 1)

    # Rinnande biolampor längs övre och nedre kanten
    phase = (tick_ms // 220) % 3
    bulb_xs = list(range(marquee_rect.left + 12, marquee_rect.right - 11, 18))
    for i, bx in enumerate(bulb_xs):
        top_state = (i - phase) % 3
        top_col = WHITE if top_state == 0 else (SILVER if top_state == 1 else (54, 54, 62))
        pygame.draw.circle(surface, top_col, (bx, my + 3), 2)

        bot_state = (i + phase) % 3
        bot_col = WHITE if bot_state == 0 else (SILVER if bot_state == 1 else (54, 54, 62))
        pygame.draw.circle(surface, bot_col, (bx, my + mh - 3), 2)

    # Växlar mjukt mellan intro-etikett och aktuell Bond-noir-titel
    t = elapsed_ms % 9000
    fade_ms = 350
    if t < 3200:
        active_text = NOIR_INTRO_TAGLINE
        seg_t, seg_len = t, 3200
    else:
        active_text = bond_tagline
        seg_t, seg_len = t - 3200, 5800

    if elapsed_ms < fade_ms:
        alpha = 255
    elif seg_t < fade_ms:
        alpha = int(255 * (seg_t / fade_ms))
    elif seg_t > seg_len - fade_ms:
        alpha = int(255 * max(0.0, (seg_len - seg_t) / fade_ms))
    else:
        alpha = 255
    alpha = max(0, min(255, alpha))

    txt_surf = render_deco_text(active_text, sub_font, WHITE, letter_spacing=3)
    if txt_surf.get_width() > mw - 34:
        txt_surf = render_deco_text(active_text, hud_font, WHITE, letter_spacing=2)
    if txt_surf.get_width() > mw - 24:
        txt_surf = hud_font.render(active_text, True, WHITE)
    txt_surf.set_alpha(alpha)
    surface.blit(txt_surf, (cx - txt_surf.get_width() // 2, cy - txt_surf.get_height() // 2))


ATTRACT_ENABLED = False
ATTRACT_IDLE_MS = 30000
ATTRACT_DURATION_MS = 16000


def show_attract_screen():
    pygame.event.clear(pygame.KEYDOWN)
    started_ms = pygame.time.get_ticks()
    blink_timer = 0
    cards = [
        (pygame.transform.scale(PLAYER_SPRITES[0], (48, 48)), "DETEKTIVEN", "Skjut banditer, hitta nyckeln", "och överlev natten."),
        (pygame.transform.scale(SPRITE_ENEMY, (48, 48)), "BANDITERNA", "Stjäl ditt liv i närkamp.", "Skjut först, fråga sen!"),
        (pygame.transform.scale(SPRITE_BOSS, (56, 56)), "BARON BRÄNNVIN", "Kvarter 10:s boss. Kastar", "brinnande molotovcocktails."),
        (pygame.transform.scale(SPRITE_COFFEE, (44, 44)), "SVART KAFFE", "+100 liv. Akta — skjut inte", "sönder din egen kopp!"),
        (pygame.transform.scale(SPRITE_WHISKY, (44, 44)), "SMUGGELWHISKY", "Drick: -45 liv & yr i 2 sek.", "Skjut: 2x2 eldpöl på golvet!"),
        (pygame.transform.scale(SPRITE_KEY, (44, 44)), "NYCKELN", "Låser upp utgångsdörren", "till nästa kvarter."),
    ]
    while True:
        clock.tick(60)
        blink_timer += 1
        now_ms = pygame.time.get_ticks()
        if (now_ms - started_ms) >= ATTRACT_DURATION_MS:
            return "SPLASH"
        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                sfx.play("click")
                return "SPLASH"

        screen.fill(BLACK)
        draw_deco_frame(screen, pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44))

        hdr = render_deco_text("KVÄLLENS ROLLISTA  •  1925", banner_font, WHITE, letter_spacing=3)
        if hdr.get_width() > WIDTH - 100:
            hdr = render_deco_text("KVÄLLENS ROLLISTA  •  1925", sub_font, WHITE, letter_spacing=2)
        screen.blit(hdr, (WIDTH // 2 - hdr.get_width() // 2, 44))

        sub = hud_font.render("FULAST I FINSPÅNG — GUIDE FÖR INVIGDA", True, SILVER)
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 92))

        col_w, row_h = 345, 112
        start_x = (WIDTH - (col_w * 2 + 24)) // 2
        start_y = 132
        for idx, (spr, title, l1, l2) in enumerate(cards):
            col_i = idx % 2
            row_i = idx // 2
            cx = start_x + col_i * (col_w + 24)
            cy = start_y + row_i * (row_h + 18)
            c_rect = pygame.Rect(cx, cy, col_w, row_h)
            pygame.draw.rect(screen, (18, 18, 22), c_rect)
            pygame.draw.rect(screen, SILVER, c_rect, 1)
            pygame.draw.rect(screen, (52, 52, 60), c_rect.inflate(-8, -8), 1)

            spr_x = c_rect.left + 16 + (56 - spr.get_width()) // 2
            spr_y = c_rect.centery - spr.get_height() // 2
            screen.blit(spr, (spr_x, spr_y))

            tx = c_rect.left + 86
            t_surf = render_deco_text(title, hud_font, WHITE, letter_spacing=2)
            screen.blit(t_surf, (tx, c_rect.top + 18))
            screen.blit(hud_font.render(l1, True, SILVER), (tx, c_rect.top + 48))
            screen.blit(hud_font.render(l2, True, SILVER), (tx, c_rect.top + 70))

        if (blink_timer // 28) % 2 == 0:
            foot = render_deco_text("TRYCK VALFRI KNAPP FÖR ATT ÅTERGÅ", hud_font, WHITE, letter_spacing=2)
            screen.blit(foot, (WIDTH // 2 - foot.get_width() // 2, 550))

        draw_film_grain(screen)
        present_frame()


# --- HUVUDMENY (SPLASH SCREEN) ---
def show_splash_screen():
    solo_scores = load_highscores("solo")
    coop_scores = load_highscores("coop")
    menu_options = [
        ("STARTA SPEL", "HOST", True),
        ("GÅ MED I SPEL", "LOBBY", not args.arcade),
        ("INSTÄLLNINGAR", "SETTINGS", True),
        ("AVSLUTA", "QUIT", True),
    ]
    selected_option = 0
    blink_timer = 0
    splash_started_ms = pygame.time.get_ticks()
    last_input_ms = splash_started_ms
    board_epoch_ms = splash_started_ms
    board_mode_offset = 0
    bond_tagline = get_current_marquee_tagline()

    while True:
        clock.tick(60)
        blink_timer += 1
        now_ms = pygame.time.get_ticks()
        if ATTRACT_ENABLED and (now_ms - last_input_ms) >= ATTRACT_IDLE_MS:
            att = show_attract_screen()
            if att == "QUIT":
                return "QUIT"
            solo_scores = load_highscores("solo")
            coop_scores = load_highscores("coop")
            splash_started_ms = pygame.time.get_ticks()
            last_input_ms = splash_started_ms
            board_epoch_ms = splash_started_ms
            pygame.event.clear(pygame.KEYDOWN)
            continue

        hs_idx = (board_mode_offset + ((now_ms - board_epoch_ms) // 5000)) % 2

        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if event.type == pygame.KEYDOWN:
                last_input_ms = now_ms
                if event.key == pygame.K_m:
                    toggle_music_hotkey()
                elif controls.is_left(event) or controls.is_right(event):
                    board_mode_offset = (hs_idx + 1) % 2
                    board_epoch_ms = now_ms
                    sfx.play("click")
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
                        sfx.play("click" if action_code == "QUIT" else "coin")
                        return action_code

        screen.fill(BLACK)
        draw_sunburst(screen, WIDTH // 2, 330, 290)
        pygame.draw.rect(screen, BLACK, (0, 330, WIDTH, HEIGHT - 330))

        frame_rect = pygame.Rect(22, 22, WIDTH - 44, HEIGHT - 44)
        draw_deco_frame(screen, frame_rect)
        ver_surf = hud_font.render(GAME_VERSION, True, MID_GRAY)
        screen.blit(ver_surf, (frame_rect.right - ver_surf.get_width() - 34, frame_rect.top + 12))

        title_surf = render_deco_text("FULAST I FINSPÅNG", title_font, WHITE, letter_spacing=3)
        if title_surf.get_width() > WIDTH - 370:
            title_surf = render_deco_text("FULAST I FINSPÅNG", banner_font, WHITE, letter_spacing=2)
        if title_surf.get_width() > WIDTH - 370:
            title_surf = render_deco_text("FULAST I FINSPÅNG", sub_font, WHITE, letter_spacing=2)
        screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 56))

        now_ms = pygame.time.get_ticks()
        draw_cinema_marquee(screen, bond_tagline, now_ms - splash_started_ms, now_ms)

        screen.blit(pygame.transform.scale(PLAYER_SPRITES[0], (64, 64)), (86, 44))
        screen.blit(pygame.transform.scale(SPRITE_ENEMY, (64, 64)), (WIDTH - 150, 44))

        # Topp 5 Tavla (rullar mellan SOLO och CO-OP var 5:e sekund)
        board_rect = pygame.Rect(WIDTH // 2 - 210, 162, 420, 198)
        board_surf = pygame.Surface(board_rect.size, pygame.SRCALPHA)
        board_surf.fill((16, 16, 20, 175))
        screen.blit(board_surf, board_rect.topleft)
        pygame.draw.rect(screen, SILVER, board_rect, 1)

        hs_idx = (board_mode_offset + ((now_ms - board_epoch_ms) // 5000)) % 2
        active_scores = coop_scores if hs_idx == 1 else solo_scores
        board_title = "MEST FRUKTADE • CO-OP" if hs_idx == 1 else "MEST FRUKTADE • SOLO"
        header = render_deco_text(board_title, hud_font, WHITE, letter_spacing=2)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 172))
        for dot_i in (0, 1):
            dx_c = board_rect.right - 28 + dot_i * 12
            dy_c = 180
            pts = [(dx_c, dy_c - 4), (dx_c + 4, dy_c), (dx_c, dy_c + 4), (dx_c - 4, dy_c)]
            if dot_i == hs_idx:
                pygame.draw.polygon(screen, WHITE, pts)
            else:
                pygame.draw.polygon(screen, MID_GRAY, pts, 1)
        pygame.draw.line(screen, MID_GRAY, (board_rect.left + 30, 198), (board_rect.right - 30, 198), 1)

        for idx, entry in enumerate(active_scores[:5]):
            y_pos = 209 + idx * 28
            rank_str = f"{idx + 1}.  {entry['name']}"
            val_str = f"{format_hs_level(entry)}   ${entry['score']}"
            color = WHITE if idx == 0 else SILVER
            r_surf = hud_font.render(rank_str, True, color)
            v_surf = hud_font.render(val_str, True, color)
            screen.blit(r_surf, (board_rect.left + 32, y_pos))
            screen.blit(v_surf, (board_rect.right - v_surf.get_width() - 32, y_pos))

        # Menyval: STARTA SPEL / GÅ MED I SPEL (gråad i arkadläge) / INSTÄLLNINGAR / AVSLUTA
        for idx, (opt, _, enabled) in enumerate(menu_options):
            oy = 372 + idx * 41
            is_sel = enabled and (idx == selected_option)
            btn_rect = pygame.Rect(WIDTH // 2 - 170, oy, 340, 34)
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
            screen.blit(opt_surf, (WIDTH // 2 - opt_surf.get_width() // 2, oy + (34 - opt_surf.get_height()) // 2))

        ctrl_text = f"UPP/NER: VÄLJ   |   {controls.action_label}: BEKRÄFTA"
        if args.arcade:
            ctrl_text += "   |   ARKADLÄGE"
        if controls.custom_label:
            ctrl_text += f"   |   {controls.custom_label}"
        ctrl = hud_font.render(ctrl_text, True, MID_GRAY)
        screen.blit(ctrl, (WIDTH // 2 - ctrl.get_width() // 2, 548))

        draw_film_grain(screen)
        present_frame()

# --- INMATNING AV 3 INITIALER ---
def enter_initials_screen(score, level, player_label=None, prev_initials=None, stick_slot=None):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ"
    indices = [0, 0, 0]
    cursor = 0
    pygame.event.clear(pygame.KEYDOWN)
    opened_at = time.time()

    while True:
        clock.tick(60)
        for event in get_events(menu_slot=stick_slot):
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
                        if cursor < 2:
                            cursor += 1
                            sfx.play("click")
                        else:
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

        if player_label:
            slot_idx = 1 if stick_slot == 1 else 0
            p_code = f"P{slot_idx + 1}"
            cur_str = "".join(alphabet[i] for i in indices)

            top_hdr = render_deco_text("NYTT CO-OP REKORD!", hud_font, SILVER, letter_spacing=3)
            screen.blit(top_hdr, (WIDTH // 2 - top_hdr.get_width() // 2, 72))

            lbl_s = render_deco_text(f"{p_code}  •  {player_label}", banner_font, BLACK, letter_spacing=3)
            plaque_w = max(360, lbl_s.get_width() + 92)
            plaque_h = 52
            plaque_rect = pygame.Rect(WIDTH // 2 - plaque_w // 2, 100, plaque_w, plaque_h)
            pygame.draw.rect(screen, WHITE, plaque_rect.inflate(8, 8), 1)
            pygame.draw.rect(screen, WHITE, plaque_rect)

            spr_box = pygame.Rect(plaque_rect.left + 8, plaque_rect.top + 6, 40, 40)
            pygame.draw.rect(screen, BLACK, spr_box)
            pygame.draw.rect(screen, DARK_GRAY, spr_box, 1)
            spr_img = pygame.transform.scale(PLAYER_SPRITES[slot_idx], (34, 34))
            screen.blit(spr_img, (spr_box.centerx - 17, spr_box.centery - 17))

            text_cx = (spr_box.right + plaque_rect.right - 8) // 2
            screen.blit(lbl_s, (text_cx - lbl_s.get_width() // 2, plaque_rect.centery - lbl_s.get_height() // 2))

            t2 = hud_font.render(f"LAGETS BYTE: ${score}  (KVARTER {level} - {get_level_name(level)})", True, SILVER)
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 166))

            p1_active = (slot_idx == 0)
            p1_txt_str = f"P1: {cur_str}" if p1_active else f"P1: {prev_initials or '---'}"
            p2_txt_str = f"P2: {cur_str}" if not p1_active else "P2: VÄNTAR"
            p1_s = hud_font.render(p1_txt_str, True, WHITE if p1_active else SILVER)
            p2_s = hud_font.render(p2_txt_str, True, WHITE if not p1_active else MID_GRAY)
            slash_s = hud_font.render("/", True, MID_GRAY)

            chip_h = 30
            p1_w = max(124, p1_s.get_width() + 24)
            p2_w = max(124, p2_s.get_width() + 24)
            slash_w = 24
            strip_w = p1_w + slash_w + p2_w
            strip_x = WIDTH // 2 - strip_w // 2
            strip_y = 196

            p1_rect = pygame.Rect(strip_x, strip_y, p1_w, chip_h)
            p2_rect = pygame.Rect(strip_x + p1_w + slash_w, strip_y, p2_w, chip_h)
            pygame.draw.rect(screen, (22, 22, 26), p1_rect)
            pygame.draw.rect(screen, WHITE if p1_active else SILVER, p1_rect, 2 if p1_active else 1)
            pygame.draw.rect(screen, (22, 22, 26), p2_rect)
            pygame.draw.rect(screen, WHITE if not p1_active else MID_GRAY, p2_rect, 2 if not p1_active else 1)
            screen.blit(p1_s, (p1_rect.centerx - p1_s.get_width() // 2, p1_rect.centery - p1_s.get_height() // 2))
            screen.blit(slash_s, (p1_rect.right + slash_w // 2 - slash_s.get_width() // 2, strip_y + chip_h // 2 - slash_s.get_height() // 2))
            screen.blit(p2_s, (p2_rect.centerx - p2_s.get_width() // 2, p2_rect.centery - p2_s.get_height() // 2))
        else:
            t1 = render_deco_text("NYTT REKORD I FINSPÅNG!", sub_font, WHITE, letter_spacing=4)
            t2 = hud_font.render(f"SLUTGILTIGT BYTE: ${score}  (KVARTER {level} - {get_level_name(level)})", True, SILVER)
            t3 = hud_font.render("SIGNERA DITT NAMN MED 3 INITIALER", True, MID_GRAY)
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, 110))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, 160))
            screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, 200))

        box_w, box_h, gap = 75, 95, 30
        start_x = WIDTH // 2 - (box_w * 3 + gap * 2) // 2
        box_y = 274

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

        act_lbl = controls.action_label if controls.custom_label else "ENTER"
        cue_str = f"{act_lbl}: SPARA INITIALER" if cursor == 2 else f"{act_lbl}: NÄSTA FÄLT ►"
        cue_s = hud_font.render(cue_str, True, WHITE if cursor == 2 else SILVER)
        cue_w = max(230, cue_s.get_width() + 36)
        cue_rect = pygame.Rect(WIDTH // 2 - cue_w // 2, 414, cue_w, 32)
        pygame.draw.rect(screen, DARK_GRAY if cursor == 2 else (22, 22, 26), cue_rect)
        pygame.draw.rect(screen, WHITE if cursor == 2 else SILVER, cue_rect, 2 if cursor == 2 else 1)
        screen.blit(cue_s, (cue_rect.centerx - cue_s.get_width() // 2, cue_rect.centery - cue_s.get_height() // 2))

        step_word = "SPARA" if cursor == 2 else "NÄSTA"
        if controls.custom_label:
            instr_txt = f"UPP/NER: BOKSTAV  •  VÄNSTER/HÖGER: BYT FÄLT  •  {controls.action_label}: {step_word}"
        else:
            instr_txt = f"A-Ö / PILAR: BOKSTAV & FÄLT  •  ENTER: {step_word}"
        instr = hud_font.render(instr_txt, True, SILVER)
        screen.blit(instr, (WIDTH // 2 - instr.get_width() // 2, 470))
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

def show_silent_intertitle(lines, subtitle=None):
    """Klassisk 1925 stumfilmsvinjett med Art Deco-ram och textskylt."""
    pygame.event.clear(pygame.KEYDOWN)
    opened_at = time.time()
    unlocked = False
    blink_timer = 0

    rendered_lines = []
    for line in lines:
        surf = render_deco_text(line, banner_font, WHITE, letter_spacing=3)
        if surf.get_width() > WIDTH - 150:
            surf = render_deco_text(line, sub_font, WHITE, letter_spacing=2)
        rendered_lines.append(surf)

    prompt_surf = render_deco_text(f"TRYCK {controls.action_label} FÖR ATT FORTSÄTTA", hud_font, WHITE, letter_spacing=2)

    while True:
        clock.tick(60)
        blink_timer += 1
        elapsed = time.time() - opened_at
        if not unlocked and elapsed >= 1.1:
            unlocked = True
            pygame.event.clear(pygame.KEYDOWN)
        if elapsed >= 6.0:
            return "CONTINUE"

        for event in get_events():
            if is_service_exit(event):
                return "QUIT"
            if unlocked and controls.is_action(event):
                sfx.play("click")
                return "CONTINUE"

        flicker = 2 if (blink_timer // 4) % 3 == 0 else 0
        screen.fill((10 + flicker, 10 + flicker, 12 + flicker))

        outer_rect = pygame.Rect(36, 36, WIDTH - 72, HEIGHT - 72)
        draw_deco_frame(screen, outer_rect)
        pygame.draw.rect(screen, MID_GRAY, outer_rect.inflate(-18, -18), 1)

        # Övre och nedre stumfilms-ornament med mittdiamant
        for dy in (148, HEIGHT - 156):
            pygame.draw.line(screen, SILVER, (160, dy), (WIDTH // 2 - 22, dy), 1)
            pygame.draw.line(screen, SILVER, (WIDTH // 2 + 22, dy), (WIDTH - 160, dy), 1)
            pygame.draw.polygon(screen, WHITE, [(WIDTH // 2, dy - 7), (WIDTH // 2 + 7, dy), (WIDTH // 2, dy + 7), (WIDTH // 2 - 7, dy)])

        total_h = sum(s.get_height() for s in rendered_lines) + max(0, len(rendered_lines) - 1) * 18
        cur_y = HEIGHT // 2 - total_h // 2 - (16 if subtitle else 0)
        for s in rendered_lines:
            screen.blit(s, (WIDTH // 2 - s.get_width() // 2, cur_y))
            cur_y += s.get_height() + 18

        if subtitle:
            sub_s = hud_font.render(subtitle, True, SILVER)
            screen.blit(sub_s, (WIDTH // 2 - sub_s.get_width() // 2, HEIGHT - 132))

        if unlocked and (blink_timer // 25) % 2 == 0:
            screen.blit(prompt_surf, (WIDTH // 2 - prompt_surf.get_width() // 2, HEIGHT - 84))

        draw_film_grain(screen)
        present_frame()


def show_death_overlay(frozen_frame, score, level, is_coop=False):
    sfx.set_music_volume(0.16)
    sfx.play("scream")
    min_wait = min(4.0, max(1.0, sfx.get_duration("scream") + 0.08))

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

    byte_lbl = "LAGETS BYTE" if is_coop else "DITT BYTE"
    sub_text = f"KVARTER {level}: {get_level_name(level)}   •   {byte_lbl}: ${score}"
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

        for event in get_events():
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
def show_game_over_screen(score, level, title_msg="SLUT PÅ TUREN", play_death_sfx=True, round_num=1, is_coop=False):
    sfx.set_music_volume(0.16)
    if play_death_sfx:
        sfx.play("scream" if title_msg == "SLUT PÅ TUREN" else "game_over")
    hs_mode = "coop" if is_coop else "solo"
    scores = load_highscores(hs_mode)
    is_new_record = qualifies_for_highscore(score, scores)
    new_entry = None

    if is_new_record:
        if is_coop:
            init1 = enter_initials_screen(score, level, player_label="SPELARE 1", stick_slot=0)
            if init1 is None:
                return "QUIT"
            init2 = enter_initials_screen(score, level, player_label="SPELARE 2", prev_initials=init1, stick_slot=1)
            if init2 is None:
                return "QUIT"
            initials = f"{init1} / {init2}"
        else:
            initials = enter_initials_screen(score, level)
            if initials is None:
                return "QUIT"
        new_entry = {"name": initials, "score": score, "level": level}
        if int(round_num) >= 2:
            new_entry["round"] = int(round_num)
        scores.append(new_entry)
        scores = save_highscores(scores, mode=hs_mode)

    blink_timer = 0
    pygame.event.clear(pygame.KEYDOWN)
    opened_at = time.time()
    while True:
        clock.tick(60)
        blink_timer += 1
        for event in get_events():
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
        rnd_lbl = f"R{int(round_num)} " if int(round_num) >= 2 else ""
        byte_lbl = "LAGETS BYTE" if is_coop else "DITT BYTE"
        sub_text = f"{byte_lbl}: ${score}  ({rnd_lbl}KVARTER {level} - {get_level_name(level)})"
        sub_score = sub_font.render(sub_text, True, SILVER)
        if sub_score.get_width() > WIDTH - 160:
            sub_score = hud_font.render(sub_text, True, SILVER)
        screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, 85))
        screen.blit(sub_score, (WIDTH // 2 - sub_score.get_width() // 2, 138))

        board_rect = pygame.Rect(WIDTH // 2 - 210, 195, 420, 235)
        pygame.draw.rect(screen, (18, 18, 22), board_rect)
        pygame.draw.rect(screen, MID_GRAY, board_rect, 1)

        hs_hdr = "TOPP 5 • CO-OP" if is_coop else "TOPP 5 • SOLO"
        header = render_deco_text(hs_hdr, hud_font, WHITE, letter_spacing=3)
        screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 210))
        pygame.draw.line(screen, MID_GRAY, (board_rect.left + 30, 238), (board_rect.right - 30, 238), 1)

        for idx, entry in enumerate(scores[:5]):
            y_pos = 252 + idx * 32
            rank_str = f"{idx + 1}.  {entry['name']}"
            val_str = f"{format_hs_level(entry)}   ${entry['score']}"
            color = WHITE if (is_new_record and entry is new_entry) else SILVER
            screen.blit(hud_font.render(rank_str, True, color), (board_rect.left + 32, y_pos))
            v_surf = hud_font.render(val_str, True, color)
            screen.blit(v_surf, (board_rect.right - v_surf.get_width() - 32, y_pos))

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
        "WWWWXWWWWW...WWWW..W",
        "W............W.....W",
        "W....M.......W..E..W",
        "W............W.....W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 2: Stationshuset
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
        "W..G...........G...W",
        "W....M...........E.W",
        "W..................W",
        "====================",
        "====================",
        "====================",
    ],
    # Kvarter 3: Lönnkrogen vid ån
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP...W.......G.....W",
        "W....W.....M.......W",
        "W..WWWWWW.WWWWWW...W",
        "W........C.........W",
        "WWWWF.WWWWWWW.FWWWWW",
        "W..G..WFFFFFW..G...W",
        "W.....W..K..W......W",
        "W.....W.....W..C...W",
        "WWWW.FWWWWXWWWW..WWW",
        "W........W.........W",
        "W...M....W....G....W",
        "W........W.......E.W",
        "W........W.........W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 4: Korsningen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "W.....W......W.....W",
        "W.K.M.WC.....W..P..W",
        "W.....W......W.....W",
        "WWWGWWW......WWW.WWW",
        "W..................W",
        "W..................W",
        "W........M.........W",
        "W..................W",
        "W..................W",
        "WWWGWWW......WWWGWWW",
        "W.....W......W.....W",
        "W..E..W.....MW.C.M.W",
        "W.....W......W.....W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 5: Spritmagasinet
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP.......M........GW",
        "W..WWWWXXWWWWXXWW..W",
        "W.....C........O.M.W",
        "WXXWW..WWWWXXWWWW..W",
        "W..G.........G.....W",
        "W..WWWWXXWWWWXXWW..W",
        "W.........M........W",
        "WXXWW..WWWW..WWWWXXW",
        "W....G........C....W",
        "W..WWWWXXWWWW..WW..W",
        "W..WO........W.....W",
        "W..W.WWXXWW..W.WW..W",
        "WK...............E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 6: Hamnkajen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "W..M..~~~..G..~~~.EW",
        "W..G..~~~.....~~~..W",
        "W..O..~~~..M..~~~..W",
        "W..........~~~.....W",
        "W..~~~~~~..~~~..G..W",
        "W..~~K..~..~~~.....W",
        "W..~~~~X~.....~~~..W",
        "W..~~~~....C..~~~..W",
        "W..~~~~~~XX~~~~~~..W",
        "W.....M...........CW",
        "W..G.....~~~~...O..W",
        "W........~~~~..G...W",
        "WP..M....~~~~......W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 7: Spiralkvarteret
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP......C.........GW",
        "W..WWWW##WWXWW##W..W",
        "W..W.F..G......OW..W",
        "W..#..WWWXXWWW..#..W",
        "W..X..#..M...#..X..W",
        "W..W..#......#..W..W",
        "W..W..#..K...#..W.GW",
        "W..W..WWW##WWW..W..W",
        "W..W......C.....W..W",
        "W..WWWWWWXXWWWWWW..W",
        "W...OG.......FM....W",
        "W..WWWW##WWXWW##W..W",
        "W.......C........E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 8: Hotellkorridoren
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "W..C.W.######.W..M.W",
        "W.G....#.MK.#....G.W",
        "W....W.##G###.W....W",
        "WWWWWW..O.....WWWWWW",
        "W.M..W........W..M.W",
        "W..................W",
        "W....W........W....W",
        "WWWWWW........WWWWWW",
        "W.G..W........W..G.W",
        "W..................W",
        "W..C.W....O...W..M.W",
        "WWWWWW........WWWWWW",
        "W.G......P.......E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 9: Pelarsalen
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "WP.......C........GW",
        "W..W..W..W..W..W...W",
        "W.....M........MO..W",
        "W.W..W..W..W..W..W.W",
        "W..G............G..W",
        "W..W..W..W..W..W...W",
        "W........K.........W",
        "W.W..W..W..W..W..W.W",
        "W..G............G..W",
        "W..W..W..W..W..W...W",
        "W..O..M........M...W",
        "W.W..W..W..W..W..W.W",
        "W........C.......E.W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
    # Kvarter 10: Baronens Bränneri
    [
        "WWWWWWWWWWWWWWWWWWWW",
        "W.K..W...G...W...E.W",
        "W....W.......W.....W",
        "W.WW.W..M.M..W.WW..W",
        "W..O............O..W",
        "WXXW...W###W...WXX.W",
        "W.GW..W.....W..WG..W",
        "W..W..W..C..W..W...W",
        "W..W..W.....W..W...W",
        "W..W...WWFWW...W...W",
        "W......M..O........W",
        "W.WWXXW.....WXXWW..W",
        "W..G..W..C..W..G...W",
        "W........P.........W",
        "WWWWWWWWWWWWWWWWWWWW",
    ],
]

LEVEL_NAMES = [
    "BRUKSGRÄNDEN",
    "STATIONSHUSET",
    "LÖNNKROGEN VID ÅN",
    "SKYMNINGSKORSNINGEN",
    "SPRITMAGASINET",
    "HAMNKAJEN",
    "SPIRALKVARTERET",
    "HOTELLKORRIDOREN",
    "PELARSALEN",
    "BARONENS BRÄNNERI",
]

LEVEL_STORY_SUBTITLES = [
    "ETT ANONYMT TIPS I NATTREGNET. JAKTEN BÖRJAR.",
    "NATTÅGET HAR JUST LOSSAT MYSTISKA KOLLIN...",
    "BARTENDERN VISKAR ETT NAMN: BARON BRÄNNVIN.",
    "FÖRSTA SPÅRET AV SMUGGELWHISKY — BAKHÅLL I GATHÖRNET.",
    "LÅDORNA STINKER AV HEMBRÄNT. SKJUT DIG FRAM.",
    "BÅTARNA LOSSAR LÄNGST UT PÅ BRYGGAN.",
    "EN LABYRINT IN MOT SYNDIKATETS HJÄRTA.",
    "NYCKELN TILL BARONENS VÅNING LIGGER BAKOM GALLER.",
    "BARONENS EGEN BANKHALL — VAKTERNA VÄNTAR.",
    "DOFTEN AV MÄSK OCH KRUT. HAN ÄR HÄR INNE.",
]
BOSS_STORY_SUBTITLE = "DAGS ATT STÄNGA KRANEN FÖR GOTT."


def get_level_name(level_num):
    return LEVEL_NAMES[(level_num - 1) % len(LEVEL_NAMES)]


def get_level_subtitle(level_num):
    return LEVEL_STORY_SUBTITLES[(level_num - 1) % len(LEVEL_STORY_SUBTITLES)]

BOSS_ARENA_MAP = [
    "WWWWWWWWWWWWWWWWWWWW",
    "W..................W",
    "W..................W",
    "W...WW........WWB..W",
    "W...WWF......FWW...W",
    "W#................#W",
    "W#................#W",
    "W..................W",
    "W#................#W",
    "W#................#W",
    "W...WWF......FWW...W",
    "W...WW........WW...W",
    "W.P.......C........W",
    "W..................W",
    "WWWWWWWWWWWWWWWWWWWW",
]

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
        self.drunk_timer = 0.0
        self.coffee_boost_timer = 0.0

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
        if self.drunk_timer > 0:
            self.drunk_timer = max(0.0, self.drunk_timer - dt_scale)
            dx, dy = -dx, -dy
        speed_mult = 1.32 if self.coffee_boost_timer > 0 else 1.0
        if self.coffee_boost_timer > 0:
            self.coffee_boost_timer = max(0.0, self.coffee_boost_timer - dt_scale)
        if dx != 0 or dy != 0:
            self.dir = (dx, dy)
            self.walk_tick += dt_scale * (1.35 if speed_mult > 1.0 else 1.0)
            length = math.hypot(dx, dy)
            step = self.speed * speed_mult * dt_scale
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

        drain_rate = DRAIN_MAP.get(game_settings.get("drain_level", "NORMAL"), 0.072)
        self.health -= drain_rate * dt_scale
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

    def draw(self, surface, is_local=False, show_tag=True):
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
        if show_tag:
            tag = PLAYER_TAGS[idx][0 if is_local else 1]
            ty = max(OFFSET_Y + 2, self.rect.top - tag.get_height() - 2)
            surface.blit(tag, (self.rect.centerx - tag.get_width() // 2, ty))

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
    def __init__(self, x, y, speed_bonus=0, hp=1):
        self.rect = pygame.Rect(x + 8, y + 8, 22, 22)
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)
        self.speed = min(1.85, 1.05 + speed_bonus)
        self.hp = hp
        self.max_hp = hp
        self.hit_flash = 0.0
        self.fire_slow_timer = 0.0
        self.fire_mono = False
        self.fleeing = False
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
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt_scale)
        if self.fire_slow_timer > 0:
            self.fire_slow_timer = max(0.0, self.fire_slow_timer - dt_scale)

        if self.fleeing:
            cx, cy = WIDTH * 0.5, HEIGHT * 0.5
            dx = self.rect.centerx - cx
            dy = self.rect.centery - cy
            if abs(dx) < 1 and abs(dy) < 1:
                dx = 1.0
            dist = math.hypot(dx, dy) or 1.0
            step = self.speed * 2.2 * dt_scale
            self.walk_tick += dt_scale * 1.8
            start_x = self.fx
            _, hit_x = self._try_move_axis("x", (dx / dist) * step, walls)
            _, hit_y = self._try_move_axis("y", (dy / dist) * step, walls)
            self.facing_left = (self.fx - start_x) < 0
            if (
                hit_x or hit_y
                or self.rect.left <= OFFSET_X + TILE_SIZE + 4
                or self.rect.right >= WIDTH - OFFSET_X - TILE_SIZE - 4
                or self.rect.top <= OFFSET_Y + TILE_SIZE + 4
                or self.rect.bottom >= OFFSET_Y + 14 * TILE_SIZE - 4
            ):
                self.hp = 0
            return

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
        speed_mult = 0.40 if self.fire_slow_timer > 0 else 1.0
        step = self.speed * speed_mult * dt_scale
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
        if self.hit_flash > 0:
            img = SPRITE_ENEMY_HURT_LEFT if self.facing_left else SPRITE_ENEMY_HURT
        else:
            img = SPRITE_ENEMY_LEFT if self.facing_left else SPRITE_ENEMY
        surface.blit(img, (self.rect.centerx - img.get_width() // 2, self.rect.centery - img.get_height() // 2 + bob))

        if self.fire_slow_timer > 0:
            t_ms = pygame.time.get_ticks()
            ox = -4 if (t_ms // 80) % 2 == 0 else 4
            c1 = SILVER if self.fire_mono else FIRE_ORANGE
            c2 = WHITE if self.fire_mono else FIRE_YELLOW
            pygame.draw.circle(surface, c1, (self.rect.centerx + ox, self.rect.bottom - 6), 3)
            pygame.draw.circle(surface, c2, (self.rect.centerx - ox, self.rect.centery + 2), 2)

        if self.max_hp > 1 and self.hp < self.max_hp and not self.fleeing:
            bw = 24
            bx = self.rect.centerx - bw // 2
            by = self.rect.top - 7
            pygame.draw.rect(surface, BLACK, (bx - 1, by - 1, bw + 2, 5))
            fill_w = max(1, int(bw * max(0.0, self.hp) / self.max_hp))
            pygame.draw.rect(surface, WHITE, (bx, by, fill_w, 3))


class Molotov:
    def __init__(self, sx, sy, tx, ty):
        self.sx = float(sx)
        self.sy = float(sy)
        self.tx = float(tx)
        self.ty = float(ty)
        self.t = 0.0
        self.duration = 38.0
        dist = math.hypot(self.tx - self.sx, self.ty - self.sy)
        self.arc_h = max(26.0, min(72.0, dist * 0.25))

    def update(self, dt_scale=1.0):
        self.t += dt_scale
        return self.t >= self.duration

    def draw(self, surface):
        u = min(1.0, self.t / self.duration)
        gx = self.sx + (self.tx - self.sx) * u
        gy = self.sy + (self.ty - self.sy) * u
        arc_y = 4.0 * self.arc_h * u * (1.0 - u)
        pygame.draw.ellipse(surface, (20, 20, 24), (int(gx) - 6, int(gy) - 3, 12, 6))
        bx, by = int(gx), int(gy - arc_y)
        pygame.draw.circle(surface, DARK_GRAY, (bx, by), 5)
        pygame.draw.circle(surface, SILVER, (bx, by), 5, 1)
        pygame.draw.circle(surface, FIRE_ORANGE, (bx, by - 5), 4)
        pygame.draw.circle(surface, FIRE_YELLOW, (bx, by - 6), 2)


class FirePool:
    def __init__(self, x, y, radius=38, duration=270.0, monochrome=False):
        self.x = float(x)
        self.y = float(y)
        self.radius = radius
        self.ttl = float(duration)
        self.max_ttl = float(duration)
        self.monochrome = monochrome
        self.seed = random.randint(0, 9999)

    def update(self, dt_scale=1.0):
        self.ttl -= dt_scale
        return self.ttl > 0

    def draw(self, surface):
        fade = min(1.0, self.ttl / 40.0)
        r = max(8, int(self.radius * (0.70 + 0.30 * fade)))
        cx, cy = int(self.x), int(self.y)
        base_col = (24, 24, 28) if self.monochrome else (36, 20, 18)
        c_outer = MID_GRAY if self.monochrome else FIRE_RED
        c_mid = SILVER if self.monochrome else FIRE_ORANGE
        c_core = WHITE if self.monochrome else FIRE_YELLOW
        c_smoke = DARK_GRAY if self.monochrome else MID_GRAY

        pygame.draw.ellipse(surface, base_col, (cx - r, cy - int(r * 0.65), r * 2, int(r * 1.3)))
        t_tick = pygame.time.get_ticks() // 70 + self.seed
        for i in range(6):
            ang = (i * 1.047) + (t_tick % 7) * 0.25
            dist = r * (0.28 + 0.32 * ((i + t_tick) % 3) / 2.0)
            fx = cx + int(math.cos(ang) * dist)
            fy = cy + int(math.sin(ang) * dist * 0.65)
            pygame.draw.circle(surface, c_outer, (fx, fy), max(4, int(10 * fade)))
            pygame.draw.circle(surface, c_mid, (fx, fy - 2), max(3, int(6 * fade)))
            pygame.draw.circle(surface, c_core, (fx, fy - 4), max(1, int(3 * fade)))
        if (t_tick % 3) == 0:
            pygame.draw.circle(surface, c_smoke, (cx + ((t_tick * 5) % 13 - 6), cy - r // 2), 3, 1)


class RollingBarrel:
    def __init__(self, row, from_left=True, speed=3.6, hp=4):
        self.row = row
        self.from_left = bool(from_left)
        self.vx = float(speed if from_left else -speed)
        self.hp = int(hp)
        self.max_hp = int(hp)
        self.warn_timer = 50.0
        self.roll_phase = 0.0
        x0 = OFFSET_X + TILE_SIZE + 2 if from_left else OFFSET_X + 18 * TILE_SIZE + 2
        y0 = OFFSET_Y + row * TILE_SIZE + 2
        self.fx = float(x0)
        self.fy = float(y0)
        self.rect = pygame.Rect(int(x0), int(y0), TILE_SIZE - 4, TILE_SIZE - 4)

    def update(self, dt_scale=1.0):
        if self.warn_timer > 0:
            self.warn_timer = max(0.0, self.warn_timer - dt_scale)
            return False
        self.fx += self.vx * dt_scale
        self.rect.x = int(round(self.fx))
        self.roll_phase += self.vx * dt_scale * 0.14
        if self.vx > 0 and self.rect.right >= OFFSET_X + 19 * TILE_SIZE - 1:
            return True
        if self.vx < 0 and self.rect.left <= OFFSET_X + TILE_SIZE + 1:
            return True
        return False

    def draw(self, surface, tick_ms=0):
        if self.warn_timer > 0:
            # Färgad/vit varningspil och svag spårlinje före rullstart
            lane = pygame.Surface((18 * TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
            ly = TILE_SIZE // 2
            for lx in range(6, 18 * TILE_SIZE - 10, 22):
                pygame.draw.line(lane, (255, 165, 60, 42), (lx, ly), (lx + 11, ly), 2)
            surface.blit(lane, (OFFSET_X + TILE_SIZE, OFFSET_Y + self.row * TILE_SIZE))
            if (int(tick_ms // 110) % 2) == 0:
                ax, ay = self.rect.centerx, self.rect.centery
                d = 1 if self.from_left else -1
                pts = [(ax + 7 * d, ay), (ax - 5 * d, ay - 8), (ax - 5 * d, ay + 8)]
                pygame.draw.polygon(surface, FIRE_ORANGE, pts)
                pygame.draw.polygon(surface, WHITE, pts, 1)
            return

        r = self.rect
        # Skugga under tunnan
        pygame.draw.ellipse(surface, (10, 10, 14), (r.left + 2, r.bottom - 5, r.width - 4, 8))
        # Tunna liggande med axeln vertikalt (ändar uppe/nere) så den rullar åt vänster/höger
        body = r.inflate(-4, -2)
        pygame.draw.rect(surface, (58, 58, 62), body, border_radius=5)
        for k in range(4):
            s = math.sin(self.roll_phase + k * math.pi * 0.5)
            c = math.cos(self.roll_phase + k * math.pi * 0.5)
            if c > -0.25:
                sx = body.centerx + int(s * (body.width // 2 - 4))
                col = (94, 94, 102) if c > 0.3 else (34, 34, 38)
                pygame.draw.line(surface, col, (sx, body.top + 2), (sx, body.bottom - 3), 2)
        pygame.draw.rect(surface, SILVER, body, 2, border_radius=5)
        # Två horisontella järnband med nitar som rullar åt vänster/höger
        for hy in (body.top + 6, body.bottom - 10):
            pygame.draw.rect(surface, (24, 24, 28), (body.left + 1, hy, body.width - 2, 4))
            pygame.draw.line(surface, WHITE, (body.left + 1, hy), (body.right - 2, hy), 1)
            for m in range(2):
                mc = math.cos(self.roll_phase + m * math.pi)
                if mc > -0.15:
                    rx = body.centerx + int(math.sin(self.roll_phase + m * math.pi) * (body.width // 2 - 4))
                    pygame.draw.circle(surface, WHITE, (rx, hy + 2), 1)
        if self.hp <= 2:
            pygame.draw.line(surface, BLACK, (body.left + 6, body.top + 6), (body.centerx, body.bottom - 6), 2)
            pygame.draw.line(surface, BLACK, (body.centerx, body.bottom - 6), (body.right - 6, body.top + 8), 2)


BOSS_TAUNTS = [
    "INGEN RÖR MIN HEMBRÄNNING!",
    "HÄR SERVERAS BARA ELDVATTEN!",
    "EN RUNDA PÅ HUSET, KAMRAT!",
    "FINSPÅNG TILLHÖR BARONEN!",
]


class Boss(Enemy):
    WAVE_THRESHOLDS = (
        (0.75, 2, 2),
        (0.50, 2, 4),
        (0.25, 3, 7),
        (0.10, 6, 14),
    )

    def __init__(self, x, y, eff_diff=1.0, coop=False):
        super().__init__(x, y, speed_bonus=0, hp=int(round(90 * eff_diff)))
        self.rect = pygame.Rect(x - 5, y - 5, 48, 48)
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)
        self.eff_diff = eff_diff
        self.speed = min(1.55, 0.88 * (0.85 + 0.15 * eff_diff))
        self.molotov_cd = 100.0
        self.windup_timer = 0.0
        self.target_pos = None
        self.triggered_waves = set()
        self.speech_text = random.choice(BOSS_TAUNTS)
        self.speech_timer = 195.0
        self.coop_scaled = False
        if coop:
            self.apply_coop_scale()

    def apply_coop_scale(self):
        if not self.coop_scaled:
            self.coop_scaled = True
            self.max_hp = int(round(self.max_hp * 1.5))
            self.hp = int(round(self.hp * 1.5))

    def update_boss(self, players_dict, walls, molotovs, dt_scale=1.0):
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt_scale)
        if self.speech_timer > 0:
            self.speech_timer = max(0.0, self.speech_timer - dt_scale)
        if not players_dict:
            return
        target = min(
            players_dict.values(),
            key=lambda p: math.hypot(p.rect.centerx - self.rect.centerx, p.rect.centery - self.rect.centery),
        )
        if self.windup_timer > 0:
            self.windup_timer -= dt_scale
            self.facing_left = target.rect.centerx < self.rect.centerx
            if self.windup_timer <= 0 and self.target_pos is not None:
                molotovs.append(Molotov(self.rect.centerx, self.rect.centery - 12, self.target_pos[0], self.target_pos[1]))
                self.target_pos = None
                base_cd = 92.0 if self.hp < self.max_hp * 0.5 else 132.0
                self.molotov_cd = base_cd / max(0.75, min(1.5, self.eff_diff))
            return

        self.molotov_cd -= dt_scale
        if self.molotov_cd <= 0:
            tx = target.rect.centerx
            ty = target.rect.centery
            if self.hp < self.max_hp * 0.5:
                tx += target.dir[0] * 26
                ty += target.dir[1] * 26
            tx = max(OFFSET_X + TILE_SIZE + 20, min(WIDTH - OFFSET_X - TILE_SIZE - 20, tx))
            ty = max(OFFSET_Y + TILE_SIZE + 20, min(OFFSET_Y + 14 * TILE_SIZE - 20, ty))
            self.target_pos = (tx, ty)
            self.windup_timer = 24.0
            return

        super().update(players_dict, walls, dt_scale)

    def pop_whistle_waves(self):
        waves = []
        ratio = self.hp / max(1, self.max_hp)
        for pct, count, b_hp in self.WAVE_THRESHOLDS:
            if pct not in self.triggered_waves and ratio <= pct:
                self.triggered_waves.add(pct)
                waves.append((count, b_hp))
        return waves

    def draw(self, surface):
        bob = -2 if (int(self.walk_tick) // 13) % 2 == 1 else 0
        shadow_rect = pygame.Rect(self.rect.centerx - 24, self.rect.bottom - 8, 48, 12)
        pygame.draw.ellipse(surface, (24, 24, 30), shadow_rect)
        if self.hit_flash > 0:
            img = SPRITE_BOSS_HURT_LEFT if self.facing_left else SPRITE_BOSS_HURT
        else:
            img = SPRITE_BOSS_LEFT if self.facing_left else SPRITE_BOSS
        surface.blit(img, (self.rect.centerx - img.get_width() // 2, self.rect.centery - img.get_height() // 2 + bob))
        if self.windup_timer > 0:
            hx = self.rect.centerx + (-20 if self.facing_left else 20)
            hy = self.rect.top - 4 + bob
            pygame.draw.circle(surface, DARK_GRAY, (hx, hy), 5)
            pygame.draw.circle(surface, FIRE_ORANGE, (hx, hy - 5), 5)
            pygame.draw.circle(surface, FIRE_YELLOW, (hx, hy - 7), 3)

    def draw_speech_bubble(self, surface):
        if self.speech_timer <= 0 or not self.speech_text:
            return
        txt_s = hud_font.render(self.speech_text, True, WHITE)
        bw = txt_s.get_width() + 24
        bh = txt_s.get_height() + 18
        bx = max(OFFSET_X + 14, min(WIDTH - OFFSET_X - 14 - bw, self.rect.left - bw - 14))
        by = max(OFFSET_Y + 8, min(HEIGHT - 90 - bh, self.rect.top - bh - 4))
        bubble = pygame.Rect(bx, by, bw, bh)
        pygame.draw.rect(surface, (18, 18, 22), bubble)
        pygame.draw.rect(surface, WHITE, bubble, 2)
        px = min(self.rect.centerx - 8, bubble.right + 14)
        py = min(self.rect.top + 8, bubble.bottom + 10)
        tip = [(bubble.right - 2, bubble.bottom - 14), (px, py), (bubble.right - 14, bubble.bottom - 2)]
        pygame.draw.polygon(surface, (18, 18, 22), tip)
        pygame.draw.line(surface, WHITE, tip[0], tip[1], 2)
        pygame.draw.line(surface, WHITE, tip[1], tip[2], 2)
        surface.blit(txt_s, (bubble.left + 12, bubble.top + 9))

class Generator:
    def __init__(self, x, y, level):
        self.rect = pygame.Rect(x + 2, y + 2, 34, 34)
        self.hp = 3 + (level // 3)
        self.level = level
        self.spawn_delay = max(105, 225 - (level * 15))
        self.spawn_timer = random.randint(45, self.spawn_delay)

    def update(self, enemies, eff_diff=1.0, player_count=1, enemy_hp=None):
        self.spawn_timer -= 1
        if self.spawn_timer <= 0:
            coop_mult = 1.4 if player_count >= 2 else 1.0
            min_delay = 40 if player_count >= 2 else 55
            cap = 44 if player_count >= 2 else 32
            self.spawn_timer = max(min_delay, int(self.spawn_delay / max(0.75, eff_diff * coop_mult)))
            if len(enemies) < cap:
                if enemy_hp is None:
                    enemy_hp = 2 if float(game_settings.get("difficulty_scale", 1.0)) >= DIFFICULTY_VALUES[-1] else 1
                enemies.append(Enemy(self.rect.x, self.rect.y, speed_bonus=(self.level - 1) * 0.10 + (eff_diff - 1.0) * 0.25, hp=enemy_hp))

    def draw(self, surface):
        surface.blit(SPRITE_DOOR, self.rect.topleft)
        if self.spawn_timer < 25:
            pygame.draw.rect(surface, WHITE, (self.rect.centerx - 5, self.rect.top + 9, 10, 4))

def _pick_between(candidates, a_pos, b_pos, rng, count):
    if not candidates or count <= 0:
        return []
    ax, ay = a_pos
    bx, by = b_pos
    vx, vy = bx - ax, by - ay
    seg_len2 = vx * vx + vy * vy
    if seg_len2 <= 1:
        return rng.sample(candidates, min(count, len(candidates)))
    far = [
        p for p in candidates
        if math.hypot(p[0] - ax, p[1] - ay) >= TILE_SIZE * 1.4
        and math.hypot(p[0] - bx, p[1] - by) >= TILE_SIZE * 1.4
    ]
    pool = far if far else list(candidates)
    seg_len = math.sqrt(seg_len2)

    def score_pos(pos):
        px, py = pos
        t = ((px - ax) * vx + (py - ay) * vy) / seg_len2
        proj_x = ax + t * vx
        proj_y = ay + t * vy
        perp = math.hypot(px - proj_x, py - proj_y)
        in_span = 0 if (0.15 <= t <= 0.85) else 1
        return (in_span, abs(t - 0.5) * seg_len * 0.4 + perp)

    pool.sort(key=score_pos)
    picked = []
    remaining = list(pool)
    while remaining and len(picked) < count:
        if not picked:
            cand = remaining[:max(4, min(8, len(remaining)))]
            chosen = rng.choice(cand)
        else:
            cand = []
            for min_sep in (TILE_SIZE * 4.5, TILE_SIZE * 3.0, TILE_SIZE * 2.0, 0.0):
                cand = [
                    p for p in remaining
                    if all(math.hypot(p[0] - s[0], p[1] - s[1]) >= min_sep for s in picked)
                ]
                if cand:
                    break
            top_cand = cand[:max(4, min(8, len(cand)))]
            chosen = rng.choice(top_cand)
        picked.append(chosen)
        remaining.remove(chosen)
    return picked


def draw_station_clock(surface, cx, cy):
    r = 15
    pygame.draw.circle(surface, (18, 18, 22), (cx, cy), r + 2)
    pygame.draw.circle(surface, SILVER, (cx, cy), r + 1, 2)
    pygame.draw.circle(surface, WHITE, (cx, cy), r - 1)
    for h in range(12):
        ang = math.radians(h * 30 - 90)
        x0 = cx + math.cos(ang) * (r - 4)
        y0 = cy + math.sin(ang) * (r - 4)
        x1 = cx + math.cos(ang) * (r - 2)
        y1 = cy + math.sin(ang) * (r - 2)
        pygame.draw.line(surface, (42, 42, 48), (x0, y0), (x1, y1), 1)
    # 11:55
    pygame.draw.line(surface, BLACK, (cx, cy), (cx - 4, cy - 6), 2)
    pygame.draw.line(surface, BLACK, (cx, cy), (cx - 5, cy - 10), 1)
    pygame.draw.circle(surface, BLACK, (cx, cy), 2)


def draw_train_sign(surface, cx, cy):
    w, h = 176, 24
    rect = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
    pygame.draw.rect(surface, (14, 14, 18), rect)
    pygame.draw.rect(surface, WHITE, rect, 2)
    pygame.draw.rect(surface, SILVER, rect.inflate(-4, -4), 1)
    for bx in (rect.left + 6, rect.right - 7):
        pygame.draw.circle(surface, SILVER, (bx, cy), 1)
    txt = hud_font.render("FINSPÅNG C • SPÅR 1", True, WHITE)
    if txt.get_width() > w - 18:
        txt = pygame.transform.smoothscale(txt, (w - 18, txt.get_height()))
    surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))


def draw_station_platform_and_tracks(surface):
    # Perrong (rader 9–11, kolumner 1–18)
    plat_x = OFFSET_X + TILE_SIZE
    plat_y = OFFSET_Y + 9 * TILE_SIZE
    plat_w = 18 * TILE_SIZE
    plat_h = 3 * TILE_SIZE
    pygame.draw.rect(surface, (34, 34, 40), (plat_x, plat_y, plat_w, plat_h))
    for col in range(1, 19):
        sx = OFFSET_X + col * TILE_SIZE
        pygame.draw.line(surface, (24, 24, 28), (sx, plat_y), (sx, plat_y + plat_h), 1)
    for row in (10, 11):
        sy = OFFSET_Y + row * TILE_SIZE
        pygame.draw.line(surface, (24, 24, 28), (plat_x, sy), (plat_x + plat_w, sy), 1)

    # Perrongkant + säkerhetslinje längst ned på rad 11
    edge_y = plat_y + plat_h
    for sx in range(plat_x + 6, plat_x + plat_w - 6, 16):
        pygame.draw.rect(surface, SILVER, (sx, edge_y - 8, 9, 2))
    pygame.draw.rect(surface, (76, 76, 86), (plat_x, edge_y - 4, plat_w, 4))
    pygame.draw.line(surface, SILVER, (plat_x, edge_y - 4), (plat_x + plat_w - 1, edge_y - 4), 1)
    pygame.draw.rect(surface, (10, 10, 12), (plat_x - TILE_SIZE, edge_y, 20 * TILE_SIZE, 8))

    # Spårbädd / makadam (rader 12–14, kolumner 0–19)
    bed_x = OFFSET_X
    bed_y = OFFSET_Y + 12 * TILE_SIZE + 8
    bed_w = 20 * TILE_SIZE
    bed_h = 3 * TILE_SIZE - 8
    pygame.draw.rect(surface, (16, 16, 20), (bed_x, bed_y, bed_w, bed_h))
    rng = random.Random(192502)
    for _ in range(420):
        gx = rng.randint(bed_x + 2, bed_x + bed_w - 3)
        gy = rng.randint(bed_y + 2, bed_y + bed_h - 3)
        shade = rng.choice((24, 28, 34, 42))
        pygame.draw.rect(surface, (shade, shade, shade + 2), (gx, gy, 2, 2))

    # Slipers + parallella stålräler
    y_mid = OFFSET_Y + 13 * TILE_SIZE + TILE_SIZE // 2
    y_r1 = y_mid - 16
    y_r2 = y_mid + 16
    for sx in range(bed_x + 4, bed_x + bed_w - 6, 14):
        sleeper = pygame.Rect(sx, y_r1 - 10, 6, (y_r2 - y_r1) + 20)
        pygame.draw.rect(surface, (36, 36, 40), sleeper)
        pygame.draw.rect(surface, (22, 22, 26), sleeper, 1)
    for ry in (y_r1, y_r2):
        pygame.draw.line(surface, (10, 10, 12), (bed_x, ry + 2), (bed_x + bed_w, ry + 2), 2)
        pygame.draw.line(surface, (118, 118, 128), (bed_x, ry), (bed_x + bed_w, ry), 3)
        pygame.draw.line(surface, SILVER, (bed_x, ry - 1), (bed_x + bed_w, ry - 1), 1)

    # Parkerat 1920-tals ånglok + koltender + passagerarvagn (högra delen av rälsen)
    x_front = OFFSET_X + 9 * TILE_SIZE
    x_end = OFFSET_X + 20 * TILE_SIZE

    # Strålkastarkägla åt vänster längs tomma spåret
    beam_surf = pygame.Surface((x_front - bed_x + 12, 76), pygame.SRCALPHA)
    pygame.draw.polygon(
        beam_surf,
        (225, 225, 235, 32),
        [(x_front - bed_x - 10, 38), (0, 6), (0, 70)],
    )
    pygame.draw.polygon(
        beam_surf,
        (240, 240, 248, 22),
        [(x_front - bed_x - 10, 38), (40, 18), (40, 58)],
    )
    surface.blit(beam_surf, (bed_x, y_mid - 38))

    # Slagskugga under tågsättet
    pygame.draw.rect(surface, (8, 8, 10), (x_front - 14, y_mid - 22, x_end - x_front + 14, 52))

    # Kofångare / plog framtill
    plow = [(x_front - 18, y_mid), (x_front, y_mid - 16), (x_front, y_mid + 16)]
    pygame.draw.polygon(surface, (34, 34, 40), plow)
    pygame.draw.polygon(surface, SILVER, plow, 1)
    for dy in (-9, -3, 3, 9):
        pygame.draw.line(surface, (88, 88, 98), (x_front - 14, y_mid + dy // 3), (x_front - 1, y_mid + dy), 1)
    pygame.draw.circle(surface, WHITE, (x_front - 3, y_mid), 3)

    # Ånglok: nitad panna (x_front .. x_front + 96)
    boiler = pygame.Rect(x_front, y_mid - 20, 96, 40)
    pygame.draw.rect(surface, (32, 32, 38), boiler, border_radius=4)
    pygame.draw.rect(surface, (52, 52, 60), (x_front + 4, y_mid - 12, 88, 24))
    pygame.draw.rect(surface, (76, 76, 86), (x_front + 6, y_mid - 5, 84, 10))
    pygame.draw.rect(surface, SILVER, boiler, 2, border_radius=4)
    for bx in (x_front + 34, x_front + 50, x_front + 74):
        pygame.draw.line(surface, (20, 20, 24), (bx, y_mid - 19), (bx, y_mid + 19), 2)
    # Ångdom & skorsten
    pygame.draw.circle(surface, (44, 44, 52), (x_front + 60, y_mid), 9)
    pygame.draw.circle(surface, SILVER, (x_front + 60, y_mid), 9, 1)
    pygame.draw.circle(surface, (18, 18, 22), (x_front + 24, y_mid), 8)
    pygame.draw.circle(surface, SILVER, (x_front + 24, y_mid), 8, 2)
    pygame.draw.circle(surface, (10, 10, 12), (x_front + 24, y_mid), 4)

    # Förarhytt (x_front + 96 .. x_front + 140)
    cab = pygame.Rect(x_front + 96, y_mid - 24, 44, 48)
    pygame.draw.rect(surface, (40, 40, 48), cab)
    pygame.draw.rect(surface, SILVER, cab, 2)
    pygame.draw.rect(surface, (24, 24, 28), (x_front + 102, y_mid - 18, 32, 36))
    pygame.draw.rect(surface, (165, 165, 178), (x_front + 106, y_mid - 23, 18, 3))
    pygame.draw.rect(surface, (165, 165, 178), (x_front + 106, y_mid + 20, 18, 3))

    # Koppel + koltender (x_front + 148 .. x_front + 216)
    pygame.draw.rect(surface, SILVER, (x_front + 140, y_mid - 3, 8, 6))
    tender = pygame.Rect(x_front + 148, y_mid - 22, 68, 44)
    pygame.draw.rect(surface, (28, 28, 34), tender)
    pygame.draw.rect(surface, SILVER, tender, 2)
    coal = pygame.Rect(x_front + 154, y_mid - 16, 56, 32)
    pygame.draw.rect(surface, (16, 16, 20), coal, border_radius=3)
    for cx_c in range(coal.left + 4, coal.right - 4, 7):
        for cy_c in range(coal.top + 4, coal.bottom - 4, 7):
            c_shade = rng.choice((28, 38, 50))
            pygame.draw.circle(surface, (c_shade, c_shade, c_shade + 2), (cx_c, cy_c), 2)

    # Koppel + passagerarvagn (x_front + 224 .. x_end)
    pygame.draw.rect(surface, SILVER, (x_front + 216, y_mid - 3, 8, 6))
    car_w = max(40, x_end - (x_front + 224))
    carriage = pygame.Rect(x_front + 224, y_mid - 24, car_w, 48)
    pygame.draw.rect(surface, (36, 36, 44), carriage)
    pygame.draw.rect(surface, SILVER, carriage, 2)
    pygame.draw.rect(surface, (52, 52, 62), (carriage.left + 4, y_mid - 10, car_w - 8, 20))
    pygame.draw.rect(surface, (72, 72, 82), (carriage.left + 4, y_mid - 10, car_w - 8, 20), 1)
    for vx in range(carriage.left + 18, carriage.right - 12, 28):
        pygame.draw.circle(surface, (26, 26, 32), (vx, y_mid), 4)
        pygame.draw.circle(surface, SILVER, (vx, y_mid), 4, 1)
    for wx in range(carriage.left + 10, carriage.right - 14, 18):
        pygame.draw.rect(surface, (215, 215, 225), (wx, y_mid - 23, 10, 3))
        pygame.draw.rect(surface, (215, 215, 225), (wx, y_mid + 20, 10, 3))


def draw_lamppost_glow(surface, cx, cy):
    glow = pygame.Surface((116, 116), pygame.SRCALPHA)
    pygame.draw.circle(glow, (230, 230, 238, 16), (58, 58), 54)
    pygame.draw.circle(glow, (240, 240, 245, 22), (58, 58), 36)
    pygame.draw.circle(glow, (255, 255, 255, 34), (58, 58), 20)
    surface.blit(glow, (cx - 58, cy - 58))


def draw_lamppost_fixture(surface, cx, cy):
    pygame.draw.ellipse(surface, (16, 16, 20), (cx - 7, cy + 8, 14, 6))
    pygame.draw.rect(surface, (28, 28, 32), (cx - 4, cy + 5, 8, 5))
    pygame.draw.line(surface, (22, 22, 26), (cx, cy + 6), (cx, cy - 11), 3)
    pygame.draw.line(surface, SILVER, (cx - 1, cy + 4), (cx - 1, cy - 10), 1)
    pygame.draw.line(surface, (74, 74, 82), (cx - 5, cy - 10), (cx + 5, cy - 10), 2)
    pygame.draw.circle(surface, (160, 160, 170), (cx, cy - 12), 6)
    pygame.draw.circle(surface, WHITE, (cx, cy - 12), 4)
    pygame.draw.polygon(surface, (26, 26, 30), [(cx - 5, cy - 15), (cx + 5, cy - 15), (cx, cy - 20)])


def draw_harbor_boat(surface, cx, cy, tick_ms):
    bob = int(round(math.sin(tick_ms * 0.004) * 1.5))
    by = cy + bob
    # Diskreta vågringar runt skrovet
    ripple_off = int((tick_ms // 450) % 2) * 2
    pygame.draw.arc(surface, (58, 62, 76), (cx - 26 - ripple_off, by - 40, 52 + ripple_off * 2, 82), 0.3, math.pi - 0.3, 1)
    pygame.draw.arc(surface, (46, 50, 62), (cx - 24, by - 46 - ripple_off, 48, 24), math.pi + 0.4, 2 * math.pi - 0.4, 1)
    # Skrov
    hull = [
        (cx, by - 40),
        (cx + 16, by - 20),
        (cx + 18, by + 26),
        (cx + 12, by + 36),
        (cx - 12, by + 36),
        (cx - 18, by + 26),
        (cx - 16, by - 20),
    ]
    pygame.draw.polygon(surface, (26, 26, 30), hull)
    pygame.draw.polygon(surface, SILVER, hull, 2)
    # Däcksplankor
    deck = [
        (cx, by - 34),
        (cx + 12, by - 18),
        (cx + 13, by + 24),
        (cx + 9, by + 31),
        (cx - 9, by + 31),
        (cx - 13, by + 24),
        (cx - 12, by - 18),
    ]
    pygame.draw.polygon(surface, (44, 44, 46), deck)
    for dy in range(-18, 28, 6):
        pygame.draw.line(surface, (30, 30, 32), (cx - 11, by + dy), (cx + 11, by + dy), 1)
    # Styrhytt + ventil
    cabin = pygame.Rect(cx - 9, by - 14, 18, 20)
    pygame.draw.rect(surface, (22, 22, 26), cabin)
    pygame.draw.rect(surface, WHITE, cabin, 1)
    pygame.draw.rect(surface, (68, 68, 74), (cx - 7, by - 12, 14, 7))
    pygame.draw.circle(surface, WHITE, (cx, by - 1), 2)
    # Smuggellådor i aktern
    for lx in (cx - 9, cx + 2):
        pygame.draw.rect(surface, (52, 52, 52), (lx, by + 13, 7, 7))
        pygame.draw.rect(surface, SILVER, (lx, by + 13, 7, 7), 1)


def draw_speakeasy_props(surface):
    # "LÖNNKROGEN"-skylt på mittväggen i Kvarter 3
    cx = OFFSET_X + int(9.5 * TILE_SIZE)
    cy = OFFSET_Y + 5 * TILE_SIZE + TILE_SIZE // 2
    rect = pygame.Rect(cx - 66, cy - 12, 132, 24)
    pygame.draw.rect(surface, (14, 14, 18), rect)
    pygame.draw.rect(surface, WHITE, rect, 2)
    pygame.draw.rect(surface, SILVER, rect.inflate(-4, -4), 1)
    txt = hud_font.render("LÖNNKROGEN", True, WHITE)
    if txt.get_width() > rect.width - 14:
        txt = pygame.transform.smoothscale(txt, (rect.width - 14, txt.get_height()))
    surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))


def draw_speakeasy_bar(surface):
    bar_x = OFFSET_X + 8 * TILE_SIZE + 2
    bar_w = 3 * TILE_SIZE - 4

    # Flaskhylla & spegel på norra väggen (rad 0, kol 8–10)
    shelf = pygame.Rect(bar_x, OFFSET_Y + 4, bar_w, 30)
    pygame.draw.rect(surface, (18, 18, 22), shelf)
    pygame.draw.rect(surface, SILVER, shelf, 2)
    pygame.draw.line(surface, (62, 62, 72), (shelf.left + 4, shelf.top + 16), (shelf.right - 4, shelf.top + 16), 1)
    for bx in range(shelf.left + 10, shelf.right - 8, 11):
        pygame.draw.rect(surface, (118, 118, 128), (bx, shelf.top + 7, 5, 9))
        pygame.draw.rect(surface, WHITE, (bx + 1, shelf.top + 4, 3, 3))
        pygame.draw.rect(surface, (90, 90, 100), (bx, shelf.top + 20, 5, 7))
        pygame.draw.rect(surface, SILVER, (bx + 1, shelf.top + 17, 3, 3))

    # Bartender bakom disken (kol 9, övre delen av rad 1)
    bt_x = OFFSET_X + 9 * TILE_SIZE + TILE_SIZE // 2
    bt_y = OFFSET_Y + TILE_SIZE + 10
    # Axlar / mörk väst & vit skjorta + fluga
    pygame.draw.ellipse(surface, (24, 24, 28), (bt_x - 11, bt_y + 1, 22, 13))
    pygame.draw.ellipse(surface, SILVER, (bt_x - 11, bt_y + 1, 22, 13), 1)
    pygame.draw.polygon(surface, WHITE, [(bt_x - 4, bt_y + 3), (bt_x + 4, bt_y + 3), (bt_x, bt_y + 10)])
    pygame.draw.rect(surface, BLACK, (bt_x - 3, bt_y + 5, 6, 3))
    # Huvud, kammat hår & mustasch
    pygame.draw.circle(surface, (218, 218, 226), (bt_x, bt_y - 1), 6)
    pygame.draw.arc(surface, (20, 20, 24), (bt_x - 6, bt_y - 7, 12, 8), 0.1, math.pi - 0.1, 3)
    pygame.draw.line(surface, BLACK, (bt_x - 3, bt_y + 1), (bt_x + 3, bt_y + 1), 1)

    # Polerad bardisk (kol 8–10, nedre halvan av rad 1)
    counter = pygame.Rect(bar_x, OFFSET_Y + TILE_SIZE + 18, bar_w, 16)
    pygame.draw.rect(surface, (44, 44, 50), counter, border_radius=2)
    pygame.draw.rect(surface, WHITE, counter, 2, border_radius=2)
    pygame.draw.line(surface, SILVER, (counter.left + 3, counter.top + 4), (counter.right - 3, counter.top + 4), 1)
    # Glas & liten kassaapparat på disken
    for gx in (counter.left + 14, counter.left + 26, counter.left + 64):
        pygame.draw.circle(surface, WHITE, (gx, counter.centery + 2), 2)
    pygame.draw.rect(surface, (24, 24, 28), (counter.right - 18, counter.top + 4, 12, 9))
    pygame.draw.rect(surface, SILVER, (counter.right - 18, counter.top + 4, 12, 9), 1)

    # 3 runda barstolar framför disken
    for sc in (8, 9, 10):
        sx = OFFSET_X + sc * TILE_SIZE + TILE_SIZE // 2
        sy = OFFSET_Y + 2 * TILE_SIZE + 1
        pygame.draw.circle(surface, (12, 12, 16), (sx + 1, sy + 2), 5)
        pygame.draw.circle(surface, (36, 36, 42), (sx, sy), 5)
        pygame.draw.circle(surface, SILVER, (sx, sy), 5, 1)


def draw_speakeasy_table(surface, x, y):
    # Långbord (2x1 rutor: 76x38 px) som går att gå runt
    pygame.draw.rect(surface, (10, 10, 14), (x + 8, y + 12, 64, 20), border_radius=3)
    # 6 runda stolar längs långsidorna
    for cx_s in (x + 16, x + 38, x + 60):
        for cy_s in (y + 5, y + 32):
            pygame.draw.circle(surface, (12, 12, 16), (cx_s + 1, cy_s + 1), 4)
            pygame.draw.circle(surface, (34, 34, 40), (cx_s, cy_s), 4)
            pygame.draw.circle(surface, SILVER, (cx_s, cy_s), 4, 1)
    # Bordsskiva med planklinjer & glas
    top = pygame.Rect(x + 6, y + 9, 64, 20)
    pygame.draw.rect(surface, (46, 46, 52), top, border_radius=2)
    pygame.draw.rect(surface, SILVER, top, 2, border_radius=2)
    pygame.draw.line(surface, (30, 30, 34), (top.left + 3, top.centery), (top.right - 3, top.centery), 1)
    for gx, gy in ((x + 19, y + 16), (x + 36, y + 21), (x + 56, y + 17)):
        pygame.draw.circle(surface, WHITE, (gx, gy), 2)


def draw_crosswalk_and_manhole(surface):
    # 4 trottoarkvarter i dämpad betong runt byggnaderna
    quads = (
        (1, 1, 7, 5),
        (12, 1, 7, 5),
        (1, 9, 7, 5),
        (12, 9, 7, 5),
    )
    for qc, qr, qw, qh in quads:
        rx = OFFSET_X + qc * TILE_SIZE
        ry = OFFSET_Y + qr * TILE_SIZE
        rw = qw * TILE_SIZE
        rh = qh * TILE_SIZE
        pygame.draw.rect(surface, (38, 38, 44), (rx, ry, rw, rh))
        for c in range(qc + 1, qc + qw):
            sx = OFFSET_X + c * TILE_SIZE
            pygame.draw.line(surface, (28, 28, 34), (sx, ry), (sx, ry + rh), 1)
        for r in range(qr + 1, qr + qh):
            sy = OFFSET_Y + r * TILE_SIZE
            pygame.draw.line(surface, (28, 28, 34), (rx, sy), (rx + rw, sy), 1)

    # Inomhusgolv (träplankor) i de 4 ihåliga hörnbyggnaderna
    for bc, br, bw, bh in ((1, 1, 5, 3), (14, 1, 5, 3), (1, 11, 5, 3), (14, 11, 5, 3)):
        ix = OFFSET_X + bc * TILE_SIZE
        iy = OFFSET_Y + br * TILE_SIZE
        iw = bw * TILE_SIZE
        ih = bh * TILE_SIZE
        pygame.draw.rect(surface, (22, 22, 26), (ix, iy, iw, ih))
        for py in range(iy + 4, iy + ih, 8):
            pygame.draw.line(surface, (16, 16, 20), (ix, py), (ix + iw - 1, py), 1)

    # Två korsande asfaltsvägar (E–V rader 6–8, N–S kolumner 8–11)
    road_h = pygame.Rect(OFFSET_X + TILE_SIZE, OFFSET_Y + 6 * TILE_SIZE, 18 * TILE_SIZE, 3 * TILE_SIZE)
    road_v = pygame.Rect(OFFSET_X + 8 * TILE_SIZE, OFFSET_Y + TILE_SIZE, 4 * TILE_SIZE, 13 * TILE_SIZE)
    pygame.draw.rect(surface, (20, 20, 24), road_h)
    pygame.draw.rect(surface, (20, 20, 24), road_v)

    # Trottoarkanter + diskreta skuggor mot vägen
    curb = (74, 74, 84)
    # Horisontella trottoarkanter längs rad 6 och rad 9
    for rx1, rx2 in ((OFFSET_X + TILE_SIZE, OFFSET_X + 8 * TILE_SIZE), (OFFSET_X + 12 * TILE_SIZE, OFFSET_X + 19 * TILE_SIZE)):
        pygame.draw.line(surface, curb, (rx1, road_h.top), (rx2, road_h.top), 2)
        pygame.draw.line(surface, (12, 12, 16), (rx1, road_h.top + 2), (rx2, road_h.top + 2), 2)
        pygame.draw.line(surface, curb, (rx1, road_h.bottom), (rx2, road_h.bottom), 2)
    # Vertikala trottoarkanter längs kol 8 och kol 12
    for ry1, ry2 in ((OFFSET_Y + TILE_SIZE, OFFSET_Y + 6 * TILE_SIZE), (OFFSET_Y + 9 * TILE_SIZE, OFFSET_Y + 14 * TILE_SIZE)):
        pygame.draw.line(surface, curb, (road_v.left, ry1), (road_v.left, ry2), 2)
        pygame.draw.line(surface, curb, (road_v.right, ry1), (road_v.right, ry2), 2)

    # Streckade mittlinjer på vägarna
    lane_col = (68, 68, 78)
    yc = OFFSET_Y + 7 * TILE_SIZE + TILE_SIZE // 2
    for x1, x2 in ((OFFSET_X + TILE_SIZE + 8, OFFSET_X + 7 * TILE_SIZE - 8), (OFFSET_X + 13 * TILE_SIZE + 8, OFFSET_X + 19 * TILE_SIZE - 8)):
        for lx in range(x1, x2 - 8, 20):
            pygame.draw.line(surface, lane_col, (lx, yc), (lx + 11, yc), 2)
    xc = OFFSET_X + 10 * TILE_SIZE
    for y1, y2 in ((OFFSET_Y + TILE_SIZE + 8, OFFSET_Y + 5 * TILE_SIZE - 8), (OFFSET_Y + 10 * TILE_SIZE + 8, OFFSET_Y + 14 * TILE_SIZE - 8)):
        for ly in range(y1, y2 - 8, 20):
            pygame.draw.line(surface, lane_col, (xc, ly), (xc, ly + 11), 2)

    # 4 övergångsställen som korsar bilvägarna runt korsningen
    stripe_col = (72, 72, 82)
    for col in (7, 12):
        x0 = OFFSET_X + col * TILE_SIZE + 4
        for row in range(6, 9):
            y0 = OFFSET_Y + row * TILE_SIZE + 5
            pygame.draw.rect(surface, stripe_col, (x0, y0, TILE_SIZE - 8, 9))
            pygame.draw.rect(surface, stripe_col, (x0, y0 + 18, TILE_SIZE - 8, 9))
    for row in (5, 9):
        y0 = OFFSET_Y + row * TILE_SIZE + 4
        for col in range(8, 12):
            x0 = OFFSET_X + col * TILE_SIZE + 5
            pygame.draw.rect(surface, stripe_col, (x0, y0, 9, TILE_SIZE - 8))
            pygame.draw.rect(surface, stripe_col, (x0 + 18, y0, 9, TILE_SIZE - 8))

    # Strålkastarkäglor från den parkerade bilen vid (14, 6)–(15, 6) åt vänster
    cx = OFFSET_X + 14 * TILE_SIZE + 4
    cy = OFFSET_Y + 6 * TILE_SIZE + TILE_SIZE // 2
    beam_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for ly in (cy - 9, cy + 9):
        pygame.draw.polygon(beam_surf, (230, 230, 242, 24), [(cx, ly), (cx - 175, ly - 24), (cx - 175, ly + 24)])
        pygame.draw.polygon(beam_surf, (245, 245, 255, 18), [(cx, ly), (cx - 110, ly - 11), (cx - 110, ly + 11)])
    surface.blit(beam_surf, (0, 0))

    # Diskret brunnslock på nedre vägavsnittet vid (10, 12)
    mx = OFFSET_X + 10 * TILE_SIZE + TILE_SIZE // 2
    my = OFFSET_Y + 12 * TILE_SIZE + TILE_SIZE // 2
    pygame.draw.circle(surface, (28, 28, 33), (mx, my), 15)
    pygame.draw.circle(surface, (76, 76, 86), (mx, my), 15, 2)
    pygame.draw.circle(surface, (56, 56, 64), (mx, my), 11, 1)
    for dy in (-6, -2, 2, 6):
        pygame.draw.line(surface, (16, 16, 20), (mx - 8, my + dy), (mx + 8, my + dy), 2)
    pygame.draw.circle(surface, (72, 72, 82), (mx, my), 2)


def draw_hotel_carpet(surface):
    x0 = OFFSET_X + 7 * TILE_SIZE + 8
    y0 = OFFSET_Y + 4 * TILE_SIZE
    w = 6 * TILE_SIZE - 16
    h = 10 * TILE_SIZE
    c_rect = pygame.Rect(x0, y0, w, h)
    pygame.draw.rect(surface, (34, 34, 40), c_rect)
    pygame.draw.rect(surface, (92, 92, 102), c_rect, 2)
    pygame.draw.rect(surface, (56, 56, 64), c_rect.inflate(-10, -10), 1)
    for ry in range(y0 + 18, y0 + h - 18, 38):
        cx = x0 + w // 2
        pts = [(cx, ry - 9), (cx + 12, ry), (cx, ry + 9), (cx - 12, ry)]
        pygame.draw.polygon(surface, (62, 62, 70), pts, 1)


def draw_hotel_room_numbers(surface):
    plaques = [
        (5, 1, "201"), (5, 5, "202"), (5, 9, "203"),
        (14, 1, "204"), (14, 5, "205"), (14, 9, "206"),
    ]
    for col, row, num in plaques:
        cx = OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2
        cy = OFFSET_Y + row * TILE_SIZE + TILE_SIZE // 2
        pr = pygame.Rect(cx - 15, cy - 8, 30, 16)
        pygame.draw.rect(surface, (14, 14, 18), pr)
        pygame.draw.rect(surface, SILVER, pr, 1)
        ts = hud_font.render(num, True, WHITE)
        if ts.get_width() > 26:
            ts = pygame.transform.smoothscale(ts, (24, ts.get_height() - 2))
        surface.blit(ts, (cx - ts.get_width() // 2, cy - ts.get_height() // 2))


def draw_hotel_divan(surface, x, y, facing_right=True):
    w, h = TILE_SIZE, TILE_SIZE * 2
    pygame.draw.rect(surface, (10, 10, 14), (x + 2, y + 4, w - 4, h - 4))
    body = pygame.Rect(x + 4, y + 4, w - 8, h - 8)
    pygame.draw.rect(surface, (46, 46, 52), body)
    pygame.draw.rect(surface, SILVER, body, 1)
    # Ryggstöd mot yttre kanten + armstöd upptill/nedtill
    back_x = body.left if facing_right else body.right - 7
    pygame.draw.rect(surface, (68, 68, 76), (back_x, body.top, 7, body.height))
    pygame.draw.rect(surface, WHITE, (back_x, body.top, 7, body.height), 1)
    for ay in (body.top, body.bottom - 7):
        pygame.draw.rect(surface, (62, 62, 70), (body.left, ay, body.width, 7))
        pygame.draw.rect(surface, SILVER, (body.left, ay, body.width, 7), 1)
    # Djuphäftade knappar i dynan
    cx = body.centerx + (2 if facing_right else -2)
    for ty in (body.top + 18, body.centery, body.bottom - 18):
        pygame.draw.circle(surface, (26, 26, 30), (cx, ty), 2)
        pygame.draw.circle(surface, SILVER, (cx, ty), 1)


def draw_hotel_palm(surface, x, y):
    cx = x + TILE_SIZE // 2
    cy = y + TILE_SIZE // 2
    pygame.draw.circle(surface, (12, 12, 16), (cx + 1, cy + 3), 13)
    pygame.draw.circle(surface, (42, 42, 48), (cx, cy), 10)
    pygame.draw.circle(surface, SILVER, (cx, cy), 10, 1)
    for i in range(8):
        ang = math.radians(i * 45 + 15)
        r_len = 15 if i % 2 == 0 else 12
        x1 = cx + math.cos(ang) * r_len
        y1 = cy + math.sin(ang) * r_len
        col = WHITE if i % 2 == 0 else SILVER
        pygame.draw.line(surface, (24, 24, 28), (cx, cy), (x1, y1), 4)
        pygame.draw.line(surface, col, (cx, cy), (x1, y1), 2)
    pygame.draw.circle(surface, (28, 28, 34), (cx, cy), 3)


def draw_deco_floor_medallion(surface, cx, cy):
    prev_clip = surface.get_clip()
    surface.set_clip(pygame.Rect(OFFSET_X + TILE_SIZE, OFFSET_Y + TILE_SIZE, 18 * TILE_SIZE, 13 * TILE_SIZE))
    star_pts = []
    for i in range(16):
        ang = math.radians(i * 22.5 - 90)
        rad = 144 if i % 2 == 0 else 56
        star_pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    pygame.draw.polygon(surface, (34, 34, 42), star_pts)
    pygame.draw.polygon(surface, (76, 76, 88), star_pts, 1)
    for r, col, w in (
        (210, (56, 56, 66), 2),
        (196, (78, 78, 90), 1),
        (145, (56, 56, 66), 2),
        (96, (72, 72, 84), 1),
        (48, (56, 56, 66), 1),
    ):
        pygame.draw.circle(surface, col, (cx, cy), r, w)
    for i in range(16):
        ang = math.radians(i * 22.5)
        r_out = 194 if i % 2 == 0 else 142
        x1 = cx + math.cos(ang) * r_out
        y1 = cy + math.sin(ang) * r_out
        pygame.draw.line(surface, (48, 48, 56), (cx, cy), (x1, y1), 2 if i % 2 == 0 else 1)
    surface.set_clip(prev_clip)


def draw_distillery_props(surface):
    # Tryckmätare på pannans nedre väggar + rörledning på ovankant
    y_top = OFFSET_Y + 5 * TILE_SIZE + TILE_SIZE // 2
    x0 = OFFSET_X + 7 * TILE_SIZE + 8
    x1 = OFFSET_X + 12 * TILE_SIZE - 8
    pygame.draw.line(surface, SILVER, (x0, y_top - 4), (x1, y_top - 4), 3)
    pygame.draw.line(surface, WHITE, (x0, y_top - 5), (x1, y_top - 5), 1)
    for gc in (8, 10):
        gx = OFFSET_X + gc * TILE_SIZE + TILE_SIZE // 2
        gy = OFFSET_Y + 9 * TILE_SIZE + TILE_SIZE // 2
        pygame.draw.circle(surface, (16, 16, 20), (gx, gy), 11)
        pygame.draw.circle(surface, SILVER, (gx, gy), 11, 2)
        pygame.draw.circle(surface, WHITE, (gx, gy), 8)
        pygame.draw.line(surface, BLACK, (gx, gy), (gx + 5, gy - 4), 2)
        pygame.draw.circle(surface, BLACK, (gx, gy), 2)


def draw_boss_emblem(surface, cx, cy):
    pygame.draw.circle(surface, (20, 20, 24), (cx, cy), 78)
    pygame.draw.circle(surface, (58, 58, 66), (cx, cy), 78, 2)
    pygame.draw.circle(surface, (44, 44, 52), (cx, cy), 68, 1)
    for i in range(12):
        ang = math.radians(i * 30)
        pygame.draw.line(surface, (36, 36, 42), (cx + math.cos(ang) * 52, cy + math.sin(ang) * 52),
                         (cx + math.cos(ang) * 76, cy + math.sin(ang) * 76), 1)
    t1 = render_deco_text("B.B.", sub_font, (86, 86, 96), letter_spacing=4)
    t2 = hud_font.render("1925", True, (72, 72, 82))
    surface.blit(t1, (cx - t1.get_width() // 2, cy - 18))
    surface.blit(t2, (cx - t2.get_width() // 2, cy + 6))


def draw_boss_spotlights(surface):
    cx = OFFSET_X + 10 * TILE_SIZE
    cy = OFFSET_Y + int(7.5 * TILE_SIZE)
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    corners = [
        (OFFSET_X + TILE_SIZE, OFFSET_Y + TILE_SIZE),
        (OFFSET_X + 19 * TILE_SIZE, OFFSET_Y + TILE_SIZE),
        (OFFSET_X + TILE_SIZE, OFFSET_Y + 14 * TILE_SIZE),
        (OFFSET_X + 19 * TILE_SIZE, OFFSET_Y + 14 * TILE_SIZE),
    ]
    for sx, sy in corners:
        dx = cx - sx
        dy = cy - sy
        dist = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / dist, dx / dist
        pygame.draw.polygon(
            overlay,
            (235, 235, 245, 16),
            [(sx, sy), (cx + nx * 62, cy + ny * 62), (cx - nx * 62, cy - ny * 62)],
        )
        pygame.draw.polygon(
            overlay,
            (245, 245, 255, 14),
            [(sx, sy), (cx + nx * 30, cy + ny * 30), (cx - nx * 30, cy - ny * 30)],
        )
    pygame.draw.circle(overlay, (240, 240, 248, 16), (cx, cy), 96)
    pygame.draw.circle(overlay, (250, 250, 255, 12), (cx, cy), 60)
    surface.blit(overlay, (0, 0))


def draw_boss_arena_props(surface):
    # Dubbla stålrör längs norra väggen (rad 0)
    y0 = OFFSET_Y
    px1 = OFFSET_X + 3 * TILE_SIZE
    px2 = OFFSET_X + 17 * TILE_SIZE
    for py in (y0 + 10, y0 + 28):
        pygame.draw.line(surface, (16, 16, 20), (px1, py + 2), (px2, py + 2), 4)
        pygame.draw.line(surface, (74, 74, 84), (px1, py), (px2, py), 3)
        pygame.draw.line(surface, SILVER, (px1, py - 1), (px2, py - 1), 1)

    # Två stora nitade destillationspannor inbyggda i norra väggen
    for scx in (OFFSET_X + 5 * TILE_SIZE + TILE_SIZE // 2, OFFSET_X + 14 * TILE_SIZE + TILE_SIZE // 2):
        still = pygame.Rect(scx - 44, y0 + 4, 88, 30)
        pygame.draw.rect(surface, (28, 28, 34), still, border_radius=4)
        pygame.draw.rect(surface, SILVER, still, 2, border_radius=4)
        for rx in range(still.left + 10, still.right - 26, 8):
            pygame.draw.line(surface, (52, 52, 60), (rx, still.top + 4), (rx, still.bottom - 5), 2)
        # Tryckmätare på pannan
        gx, gy = still.right - 14, y0 + 19
        pygame.draw.circle(surface, WHITE, (gx, gy), 7)
        pygame.draw.circle(surface, BLACK, (gx, gy), 7, 1)
        pygame.draw.line(surface, BLACK, (gx, gy), (gx + 4, gy - 3), 2)
        pygame.draw.circle(surface, BLACK, (gx, gy), 1)

    # Art Deco-skylt "BARONENS VALV" centrerad på norra väggen
    cx = OFFSET_X + 10 * TILE_SIZE
    cy = y0 + TILE_SIZE // 2
    plaque = pygame.Rect(cx - 78, cy - 12, 156, 24)
    pygame.draw.rect(surface, (14, 14, 18), plaque)
    pygame.draw.rect(surface, WHITE, plaque, 2)
    pygame.draw.rect(surface, SILVER, plaque.inflate(-4, -4), 1)
    txt = hud_font.render("BARONENS VALV", True, WHITE)
    if txt.get_width() > plaque.width - 14:
        txt = pygame.transform.smoothscale(txt, (plaque.width - 14, txt.get_height()))
    surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))

    # Extra tryckmätare på övre pelarna
    for gx, gy in (
        (OFFSET_X + 4 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 3 * TILE_SIZE + TILE_SIZE // 2),
        (OFFSET_X + 15 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 3 * TILE_SIZE + TILE_SIZE // 2),
    ):
        pygame.draw.circle(surface, (24, 24, 28), (gx, gy), 11)
        pygame.draw.circle(surface, SILVER, (gx, gy), 11, 2)
        pygame.draw.circle(surface, WHITE, (gx, gy), 8)
        pygame.draw.line(surface, BLACK, (gx, gy), (gx + 4, gy - 4), 2)
        pygame.draw.circle(surface, BLACK, (gx, gy), 2)

    # 4 hörnstrålkastare riktade mot mittemblemet
    mid_x = OFFSET_X + 10 * TILE_SIZE
    mid_y = OFFSET_Y + int(7.5 * TILE_SIZE)
    for sx, sy in (
        (OFFSET_X + TILE_SIZE, OFFSET_Y + TILE_SIZE),
        (OFFSET_X + 19 * TILE_SIZE, OFFSET_Y + TILE_SIZE),
        (OFFSET_X + TILE_SIZE, OFFSET_Y + 14 * TILE_SIZE),
        (OFFSET_X + 19 * TILE_SIZE, OFFSET_Y + 14 * TILE_SIZE),
    ):
        dx = mid_x - sx
        dy = mid_y - sy
        dist = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist
        fx = int(sx + ux * 6)
        fy = int(sy + uy * 6)
        pygame.draw.circle(surface, (24, 24, 28), (sx, sy), 9)
        pygame.draw.circle(surface, SILVER, (sx, sy), 9, 2)
        pygame.draw.circle(surface, WHITE, (fx, fy), 4)


def _draw_noir_plaque(surface, cx, cy, text, width=156):
    rect = pygame.Rect(cx - width // 2, cy - 11, width, 22)
    pygame.draw.rect(surface, (14, 14, 18), rect)
    pygame.draw.rect(surface, WHITE, rect, 2)
    pygame.draw.rect(surface, SILVER, rect.inflate(-4, -4), 1)
    for rx in (rect.left + 5, rect.right - 6):
        pygame.draw.circle(surface, SILVER, (rx, cy), 1)
    txt = hud_font.render(text, True, WHITE)
    if txt.get_width() > width - 16:
        txt = pygame.transform.smoothscale(txt, (width - 16, txt.get_height()))
    surface.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))


def draw_alley_floor_props(surface):
    # Diskret dagvattenbrunn vid (11, 5)
    gx = OFFSET_X + 11 * TILE_SIZE + 7
    gy = OFFSET_Y + 5 * TILE_SIZE + 7
    grate = pygame.Rect(gx, gy, 24, 24)
    pygame.draw.rect(surface, (24, 24, 28), grate)
    pygame.draw.rect(surface, (62, 62, 70), grate, 1)
    for bx in range(gx + 5, gx + 21, 4):
        pygame.draw.line(surface, (14, 14, 18), (bx, gy + 3), (bx, gy + 20), 2)

    # Två plåtsoptunnor i grändvrårna längs vänstra tegelväggen
    for tx, ty in (
        (OFFSET_X + TILE_SIZE + 10, OFFSET_Y + 5 * TILE_SIZE + 10),
        (OFFSET_X + TILE_SIZE + 10, OFFSET_Y + 13 * TILE_SIZE + 28),
    ):
        pygame.draw.circle(surface, (10, 10, 14), (tx + 2, ty + 2), 8)
        pygame.draw.circle(surface, (34, 34, 40), (tx, ty), 7)
        pygame.draw.circle(surface, SILVER, (tx, ty), 7, 1)
        pygame.draw.circle(surface, (52, 52, 60), (tx, ty), 4, 1)
        pygame.draw.line(surface, SILVER, (tx - 3, ty), (tx + 3, ty), 1)

    # Strålkastarkäglor från den parkerade 1920-talsbilen vid (17, 1)–(18, 1)
    cx = OFFSET_X + 17 * TILE_SIZE + 4
    cy = OFFSET_Y + TILE_SIZE + TILE_SIZE // 2
    beam_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for ly in (cy - 9, cy + 9):
        pygame.draw.polygon(
            beam_surf,
            (230, 230, 242, 24),
            [(cx, ly), (cx - 175, ly - 24), (cx - 175, ly + 24)],
        )
        pygame.draw.polygon(
            beam_surf,
            (245, 245, 255, 18),
            [(cx, ly), (cx - 110, ly - 11), (cx - 110, ly + 11)],
        )
    surface.blit(beam_surf, (0, 0))


def draw_alley_wall_props(surface):
    _draw_noir_plaque(surface, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2, "BRUKSGRÄND", width=140)
    # Två slitna 1920-talsaffischer på tegelväggar
    for wx, wy in (
        (OFFSET_X + 7 * TILE_SIZE + 10, OFFSET_Y + 4 * TILE_SIZE + 8),
        (OFFSET_X + 14 * TILE_SIZE + 10, OFFSET_Y + 10 * TILE_SIZE + 8),
    ):
        poster = pygame.Rect(wx, wy, 18, 22)
        pygame.draw.rect(surface, (126, 126, 134), poster)
        pygame.draw.rect(surface, (42, 42, 48), poster, 1)
        pygame.draw.line(surface, (24, 24, 28), (wx + 3, wy + 5), (wx + 14, wy + 5), 2)
        for ly in (10, 14, 18):
            pygame.draw.line(surface, (48, 48, 56), (wx + 3, wy + ly), (wx + 13, wy + ly), 1)


def draw_alley_car(surface, x, y):
    # Parkerad 1920-talsbil (2x1 rutor: 76x38 px) riktad åt vänster
    pygame.draw.rect(surface, (10, 10, 14), (x + 4, y + 6, 70, 30), border_radius=5)
    # Skärmar & fotsteg
    for wy in (y + 3, y + 31):
        pygame.draw.rect(surface, (22, 22, 26), (x + 6, wy, 16, 4), border_radius=2)
        pygame.draw.rect(surface, (22, 22, 26), (x + 48, wy, 16, 4), border_radius=2)
        pygame.draw.line(surface, SILVER, (x + 22, wy + (1 if wy == y + 3 else 2)), (x + 48, wy + (1 if wy == y + 3 else 2)), 1)
    # Motorhuv (vänster)
    hood = pygame.Rect(x + 5, y + 8, 22, 22)
    pygame.draw.rect(surface, (28, 28, 34), hood, border_radius=3)
    pygame.draw.rect(surface, SILVER, hood, 1, border_radius=3)
    pygame.draw.line(surface, (66, 66, 76), (x + 7, y + 19), (x + 26, y + 19), 1)
    pygame.draw.line(surface, WHITE, (x + 5, y + 12), (x + 5, y + 26), 2)
    # Tända strålkastare framtill
    for ly in (y + 10, y + 28):
        pygame.draw.circle(surface, WHITE, (x + 4, ly), 3)
    # Kupé / tak
    cab = pygame.Rect(x + 27, y + 6, 37, 26)
    pygame.draw.rect(surface, (38, 38, 46), cab, border_radius=3)
    pygame.draw.rect(surface, SILVER, cab, 2, border_radius=3)
    pygame.draw.rect(surface, (18, 18, 22), (x + 29, y + 9, 4, 20))
    pygame.draw.rect(surface, (18, 18, 22), (x + 57, y + 10, 4, 18))
    # Reservhjul bak
    pygame.draw.rect(surface, (20, 20, 24), (x + 64, y + 12, 5, 14), border_radius=2)
    pygame.draw.rect(surface, SILVER, (x + 64, y + 12, 5, 14), 1, border_radius=2)


def draw_alley_overhead_wires(surface):
    for (x1, y1), (x2, y2), sag in (
        ((OFFSET_X + TILE_SIZE, OFFSET_Y + 4 * TILE_SIZE + 14), (OFFSET_X + 9 * TILE_SIZE + 18, OFFSET_Y + 2 * TILE_SIZE + 10), 18),
        ((OFFSET_X + 13 * TILE_SIZE + 18, OFFSET_Y + 7 * TILE_SIZE + 16), (OFFSET_X + 19 * TILE_SIZE, OFFSET_Y + 10 * TILE_SIZE + 14), 16),
    ):
        pts = []
        for i in range(9):
            t = i / 8.0
            px = int(x1 + (x2 - x1) * t)
            py = int(y1 + (y2 - y1) * t + sag * 4.0 * t * (1.0 - t))
            pts.append((px, py))
        pygame.draw.lines(surface, (18, 18, 22), False, pts, 2)
        pygame.draw.lines(surface, (56, 56, 66), False, [(px, py - 1) for px, py in pts], 1)


def draw_warehouse_floor_props(surface):
    track_col = (42, 42, 52)

    def _draw_tire_path(pts):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if y0 == y1:
                xa, xb = min(x0, x1), max(x0, x1)
                for dx in range(xa, xb, 14):
                    ex = min(xb, dx + 8)
                    pygame.draw.line(surface, track_col, (dx, y0 - 5), (ex, y0 - 5), 1)
                    pygame.draw.line(surface, track_col, (dx, y0 + 5), (ex, y0 + 5), 1)
            elif x0 == x1:
                ya, yb = min(y0, y1), max(y0, y1)
                for dy in range(ya, yb, 14):
                    ey = min(yb, dy + 8)
                    pygame.draw.line(surface, track_col, (x0 - 5, dy), (x0 - 5, ey), 1)
                    pygame.draw.line(surface, track_col, (x0 + 5, dy), (x0 + 5, ey), 1)

    ym5 = OFFSET_Y + 5 * TILE_SIZE + TILE_SIZE // 2
    ym7 = OFFSET_Y + 7 * TILE_SIZE + TILE_SIZE // 2
    ym9 = OFFSET_Y + 9 * TILE_SIZE + TILE_SIZE // 2

    # Rutt 1: Från LASTZON västerut via vänster korridor upp till gaffeltrucken vid (5, 4)
    _draw_tire_path([
        (OFFSET_X + 8 * TILE_SIZE + 4, ym7),
        (OFFSET_X + 2 * TILE_SIZE + TILE_SIZE // 2, ym7),
        (OFFSET_X + 2 * TILE_SIZE + TILE_SIZE // 2, ym5),
        (OFFSET_X + 5 * TILE_SIZE + TILE_SIZE // 2, ym5),
        (OFFSET_X + 5 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 4 * TILE_SIZE + TILE_SIZE - 4),
    ])

    # Rutt 2: Från LASTZON österut ner genom öppningen till lådan vid (7, 10)
    _draw_tire_path([
        (OFFSET_X + 11 * TILE_SIZE - 4, ym7),
        (OFFSET_X + 11 * TILE_SIZE + TILE_SIZE // 2, ym7),
        (OFFSET_X + 11 * TILE_SIZE + TILE_SIZE // 2, ym9),
        (OFFSET_X + 7 * TILE_SIZE + TILE_SIZE // 2, ym9),
        (OFFSET_X + 7 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 10 * TILE_SIZE),
    ])

    # Diskret schablonmålad lastzon i mittkorset (kol 8–10, rad 7)
    lz = pygame.Rect(OFFSET_X + 8 * TILE_SIZE + 4, OFFSET_Y + 7 * TILE_SIZE + 4, 3 * TILE_SIZE - 8, TILE_SIZE - 8)
    for sx in range(lz.left, lz.right - 4, 12):
        pygame.draw.line(surface, (46, 46, 54), (sx, lz.top), (sx + 7, lz.top), 1)
        pygame.draw.line(surface, (46, 46, 54), (sx, lz.bottom), (sx + 7, lz.bottom), 1)
    for sy in range(lz.top, lz.bottom - 2, 10):
        pygame.draw.line(surface, (46, 46, 54), (lz.left, sy), (lz.left, sy + 5), 1)
        pygame.draw.line(surface, (46, 46, 54), (lz.right, sy), (lz.right, sy + 5), 1)
    lbl = hud_font.render("LASTZON", True, (64, 64, 72))
    surface.blit(lbl, (lz.centerx - lbl.get_width() // 2, lz.centery - lbl.get_height() // 2))


def draw_warehouse_wall_props(surface):
    _draw_noir_plaque(surface, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2, "LAGER NR 5", width=132)
    for label, col, row in (("01", 4, 2), ("02", 10, 6), ("03", 10, 10)):
        cx = OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2
        cy = OFFSET_Y + row * TILE_SIZE + TILE_SIZE // 2
        st = hud_font.render(label, True, (110, 110, 120))
        surface.blit(st, (cx - st.get_width() // 2, cy - st.get_height() // 2))


def draw_warehouse_forklift(surface, x, y):
    # Skugga under gaffeltrucken (2x1 rutor: 76x38 px)
    pygame.draw.rect(surface, (10, 10, 14), (x + 3, y + 6, 70, 30), border_radius=4)
    # 4 mörka gummihjul
    for wx, wy in ((x + 7, y + 2), (x + 30, y + 2), (x + 7, y + 32), (x + 30, y + 32)):
        pygame.draw.rect(surface, (14, 14, 18), (wx, wy, 9, 4), border_radius=1)
        pygame.draw.rect(surface, (62, 62, 72), (wx, wy, 9, 4), 1, border_radius=1)
    # Motvikt + chassi (vänstra delen)
    body = pygame.Rect(x + 2, y + 5, 40, 28)
    pygame.draw.rect(surface, (34, 34, 40), body, border_radius=4)
    pygame.draw.rect(surface, SILVER, body, 2, border_radius=4)
    # Bakre motviktslinjer
    pygame.draw.line(surface, (76, 76, 88), (x + 7, y + 9), (x + 7, y + 28), 2)
    # Förarsäte + ratt + skyddsbur
    pygame.draw.rect(surface, (20, 20, 24), (x + 13, y + 11, 12, 16), border_radius=2)
    pygame.draw.circle(surface, SILVER, (x + 31, y + 19), 5, 1)
    pygame.draw.line(surface, (82, 82, 92), (x + 11, y + 8), (x + 37, y + 8), 1)
    pygame.draw.line(surface, (82, 82, 92), (x + 11, y + 29), (x + 37, y + 29), 1)
    # Stativ / mast
    pygame.draw.rect(surface, WHITE, (x + 41, y + 4, 3, 30))
    # Dubbla stålgafflar + träpall
    for fy in (y + 10, y + 25):
        pygame.draw.rect(surface, SILVER, (x + 44, fy, 29, 3))
    pallet = pygame.Rect(x + 49, y + 7, 21, 24)
    pygame.draw.rect(surface, (48, 48, 52), pallet)
    pygame.draw.rect(surface, SILVER, pallet, 1)
    for py in (y + 11, y + 17, y + 23, y + 28):
        pygame.draw.line(surface, (26, 26, 30), (x + 50, py), (x + 69, py), 2)


def draw_spiral_floor_props(surface):
    # Art Deco-golvram längs den inre korridoren
    cor = pygame.Rect(
        OFFSET_X + 4 * TILE_SIZE + 12,
        OFFSET_Y + 3 * TILE_SIZE + 12,
        12 * TILE_SIZE - 24,
        7 * TILE_SIZE - 24,
    )
    pygame.draw.rect(surface, (38, 38, 46), cor, 1)
    pygame.draw.rect(surface, (28, 28, 34), cor.inflate(-8, -8), 1)
    for dx, dy in ((cor.left, cor.top), (cor.right, cor.top), (cor.left, cor.bottom), (cor.right, cor.bottom)):
        pygame.draw.polygon(surface, (52, 52, 62), [(dx, dy - 4), (dx + 4, dy), (dx, dy + 4), (dx - 4, dy)])

    cx = OFFSET_X + int(9.5 * TILE_SIZE)
    cy = OFFSET_Y + int(6.5 * TILE_SIZE)
    glow = pygame.Surface((128, 128), pygame.SRCALPHA)
    pygame.draw.circle(glow, (235, 235, 245, 20), (64, 64), 58)
    surface.blit(glow, (cx - 64, cy - 64))
    for col, row in ((6, 4), (13, 4), (6, 8), (13, 8)):
        lx = OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2
        ly = OFFSET_Y + row * TILE_SIZE + TILE_SIZE // 2
        sg = pygame.Surface((96, 96), pygame.SRCALPHA)
        pygame.draw.circle(sg, (235, 235, 245, 24), (48, 48), 46)
        pygame.draw.circle(sg, (250, 250, 255, 34), (48, 48), 24)
        surface.blit(sg, (lx - 48, ly - 48))
    oct_pts = [
        (cx + int(math.cos(math.radians(i * 45 + 22.5)) * 52), cy + int(math.sin(math.radians(i * 45 + 22.5)) * 52))
        for i in range(8)
    ]
    pygame.draw.polygon(surface, (44, 44, 52), oct_pts, 1)
    for rad, col in ((46, (64, 64, 74)), (34, (44, 44, 52)), (20, (64, 64, 74))):
        pygame.draw.circle(surface, col, (cx, cy), rad, 1)
    for i in range(8):
        ang = math.radians(i * 45)
        pygame.draw.line(
            surface,
            (64, 64, 74),
            (cx + int(math.cos(ang) * 20), cy + int(math.sin(ang) * 20)),
            (cx + int(math.cos(ang) * 46), cy + int(math.sin(ang) * 46)),
            1,
        )


def _draw_wall_lantern(surface, sx, sy):
    # Art Deco-vägglykta (14x24 px) med glödande vit kupa
    pygame.draw.rect(surface, (20, 20, 24), (sx - 7, sy - 12, 14, 24), border_radius=2)
    pygame.draw.rect(surface, SILVER, (sx - 7, sy - 12, 14, 24), 1, border_radius=2)
    pygame.draw.rect(surface, WHITE, (sx - 5, sy - 6, 10, 12), border_radius=2)
    pygame.draw.line(surface, (110, 110, 122), (sx - 2, sy - 6), (sx - 2, sy + 5), 1)
    pygame.draw.line(surface, (110, 110, 122), (sx + 2, sy - 6), (sx + 2, sy + 5), 1)
    pygame.draw.rect(surface, SILVER, (sx - 6, sy - 10, 12, 3))
    pygame.draw.rect(surface, SILVER, (sx - 6, sy + 7, 12, 3))


def draw_spiral_wall_props(surface):
    _draw_noir_plaque(surface, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2, "SYNDIKATETS KÄRNA", width=176)
    for col, row in ((6, 4), (13, 4), (6, 8), (13, 8)):
        _draw_wall_lantern(surface, OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + row * TILE_SIZE + TILE_SIZE // 2)


def draw_bank_floor_glow(surface):
    for col in (3, 16):
        lx = OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2
        ly = OFFSET_Y + TILE_SIZE // 2
        sg = pygame.Surface((96, 96), pygame.SRCALPHA)
        pygame.draw.circle(sg, (235, 235, 245, 22), (48, 48), 46)
        pygame.draw.circle(sg, (250, 250, 255, 30), (48, 48), 24)
        surface.blit(sg, (lx - 48, ly - 48))


def draw_bank_props(surface):
    _draw_noir_plaque(surface, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2, "FINSPÅNGS BANK", width=164)
    # Stor rund kassavalvsdörr på norra väggen bredvid skylten (kol 6, rad 0)
    vx = OFFSET_X + 6 * TILE_SIZE + TILE_SIZE // 2
    vy = OFFSET_Y + TILE_SIZE // 2
    frame = pygame.Rect(vx - 17, vy - 17, 34, 34)
    pygame.draw.rect(surface, (26, 26, 32), frame, border_radius=2)
    pygame.draw.rect(surface, SILVER, frame, 2, border_radius=2)
    for bx, by in ((frame.left + 3, frame.top + 3), (frame.right - 4, frame.top + 3), (frame.left + 3, frame.bottom - 4), (frame.right - 4, frame.bottom - 4)):
        pygame.draw.circle(surface, SILVER, (bx, by), 1)
    pygame.draw.circle(surface, (42, 42, 50), (vx, vy), 14)
    pygame.draw.circle(surface, WHITE, (vx, vy), 14, 2)
    pygame.draw.circle(surface, SILVER, (vx, vy), 10, 1)
    # Gångjärn på vänster sida + låsratt med 4 ekrar i mitten
    pygame.draw.rect(surface, SILVER, (vx - 15, vy - 7, 3, 14))
    for i in range(4):
        ang = math.radians(i * 45)
        pygame.draw.line(surface, WHITE, (vx - int(math.cos(ang) * 6), vy - int(math.sin(ang) * 6)), (vx + int(math.cos(ang) * 6), vy + int(math.sin(ang) * 6)), 1)
    pygame.draw.circle(surface, SILVER, (vx, vy), 6, 1)
    pygame.draw.circle(surface, BLACK, (vx, vy), 2)
    # Två Art Deco-vägglyktor på norra väggen
    for col in (3, 16):
        _draw_wall_lantern(surface, OFFSET_X + col * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + TILE_SIZE // 2)


def draw_harbor_props(surface):
    _draw_noir_plaque(surface, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2, "HAMNKAJEN", width=132)
    # 6 förtöjningspollare i gjutjärn längs kajkanten
    for bx, by in (
        (OFFSET_X + 5 * TILE_SIZE + 31, OFFSET_Y + 2 * TILE_SIZE + 19),
        (OFFSET_X + 9 * TILE_SIZE + 7, OFFSET_Y + 2 * TILE_SIZE + 19),
        (OFFSET_X + 5 * TILE_SIZE + 19, OFFSET_Y + 10 * TILE_SIZE + 6),
        (OFFSET_X + 14 * TILE_SIZE + 19, OFFSET_Y + 10 * TILE_SIZE + 6),
        (OFFSET_X + 8 * TILE_SIZE + 31, OFFSET_Y + 12 * TILE_SIZE + 19),
        (OFFSET_X + 13 * TILE_SIZE + 7, OFFSET_Y + 12 * TILE_SIZE + 19),
    ):
        pygame.draw.circle(surface, (10, 10, 14), (bx + 2, by + 2), 6)
        pygame.draw.rect(surface, (26, 26, 32), (bx - 6, by - 6, 12, 12), border_radius=2)
        pygame.draw.arc(surface, (92, 92, 102), (bx - 7, by - 7, 14, 14), 0.2, math.pi + 0.5, 1)
        pygame.draw.circle(surface, (48, 48, 56), (bx, by), 5)
        pygame.draw.circle(surface, SILVER, (bx, by), 5, 1)
        pygame.draw.circle(surface, WHITE, (bx, by), 1)


def draw_steam_puff(surface, cx, cy, tick_ms, seed=0):
    puff_surf = pygame.Surface((48, 64), pygame.SRCALPHA)
    t_base = (tick_ms * 0.025 + seed * 17.0) % 40.0
    for k in range(4):
        prog = ((t_base + k * 10.0) % 40.0) / 40.0
        px = 24 + int(math.sin(prog * math.pi * 2 + seed + k) * 4)
        py = int(56 - prog * 44)
        rad = int(5 + prog * 8)
        alpha = int(95 * (1.0 - prog))
        if alpha > 0:
            pygame.draw.circle(puff_surf, (220, 220, 232, alpha), (px, py), rad)
    surface.blit(puff_surf, (cx - 24, cy - 56))


_RAIN_W = 20 * TILE_SIZE
_RAIN_H = 15 * TILE_SIZE
_RAIN_RNG = random.Random(192501)
_RAIN_DROPS = [
    (
        _RAIN_RNG.uniform(0, _RAIN_W),
        _RAIN_RNG.uniform(0, _RAIN_H),
        _RAIN_RNG.uniform(0.32, 0.56),
        _RAIN_RNG.randint(9, 16),
        i < 30,
    )
    for i in range(75)
]
_RAIN_SPLASHES = [
    (
        _RAIN_RNG.randint(TILE_SIZE + 8, 19 * TILE_SIZE - 8),
        _RAIN_RNG.randint(TILE_SIZE + 8, 14 * TILE_SIZE - 8),
        _RAIN_RNG.uniform(0.0, 1.0),
    )
    for _ in range(14)
]
_RAIN_SURF = None


def draw_alley_rain(surface, tick_ms):
    global _RAIN_SURF
    if _RAIN_SURF is None:
        _RAIN_SURF = pygame.Surface((_RAIN_W, _RAIN_H), pygame.SRCALPHA)
    cycle = tick_ms % 14000
    flash_alpha = 42 if 12000 <= cycle < 12090 else (24 if 12150 <= cycle < 12260 else 0)
    _RAIN_SURF.fill((235, 235, 248, flash_alpha) if flash_alpha else (0, 0, 0, 0))
    for x0, y0, spd, ln, is_fg in _RAIN_DROPS:
        dist = tick_ms * spd
        rx = (x0 - 0.28 * dist) % _RAIN_W
        ry = (y0 + dist) % _RAIN_H
        col = (220, 220, 232, 70) if is_fg else (175, 175, 188, 42)
        pygame.draw.line(_RAIN_SURF, col, (int(rx), int(ry)), (int(rx - 0.28 * ln), int(ry + ln)), 1)
    for sx, sy, phase in _RAIN_SPLASHES:
        prog = (tick_ms * 0.0022 + phase) % 1.0
        if prog < 0.45:
            rad = 2 + int(prog * 9)
            alpha = int(72 * (1.0 - prog / 0.45))
            if alpha > 0:
                pygame.draw.ellipse(_RAIN_SURF, (195, 195, 208, alpha), (sx - rad, sy - max(1, rad // 2), rad * 2, max(2, rad)), 1)
    surface.blit(_RAIN_SURF, (OFFSET_X, OFFSET_Y))


LAST_LEVEL_EXTRAS = {"water_rects": [], "grate_rects": [], "crates": [], "barrels": [], "spills": [], "boats": [], "steam_vents": []}


def build_level_geometry(level_num, boss_mode=False, loop_count=0):
    layout = BOSS_ARENA_MAP if boss_mode else LEVEL_MAPS[(level_num - 1) % len(LEVEL_MAPS)]
    walls, floor_tiles = [], []
    water_rects, grate_rects, rail_rects, crates, barrels, spills, boats, steam_vents = [], [], [], [], [], [], [], []
    generators, coffees, money, keys_items, whiskies = [], [], [], [], []
    spawn_pos = (OFFSET_X + TILE_SIZE, OFFSET_Y + TILE_SIZE)
    boss_spawn = None
    exit_rect = None
    gen_tiles = set()
    spill_tiles = set()
    free_tiles = []

    for row_idx, row in enumerate(layout):
        for col_idx, cell in enumerate(row):
            x = OFFSET_X + col_idx * TILE_SIZE
            y = OFFSET_Y + row_idx * TILE_SIZE
            if cell == "W":
                walls.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            elif cell == "~":
                water_rects.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            elif cell == "#":
                grate_rects.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            elif cell == "X":
                crates.append([pygame.Rect(x, y, TILE_SIZE, TILE_SIZE), 2])
            elif cell == "F":
                barrels.append([pygame.Rect(x, y, TILE_SIZE, TILE_SIZE), 2])
            elif cell == "=":
                rail_rects.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            else:
                floor_tiles.append((x, y))
                if cell == "P":
                    spawn_pos = (x, y)
                elif cell == "B":
                    boss_spawn = (x, y)
                elif cell == "G":
                    generators.append(Generator(x, y, level_num))
                    gen_tiles.add((x, y))
                elif cell == "C":
                    coffees.append(pygame.Rect(x + 7, y + 7, 24, 24))
                elif cell == "M":
                    money.append(pygame.Rect(x + 6, y + 6, 26, 26))
                elif cell == "K":
                    keys_items.append(pygame.Rect(x + 6, y + 6, 26, 26))
                elif cell == "E":
                    exit_rect = pygame.Rect(x + 3, y + 3, 32, 32)
                elif cell == "O":
                    spills.append(pygame.Rect(x + 4, y + 4, TILE_SIZE - 8, TILE_SIZE - 8))
                    spill_tiles.add((x, y))
                elif cell == ".":
                    free_tiles.append((x, y))

    if not boss_mode and level_num == 1:
        car_tiles = {
            (OFFSET_X + 17 * TILE_SIZE, OFFSET_Y + 1 * TILE_SIZE),
            (OFFSET_X + 18 * TILE_SIZE, OFFSET_Y + 1 * TILE_SIZE),
        }
        free_tiles = [p for p in free_tiles if p not in car_tiles]
        spill_tiles |= car_tiles

    if not boss_mode and level_num == 3:
        bar_tiles = (
            {(OFFSET_X + c * TILE_SIZE, OFFSET_Y + 1 * TILE_SIZE) for c in (8, 9, 10)}
            | {(OFFSET_X + c * TILE_SIZE, OFFSET_Y + 11 * TILE_SIZE) for c in (5, 6)}
            | {(OFFSET_X + c * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE) for c in (11, 12)}
        )
        free_tiles = [p for p in free_tiles if p not in bar_tiles]
        spill_tiles |= bar_tiles

    if not boss_mode and level_num == 4:
        k4_car_tiles = {
            (OFFSET_X + 14 * TILE_SIZE, OFFSET_Y + 6 * TILE_SIZE),
            (OFFSET_X + 15 * TILE_SIZE, OFFSET_Y + 6 * TILE_SIZE),
        }
        free_tiles = [p for p in free_tiles if p not in k4_car_tiles]
        spill_tiles |= k4_car_tiles

    if not boss_mode and level_num == 5:
        forklift_tiles = {
            (OFFSET_X + 5 * TILE_SIZE, OFFSET_Y + 4 * TILE_SIZE),
            (OFFSET_X + 6 * TILE_SIZE, OFFSET_Y + 4 * TILE_SIZE),
        }
        free_tiles = [p for p in free_tiles if p not in forklift_tiles]
        spill_tiles |= forklift_tiles

    if not boss_mode and level_num == 8:
        furniture_tiles = {
            (OFFSET_X + 7 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE),
            (OFFSET_X + 7 * TILE_SIZE, OFFSET_Y + 8 * TILE_SIZE),
            (OFFSET_X + 12 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE),
            (OFFSET_X + 12 * TILE_SIZE, OFFSET_Y + 8 * TILE_SIZE),
            (OFFSET_X + 7 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE),
            (OFFSET_X + 12 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE),
        }
        free_tiles = [p for p in free_tiles if p not in furniture_tiles]
        spill_tiles |= furniture_tiles
        grate_rects.append(pygame.Rect(OFFSET_X + 7 * TILE_SIZE + 3, OFFSET_Y + 7 * TILE_SIZE + 3, TILE_SIZE - 6, TILE_SIZE * 2 - 6))
        grate_rects.append(pygame.Rect(OFFSET_X + 12 * TILE_SIZE + 3, OFFSET_Y + 7 * TILE_SIZE + 3, TILE_SIZE - 6, TILE_SIZE * 2 - 6))
        grate_rects.append(pygame.Rect(OFFSET_X + 7 * TILE_SIZE + 3, OFFSET_Y + 12 * TILE_SIZE + 3, TILE_SIZE - 6, TILE_SIZE - 6))
        grate_rects.append(pygame.Rect(OFFSET_X + 12 * TILE_SIZE + 3, OFFSET_Y + 12 * TILE_SIZE + 3, TILE_SIZE - 6, TILE_SIZE - 6))

    if not boss_mode:
        exit_anchor = (exit_rect.x - 3, exit_rect.y - 3) if exit_rect else (WIDTH // 2, HEIGHT // 2)
        if loop_count == 0:
            key_anchor = (keys_items[0].x - 6, keys_items[0].y - 6) if keys_items else spawn_pos
            if level_num >= 4 and free_tiles:
                rng = random.Random(1925 + level_num * 37)
                n_bottles = 2 if level_num >= 7 else 1
                for wx, wy in _pick_between(free_tiles, key_anchor, exit_anchor, rng, n_bottles):
                    whiskies.append(pygame.Rect(wx + 7, wy + 7, 24, 24))
        else:
            # Runda 2+: alla pickups flyttas om deterministiskt per (runda, bana); nyckel långt från dörren, whisky mellan nyckel & dörr
            # Runda 2: 1 kaffe; Runda 3+: 0 kaffe (utom bossarenan); borttagna kaffekoppar ersätts med extra dollarsedlar
            rng = random.Random(192500 + loop_count * 1009 + level_num * 37)
            exit_tile = (exit_rect.x - 3, exit_rect.y - 3) if exit_rect else None
            open_pool = [
                pos for pos in floor_tiles
                if pos != spawn_pos and pos != exit_tile and pos not in gen_tiles and pos not in spill_tiles
            ]
            had_key = len(keys_items) > 0
            orig_coffees = len(coffees)
            target_coffees = min(1, orig_coffees) if loop_count == 1 else 0
            extra_money = max(0, orig_coffees - target_coffees)
            n_money = len(money) + extra_money
            keys_items, money, coffees, whiskies = [], [], [], []

            key_anchor = spawn_pos
            if had_key and open_pool:
                open_pool.sort(key=lambda p: math.hypot(p[0] - exit_anchor[0], p[1] - exit_anchor[1]), reverse=True)
                far_pool = open_pool[:max(1, len(open_pool) // 4)]
                kx, ky = rng.choice(far_pool)
                open_pool.remove((kx, ky))
                keys_items.append(pygame.Rect(kx + 6, ky + 6, 26, 26))
                key_anchor = (kx, ky)

            if level_num >= 4 and open_pool:
                n_bottles = 2 if level_num >= 7 else 1
                picked_w = _pick_between(open_pool, key_anchor, exit_anchor, rng, n_bottles)
                for wx, wy in picked_w:
                    if (wx, wy) in open_pool:
                        open_pool.remove((wx, wy))
                    whiskies.append(pygame.Rect(wx + 7, wy + 7, 24, 24))

            for _ in range(target_coffees):
                if open_pool:
                    cx, cy = rng.choice(open_pool)
                    open_pool.remove((cx, cy))
                    coffees.append(pygame.Rect(cx + 7, cy + 7, 24, 24))

            if n_money > 0 and open_pool:
                for mx, my in rng.sample(open_pool, min(n_money, len(open_pool))):
                    money.append(pygame.Rect(mx + 6, my + 6, 26, 26))

    boss_spawns = [
        (OFFSET_X + 2 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE),
        (OFFSET_X + 17 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE),
        (OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + 2 * TILE_SIZE),
    ]
    has_key = False if boss_mode else (len(keys_items) == 0)
    floor_tile = TILE_FLOOR if boss_mode else LEVEL_FLOOR_STYLES.get(level_num, TILE_FLOOR)
    wall_tile = TILE_WALL_METAL if boss_mode else LEVEL_WALL_STYLES.get(level_num, TILE_WALL)
    level_bg = pygame.Surface((WIDTH, HEIGHT)).convert()
    level_bg.fill(BLACK)
    for pos in floor_tiles:
        level_bg.blit(floor_tile, pos)
    for cr_rect, _ in crates:
        level_bg.blit(floor_tile, cr_rect.topleft)
    for br_rect, _ in barrels:
        level_bg.blit(floor_tile, br_rect.topleft)
    for gr_rect in grate_rects:
        level_bg.blit(floor_tile, gr_rect.topleft)
        level_bg.blit(TILE_GRATE, gr_rect.topleft)
    grate_rects.extend(rail_rects)
    if not boss_mode and level_num == 1:
        grate_rects.append(pygame.Rect(OFFSET_X + 17 * TILE_SIZE + 2, OFFSET_Y + 1 * TILE_SIZE + 3, TILE_SIZE * 2 - 4, TILE_SIZE - 6))
    if not boss_mode and level_num == 3:
        grate_rects.append(pygame.Rect(OFFSET_X + 8 * TILE_SIZE + 2, OFFSET_Y + 1 * TILE_SIZE + 2, TILE_SIZE * 3 - 4, TILE_SIZE - 4))
        grate_rects.append(pygame.Rect(OFFSET_X + 5 * TILE_SIZE + 5, OFFSET_Y + 11 * TILE_SIZE + 8, TILE_SIZE * 2 - 10, TILE_SIZE - 16))
        grate_rects.append(pygame.Rect(OFFSET_X + 11 * TILE_SIZE + 5, OFFSET_Y + 12 * TILE_SIZE + 8, TILE_SIZE * 2 - 10, TILE_SIZE - 16))
    if not boss_mode and level_num == 4:
        grate_rects.append(pygame.Rect(OFFSET_X + 14 * TILE_SIZE + 2, OFFSET_Y + 6 * TILE_SIZE + 3, TILE_SIZE * 2 - 4, TILE_SIZE - 6))
    if not boss_mode and level_num == 5:
        grate_rects.append(pygame.Rect(OFFSET_X + 5 * TILE_SIZE + 2, OFFSET_Y + 4 * TILE_SIZE + 3, TILE_SIZE * 2 - 4, TILE_SIZE - 6))
    wall_coords = {(w.x, w.y) for w in walls}
    lampposts = []
    if not boss_mode:
        lamp_map = {
            1: [(5, 3), (12, 6), (8, 9)],
            2: [(2, 2), (7, 10), (13, 10)],
            4: [(7, 5), (12, 5), (7, 9), (12, 9)],
            6: [(1, 5), (18, 4)],
        }
        for lc, lr in lamp_map.get(level_num, []):
            lampposts.append((OFFSET_X + lc * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + lr * TILE_SIZE + TILE_SIZE // 2))
        if level_num == 6:
            boats.append((OFFSET_X + 7 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 2 * TILE_SIZE + TILE_SIZE // 2))

    if not boss_mode and level_num == 2:
        draw_station_platform_and_tracks(level_bg)
        steam_vents.append((OFFSET_X + 9 * TILE_SIZE + 24, OFFSET_Y + 13 * TILE_SIZE + TILE_SIZE // 2))
    elif not boss_mode and level_num == 4:
        draw_crosswalk_and_manhole(level_bg)
        steam_vents.append((OFFSET_X + 10 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 12 * TILE_SIZE + TILE_SIZE // 2))
    for lx, ly in lampposts:
        draw_lamppost_glow(level_bg, lx, ly)
    if boss_mode:
        draw_boss_emblem(level_bg, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + int(7.5 * TILE_SIZE))
        draw_boss_spotlights(level_bg)
        steam_vents.extend([
            (OFFSET_X + 5 * TILE_SIZE, OFFSET_Y + TILE_SIZE + 4),
            (OFFSET_X + 6 * TILE_SIZE, OFFSET_Y + TILE_SIZE + 4),
            (OFFSET_X + 14 * TILE_SIZE, OFFSET_Y + TILE_SIZE + 4),
            (OFFSET_X + 15 * TILE_SIZE, OFFSET_Y + TILE_SIZE + 4),
        ])
    elif level_num == 1:
        draw_alley_floor_props(level_bg)
    elif level_num == 5:
        draw_warehouse_floor_props(level_bg)
    elif level_num == 7:
        draw_spiral_floor_props(level_bg)
    elif level_num == 8:
        draw_hotel_carpet(level_bg)
    elif level_num == 9:
        draw_deco_floor_medallion(level_bg, OFFSET_X + int(9.5 * TILE_SIZE), OFFSET_Y + int(7.5 * TILE_SIZE))
        draw_bank_floor_glow(level_bg)

    for w in walls:
        if (w.x, w.bottom) not in wall_coords:
            level_bg.blit(WALL_SHADOW_STRIP, (w.x, w.bottom))
    for w in walls:
        level_bg.blit(wall_tile, w.topleft)
    for lx, ly in lampposts:
        draw_lamppost_fixture(level_bg, lx, ly)
    if boss_mode:
        draw_boss_arena_props(level_bg)
    if not boss_mode:
        if level_num == 1:
            draw_alley_wall_props(level_bg)
            draw_alley_car(level_bg, OFFSET_X + 17 * TILE_SIZE, OFFSET_Y + 1 * TILE_SIZE)
        elif level_num == 2:
            draw_station_clock(level_bg, OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + TILE_SIZE // 2)
            draw_train_sign(level_bg, OFFSET_X + int(9.5 * TILE_SIZE), OFFSET_Y + 8 * TILE_SIZE + TILE_SIZE // 2)
        elif level_num == 3:
            draw_speakeasy_props(level_bg)
            draw_speakeasy_bar(level_bg)
            draw_speakeasy_table(level_bg, OFFSET_X + 5 * TILE_SIZE, OFFSET_Y + 11 * TILE_SIZE)
            draw_speakeasy_table(level_bg, OFFSET_X + 11 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE)
        elif level_num == 4:
            draw_alley_car(level_bg, OFFSET_X + 14 * TILE_SIZE, OFFSET_Y + 6 * TILE_SIZE)
        elif level_num == 5:
            draw_warehouse_wall_props(level_bg)
            draw_warehouse_forklift(level_bg, OFFSET_X + 5 * TILE_SIZE, OFFSET_Y + 4 * TILE_SIZE)
        elif level_num == 6:
            draw_harbor_props(level_bg)
        elif level_num == 7:
            draw_spiral_wall_props(level_bg)
        elif level_num == 8:
            draw_hotel_room_numbers(level_bg)
            draw_hotel_divan(level_bg, OFFSET_X + 7 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE, facing_right=True)
            draw_hotel_divan(level_bg, OFFSET_X + 12 * TILE_SIZE, OFFSET_Y + 7 * TILE_SIZE, facing_right=False)
            draw_hotel_palm(level_bg, OFFSET_X + 7 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE)
            draw_hotel_palm(level_bg, OFFSET_X + 12 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE)
        elif level_num == 9:
            draw_bank_props(level_bg)
        elif level_num == 10:
            draw_distillery_props(level_bg)
            steam_vents.append((OFFSET_X + 8 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 5 * TILE_SIZE + TILE_SIZE // 2))
            steam_vents.append((OFFSET_X + 10 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 5 * TILE_SIZE + TILE_SIZE // 2))
            steam_vents.append((OFFSET_X + 7 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 7 * TILE_SIZE + TILE_SIZE // 2))
            steam_vents.append((OFFSET_X + 11 * TILE_SIZE + TILE_SIZE // 2, OFFSET_Y + 7 * TILE_SIZE + TILE_SIZE // 2))
    LAST_LEVEL_EXTRAS["water_rects"] = water_rects
    LAST_LEVEL_EXTRAS["grate_rects"] = grate_rects
    LAST_LEVEL_EXTRAS["crates"] = crates
    LAST_LEVEL_EXTRAS["barrels"] = barrels
    LAST_LEVEL_EXTRAS["spills"] = spills
    LAST_LEVEL_EXTRAS["boats"] = boats
    LAST_LEVEL_EXTRAS["steam_vents"] = steam_vents
    return spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, whiskies, exit_rect, has_key, boss_spawn, boss_spawns, level_bg

# --- HUVUDLOOP FÖR SPEL (STÖDER BÅDE HOST & KLIENT + HOST MIGRATION) ---
def play_game(net: LanSessionManager, start_boss=False):
    level = 1
    loop_count = 0
    is_boss_level = bool(start_boss)
    def eff_diff():
        return float(game_settings.get("difficulty_scale", 1.0)) * (1.0 + loop_count * float(game_settings.get("loop_step", 0.20)))

    spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, whiskies, exit_rect, has_key, boss_spawn, boss_spawns, level_bg = build_level_geometry(level, boss_mode=is_boss_level, loop_count=loop_count)
    water_rects, grate_rects, rail_rects, crates, barrels, spills, boats, steam_vents = [], [], [], [], [], [], [], []

    def sync_level_extras():
        nonlocal water_rects, grate_rects, crates, barrels, spills, boats, steam_vents
        water_rects = list(LAST_LEVEL_EXTRAS["water_rects"])
        grate_rects = list(LAST_LEVEL_EXTRAS["grate_rects"])
        crates = [[cr_r.copy(), hp] for cr_r, hp in LAST_LEVEL_EXTRAS["crates"]]
        barrels = [[br_r.copy(), hp] for br_r, hp in LAST_LEVEL_EXTRAS["barrels"]]
        spills = [sp_r.copy() for sp_r in LAST_LEVEL_EXTRAS["spills"]]
        boats = list(LAST_LEVEL_EXTRAS["boats"])
        steam_vents = list(LAST_LEVEL_EXTRAS["steam_vents"])

    sync_level_extras()
    enemies, bullets, hit_sparks = [], [], []
    molotovs, fire_pools, rolling_barrels = [], [], []
    boss = Boss(boss_spawn[0], boss_spawn[1], eff_diff()) if (is_boss_level and boss_spawn) else None
    boss_clear_timer = 0.0
    boss_coffee_timer = 480.0
    boss_barrel_timer = 320.0

    # Alla aktiva spelare i sessionen {client_id: Player}
    start_hp = float(game_settings.get("start_hp", 500))
    players = {
        net.client_id: Player(net.client_id, net.player_name, spawn_pos[0], spawn_pos[1], slot=0, health=start_hp)
    }
    was_coop = False
    p2_has_joined_run = False
    saved_local_scores = {}
    fallen_local_ids = set()
    local_ids = (net.client_id, "local_p2")
    peer_inputs = {}  # {client_id: {"dx": int, "dy": int, "shoot": bool}}

    def revive_fallen_local_players():
        if not fallen_local_ids:
            return
        revive_hp = max(100.0, start_hp * 0.5)
        for f_cid in list(fallen_local_ids):
            slot_i = 0 if f_cid == net.client_id else 1
            name_i = net.player_name if f_cid == net.client_id else "SPELARE 2"
            rp = Player(f_cid, name_i, spawn_pos[0], spawn_pos[1], slot=slot_i, health=revive_hp, score=saved_local_scores.get(f_cid, 0))
            players[f_cid] = rp
        fallen_local_ids.clear()
    pending_sfx = []  # Ljudeffekter att skicka till klienter
    pending_fx = []   # Träffgnistor att skicka till klienter

    level_banner_timer = 95
    banner_text = "BARON BRÄNNVIN" if is_boss_level else f"KVARTER {level} - {get_level_name(level)}"
    banner_subtitle = BOSS_STORY_SUBTITLE if is_boss_level else get_level_subtitle(level)
    pulse_timer = 0
    low_hp_timer = 0
    state_sync_timer = 0
    last_sent_input = None
    last_known_score = 0
    last_known_level = 1
    shake_timer = 0.0
    shake_mag = 0.0
    shake_buf = pygame.Surface((WIDTH, HEIGHT)).convert()
    combo_count = 0
    combo_timer = 0.0
    floating_texts = []
    prev_arc_mode = [False, False]

    def trigger_shake(frames, mag=3.0):
        nonlocal shake_timer, shake_mag
        shake_timer = max(shake_timer, float(frames))
        shake_mag = max(shake_mag, float(mag))

    def trigger_banner(text, duration=90, subtitle=""):
        nonlocal banner_text, banner_subtitle, level_banner_timer
        banner_text = text
        banner_subtitle = subtitle
        level_banner_timer = duration

    while True:
        dt_ms = clock.tick(60)
        dt_scale = min(dt_ms / (1000.0 / 60.0), 1.5)
        pulse_timer += 1
        now = time.time()

        hotplug_ev = tuple(
            ev_t for ev_t in (getattr(pygame, "JOYDEVICEADDED", None), getattr(pygame, "JOYDEVICEREMOVED", None)) if ev_t is not None
        )
        for event in pygame.event.get():
            if is_service_exit(event):
                net.close()
                return "QUIT"
            if hotplug_ev and event.type in hotplug_ev:
                arcade_joys.refresh()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                toggle_music_hotkey()

        keys = pygame.key.get_pressed()
        mods = pygame.key.get_mods()
        ctrl_held = bool(mods & pygame.KMOD_CTRL)
        dx, dy, want_shoot = controls.get_gameplay_input(keys, ctrl_held)

        # Framsidans mode-knappar (K7 & K8) + musikknapp + lokal Spelare 2 drop-in
        for s_i in (0, 1):
            _, _, _, s_start, s_mode, s_music = arcade_joys.get_stick_input(s_i)
            if s_start and s_mode:
                net.close()
                return "QUIT"
            if (s_mode or s_music) and not prev_arc_mode[s_i] and not s_start:
                toggle_music_hotkey()
            prev_arc_mode[s_i] = (s_mode or s_music)

        if net.is_host and arcade_joys.get_joy(1) is not None:
            j2_dx, j2_dy, j2_shoot, j2_start, _, _ = arcade_joys.get_stick_input(1)
            if "local_p2" not in players and not p2_has_joined_run and (j2_start or j2_shoot) and len(players) < MAX_PLAYERS:
                used_slots = {p.slot for p in players.values()}
                free_slot = next((s for s in range(MAX_PLAYERS) if s not in used_slots), len(players))
                p2 = Player("local_p2", "SPELARE 2", spawn_pos[0], spawn_pos[1], slot=free_slot, health=start_hp)
                p2.reset_position(spawn_pos[0], spawn_pos[1])
                players["local_p2"] = p2
                was_coop = True
                p2_has_joined_run = True
                if boss is not None:
                    boss.apply_coop_scale()
                sfx.play("key")
                pending_sfx.append("key")
                trigger_banner("SPELARE 2 ANSLÖT!", 75)
            if "local_p2" in players:
                peer_inputs["local_p2"] = {"dx": j2_dx, "dy": j2_dy, "shoot": j2_shoot}

        # =====================================================================
        # LÄGE A: JAG ÄR HOST (AUKTORITATIV SIMULERING + BEACONS)
        # =====================================================================
        if net.is_host:
            net.broadcast_beacon(len(players), level=level, loop_count=loop_count, is_boss=is_boss_level)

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
                        ok_ver, ver_reason = check_version_compatibility(pkt.get("version"), pkt.get("netMajor"))
                        if not ok_ver:
                            net._send_json(
                                net.game_sock,
                                {"type": "VERSION_MISMATCH", "hostVersion": GAME_VERSION, "reason": ver_reason},
                                addr,
                            )
                            continue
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
                            new_p = Player(cid, pname, spawn_pos[0], spawn_pos[1], slot=free_slot, health=start_hp)
                            new_p.reset_position(spawn_pos[0], spawn_pos[1])
                            players[cid] = new_p
                            was_coop = True
                            if boss is not None:
                                boss.apply_coop_scale()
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
            move_walls = walls + water_rects + grate_rects + [cr[0] for cr in crates] + [br[0] for br in barrels]
            player_move_walls = move_walls + [gen.rect for gen in generators]
            for cid, p in list(players.items()):
                if cid == net.client_id:
                    p_dx, p_dy, p_shoot = dx, dy, want_shoot
                else:
                    inp = peer_inputs.get(cid, {"dx": 0, "dy": 0, "shoot": False})
                    p_dx, p_dy, p_shoot = inp["dx"], inp["dy"], inp["shoot"]

                p.move_with_input(p_dx, p_dy, player_move_walls, dt_scale)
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
                    if e.fleeing:
                        continue
                    hit_box = e.rect.inflate(14, 14)
                    if b.rect.colliderect(hit_box) or bool(hit_box.clipline(seg)):
                        e.hp -= 1
                        if e.hp <= 0:
                            enemies.remove(e)
                            if b.owner_id in players:
                                players[b.owner_id].score += 10
                                if b.owner_id == net.client_id:
                                    combo_count += 1
                                    combo_timer = 150.0
                                    if combo_count >= 2:
                                        bonus = min(3, combo_count - 1) * 25
                                        players[b.owner_id].score += bonus
                                        floating_texts.append([float(e.rect.centerx), float(e.rect.top - 6), f"{combo_count}x +${bonus}", 42.0])
                        else:
                            e.hit_flash = 5.0
                        sfx.play("hit")
                        pending_sfx.append("hit")
                        hit_sparks.append([e.rect.centerx, e.rect.centery, 5])
                        pending_fx.append([e.rect.centerx, e.rect.centery])
                        hit = True
                        break
                if hit:
                    bullets.remove(b)
                    continue
                if boss is not None:
                    boss_box = boss.rect.inflate(8, 8)
                    if b.rect.colliderect(boss_box) or bool(boss_box.clipline(seg)):
                        boss.hp -= 1
                        boss.hit_flash = 5.0
                        sfx.play("hit")
                        pending_sfx.append("hit")
                        hit_sparks.append([round(b.x), round(b.y), 4])
                        pending_fx.append([round(b.x), round(b.y)])
                        for w_cnt, w_hp in boss.pop_whistle_waves():
                            sfx.play("whistle")
                            pending_sfx.append("whistle")
                            trigger_banner("BARONEN VISSLAR IN FÖRSTÄRKNING!", 85)
                            for wi in range(w_cnt):
                                spx, spy = boss_spawns[wi % len(boss_spawns)]
                                enemies.append(Enemy(spx, spy, speed_bonus=0.12 * eff_diff(), hp=w_hp))
                        if boss.hp <= 0:
                            bx, by = boss.rect.centerx, boss.rect.centery
                            boss = None
                            boss_clear_timer = 85.0
                            molotovs.clear()
                            rolling_barrels.clear()
                            sfx.play("boom")
                            pending_sfx.append("boom")
                            for p in players.values():
                                p.score += 2000
                            for e in enemies:
                                e.fleeing = True
                            for offx, offy in ((-18, -14), (18, -10), (-12, 16), (16, 14), (0, 0)):
                                hit_sparks.append([bx + offx, by + offy, 7])
                            trigger_shake(26, 5.0)
                            trigger_banner("BARON BRÄNNVIN BESEGRAD! +$2000", 140)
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
                for wk in whiskies[:]:
                    if b.rect.colliderect(wk):
                        whiskies.remove(wk)
                        sfx.play("glass")
                        pending_sfx.append("glass")
                        hit_sparks.append([wk.centerx, wk.centery, 5])
                        trigger_shake(10, 3.0)
                        fire_pools.append(FirePool(wk.centerx, wk.centery, radius=TILE_SIZE, duration=210.0, monochrome=True))
                        if len(fire_pools) > 6:
                            fire_pools.pop(0)
                        if b in bullets: bullets.remove(b)
                        break
                if b not in bullets:
                    continue
                for cr in crates[:]:
                    if b.rect.colliderect(cr[0]) or bool(cr[0].clipline(seg)):
                        cr[1] -= 1
                        hit_sparks.append([cr[0].centerx, cr[0].centery, 5])
                        pending_fx.append([cr[0].centerx, cr[0].centery])
                        if cr[1] <= 0:
                            crates.remove(cr)
                            sfx.play("boom")
                            pending_sfx.append("boom")
                            trigger_shake(7, 2.0)
                        else:
                            sfx.play("hit")
                            pending_sfx.append("hit")
                        if b in bullets: bullets.remove(b)
                        break
                if b not in bullets:
                    continue
                for br in barrels[:]:
                    if b.rect.colliderect(br[0]) or bool(br[0].clipline(seg)):
                        br[1] -= 1
                        hit_sparks.append([br[0].centerx, br[0].centery, 5])
                        pending_fx.append([br[0].centerx, br[0].centery])
                        if br[1] <= 0:
                            barrels.remove(br)
                            spills.append(pygame.Rect(br[0].x + 4, br[0].y + 4, TILE_SIZE - 8, TILE_SIZE - 8))
                            if is_boss_level:
                                for ox, oy in ((0, 0), (-10, -8), (10, -6), (-8, 10), (9, 8)):
                                    hit_sparks.append([br[0].centerx + ox, br[0].centery + oy, 6, True])
                                    pending_fx.append([br[0].centerx + ox, br[0].centery + oy, 1])
                            sfx.play("boom")
                            pending_sfx.append("boom")
                            trigger_shake(7, 2.0)
                        else:
                            sfx.play("hit")
                            pending_sfx.append("hit")
                        if b in bullets: bullets.remove(b)
                        break
                if b not in bullets:
                    continue
                for rb in rolling_barrels[:]:
                    if rb.warn_timer <= 0 and (b.rect.colliderect(rb.rect) or bool(rb.rect.clipline(seg))):
                        rb.hp -= 1
                        hit_sparks.append([rb.rect.centerx, rb.rect.centery, 5, is_boss_level])
                        pending_fx.append([rb.rect.centerx, rb.rect.centery])
                        if rb.hp <= 0:
                            rolling_barrels.remove(rb)
                            for ox, oy in ((0, 0), (-10, -8), (10, -6), (-8, 10), (9, 8)):
                                hit_sparks.append([rb.rect.centerx + ox, rb.rect.centery + oy, 6, is_boss_level])
                            spills.append(pygame.Rect(rb.rect.x + 2, rb.rect.y + 2, TILE_SIZE - 8, TILE_SIZE - 8))
                            if len(spills) > 6:
                                spills.pop(0)
                            sfx.play("boom")
                            pending_sfx.append("boom")
                            trigger_shake(8, 2.5)
                        else:
                            sfx.play("hit")
                            pending_sfx.append("hit")
                        if b in bullets: bullets.remove(b)
                        break
                if b not in bullets:
                    continue
                for sp in spills[:]:
                    if b.rect.colliderect(sp) or bool(sp.clipline(seg)):
                        spills.remove(sp)
                        sfx.play("glass")
                        pending_sfx.append("glass")
                        if is_boss_level:
                            for ox, oy in ((0, 0), (-8, -6), (8, 6)):
                                hit_sparks.append([sp.centerx + ox, sp.centery + oy, 6, True])
                                pending_fx.append([sp.centerx + ox, sp.centery + oy, 1])
                        else:
                            hit_sparks.append([sp.centerx, sp.centery, 5])
                            pending_fx.append([sp.centerx, sp.centery])
                        trigger_shake(8, 2.5)
                        fire_pools.append(FirePool(sp.centerx, sp.centery, radius=TILE_SIZE, duration=210.0, monochrome=(not is_boss_level)))
                        if len(fire_pools) > 6:
                            fire_pools.pop(0)
                        if b in bullets: bullets.remove(b)
                        break

            # 5. Uppdatera generatorer, boss, molotovs, eld & fiender
            if combo_timer > 0:
                combo_timer -= dt_scale
                if combo_timer <= 0:
                    combo_count = 0
            for ft in floating_texts[:]:
                ft[1] -= 0.55 * dt_scale
                ft[3] -= dt_scale
                if ft[3] <= 0:
                    floating_texts.remove(ft)
            cur_diff = eff_diff()
            for g in generators:
                g.update(enemies, eff_diff=cur_diff, player_count=len(players))
            if boss is not None:
                boss.update_boss(players, move_walls, molotovs, dt_scale)
                boss_coffee_timer -= dt_scale
                if boss_coffee_timer <= 0:
                    boss_coffee_timer = 720.0
                    if len(coffees) < 2:
                        cx_c, cy_c = random.choice((
                            (OFFSET_X + 2 * TILE_SIZE, OFFSET_Y + 2 * TILE_SIZE),
                            (OFFSET_X + 17 * TILE_SIZE, OFFSET_Y + 12 * TILE_SIZE),
                        ))
                        coffees.append(pygame.Rect(cx_c + 7, cy_c + 7, 24, 24))
                boss_barrel_timer -= dt_scale
                if boss_barrel_timer <= 0:
                    boss_barrel_timer = random.uniform(360.0, 460.0) / max(0.85, min(1.35, cur_diff))
                    if len(rolling_barrels) < 2:
                        rolling_barrels.append(RollingBarrel(random.choice((2, 7, 12)), from_left=random.choice((True, False))))
                for p in players.values():
                    if boss.rect.colliderect(p.rect):
                        p.health -= 0.75 * cur_diff * dt_scale
                        p.hurt_timer = 14.0
                        if p.hurt_sfx_cd <= 0:
                            p.hurt_sfx_cd = 16.0
                            sfx.play("hurt")
                            pending_sfx.append("hurt")

            for mol in molotovs[:]:
                if mol.update(dt_scale):
                    molotovs.remove(mol)
                    sfx.play("glass")
                    pending_sfx.append("glass")
                    trigger_shake(12, 3.5)
                    fire_pools.append(FirePool(mol.tx, mol.ty, radius=38, duration=270.0))
                    if len(fire_pools) > 6:
                        fire_pools.pop(0)
                    for sp in spills[:]:
                        if math.hypot(sp.centerx - mol.tx, sp.centery - mol.ty) <= 58:
                            spills.remove(sp)
                            fire_pools.append(FirePool(sp.centerx, sp.centery, radius=TILE_SIZE, duration=210.0, monochrome=(not is_boss_level)))
                            if len(fire_pools) > 6:
                                fire_pools.pop(0)
                    for p in players.values():
                        if math.hypot(p.rect.centerx - mol.tx, p.rect.centery - mol.ty) <= 56:
                            p.health -= 30.0 * cur_diff
                            p.hurt_timer = 16.0
                            sfx.play("hurt")
                            if p is players.get(net.client_id):
                                trigger_shake(10, 3.5)

            for rb in rolling_barrels[:]:
                hit_wall = rb.update(dt_scale)
                if rb.warn_timer <= 0:
                    min_x = OFFSET_X + TILE_SIZE
                    max_x_p = OFFSET_X + 19 * TILE_SIZE
                    for p in players.values():
                        if rb.rect.colliderect(p.rect):
                            nx = rb.rect.right if rb.vx > 0 else rb.rect.left - p.rect.width
                            nx = max(min_x, min(max_x_p - p.rect.width, nx))
                            p.rect.x = nx
                            p.fx = float(nx)
                            if hit_wall:
                                p.health -= 18.0 * cur_diff
                                p.hurt_timer = 16.0
                                sfx.play("hurt")
                                pending_sfx.append("hurt")
                                if p is players.get(net.client_id):
                                    trigger_shake(10, 3.5)
                    for e in enemies:
                        if not e.fleeing and rb.rect.colliderect(e.rect):
                            nx = rb.rect.right if rb.vx > 0 else rb.rect.left - e.rect.width
                            nx = max(min_x, min(max_x_p - e.rect.width, nx))
                            e.rect.x = nx
                            e.fx = float(nx)
                            e.hp -= (2.0 if hit_wall else 0.08 * dt_scale)
                if hit_wall:
                    rolling_barrels.remove(rb)
                    for ox, oy in ((0, 0), (-10, -8), (10, -6), (-8, 10), (9, 8)):
                        hit_sparks.append([rb.rect.centerx + ox, rb.rect.centery + oy, 6, is_boss_level])
                    spills.append(pygame.Rect(rb.rect.x + 2, rb.rect.y + 2, TILE_SIZE - 8, TILE_SIZE - 8))
                    if len(spills) > 6:
                        spills.pop(0)
                    sfx.play("boom")
                    pending_sfx.append("boom")
                    trigger_shake(9, 2.5)

            for fp in fire_pools[:]:
                if not fp.update(dt_scale):
                    fire_pools.remove(fp)
                    continue
                for p in players.values():
                    if math.hypot(p.rect.centerx - fp.x, p.rect.centery - fp.y) <= fp.radius:
                        p.health -= 0.42 * cur_diff * dt_scale
                        p.hurt_timer = 14.0
                        if p.hurt_sfx_cd <= 0:
                            p.hurt_sfx_cd = 18.0
                            sfx.play("hurt")
                for e in enemies:
                    if not e.fleeing and math.hypot(e.rect.centerx - fp.x, e.rect.centery - fp.y) <= fp.radius + 8:
                        e.fire_slow_timer = 18.0
                        e.fire_mono = fp.monochrome
                        e.hp -= 0.035 * dt_scale

            for e in enemies:
                e.update(players, move_walls, dt_scale)
                if e.fleeing:
                    continue
                for p in players.values():
                    if e.rect.colliderect(p.rect):
                        p.health -= 0.55 * cur_diff * dt_scale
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
            enemies = [e for e in enemies if e.hp > 0]

            # 6. Föremål (Kaffe, Pengar, Whisky, Nyckel)
            for p in players.values():
                for c in coffees[:]:
                    if p.rect.colliderect(c):
                        coffees.remove(c)
                        p.health = min(999, p.health + 100)
                        p.coffee_boost_timer = 60.0
                        floating_texts.append([float(c.centerx), float(c.top - 4), "+100  KOFFEIN!", 40.0])
                        sfx.play("coffee")
                        pending_sfx.append("coffee")
                for m in money[:]:
                    if p.rect.colliderect(m):
                        money.remove(m)
                        p.score += 250
                        floating_texts.append([float(m.centerx), float(m.top - 4), "+$250", 36.0])
                        sfx.play("coin")
                        pending_sfx.append("coin")
                for wk in whiskies[:]:
                    if p.rect.colliderect(wk):
                        whiskies.remove(wk)
                        p.health -= 45.0
                        p.hurt_timer = 14.0
                        p.drunk_timer = float(game_settings.get("whisky_drunk_sec", 2.0)) * 60.0
                        sfx.play("whisky")
                        pending_sfx.append("whisky")
                        if p is players.get(net.client_id):
                            trigger_shake(9, 2.5)
                for k in keys_items[:]:
                    if p.rect.colliderect(k):
                        keys_items.remove(k)
                        has_key = True
                        p.score += 50
                        sfx.play("key")
                        pending_sfx.append("key")

            # 7. Nästa kvarter / Bossarena / Ny loop
            if is_boss_level and boss is None and boss_clear_timer > 0:
                boss_clear_timer -= dt_scale
                if boss_clear_timer <= 0:
                    inter_res = show_silent_intertitle(
                        ['"DET VAR SISTA DROPPEN', 'FÖR BARON BRÄNNVIN."'],
                        subtitle=f"+$2000   •   OMGÅNG {loop_count + 2} VÄNTAR",
                    )
                    if inter_res == "QUIT":
                        net.close()
                        return "QUIT"
                    loop_count += 1
                    level = 1
                    is_boss_level = False
                    spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, whiskies, exit_rect, has_key, boss_spawn, boss_spawns, level_bg = build_level_geometry(level, boss_mode=False, loop_count=loop_count)
                    sync_level_extras()
                    enemies, bullets, hit_sparks, molotovs, fire_pools, rolling_barrels = [], [], [], [], [], []
                    revive_fallen_local_players()
                    for p in players.values():
                        p.reset_position(spawn_pos[0], spawn_pos[1])
                    sfx.play("level_up")
                    pending_sfx.append("level_up")
                    trigger_banner(f"OMGÅNG {loop_count + 1} - KVARTER 1", 95, subtitle=get_level_subtitle(1))

            elif (not is_boss_level) and exit_rect and has_key and any(p.rect.colliderect(exit_rect) for p in players.values()):
                for p in players.values():
                    p.score += 200 * level
                if level >= len(LEVEL_MAPS):
                    is_boss_level = True
                    spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, whiskies, exit_rect, has_key, boss_spawn, boss_spawns, level_bg = build_level_geometry(level, boss_mode=True, loop_count=loop_count)
                    sync_level_extras()
                    enemies, bullets, hit_sparks, molotovs, fire_pools, rolling_barrels = [], [], [], [], [], []
                    boss = Boss(boss_spawn[0], boss_spawn[1], eff_diff(), coop=(was_coop or len(players) >= 2)) if boss_spawn else None
                    boss_coffee_timer = 480.0
                    boss_barrel_timer = 320.0
                    revive_fallen_local_players()
                    for p in players.values():
                        p.reset_position(spawn_pos[0], spawn_pos[1])
                    sfx.play("whistle")
                    pending_sfx.append("whistle")
                    trigger_banner("BARON BRÄNNVIN", 100, subtitle=BOSS_STORY_SUBTITLE)
                else:
                    level += 1
                    spawn_pos, walls, floor_tiles, generators, coffees, money, keys_items, whiskies, exit_rect, has_key, boss_spawn, boss_spawns, level_bg = build_level_geometry(level, boss_mode=False, loop_count=loop_count)
                    sync_level_extras()
                    enemies, bullets, hit_sparks, molotovs, fire_pools, rolling_barrels = [], [], [], [], [], []
                    revive_fallen_local_players()
                    for p in players.values():
                        p.reset_position(spawn_pos[0], spawn_pos[1])
                    sfx.play("level_up")
                    pending_sfx.append("level_up")
                    trigger_banner(f"KVARTER {level} - {get_level_name(level)}", 90, subtitle=get_level_subtitle(level))

            # 8. Ta bort utslagna spelare (i 2P fortsätter spelet tills båda lokala stupat!)
            dead_ids = [cid for cid, p in players.items() if p.health <= 0]
            for cid in dead_ids:
                if cid in local_ids:
                    saved_local_scores[cid] = players[cid].score
                    players.pop(cid, None)
                    fallen_local_ids.add(cid)
                    if any(lid in players for lid in local_ids):
                        sfx.play("scream")
                        who = "SPELARE 1" if cid == net.client_id else "SPELARE 2"
                        trigger_banner(f"{who} STUPADE!", 75)
                    else:
                        total_score = (
                            saved_local_scores.get(net.client_id, 0) + saved_local_scores.get("local_p2", 0)
                            if was_coop
                            else saved_local_scores.get(net.client_id, 0)
                        )
                        net.close()
                        frozen = screen.copy()
                        if show_death_overlay(frozen, total_score, level, is_coop=was_coop) == "QUIT":
                            return "QUIT"
                        return show_game_over_screen(total_score, level, play_death_sfx=False, round_num=loop_count + 1, is_coop=was_coop)
                else:
                    players.pop(cid, None)
                    net.peers.pop(cid, None)

            # 9. Synka deltagarlistan (roster) & skicka världstillstånd (20 Hz)
            roster_sync = {}
            if net.client_id in players:
                roster_sync[net.client_id] = {"ip": "127.0.0.1", "port": GAME_PORT, "name": net.player_name, "slot": players[net.client_id].slot}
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
            if net.peers and (state_sync_timer >= 2 or pending_sfx or pending_fx):
                state_sync_timer = 0
                state_pkt = {
                    "type": "STATE",
                    "version": GAME_VERSION,
                    "sessionId": net.session_id,
                    "hostId": net.client_id,
                    "level": level,
                    "isBoss": bool(is_boss_level),
                    "loopCount": int(loop_count),
                    "wasCoop": bool(was_coop),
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
                            "drunk": int(round(p.drunk_timer)),
                        } for cid, p in players.items()
                    },
                    "enemies": [
                        [e.rect.x, e.rect.y, int(e.facing_left), int(e.walk_tick), int(e.hp), int(e.max_hp), int(round(e.hit_flash)), int(e.fleeing)]
                        for e in enemies
                    ],
                    "generators": [[g.rect.x, g.rect.y, g.hp, g.spawn_timer] for g in generators],
                    "bullets": [[round(b.x), round(b.y), round(b.vx, 1), round(b.vy, 1)] for b in bullets],
                    "fx": pending_fx,
                    "coffees": [[c.x, c.y] for c in coffees],
                    "money": [[m.x, m.y] for m in money],
                    "keys": [[k.x, k.y] for k in keys_items],
                    "whiskies": [[wk.x, wk.y, wk.w, wk.h] for wk in whiskies],
                    "crates": [[cr.x, cr.y, cr.w, cr.h, int(hp)] for cr, hp in crates],
                    "barrels": [[br.x, br.y, br.w, br.h, int(hp)] for br, hp in barrels],
                    "spills": [[sp.x, sp.y, sp.w, sp.h] for sp in spills],
                    "boss": (
                        [
                            boss.rect.x, boss.rect.y, int(boss.hp), int(boss.max_hp),
                            int(boss.facing_left), int(boss.walk_tick), int(round(boss.hit_flash)),
                            round(boss.windup_timer, 1),
                            boss.speech_text if boss.speech_timer > 0 else "",
                            int(round(boss.speech_timer)),
                        ]
                        if boss is not None else None
                    ),
                    "molotovs": [[round(m.sx, 1), round(m.sy, 1), round(m.tx, 1), round(m.ty, 1), round(m.t, 1), round(m.duration, 1)] for m in molotovs],
                    "firePools": [[round(fp.x, 1), round(fp.y, 1), int(fp.radius), round(fp.ttl, 1), int(fp.monochrome), int(fp.seed)] for fp in fire_pools],
                    "rollingBarrels": [[rb.row, int(rb.from_left), round(rb.fx, 1), int(rb.hp), round(rb.warn_timer, 1), round(rb.roll_phase, 2)] for rb in rolling_barrels],
                }
                pending_sfx.clear()
                pending_fx.clear()
                for peer in net.peers.values():
                    net._send_json(net.game_sock, state_pkt, peer["addr"])

        # =====================================================================
        # LÄGE B: JAG ÄR KLIENT (SKICKA INPUT + LYSSNA PÅ HOST + HOST MIGRATION)
        # =====================================================================
        else:
            # Skicka knapptryckningar till nuvarande Host direkt vid ändring samt upp till 60 Hz
            cur_input = (dx, dy, bool(want_shoot))
            if cur_input != last_sent_input or (now - net.last_input_send_time) >= 0.016:
                net.last_input_send_time = now
                last_sent_input = cur_input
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
                    data, addr = net.game_sock.recvfrom(65535)
                    pkt = json.loads(data.decode("utf-8"))
                    ptype = pkt.get("type")

                    if ptype == "SESSION_FULL":
                        net.close()
                        return show_game_over_screen(0, 1, title_msg="MATCHEN ÄR FULL (4/4)")

                    if ptype == "VERSION_MISMATCH":
                        net.close()
                        hv = pkt.get("hostVersion", "?")
                        return show_game_over_screen(0, 1, title_msg=f"INKOMPATIBEL VERSION ({hv})")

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
                        new_boss = bool(pkt.get("isBoss", is_boss_level))
                        new_loop = int(pkt.get("loopCount", loop_count))
                        level_changed = ((new_lvl, new_boss, new_loop) != (level, is_boss_level, loop_count))
                        if level_changed:
                            level = new_lvl
                            is_boss_level = new_boss
                            loop_count = new_loop
                            spawn_pos, walls, floor_tiles, _, _, _, _, _, exit_rect, _, boss_spawn, boss_spawns, level_bg = build_level_geometry(level, boss_mode=is_boss_level, loop_count=loop_count)
                            sync_level_extras()
                            hit_sparks = []
                            if is_boss_level:
                                trigger_banner("BARON BRÄNNVIN", 100, subtitle=BOSS_STORY_SUBTITLE)
                            else:
                                rnd_tag = f"OMGÅNG {loop_count + 1} - " if loop_count > 0 else ""
                                trigger_banner(f"{rnd_tag}KVARTER {level} - {get_level_name(level)}", 90, subtitle=get_level_subtitle(level))

                        was_coop = bool(pkt.get("wasCoop", was_coop))
                        has_key = pkt.get("hasKey", has_key)
                        for s_name in pkt.get("sfx", []):
                            sfx.play(s_name)

                        # Uppdatera spelare från Hostens världsbild + mjuk klientprediktion
                        prev_me = players.get(net.client_id)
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
                            pl.drunk_timer = float(pd.get("drunk", 0))
                            if cid == net.client_id and prev_me is not None and not level_changed:
                                err = math.hypot(prev_me.fx - pd["x"], prev_me.fy - pd["y"])
                                if err < 28.0:
                                    pl.fx = prev_me.fx + (pd["x"] - prev_me.fx) * 0.30
                                    pl.fy = prev_me.fy + (pd["y"] - prev_me.fy) * 0.30
                                    pl.rect.topleft = (int(round(pl.fx)), int(round(pl.fy)))
                                    pl.walk_tick = prev_me.walk_tick
                                    if (dx, dy) != (0, 0):
                                        pl.dir = prev_me.dir
                            new_players[cid] = pl
                        players = new_players
                        if len(players) > 1:
                            was_coop = True

                        if net.client_id in players:
                            last_known_score = players[net.client_id].score
                            last_known_level = level
                        elif len(players) > 0:
                            # Jag stupade på Hostens server -> Game Over
                            net.close()
                            frozen = screen.copy()
                            if show_death_overlay(frozen, last_known_score, last_known_level, is_coop=was_coop) == "QUIT":
                                return "QUIT"
                            return show_game_over_screen(last_known_score, last_known_level, play_death_sfx=False, round_num=loop_count + 1, is_coop=was_coop)

                        # Återskapa fiender, generatorer, kulor, boss & miljöobjekt
                        enemies = []
                        for ed in pkt.get("enemies", []):
                            e_hp = ed[4] if len(ed) > 4 else 1
                            en = Enemy(ed[0] - 8, ed[1] - 8, hp=e_hp)
                            en.rect.topleft = (ed[0], ed[1])
                            en.fx = float(en.rect.x)
                            en.fy = float(en.rect.y)
                            en.facing_left = bool(ed[2])
                            en.walk_tick = ed[3]
                            if len(ed) > 5:
                                en.max_hp = ed[5]
                            if len(ed) > 6:
                                en.hit_flash = float(ed[6])
                            if len(ed) > 7:
                                en.fleeing = bool(ed[7])
                            enemies.append(en)

                        bd_state = pkt.get("boss")
                        if bd_state:
                            b_obj = Boss(bd_state[0] + 5, bd_state[1] + 5)
                            b_obj.rect.topleft = (bd_state[0], bd_state[1])
                            b_obj.fx = float(b_obj.rect.x)
                            b_obj.fy = float(b_obj.rect.y)
                            b_obj.hp = bd_state[2]
                            b_obj.max_hp = bd_state[3]
                            b_obj.facing_left = bool(bd_state[4])
                            b_obj.walk_tick = bd_state[5]
                            b_obj.hit_flash = float(bd_state[6])
                            b_obj.windup_timer = float(bd_state[7])
                            b_obj.speech_text = bd_state[8]
                            b_obj.speech_timer = float(bd_state[9])
                            boss = b_obj
                        else:
                            boss = None

                        molotovs = []
                        for md in pkt.get("molotovs", []):
                            m_obj = Molotov(md[0], md[1], md[2], md[3])
                            m_obj.t = float(md[4])
                            m_obj.duration = float(md[5])
                            molotovs.append(m_obj)

                        fire_pools = []
                        for fpd in pkt.get("firePools", []):
                            fp_obj = FirePool(fpd[0], fpd[1], radius=fpd[2], duration=fpd[3], monochrome=bool(fpd[4]))
                            fp_obj.seed = int(fpd[5])
                            fire_pools.append(fp_obj)

                        rolling_barrels = []
                        for rbd in pkt.get("rollingBarrels", []):
                            rb_obj = RollingBarrel(rbd[0], from_left=bool(rbd[1]))
                            rb_obj.fx = float(rbd[2])
                            rb_obj.rect.x = int(round(rb_obj.fx))
                            rb_obj.hp = int(rbd[3])
                            rb_obj.warn_timer = float(rbd[4])
                            rb_obj.roll_phase = float(rbd[5])
                            rolling_barrels.append(rb_obj)

                        if "crates" in pkt:
                            crates = [[pygame.Rect(c[0], c[1], c[2], c[3]), int(c[4])] for c in pkt["crates"]]
                        if "barrels" in pkt:
                            barrels = [[pygame.Rect(b_d[0], b_d[1], b_d[2], b_d[3]), int(b_d[4])] for b_d in pkt["barrels"]]
                        if "spills" in pkt:
                            spills = [pygame.Rect(s[0], s[1], s[2], s[3]) for s in pkt["spills"]]
                        if "whiskies" in pkt:
                            whiskies = [pygame.Rect(w[0], w[1], w[2], w[3]) for w in pkt["whiskies"]]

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
                            if len(fx) >= 3 and fx[2]:
                                hit_sparks.append([fx[0], fx[1], 6, True])
                            else:
                                hit_sparks.append([fx[0], fx[1], 5])

                        coffees = [pygame.Rect(c[0], c[1], 24, 24) for c in pkt.get("coffees", [])]
                        money = [pygame.Rect(m[0], m[1], 26, 26) for m in pkt.get("money", [])]
                        keys_items = [pygame.Rect(k[0], k[1], 26, 26) for k in pkt.get("keys", [])]

                except BlockingIOError:
                    break
                except Exception:
                    break

            # Lokal klientprediktion för direkt respons (60 FPS)
            me_local = players.get(net.client_id)
            if me_local is not None:
                client_walls = walls + water_rects + grate_rects + [cr[0] for cr in crates] + [br[0] for br in barrels] + [gen.rect for gen in generators]
                me_local.move_with_input(dx, dy, client_walls, dt_scale)
            for b in bullets[:]:
                b.update(dt_scale)
                if any(b.rect.colliderect(w) for w in walls):
                    bullets.remove(b)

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
        now_draw_ms = pygame.time.get_ticks()
        water_frame = TILE_WATER_FRAMES[(now_draw_ms // 450) % 2]
        for wr in water_rects:
            screen.blit(water_frame, wr.topleft)
        for bx, by in boats:
            draw_harbor_boat(screen, bx, by, now_draw_ms)
        for sp in spills:
            screen.blit(TILE_SPILL, (sp.x - 4, sp.y - 4))
        for cr_rect, cr_hp in crates:
            if not is_boss_level and level == 3 and cr_rect.topleft == (OFFSET_X + 10 * TILE_SIZE, OFFSET_Y + 9 * TILE_SIZE):
                screen.blit(TILE_STOREROOM_DOOR if cr_hp >= 2 else TILE_STOREROOM_DOOR_CRACKED, cr_rect.topleft)
            else:
                screen.blit(TILE_CRATE if cr_hp >= 2 else TILE_CRATE_CRACKED, cr_rect.topleft)
        for br_rect, br_hp in barrels:
            screen.blit(TILE_BARREL if br_hp >= 2 else TILE_BARREL_CRACKED, br_rect.topleft)

        my_hurt = bool(my_player and my_player.hurt_timer > 0)
        hurt_pulse = my_hurt and ((pygame.time.get_ticks() // 90) % 2 == 0)

        hud_rect = pygame.Rect(OFFSET_X, 10, 20 * TILE_SIZE, 38)
        pygame.draw.rect(screen, (20, 20, 24), hud_rect)
        pygame.draw.rect(screen, WHITE if hurt_pulse else SILVER, hud_rect, 2 if hurt_pulse else 1)

        lvl_name = get_level_name(level)
        round_num = loop_count + 1
        round_prefix = f"R{round_num} " if round_num >= 2 else ""
        my_drunk = bool(my_player and my_player.drunk_timer > 0)
        if p2_has_joined_run:
            kv_short = f"{round_prefix}BOSS" if is_boss_level else f"{round_prefix}KV.{level}"
            kv_txt = hud_font.render(kv_short, True, SILVER)
            p1_obj = players.get(net.client_id)
            p2_obj = players.get("local_p2")
            p1_str = f"P1:{int(p1_obj.health)} ${p1_obj.score}" if p1_obj else f"P1:UTSL. ${saved_local_scores.get(net.client_id, 0)}"
            p2_str = f"P2:{int(p2_obj.health)} ${p2_obj.score}" if p2_obj else f"P2:UTSL. ${saved_local_scores.get('local_p2', 0)}"
            p1_col = (WHITE if (p1_obj.health >= 100 or (pulse_timer // 12) % 2 == 0) else MID_GRAY) if p1_obj else MID_GRAY
            p2_col = (WHITE if (p2_obj.health >= 100 or (pulse_timer // 12) % 2 == 0) else MID_GRAY) if p2_obj else MID_GRAY
            p1_txt = hud_font.render(p1_str, True, p1_col)
            p2_txt = hud_font.render(p2_str, True, p2_col)
            key_str = "NYCKEL:JA" if has_key else "NYCKEL:NEJ"
            key_txt = hud_font.render(key_str, True, WHITE if has_key else MID_GRAY)
            screen.blit(kv_txt, (hud_rect.left + 10, 21))
            screen.blit(key_txt, (hud_rect.right - key_txt.get_width() - 10, 21))
            mid_left = hud_rect.left + 10 + kv_txt.get_width() + 18
            mid_right = hud_rect.right - key_txt.get_width() - 10 - 18
            avail_w = max(40, mid_right - mid_left)
            gap_w = max(12, avail_w - p1_txt.get_width() - p2_txt.get_width())
            p1_x = mid_left + gap_w // 3
            p2_x = p1_x + p1_txt.get_width() + gap_w // 3
            screen.blit(p1_txt, (p1_x, 21))
            screen.blit(p2_txt, (p2_x, 21))
        else:
            hud_left_str = f"{round_prefix}BARON BRÄNNVIN" if is_boss_level else f"{round_prefix}KV.{level} {lvl_name}"
            kv_txt = hud_font.render(hud_left_str, True, SILVER)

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

            drunk_txt = None
            drunk_x = liv_x
            if my_drunk:
                d_col = BLACK if (pulse_timer // 10) % 2 == 0 else WHITE
                drunk_txt = hud_font.render("BERUSAD", True, d_col)
                drunk_x = liv_x - drunk_txt.get_width() - 18

            left_limit = drunk_x - 10 if my_drunk else liv_x - 12
            if hud_rect.left + 10 + kv_txt.get_width() > left_limit:
                kv_txt = hud_font.render(f"{round_prefix}BOSS" if is_boss_level else f"{round_prefix}KV.{level}", True, SILVER)

            screen.blit(kv_txt, (hud_rect.left + 10, 21))
            if my_drunk and drunk_txt is not None:
                if (pulse_timer // 10) % 2 == 0:
                    pygame.draw.rect(screen, SILVER, (drunk_x - 5, 17, drunk_txt.get_width() + 10, drunk_txt.get_height() + 6))
                screen.blit(drunk_txt, (drunk_x, 21))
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

        for fp in fire_pools:
            fp.draw(screen)
        for s_idx, (sx, sy) in enumerate(steam_vents):
            draw_steam_puff(screen, sx, sy, now_draw_ms, seed=s_idx)
        for c in coffees:
            screen.blit(SPRITE_COFFEE, c.topleft)
        for wk in whiskies:
            screen.blit(SPRITE_WHISKY, wk.topleft)
        for m in money:
            screen.blit(SPRITE_MONEY, m.topleft)
        for k in keys_items:
            screen.blit(SPRITE_KEY, k.topleft)

        for g in generators:
            g.draw(screen)
        for e in enemies:
            e.draw(screen)
        if boss is not None:
            boss.draw(screen)
            boss.draw_speech_bubble(screen)
        for mol in molotovs:
            mol.draw(screen)
        for rb in rolling_barrels:
            rb.draw(screen, now_draw_ms)
        for b in bullets:
            b.draw(screen)
        for sp in hit_sparks[:]:
            sx, sy, ttl = sp[0], sp[1], sp[2]
            is_fire = len(sp) > 3 and sp[3]
            r = (6 - ttl) * 2
            c_cross = FIRE_YELLOW if is_fire else WHITE
            c_ring = FIRE_ORANGE if is_fire else SILVER
            pygame.draw.line(screen, c_cross, (sx - r, sy - r), (sx + r, sy + r), 2)
            pygame.draw.line(screen, c_cross, (sx - r, sy + r), (sx + r, sy - r), 2)
            pygame.draw.circle(screen, c_ring, (sx, sy), max(1, r // 2), 2 if is_fire else 1)
            sp[2] -= 1
            if sp[2] <= 0:
                hit_sparks.remove(sp)

        for cid, p in players.items():
            p.draw(screen, is_local=(cid == net.client_id), show_tag=(len(players) > 1 or was_coop))
            if p.drunk_timer > 0:
                wob_x = int(math.sin(now_draw_ms * 0.018) * 3)
                hick_s = hud_font.render("*HICK!*", True, WHITE)
                bw, bh = hick_s.get_width() + 10, hick_s.get_height() + 6
                bx = max(OFFSET_X + 2, min(OFFSET_X + 20 * TILE_SIZE - bw - 2, p.rect.centerx - bw // 2 + wob_x))
                by = max(OFFSET_Y + 2, p.rect.top - bh - 6)
                b_rect = pygame.Rect(bx, by, bw, bh)
                pygame.draw.rect(screen, BLACK, b_rect)
                pygame.draw.rect(screen, WHITE, b_rect, 1)
                pygame.draw.polygon(screen, BLACK, [(bx + bw // 2 - 3, by + bh), (bx + bw // 2 + 3, by + bh), (bx + bw // 2, by + bh + 4)])
                pygame.draw.line(screen, WHITE, (bx + bw // 2 - 3, by + bh), (bx + bw // 2, by + bh + 4), 1)
                pygame.draw.line(screen, WHITE, (bx + bw // 2 + 3, by + bh), (bx + bw // 2, by + bh + 4), 1)
                screen.blit(hick_s, (bx + 5, by + 3))

        if not is_boss_level and level == 1:
            draw_alley_overhead_wires(screen)
        if not is_boss_level and level in (1, 4):
            draw_alley_rain(screen, now_draw_ms)

        for fx_x, fx_y, fx_txt, _ in floating_texts:
            sh = hud_font.render(fx_txt, True, BLACK)
            fg = hud_font.render(fx_txt, True, WHITE)
            tx = int(fx_x) - fg.get_width() // 2
            ty = int(fx_y) - fg.get_height() // 2
            screen.blit(sh, (tx + 1, ty + 1))
            screen.blit(fg, (tx, ty))

        if my_drunk:
            wob = int(math.sin(now_draw_ms * 0.02) * 3)
            pf_rect = pygame.Rect(OFFSET_X + wob, OFFSET_Y, 20 * TILE_SIZE, 15 * TILE_SIZE)
            pygame.draw.rect(screen, SILVER, pf_rect, 2)
            pygame.draw.rect(screen, DARK_GRAY, pf_rect.inflate(-6, -6), 1)

        if my_hurt:
            screen.blit(HURT_VIGNETTE_STRONG if hurt_pulse else HURT_VIGNETTE_SOFT, (0, 0))

        if boss is not None:
            bar_w = 480
            bar_h = 18
            bar_x = WIDTH // 2 - bar_w // 2
            bar_y = HEIGHT - 32
            b_lbl = hud_font.render("BARON BRÄNNVIN", True, WHITE)
            screen.blit(b_lbl, (WIDTH // 2 - b_lbl.get_width() // 2, bar_y - 20))
            bar_rect = pygame.Rect(bar_x, bar_y, bar_w, bar_h)
            pygame.draw.rect(screen, (18, 18, 22), bar_rect)
            fill_w = max(0, int((bar_w - 4) * max(0.0, boss.hp) / max(1, boss.max_hp)))
            if fill_w > 0:
                fill_col = SILVER if boss.hit_flash > 0 else WHITE
                pygame.draw.rect(screen, fill_col, (bar_x + 2, bar_y + 2, fill_w, bar_h - 4))
            for pct in (0.75, 0.50, 0.25, 0.10):
                tx = bar_x + int(bar_w * pct)
                pygame.draw.line(screen, BLACK, (tx, bar_y + 2), (tx, bar_y + bar_h - 3), 1)
            pygame.draw.rect(screen, SILVER, bar_rect, 2)

        if level_banner_timer > 0:
            level_banner_timer -= 1
            banner = render_deco_text(banner_text, banner_font, WHITE, letter_spacing=5)
            if banner.get_width() > WIDTH - 90:
                banner = render_deco_text(banner_text, sub_font, WHITE, letter_spacing=2)
            if banner_subtitle:
                sub_s = hud_font.render(banner_subtitle, True, SILVER)
                box_w = max(banner.get_width(), sub_s.get_width()) + 50
                bg = pygame.Rect(WIDTH // 2 - box_w // 2, HEIGHT // 2 - 40, box_w, 80)
                pygame.draw.rect(screen, BLACK, bg)
                pygame.draw.rect(screen, SILVER, bg, 2)
                screen.blit(banner, (WIDTH // 2 - banner.get_width() // 2, bg.top + 14))
                screen.blit(sub_s, (WIDTH // 2 - sub_s.get_width() // 2, bg.bottom - sub_s.get_height() - 12))
            else:
                bg = pygame.Rect(WIDTH // 2 - banner.get_width() // 2 - 25, HEIGHT // 2 - 30, banner.get_width() + 50, 60)
                pygame.draw.rect(screen, BLACK, bg)
                pygame.draw.rect(screen, SILVER, bg, 2)
                screen.blit(banner, (WIDTH // 2 - banner.get_width() // 2, HEIGHT // 2 - banner.get_height() // 2))

        if shake_timer > 0:
            shake_timer = max(0.0, shake_timer - dt_scale)
            mag = max(1, int(round(shake_mag)))
            sx = random.randint(-mag, mag)
            sy = random.randint(-mag, mag)
            shake_buf.blit(screen, (0, 0))
            screen.fill(BLACK)
            screen.blit(shake_buf, (sx, sy))
        else:
            shake_mag = 0.0

        draw_film_grain(screen)
        present_frame()

def main():
    client_id = str(uuid.uuid4())
    player_name = get_local_player_name(client_id)
    sfx.start_music(volume=0.34)
    pick_next_marquee_tagline()

    while True:
        choice = show_splash_screen()
        if choice == "QUIT":
            break

        elif choice == "HOST":
            if arcade_joys.last_confirm_slot == 1:
                arcade_joys.make_slot_primary(1)
            net = LanSessionManager(client_id, player_name)
            if net.start_as_host():
                res = play_game(net, start_boss=START_BOSS)
                if res == "QUIT":
                    break
                pick_next_marquee_tagline()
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
                pick_next_marquee_tagline()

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
