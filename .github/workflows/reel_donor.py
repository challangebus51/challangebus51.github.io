"""
reel_donor.py  v5  -  Studio-Grade "Day N/30 + Top Supporters" Cartoon Reel (9:16, 1080x1920)

Run:      python reel_donor.py
Options:  --data data.json  --out latest_reel.mp4  --top 7  --no-voice  --no-state
Reads:    data.json  (collected, goal, day, total_days, url, top_20 / supporters / donors)
Makes:    latest_reel.mp4, donor_thumb.jpg, donor_state.json
Needs:    numpy pillow ffmpeg  (+ edge-tts for voice, + qrcode[pil] for real QR or qr.png)
Env:      REEL_VOICE, REEL_URL, REEL_TOP_N, REEL_REQUIRE_VOICE=1
"""
import os, re, sys, json, math, wave, time, random, asyncio, argparse, datetime, hashlib, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100
HOLD = 0.75
VOICE = os.environ.get("REEL_VOICE", "hi-IN-MadhurNeural")
STATE_FILE = "donor_state.json"
INK = (24, 24, 40)
GOLD = (250, 204, 21)
GOLD_DARK = (212, 152, 10)
GREEN = (30, 168, 86)
CORAL = (248, 84, 96)
CAP_Y_BIG, CAP_Y_BOARD = 858, 1322
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

# wall_top, wall_bot, floor, floor_line, curtain, rug_rings, accent
PALETTES = [
    ((248, 236, 214), (234, 216, 186), (176, 94, 60), (144, 70, 42), (196, 44, 56),
     ((206, 48, 48), (248, 152, 44), (250, 216, 64), (62, 32, 34)), (255, 160, 40)),
    ((216, 242, 234), (192, 226, 218), (82, 122, 160), (58, 94, 132), (44, 108, 174),
     ((42, 114, 192), (92, 192, 222), (250, 216, 64), (26, 52, 92)), (56, 186, 240)),
    ((238, 226, 248), (220, 202, 238), (122, 76, 124), (94, 54, 98), (146, 54, 148),
     ((152, 62, 172), (242, 122, 182), (250, 216, 64), (62, 26, 74)), (226, 104, 202)),
    ((252, 230, 216), (240, 208, 188), (58, 128, 120), (38, 98, 92), (218, 82, 54),
     ((232, 92, 62), (250, 172, 62), (252, 232, 124), (30, 72, 66)), (244, 116, 72)),
    ((228, 236, 252), (206, 218, 244), (112, 86, 68), (86, 64, 48), (54, 86, 176),
     ((62, 102, 204), (116, 164, 246), (250, 216, 64), (36, 54, 110)), (96, 150, 255)),
    ((246, 238, 224), (230, 216, 196), (92, 116, 86), (68, 90, 64), (178, 66, 74),
     ((54, 140, 96), (112, 194, 126), (250, 216, 64), (38, 64, 48)), (74, 190, 124)),
]

AV = [
    (218, 52, 60), (46, 130, 218), (38, 172, 94), (236, 148, 28),
    (142, 72, 196), (28, 162, 172), (224, 88, 144), (92, 92, 204), (202, 118, 58),
]

# ================================================================== helpers
_FONTS = {}
def font(sz):
    sz = max(8, int(sz))
    if sz not in _FONTS:
        f = None
        for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                  "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                  "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"):
            if os.path.exists(p):
                try:
                    f = ImageFont.truetype(p, sz)
                    break
                except Exception:
                    pass
        _FONTS[sz] = f or ImageFont.load_default()
    return _FONTS[sz]

def tw(d, txt, f, stroke=0):
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    return bb[2] - bb[0]

def ctext(d, cx, y, txt, f, fill, stroke=0, sfill=INK, shadow=False):
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    x = cx - (bb[2] - bb[0]) // 2 - bb[0]
    if shadow:
        d.text((x, y + 6), txt, font=f, fill=(0, 0, 0, 95), stroke_width=stroke, stroke_fill=(0, 0, 0, 95))
    d.text((x, y), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)

def fit(d, txt, f, maxw):
    maxw = max(50, int(maxw))
    if tw(d, txt, f) <= maxw:
        return txt
    while len(txt) > 3 and tw(d, txt + ".", f) > maxw:
        txt = txt[:-1].rstrip()
    return txt + "."

def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)

def lerp(a, b, k):
    return a + (b - a) * k

def ease(x):
    x = clamp(x)
    return 1.0 - (1.0 - x) ** 3

def back(x):
    x = clamp(x)
    c = 1.70158
    return 1.0 + (c + 1.0) * (x - 1.0) ** 3 + c * (x - 1.0) ** 2

def pill(d, cx, y, txt, f, fg, bg, pad=24, h=48, shadow=True):
    bb = d.textbbox((0, 0), txt, font=f)
    tw_, th_ = bb[2] - bb[0], bb[3] - bb[1]
    w = max(h, tw_ + pad * 2)
    rad = h // 2
    if shadow:
        d.rounded_rectangle([cx - w // 2, y + 5, cx + w // 2, y + h + 5], radius=rad, fill=(0, 0, 0, 72))
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=rad, fill=bg, outline=INK, width=4)
    d.text((cx - tw_ // 2 - bb[0], y + (h - th_) // 2 - bb[1]), txt, font=f, fill=fg)

def draw_crown(d, cx, cy, sc=1.0, fill=GOLD):
    pts = [
        (cx - 22 * sc, cy + 12 * sc),
        (cx - 26 * sc, cy - 10 * sc),
        (cx - 10 * sc, cy + 2 * sc),
        (cx, cy - 16 * sc),
        (cx + 10 * sc, cy + 2 * sc),
        (cx + 26 * sc, cy - 10 * sc),
        (cx + 22 * sc, cy + 12 * sc),
    ]
    d.polygon(pts, fill=fill, outline=INK)
    d.line(pts + [pts[0]], fill=INK, width=max(2, int(3 * sc)))
    for bx, by in ((cx - 26 * sc, cy - 12 * sc), (cx, cy - 18 * sc), (cx + 26 * sc, cy - 12 * sc)):
        r = max(2, 4 * sc)
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 242, 160), outline=INK, width=2)

def draw_coin(d, cx, cy, r, spin=1.0, alpha=220):
    rx = max(3, int(r * (0.35 + 0.65 * abs(spin))))
    ry = int(r)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(250, 204, 21, alpha), outline=(26, 26, 42, alpha), width=3)
    if rx > 10:
        d.ellipse([cx - rx + 5, cy - ry + 5, cx + rx - 5, cy + ry - 5], outline=(255, 245, 175, alpha), width=2)
        if rx > 15:
            ctext(d, int(cx), int(cy - ry * 0.55), "Rs", font(max(12, int(r * 0.72))), (130, 82, 8, alpha))

def draw_speech_tag(d, cx, cy, txt, bg=GOLD, fg=INK, sc=1.0):
    if sc <= 0.05:
        return
    f = font(max(12, int(26 * sc)))
    bb = d.textbbox((0, 0), txt, font=f)
    tw_, th_ = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(18 * sc), int(10 * sc)
    w, h = tw_ + pad_x * 2, th_ + pad_y * 2
    x0, y0 = int(cx - w // 2), int(cy - h // 2)
    rad = max(6, min(18, h // 2))
    d.rounded_rectangle([x0 + 3, y0 + 5, x0 + w + 3, y0 + h + 5], radius=rad, fill=(0, 0, 0, 65))
    d.polygon([(x0 + 18, y0 + h - 4), (x0 + 8, y0 + h + int(14 * sc)), (x0 + 36, y0 + h - 4)], fill=bg, outline=INK)
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=rad, fill=bg, outline=INK, width=max(2, int(4 * sc)))
    d.text((x0 + pad_x - bb[0], y0 + pad_y - bb[1]), txt, font=f, fill=fg)

def parse_int(val, default=0):
    """Safely parse ints, floats, and strings like 'Rs. 1,500', '₹2,500.50', '+500'."""
    if isinstance(val, bool) or val is None:
        return default
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        m = re.search(r"\d[\d,]*(?:\.\d+)?", val)
        if m:
            try:
                return int(float(m.group(0).replace(",", "")))
            except Exception:
                return default
    return default

def clean_name(val):
    s = "".join(ch for ch in str(val or "") if 32 <= ord(ch) <= 0xFFFF)
    s = re.sub(r"\s+", " ", s).lstrip("@").strip()
    return s or "Supporter"

def today_ist():
    return datetime.datetime.now(IST).date()

# ================================================================== data + state
def read_json(p):
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def load_data(path, top_n):
    s = {
        "day": 1, "total": 30, "col": 0, "goal": 30000,
        "url": os.environ.get("REEL_URL", "challangebus51.github.io"),
        "donors": [], "all": [], "base_col": None, "base_names": None,
        "delta": 0, "new": set(), "crossed": [],
    }
    start = datetime.date(2026, 12, 9)
    d = read_json(path) if path and os.path.exists(path) else None
    if isinstance(d, dict):
        if isinstance(d.get("start_date"), str):
            try:
                start = datetime.date.fromisoformat(d["start_date"][:10])
            except Exception:
                pass
        for k in ("collected", "total_amount", "raised", "amount"):
            if d.get(k) is not None:
                s["col"] = max(0, parse_int(d.get(k), 0))
                break
        for k in ("goal", "target"):
            g = parse_int(d.get(k), 0)
            if g > 0:
                s["goal"] = g
                break
        td = parse_int(d.get("total_days"), 0)
        if td > 0:
            s["total"] = td
        if isinstance(d.get("url"), str) and d["url"].strip():
            s["url"] = d["url"].strip()
        day_raw = parse_int(d.get("day"), 0)
        day = day_raw if day_raw > 0 else (today_ist() - start).days + 1
        raw = d.get("top_20") or d.get("supporters") or d.get("donors") or []
        merged = {}
        order = []
        for it in raw if isinstance(raw, list) else []:
            try:
                if isinstance(it, dict):
                    nm = clean_name(it.get("name") or it.get("handle") or "Supporter")
                    am = max(0, parse_int(it.get("amount") if it.get("amount") is not None else it.get("total"), 0))
                elif isinstance(it, str) and it.strip():
                    nm, am = clean_name(it), 0
                else:
                    continue
                key = nm.lower()
                if key in merged:
                    merged[key] = (merged[key][0], merged[key][1] + am)
                else:
                    merged[key] = (nm, am)
                    order.append(key)
            except Exception:
                continue
        s["all"] = [merged[k] for k in order]
        if s["col"] == 0:
            s["col"] = sum(a for _, a in s["all"])
    else:
        day = (today_ist() - start).days + 1
        if path and not os.path.exists(path):
            print(f"NOTE: {path} nahi mili, defaults use ho rahe hain.")
    s["day"] = max(1, min(s["total"], day))
    s["all"].sort(key=lambda x: -x[1])
    s["donors"] = s["all"][:top_n]

    st = read_json(STATE_FILE)
    if isinstance(st, dict):
        if st.get("day") == s["day"] and st.get("base_col") is not None:
            s["base_col"] = parse_int(st.get("base_col"), 0)
            s["base_names"] = set(st.get("base_names") or [])
        elif isinstance(st.get("day"), int) and st["day"] < s["day"]:
            s["base_col"] = parse_int(st.get("collected"), 0)
            s["base_names"] = set((st.get("donors") or {}).keys())
    if s["base_col"] is not None:
        s["delta"] = max(0, s["col"] - s["base_col"])
        base_low = {x.lower() for x in s["base_names"]}
        s["new"] = {n for n, _ in s["donors"] if n.lower() not in base_low}
        p0 = 100.0 * s["base_col"] / float(max(1, s["goal"]))
        p1 = 100.0 * s["col"] / float(max(1, s["goal"]))
        s["crossed"] = [m for m in (25, 50, 75, 100) if p0 < m <= p1]
    return s

def save_state(s):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "day": s["day"],
                "collected": s["col"],
                "donors": {n: a for n, a in s["all"]},
                "base_col": s["base_col"],
                "base_names": sorted(s["base_names"] or []),
            }, f, indent=2)
    except Exception as e:
        print("state note:", e)

# ================================================================== QR
def make_qr(url, size=300):
    if os.path.exists("qr.png"):
        im = Image.open("qr.png").convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.paste(im, (0, 0), im)
        return bg.convert("RGB").resize((size, size), Image.NEAREST)
    try:
        import qrcode
        q = qrcode.QRCode(border=1, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(url if url.startswith("http") else "https://" + url)
        q.make(fit=True)
        return q.make_image(fill_color="black", back_color="white").convert("RGB").resize((size, size), Image.NEAREST)
    except Exception as e:
        print(f"WARN: qrcode lib nahi mili ({e}) -> placeholder QR (SCAN NAHI HOGA). `pip install qrcode[pil]` ya qr.png rakho.")
        rnd = random.Random(int(hashlib.md5(url.encode()).hexdigest()[:8], 16))
        n = 25
        im = Image.new("RGB", (n, n), "white")
        px = im.load()
        for y in range(n):
            for x in range(n):
                px[x, y] = (0, 0, 0) if rnd.random() < 0.5 else (255, 255, 255)
        for ox, oy in ((0, 0), (n - 7, 0), (0, n - 7)):
            for y in range(7):
                for x in range(7):
                    on = x in (0, 6) or y in (0, 6) or (2 <= x <= 4 and 2 <= y <= 4)
                    px[ox + x, oy + y] = (0, 0, 0) if on else (255, 255, 255)
        return im.resize((size, size), Image.NEAREST)
  # ================================================================== script (voice)
HOOKS = [
    "Dosto, Day {d} ka live update aa gaya!",
    "Namaste dosto, Day {d} par pahunch gaye hain!",
    "Aaj hai Day {d}, chalo dekhte hain kitna support mila!",
    "Day {d} live report! Dekho aaj ka score kahan pahuncha!",
    "Dosto, Day {d} shuru! Aap sabka pyaar kamaal hai!",
    "Mission ka Day {d} aa gaya, seedha score check karte hain!",
]

OUTROS = [
    "Aap bhi sirf ek rupaye se live wall par apna naam la sakte ho. QR scan karo, aur ek dost ko share karo!",
    "Bas ek rupaye se aapka naam bhi kal is board par chamak sakta hai. QR scan karo ya bio link check karo!",
    "Agla naam aapka ho sakta hai, sirf ek rupaye se! Abhi QR scan karo aur reel share karna mat bhoolna!",
]

def build_script(s):
    d, tot, col, goal, don, delta = s["day"], s["total"], s["col"], s["goal"], s["donors"], s["delta"]
    n = len(don)
    left = max(0, tot - d)
    hook = HOOKS[(d - 1) % len(HOOKS)].format(d=d)

    if col == 0 and n == 0:
        intro = f"{hook} Abhi tak board bilkul khali hai, par number one spot aapka ho sakta hai!"
    else:
        if col >= goal:
            intro = f"{hook} Kamaal ho gaya, {col} rupaye jama ho chuke hain, goal poora paar!"
        else:
            intro = f"{hook} Ab tak {col} rupaye jama hue hain, {goal} ke goal mein se."
        if delta > 0:
            intro += f" Kal se {delta} rupaye zyada!"
        if len(s["new"]) == 1:
            intro += " Aaj ek naya supporter bhi juda hai!"
        elif len(s["new"]) > 1:
            intro += f" Aaj {len(s['new'])} naye supporters jude hain!"
        if s["crossed"]:
            intro += f" Aur {s['crossed'][-1]} percent milestone poora ho gaya!"
        elif 0 < left <= 5 and col < goal:
            intro += f" Sirf {left} din baaki hain!"

    board = [{"text": "Ye rahe ab tak ke top supporters."}] if n else [
        {"text": "Abhi list khali hai, pehla naam aapka ho sakta hai!"}
    ]
    for i in range(min(3, n)):
        nm, am = don[i]
        if i == 0:
            line = f"Number 1 par hain {nm}, {am} rupaye ke saath!" if am else f"Number 1 par hain {nm}!"
        else:
            line = f"Number {i + 1}, {nm}, {am} rupaye." if am else f"Number {i + 1}, {nm}."
        board.append({"text": line, "row": i})
    if n > 3:
        board.append({"text": "Aur baaki sab supporters ka dil se shukriya!", "rest": list(range(3, n))})
    elif n:
        board.append({"text": "Aap sabka dil se shukriya!"})

    outro = OUTROS[(d - 1) % len(OUTROS)]
    return [
        {"key": "intro", "clips": [{"text": intro}], "min": 4.8},
        {"key": "board", "clips": board, "min": 3.4},
        {"key": "outro", "clips": [{"text": outro}], "min": 4.8},
    ]

def speak_text(t):
    t = re.sub(r"\blive\b", "laiv", t, flags=re.I)
    t = re.sub(r"\bQR\b", "kyu aar", t)
    t = re.sub(r"\bbio\b", "baayo", t, flags=re.I)
    t = re.sub(r"\bpercent\b", "pursent", t, flags=re.I)
    t = re.sub(r"\bmilestone\b", "maailston", t, flags=re.I)
    t = re.sub(r"(\d),(\d)", r"\1\2", t)
    return t

# ================================================================== TTS
async def _tts(text, mp3, voice_name):
    import edge_tts
    kw = dict(voice=voice_name, rate="+8%", pitch="+0Hz")
    try:
        c = edge_tts.Communicate(text, boundary="WordBoundary", **kw)
    except TypeError:
        c = edge_tts.Communicate(text, **kw)
    ev = []
    with open(mp3, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                st = ch["offset"] / 1e7
                ev.append({"w": ch["text"], "s": st, "e": st + max(0.1, ch["duration"] / 1e7)})
    if not os.path.exists(mp3) or os.path.getsize(mp3) < 800:
        raise RuntimeError("empty tts audio")
    return ev

VOICE_ON = True
def voice_clip(text, tag):
    """-> (float32 mono @SR, word events). Retries with Indian fallback voices."""
    if VOICE_ON:
        mp3, wav = f"tmp_d_{tag}.mp3", f"tmp_d_{tag}.wav"
        voices = [VOICE, VOICE, "hi-IN-SwaraNeural", "en-IN-PrabhatNeural"]
        last = None
        for attempt, v_name in enumerate(voices):
            try:
                ev = asyncio.run(_tts(speak_text(text), mp3, v_name))
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ar", str(SR), "-ac", "1", wav],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                with wave.open(wav, "rb") as wf:
                    sig = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                if len(sig) == 0:
                    raise RuntimeError("empty decoded wav")
                rms = float(np.sqrt(np.mean(sig ** 2)))
                if rms > 1e-4:
                    gain = min(0.20 / rms, 0.92 / max(float(np.max(np.abs(sig))), 1e-4))
                    sig = np.tanh(sig * gain * 1.05) * 0.92
                return sig.astype(np.float32), ev
            except Exception as e:
                last = e
                print(f"TTS attempt {attempt + 1} ({v_name}) failed: {str(e)[:80]}")
                time.sleep(1.2 * (attempt + 1))
        if os.environ.get("REEL_REQUIRE_VOICE") == "1" or os.environ.get("CI") == "true":
            raise RuntimeError(f"Voice generate nahi hui (CI mode): {last}")
        print("WARN: silent voice fallback")
    return np.zeros(int(0.32 * max(1, len(text.split())) * SR), dtype=np.float32), []

def display_tokens(text):
    out = []
    for tk in str(text).split():
        tk = re.sub(r"^[^\w@]+|[^\w]+$", "", tk)
        if tk:
            out.append(tk)
    return out

def align_words(disp, ev, t0, dur, sig):
    if not disp:
        return []
    if len(ev) >= 2:
        xs, ys, cum = [], [], 0.0
        for w in ev:
            L = float(max(1, len(w["w"])))
            xs += [cum, cum + L]
            ys += [w["s"], w["e"]]
            cum += L + 0.5
        tot = cum - 0.5
    else:
        nz = np.where(np.abs(sig) > 0.02)[0]
        s0, s1 = (nz[0] / SR, nz[-1] / SR) if len(nz) else (0.05, max(0.5, dur - 0.1))
        xs, ys, tot = [0.0, 1.0], [s0, s1], 1.0
    dl = [float(max(1, len(x))) for x in disp]
    sc = tot / (sum(dl) + 0.5 * (len(disp) - 1))
    pos = 0.0
    out = []
    for tk, L in zip(disp, dl):
        a = float(np.interp(pos * sc, xs, ys))
        b = float(np.interp((pos + L) * sc, xs, ys))
        out.append({"w": tk, "s": t0 + a, "e": t0 + max(b, a + 0.08)})
        pos += L + 0.5
    return out

def build_timeline(s):
    scenes = build_script(s)
    n = len(s["donors"])
    row_times = [0.0] * max(1, n)
    t, pieces, words, bounds, tag = 0.0, [], [], [], 0
    for sc in scenes:
        t0 = t
        last_row = t0
        for clip in sc["clips"]:
            sig, ev = voice_clip(clip["text"], tag)
            tag += 1
            dur = len(sig) / SR
            pieces.append((t, sig))
            words += align_words(display_tokens(clip["text"]), ev, t, dur, sig)
            if "row" in clip:
                row_times[clip["row"]] = t + 0.12
                last_row = max(last_row, t + 0.12)
            for j, r in enumerate(clip.get("rest", [])):
                row_times[r] = t + 0.30 + 0.42 * j
                last_row = max(last_row, row_times[r])
            t += dur + 0.13
        end = max(t + 0.25, t0 + sc["min"], last_row + 1.35 if sc["key"] == "board" else 0)
        bounds.append((t0, end, sc["key"]))
        t = end
    bounds[-1] = (bounds[-1][0], bounds[-1][1] + HOLD, "outro")
    total = bounds[-1][1]
    nf = int(math.ceil(total * FPS))
    exact_n = int(round(nf * (SR / float(FPS))))
    voice = np.zeros(exact_n, dtype=np.float32)
    for st, sig in pieces:
        a = int(st * SR)
        if a < exact_n:
            voice[a:a + len(sig)] += sig[:max(0, exact_n - a)]
    return bounds, words, voice, nf / float(FPS), row_times

# ================================================================== audio mix
def smooth_abs(x, win):
    c = np.cumsum(np.insert(np.abs(x), 0, 0.0))
    out = (c[win:] - c[:-win]) / win
    left = win // 2
    return np.pad(out, (left, len(x) - len(out) - left), mode="edge")

def mix_audio(s, bounds, voice, total, row_times):
    n = len(voice)
    t = np.arange(n, dtype=np.float32) / SR
    prog = [
        (110.0, 220.0, 261.63, 329.63, 440.0),
        (87.31, 174.61, 220.0, 261.63, 349.23),
        (130.81, 261.63, 329.63, 392.0, 523.25),
        (98.0, 196.0, 246.94, 293.66, 392.0),
    ]
    st = (t // 2.0).astype(int) % 4
    def ph(k):
        return 2.0 * np.pi * np.cumsum(np.choose(st, [p[k] for p in prog])) / SR

    swell = np.sin(np.pi * ((t % 2.0) / 2.0)) ** 0.42
    bass = np.sin(ph(0)) * 0.28 * (0.68 + 0.32 * np.exp(-((t * 2.0) % 1.0) * 6.5))
    pad = (np.sin(ph(1)) * 0.30 + np.sin(ph(2)) * 0.24 + np.sin(ph(3)) * 0.18) * swell
    pl_env = np.exp(-((t * 2.25) % 0.5) * 14.0)
    pluck = (np.sin(ph(4)) * 0.55 + np.sin(ph(3)) * 0.45) * pl_env * 0.16

    bp = (t * 2.25) % 1.0
    kick = np.sin(2.0 * np.pi * (98.0 * np.exp(-bp * 15.0)) * t) * np.exp(-bp * 11.5)

    rng = np.random.default_rng(7 + s["day"])
    hp = (t * 4.5) % 1.0
    hat = rng.standard_normal(n).astype(np.float32)
    hat = (hat - np.concatenate([[0.0], hat[:-1]])) * np.exp(-hp * 26.0) * 0.015

    bgm = (0.044 * pad + 0.042 * bass + 0.036 * pluck + 0.050 * kick + hat).astype(np.float32)
    env = smooth_abs(voice, int(0.11 * SR))
    duck = np.clip(1.20 - env * 15.0, 0.34, 1.20)
    mix = bgm * duck + voice * 1.10

    def add(sig, at):
        a = int(at * SR)
        if a < 0 or a >= n:
            return
        b = min(n, a + len(sig))
        mix[a:b] += sig[:b - a]

    L_pop = int(0.14 * SR)
    xp = np.arange(L_pop, dtype=np.float32) / SR
    add(np.sin(2.0 * np.pi * (380.0 + 420.0 * xp / 0.14) * xp) * np.exp(-xp * 26.0) * 0.15, 0.10)

    for a, b, k in bounds[1:]:
        L = int(0.34 * SR)
        x = np.linspace(0.0, 1.0, L, dtype=np.float32)
        nz = rng.standard_normal(L).astype(np.float32)
        nz = nz - np.concatenate([[0.0], nz[:-1]]) * 0.88
        add(nz * (np.sin(np.pi * x) ** 2) * 0.075, a - 0.28)

    for i, rt in enumerate(row_times[:len(s["donors"])]):
        if i == 0:
            for j, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
                L = int(0.42 * SR)
                x = np.arange(L, dtype=np.float32) / SR
                add(np.sin(2.0 * np.pi * f * x) * np.exp(-x * 8.5) * 0.17, rt + j * 0.045)
        elif i < 3:
            L = int(0.36 * SR)
            x = np.arange(L, dtype=np.float32) / SR
            ding = (np.sin(2.0 * np.pi * 1318.5 * x) + 0.65 * np.sin(2.0 * np.pi * 1760.0 * np.maximum(0.0, x - 0.05)) * (x > 0.05))
            add(ding * np.exp(-x * 9.5) * 0.19, rt)
        else:
            L = int(0.16 * SR)
            x = np.arange(L, dtype=np.float32) / SR
            add(np.sin(2.0 * np.pi * (784.0 + i * 35.0) * x) * np.exp(-x * 18.0) * 0.14, rt)

    if s["crossed"]:
        for j, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
            L = int(0.55 * SR)
            x = np.arange(L, dtype=np.float32) / SR
            add(np.sin(2.0 * np.pi * f * x) * np.exp(-x * 4.5) * 0.18, 0.32 + 0.10 * j)

    fi = min(n, int(0.06 * SR))
    if fi > 0:
        mix[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    fo = min(n, int((HOLD + 0.5) * SR))
    if fo > 0:
        mix[-fo:] *= (np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.6)

    mix = np.tanh(mix * 1.08) * 0.94

    with wave.open("tmp_d_final.wav", "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.int16(np.clip(mix, -1.0, 1.0) * 32767).tobytes())

    spf = SR // FPS
    nf = int(round(total * FPS))
    return [
        min(1.0, float(np.sqrt(np.mean(voice[i * spf:(i + 1) * spf] ** 2))) * 6.5)
        if i * spf < n and len(voice[i * spf:(i + 1) * spf]) else 0.0
        for i in range(nf)
  ]
  # ================================================================== art
def static_room(pal, day_num):
    wall, wall_lo, floor, fline, curt, rug, acc = pal
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    y_norm = np.linspace(0.0, 1.0, 1380, dtype=np.float32)[:, None]
    for c in range(3):
        arr[:1380, :, c] = np.clip(wall[c] * (1.0 - y_norm) + wall_lo[c] * y_norm, 0, 255).astype(np.uint8)
    arr[1380:, :, :] = floor
    im = Image.fromarray(arr, mode="RGB").convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")

    for sy in range(0, 285, 6):
        al = int(105 * (1.0 - sy / 285.0) ** 1.35)
        d.rectangle([0, sy, W, sy + 6], fill=(12, 14, 26, al))

    d.rectangle([0, 1358, W, 1382], fill=(255, 250, 240, 228), outline=INK + (255,), width=4)

    for y in range(1382, H, 72):
        d.line([(0, y), (W, y)], fill=fline + (255,), width=3)
        for x in range((y // 72 % 2) * 70, W, 140):
            d.line([(x, y), (x, y + 72)], fill=fline + (255,), width=3)

    d.polygon([(36, 1260), (234, 1260), (500, 1650), (130, 1650)], fill=(255, 248, 200, 34))
    d.rectangle([34, 1036, 234, 1264], fill=(138, 206, 248, 255))

    d.rounded_rectangle([764, 1016, 906, 1138], radius=12, fill=(0, 0, 0, 48))
    d.rounded_rectangle([758, 1008, 900, 1130], radius=12, fill=(255, 252, 242, 255), outline=INK + (255,), width=5)
    d.rounded_rectangle([758, 1008, 900, 1044], radius=12, fill=CORAL + (255,), outline=INK + (255,), width=5)
    ctext(d, 829, 1014, "DAY", font(20), "white")
    ctext(d, 829, 1054, str(day_num), font(52), INK)

    d.ellipse([936, 1070, 1100, 1236], fill=(255, 224, 120, 42))
    d.rectangle([928, 1244, 1080, 1272], fill=(0, 0, 0, 40))
    d.rectangle([924, 1236, 1080, 1260], fill=(154, 92, 52, 255), outline=INK + (255,), width=4)
    for i, c in enumerate(((224, 72, 72), (68, 134, 224), (242, 182, 42), (88, 174, 112))):
        bh = 68 - (i % 2) * 10
        d.rectangle([938 + i * 30, 1236 - bh, 964 + i * 30, 1236], fill=c + (255,), outline=INK + (255,), width=3)

    d.polygon([(38, 1525), (104, 1525), (94, 1590), (48, 1590)], fill=(196, 104, 62, 255), outline=INK + (255,))
    d.line([(38, 1525), (104, 1525), (94, 1590), (48, 1590), (38, 1525)], fill=INK + (255,), width=4)
    for lx, ly, rx, ry in ((71, 1495, 22, 34), (48, 1506, 20, 26), (94, 1506, 20, 26)):
        d.ellipse([lx - rx, ly - ry, lx + rx, ly + ry], fill=(64, 168, 92, 255), outline=INK + (255,), width=4)

    d.ellipse([540 - 344, 1646 - 98, 540 + 344, 1646 + 98], fill=(0, 0, 0, 46))
    for k, c in enumerate(rug):
        r = 336 - k * 64
        d.ellipse([540 - r, 1640 - r * 0.28, 540 + r, 1640 + r * 0.28], fill=c + (255,), outline=INK + (255,), width=4)

    d.ellipse([766, 1492, 1020, 1652], fill=(0, 0, 0, 45))
    d.ellipse([758, 1480, 1012, 1642], fill=(104, 188, 118, 255), outline=INK + (255,), width=5)
    d.ellipse([798, 1500, 886, 1542], fill=(158, 228, 166, 220))

    for sx in range(0, 54, 6):
        al = int(32 * (1.0 - sx / 54.0))
        d.rectangle([sx, 0, sx + 6, H], fill=(12, 14, 24, al))
        d.rectangle([W - sx - 6, 0, W - sx, H], fill=(12, 14, 24, al))

    return im.convert("RGB")

def draw_window_anim(d, t, pal):
    curt = pal[4]
    cx1 = 76 + int((t * 14) % 116)
    cx2 = 192 - int((t * 9) % 114)
    d.ellipse([max(52, cx1 - 24), 1066, min(216, cx1 + 24), 1094], fill=(255, 255, 255, 215))
    d.ellipse([max(52, cx2 - 20), 1172, min(216, cx2 + 22), 1196], fill=(255, 255, 255, 190))
    d.rectangle([34, 1036, 234, 1264], outline=INK + (255,), width=6)
    d.line([(134, 1036), (134, 1264)], fill=INK + (255,), width=5)
    d.line([(34, 1150), (234, 1150)], fill=INK + (255,), width=5)
    d.rectangle([16, 1024, 52, 1284], fill=curt + (255,), outline=INK + (255,), width=4)
    d.rectangle([216, 1024, 252, 1284], fill=curt + (255,), outline=INK + (255,), width=4)
    d.rectangle([12, 1018, 256, 1036], fill=(120, 74, 46, 255), outline=INK + (255,), width=4)

    pulse = 0.62 + 0.38 * math.sin(t * 5.2)
    d.rounded_rectangle([774, 1152, 892, 1192], radius=12, fill=(22, 24, 38, 240), outline=INK + (255,), width=3)
    d.ellipse([788, 1164, 804, 1180], fill=(255, 56, 72, int(255 * pulse)))
    d.text((814, 1160), "LIVE", font=font(22), fill=(255, 255, 255, 248))

POSE_HANDS = {
    "idle": ((-70.0, -100.0), (70.0, -100.0)),
    "phone": ((-22.0, -118.0), (22.0, -118.0)),
    "up": ((-64.0, -264.0), (64.0, -264.0)),
    "shock": ((-86.0, -194.0), (86.0, -194.0)),
    "wave": ((-70.0, -100.0), (76.0, -254.0)),
    "point": ((-66.0, -106.0), (54.0, -288.0)),
}

def draw_char(d, cx, by, sc, lvl, blink, pose, t, hand_state, look_y=0.0):
    target_l, target_r = POSE_HANDS[pose]
    sw = math.sin(t * 9.0) * 14.0
    if pose == "up":
        target_l = (target_l[0], target_l[1] + sw * 0.4)
        target_r = (target_r[0], target_r[1] - sw * 0.4)
    elif pose == "wave":
        target_r = (target_r[0] + sw * 0.5, target_r[1] + sw * 0.7)
    elif pose == "point":
        target_r = (target_r[0], target_r[1] + math.sin(t * 8.0) * 8.0)

    alpha = 0.25
    hl = (lerp(hand_state["l"][0], target_l[0], alpha), lerp(hand_state["l"][1], target_l[1], alpha))
    hr = (lerp(hand_state["r"][0], target_r[0], alpha), lerp(hand_state["r"][1], target_r[1], alpha))
    hand_state["l"], hand_state["r"] = hl, hr

    bob = math.sin(t * 5.2) * 3.5 * sc - lvl * 5.5 * sc
    w = max(2, int(5 * sc))
    by0 = by
    by = by + bob

    def P(x, y):
        return (cx + x * sc, by + y * sc)
    def E(x0, y0, x1, y1, **k):
        d.ellipse([*P(x0, y0), *P(x1, y1)], **k)

    sh_r = 72 * sc * (1.0 - lvl * 0.08)
    d.ellipse([cx - sh_r, by0 - 11 * sc, cx + sh_r, by0 + 13 * sc], fill=(0, 0, 0, 64))

    for sx in (-1, 1):
        x0, x1 = (5, 29) if sx > 0 else (-29, -5)
        d.rectangle([*P(x0, -72), *P(x1, -14)], fill=(44, 82, 138, 255), outline=INK + (255,), width=w)
        E(sx * 30 - 23, -26, sx * 30 + 23, 2, fill=(255, 255, 255, 255), outline=INK + (255,), width=w)
        d.line([P(sx * 30 - 14, -4), P(sx * 30 + 14, -4)], fill=(210, 218, 232, 255), width=max(2, int(3 * sc)))

    d.rounded_rectangle([*P(-55, -196), *P(55, -62)], radius=max(4, int(24 * sc)), fill=(36, 68, 174, 255), outline=INK + (255,), width=w)
    d.rounded_rectangle([*P(-30, -104), *P(30, -70)], radius=max(3, int(10 * sc)), fill=(28, 54, 146, 255), outline=INK + (255,), width=max(2, int(3 * sc)))
    d.line([P(-12, -184), P(-12, -152)], fill=(235, 240, 255, 230), width=max(2, int(3 * sc)))
    d.line([P(12, -184), P(12, -152)], fill=(235, 240, 255, 230), width=max(2, int(3 * sc)))
    d.line([P(-14, -146), P(14, -114)], fill=(255, 255, 255, 245), width=w)
    d.line([P(14, -146), P(-14, -114)], fill=(255, 255, 255, 245), width=w)

    for sx, h in ((-1, hl), (1, hr)):
        sh = (sx * 48, -174)
        d.line([P(*sh), P(*h)], fill=INK + (255,), width=max(4, int(36 * sc)))
        d.line([P(*sh), P(*h)], fill=(36, 68, 174, 255), width=max(2, int(26 * sc)))
        E(sh[0] - 12, sh[1] - 12, sh[0] + 12, sh[1] + 12, fill=(36, 68, 174, 255))
        E(h[0] - 14, h[1] - 14, h[0] + 14, h[1] + 14, fill=(252, 214, 180, 255), outline=INK + (255,), width=w)

    if pose == "phone":
        d.rounded_rectangle([*P(-30, -156), *P(30, -78)], radius=max(3, int(12 * sc)), fill=(56, 214, 245, 58))
        d.rounded_rectangle([*P(-24, -150), *P(24, -84)], radius=max(2, int(8 * sc)), fill=(18, 28, 78, 255), outline=INK + (255,), width=w)
        lw = max(2, int(3 * sc))
        d.line([P(-9, -130), P(9, -104)], fill=(255, 255, 255, 240), width=lw)
        d.line([P(9, -130), P(-9, -104)], fill=(255, 255, 255, 240), width=lw)

    E(-65, -264, -48, -236, fill=(246, 204, 168, 255), outline=INK + (255,), width=max(2, int(4 * sc)))
    E(48, -264, 65, -236, fill=(246, 204, 168, 255), outline=INK + (255,), width=max(2, int(4 * sc)))
    E(-61, -314, 61, -186, fill=(252, 214, 180, 255), outline=INK + (255,), width=w)

    spikes = [(-58, -270), (-46, -352), (-28, -300), (-12, -368), (6, -304), (24, -358), (40, -298), (60, -340), (62, -262)]
    d.polygon([P(-60, -262)] + [P(*q) for q in spikes] + [P(60, -262), P(0, -290)], fill=INK + (255,))
    d.line([P(-24, -314), P(-6, -326), P(14, -314)], fill=(72, 74, 108, 195), width=max(2, int(4 * sc)))

    happy = pose in ("up", "wave", "point")
    for sx in (-1, 1):
        E(sx * 25 - 22, -266, sx * 25 + 22, -222, fill=(255, 255, 255, 255), outline=INK + (255,), width=max(2, int(4 * sc)))
        if blink:
            d.line([P(sx * 25 - 14, -244), P(sx * 25 + 14, -244)], fill=INK + (255,), width=w)
        elif happy and lvl > 0.35:
            d.arc([*P(sx * 25 - 13, -254), *P(sx * 25 + 13, -232)], 190, 350, fill=INK + (255,), width=w)
        else:
            py = -244 + look_y
            E(sx * 25 - 7, py - 7, sx * 25 + 7, py + 7, fill=INK + (255,))
            E(sx * 25 - 4, py - 5, sx * 25 - 1, py - 2, fill=(255, 255, 255, 255))
        E(sx * 41 - 11, -222, sx * 41 + 11, -210, fill=(255, 142, 146, 175))
        yb = -278 - (7 if pose == "shock" else 0)
        d.line([P(sx * 25 - 14, yb), P(sx * 25 + 14, yb - (5 if happy else 0) * (-sx))], fill=INK + (255,), width=max(2, int(4 * sc)))

    if pose in ("shock", "up") and sc > 0.6:
        sp_col = GOLD + (235,) if pose == "up" else (255, 96, 96, 225)
        for ang in (-0.8, -0.35, 0.35, 0.8):
            r1, r2 = 82, 102 + math.sin(t * 14) * 5
            d.line([P(math.sin(ang) * r1, -290 - math.cos(ang) * r1),
                    P(math.sin(ang) * r2, -290 - math.cos(ang) * r2)], fill=sp_col, width=max(2, int(4 * sc)))

    if lvl < 0.08 and not happy:
        d.arc([*P(-13, -214), *P(13, -198)], 15, 165, fill=INK + (255,), width=max(2, int(4 * sc)))
    else:
        mh = 5 + lvl * 23 + (6 if happy else 0)
        E(-14, -208 - mh * 0.15, 14, -208 + mh, fill=(148, 36, 58, 255), outline=INK + (255,), width=max(2, int(3 * sc)))
        if mh > 14:
            E(-8, -208 + mh * 0.45, 8, -208 + mh * 0.92, fill=(238, 108, 128, 255))

def rank_style(i):
    if i == 0:
        return ((255, 246, 198), (250, 204, 21), (242, 186, 20))
    if i == 1:
        return ((236, 245, 254), (168, 184, 202), (120, 144, 174))
    if i == 2:
        return ((254, 234, 212), (212, 144, 82), (186, 114, 54))
    return ((255, 255, 255), (188, 194, 204), (110, 180, 130))

def draw_row(d, x, y, w, h, i, name, amt, max_amt, new, glow=0.0, t=0.0):
    fsz = 34 if h >= 88 else 29
    f_n, f_a, f_r = font(fsz), font(fsz), font(24)
    bg, edge, bar_col = rank_style(i)
    cy = y + h // 2

    if glow > 0:
        d.rounded_rectangle([x - 7, y - 7, x + w + 7, y + h + 7], radius=26, fill=(255, 220, 70, int(155 * glow)))
    d.rounded_rectangle([x + 3, y + 5, x + w + 3, y + h + 5], radius=22, fill=(0, 0, 0, 42))
    d.rounded_rectangle([x, y, x + w, y + h], radius=22, fill=bg + (255,), outline=INK + (255,), width=5)

    if max_amt > 0 and amt > 0:
        frac = clamp(amt / float(max_amt), 0.08, 1.0)
        bw = max(12, int((w - 36) * frac))
        d.rounded_rectangle([x + 18, y + h - 10, x + 18 + bw, y + h - 4], radius=3, fill=bar_col + (180,))

    if i == 0:
        sx = x + int(((t * 320) % (w + 200)) - 100)
        x_l, x_r = x + 14, x + w - 14
        if sx + 44 > x_l and sx - 22 < x_r:
            p1 = (max(x_l, min(x_r, sx)), y + 5)
            p2 = (max(x_l, min(x_r, sx + 44)), y + 5)
            p3 = (max(x_l, min(x_r, sx + 18)), y + h - 5)
            p4 = (max(x_l, min(x_r, sx - 22)), y + h - 5)
            d.polygon([p1, p2, p3, p4], fill=(255, 255, 255, 86))

    d.ellipse([x + 16, cy - 22, x + 60, cy + 22], fill=edge + (255,), outline=INK + (255,), width=3)
    ctext(d, x + 38, cy - 15, str(i + 1), f_r, INK)
    if i == 0:
        draw_crown(d, x + 38, cy - 28 + math.sin(t * 7.0) * 2.5, sc=0.58)

    cx = x + 112
    ar = min(30, h // 2 - 9)
    d.ellipse([cx - ar, cy - ar, cx + ar, cy + ar], fill=AV[i % len(AV)] + (255,), outline=INK + (255,), width=3)
    ctext(d, cx, cy - fsz // 2 - 3, (name[:1] or "?").upper(), f_n, "white")

    a = f"Rs {amt:,}" if amt > 0 else "Supporter"
    aw = tw(d, a, f_a)
    right = x + w - 26 - aw
    if new:
        d.rounded_rectangle([right - 92, cy - 16, right - 16, cy + 16], radius=14, fill=GREEN + (255,), outline=INK + (255,), width=3)
        ctext(d, right - 54, cy - 12, "NEW", font(20), "white")
    d.text((right, cy - fsz // 2 - 3), a, font=f_a, fill=(18, 134, 62, 255))

    max_nw = max(60, (right - (108 if new else 20)) - (x + 166))
    d.text((x + 166, cy - fsz // 2 - 5), fit(d, name, f_n, max_nw), font=f_n, fill=INK + (255,))

def confetti_state(seed, n=52):
    r = random.Random(seed)
    return [
        (r.random() * W, r.random() * 1200, 95 + r.random() * 170, 7 + r.random() * 9,
         r.uniform(-1.4, 1.4), r.choice([GOLD, (255, 110, 90), (84, 194, 255), (112, 224, 144), (255, 152, 222)]))
        for _ in range(n)
    ]

def coin_state(seed, n=8):
    r = random.Random(seed + 99)
    return [(120 + r.random() * (W - 240), r.random() * 900, 75 + r.random() * 70, 18 + r.random() * 8, r.random() * 6.28) for _ in range(n)]

# ================================================================== render
def caption_groups(words, bounds):
    groups = []
    for a, b, _ in bounds:
        ws = [dict(w) for w in words if a - 0.01 <= (w["s"] + w["e"]) / 2 <= b + 0.01]
        ch = [ws[i:i + 3] for i in range(0, len(ws), 3)]
        if len(ch) >= 2 and len(ch[-1]) == 1:
            ch[-2] += ch.pop()
        for g in ch:
            g[0]["s"] = max(a, g[0]["s"] - 0.04)
            g[-1]["e"] = min(b, g[-1]["e"] + 0.14)
            groups.append(g)
    for i in range(len(groups) - 1):
        if groups[i + 1][0]["s"] - groups[i][-1]["e"] < 0.25:
            groups[i][-1]["e"] = max(groups[i][-1]["s"] + 0.05, groups[i + 1][0]["s"])
    return groups
      def render(s, bounds, words, mouth, row_times, out):
    pal = PALETTES[(s["day"] - 1) % len(PALETTES)]
    room = static_room(pal, s["day"])
    qr = make_qr(s["url"], size=300)
    conf = confetti_state(19 + s["day"])
    coins = coin_state(31 + s["day"])
    f_day, f_amt, f_h, f_url, f_sm = font(84), font(52), font(34), font(32), font(34)

    don = s["donors"]
    n = len(don)
    max_amt = max((am for _, am in don), default=1)
    pct = clamp(s["col"] / float(max(1, s["goal"])))
    days_left = max(0, s["total"] - s["day"])
    rem_amt = max(0, s["goal"] - s["col"])
    groups = caption_groups(words, bounds)
    board_a = bounds[1][0]

    gap = 10
    if n > 0:
        rh = max(68, min(104, (1292 - 315 - 94 - 16) // n - gap))
        ph = 94 + n * (rh + gap) + 16
    else:
        rh = 100
        ph = 370

    ff_log = open("tmp_d_ffmpeg.log", "wb")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
         "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
         "-i", "tmp_d_final.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log,
    )

    prev = 0.0
    hand_state = {"l": POSE_HANDS["phone"][0], "r": POSE_HANDS["phone"][1]}
    char_state = {"sc": 1.90, "by": 1715.0, "look_y": 0.0}
    try:
        for fi in range(len(mouth)):
            lvl = 0.65 * mouth[fi] + 0.35 * prev
            prev = lvl
            t = fi / FPS
            k = next((i for i, (a, b, _) in enumerate(bounds) if a <= t < b), len(bounds) - 1)
            a, b, key = bounds[k]
            el = t - a

            frame = room.copy()
            d = ImageDraw.Draw(frame, "RGBA")
            draw_window_anim(d, t, pal)

            roll = ease(t / 1.7)
            col_disp = int(s["col"] * roll)
            pct_disp = int(round(pct * roll * 100))

            ctext(d, W // 2, 18, f"DAY {s['day']}/{s['total']}", f_day, "white", stroke=7, shadow=True)

            bx0, by0_, bx1, by1 = 46, 134, W - 46, 178
            d.rounded_rectangle([bx0, by0_ + 5, bx1, by1 + 5], radius=22, fill=(0, 0, 0, 65))
            d.rounded_rectangle([bx0, by0_, bx1, by1], radius=22, fill=(238, 240, 245, 255), outline=INK + (255,), width=5)
            fw = max(34, int((bx1 - bx0) * pct * roll))
            fx = bx0 + fw
            d.rounded_rectangle([bx0, by0_, fx, by1], radius=22, fill=GOLD + (255,), outline=INK + (255,), width=5)
            if fw > 56:
                d.rounded_rectangle([bx0 + 10, by0_ + 6, fx - 10, by0_ + 16], radius=5, fill=(255, 248, 195, 165))
            shx = bx0 + int(((t * 360) % (bx1 - bx0 + 140)) - 70)
            if bx0 + 14 < shx < fx - 14:
                d.polygon([(shx, by0_ + 5), (min(fx - 6, shx + 28), by0_ + 5),
                           (min(fx - 6, shx + 12), by1 - 5), (max(bx0 + 6, shx - 16), by1 - 5)],
                          fill=(255, 255, 255, 135))
            for q in (0.25, 0.5, 0.75):
                qx = bx0 + int((bx1 - bx0) * q)
                d.line([(qx, by0_ + 4), (qx, by1 - 4)], fill=INK + (80,), width=3)

            d.rounded_rectangle([bx1 - 94, by0_ - 4, bx1 + 4, by1 + 4], radius=18, fill=INK + (255,), outline=GOLD + (255,), width=3)
            ctext(d, bx1 - 45, by0_ + 7, f"{pct_disp}%", font(24), GOLD)

            ctext(d, W // 2, 188, f"Rs {col_disp:,} / Rs {s['goal']:,}", f_amt, "white", stroke=6, shadow=True)

            sub_txt = f"GOAL COMPLETE! ({days_left} din baaki)" if rem_amt == 0 else f"Rs {rem_amt:,} baaki  |  {days_left} din left"
            if key == "intro" and s["delta"] > 0 and t > 1.45:
                sc_ = max(0.02, back((t - 1.45) / 0.38))
                pill(d, W // 2, 258, f"+Rs {s['delta']:,} kal se  |  {days_left} din left", font(int(26 * sc_) or 8), "white", GREEN, h=42)
            else:
                pill(d, W // 2, 258, sub_txt, font(24), GOLD if rem_amt == 0 else "white", (24, 28, 46, 232), h=40, shadow=False)

            near = any(0.0 <= t - rt < 1.1 for rt in row_times[:n])
            if key != "board" or near:
                for cx0, cy0, sp, sz, drift, colr in conf:
                    yy = (cy0 + t * sp) % 1500 + 280
                    xx = (cx0 + math.sin(t * 2.2 + drift) * 28) % W
                    ix, iy, iw, ih = int(xx), int(yy), max(4, int(sz)), max(4, int(sz * 0.72))
                    d.rectangle([ix, iy, ix + iw, iy + ih], fill=colr + (205,))

            if (s["crossed"] or (key == "board" and n > 0 and 0.0 <= t - row_times[0] < 2.2)) and key != "outro":
                for cx0, cy0, sp, r_c, ph_c in coins:
                    yy = 1480 - ((cy0 + t * sp) % 1160)
                    xx = cx0 + math.sin(t * 2.5 + ph_c) * 22
                    draw_coin(d, xx, yy, r_c, spin=math.cos(t * 4.5 + ph_c), alpha=185)

            if key == "intro" and s["crossed"] and t > 0.45:
                sc_ = max(0.02, back((t - 0.45) / 0.45))
                pill(d, W // 2, 742, f"{s['crossed'][-1]}% MILESTONE UNLOCKED!", font(int(34 * sc_) or 8), INK, GOLD, h=56)

            if key == "board" and n > 0 and 0.0 <= t - row_times[0] < 0.65:
                rp0 = (t - row_times[0]) / 0.65
                rad_ring = int(80 + ease(rp0) * 440)
                al_ring = int(170 * (1.0 - rp0))
                d.ellipse([W // 2 - rad_ring, 460 - rad_ring // 2, W // 2 + rad_ring, 460 + rad_ring // 2],
                          outline=(250, 204, 21, al_ring), width=8)

            if key == "board" or (key == "outro" and el < 0.4):
                pe = ease((t - board_a) / 0.42) if key == "board" else ease(1.0 - el / 0.4)
                py = int(315 + (1.0 - pe) * 1400)
                d.rounded_rectangle([60, py + 10, W - 48, py + ph + 10], radius=34, fill=(0, 0, 0, 68))
                d.rounded_rectangle([52, py, W - 52, py + ph], radius=34, fill=(255, 251, 238, 255), outline=INK + (255,), width=6)
                d.rounded_rectangle([52, py, W - 52, py + 78], radius=34, fill=GOLD + (255,), outline=INK + (255,), width=6)
                d.rounded_rectangle([66, py + 8, W - 66, py + 24], radius=8, fill=(255, 245, 185, 145))
                draw_crown(d, W // 2 - 205, py + 38, sc=0.85, fill=(255, 240, 120))
                draw_crown(d, W // 2 + 205, py + 38, sc=0.85, fill=(255, 240, 120))
                ctext(d, W // 2, py + 18, f"TOP {n} SUPPORTERS" if n else "TOP SUPPORTERS", f_h, INK)

                if n:
                    lay = Image.new("RGBA", (W - 104, ph - 84), (0, 0, 0, 0))
                    ld = ImageDraw.Draw(lay, "RGBA")
                    for i, (nm, am) in enumerate(don):
                        rp = 1.0 if key == "outro" else (t - row_times[i]) / 0.46
                        if rp <= 0:
                            continue
                        off = int((1.0 - back(rp)) * 880)
                        glow = (1.0 - min(1.0, (t - row_times[i]) / 0.9)) if (i == 0 and key == "board") else (
                            0.5 * (1.0 - min(1.0, (t - row_times[i]) / 0.5)) if key == "board" else 0.0
                        )
                        draw_row(ld, 24 + off, 12 + i * (rh + gap), W - 152, rh, i, nm, am, max_amt, nm in s["new"], glow, t)
                    frame.paste(lay, (52, py + 84), lay)
                    d = ImageDraw.Draw(frame, "RGBA")
                else:
                    pulse_sc = 1.0 + 0.08 * math.sin(t * 6.0)
                    draw_crown(d, W // 2, py + 136, sc=1.55 * pulse_sc)
                    ctext(d, W // 2, py + 182, "#1 SPOT ABHI KHALI HAI!", font(38), INK)
                    ctext(d, W // 2, py + 236, "Pehla naam aapka ho sakta hai", f_sm, (70, 74, 96))
                    pill(d, W // 2, py + 292, "Sirf Rs 1 se shuru karo!", font(28), "white", GREEN, h=48)

            qs = None
            if key == "intro":
                qs = back(el / 0.48)
            elif key == "outro" and el >= 0.4:
                qs = back((el - 0.4) / 0.48)
            elif key == "board" and t - board_a < 0.28:
                qs = 1.0 - ease((t - board_a) / 0.28)
            if qs is not None:
                qw = max(12, int(300 * max(0.02, qs)))
                qx, qy = W // 2 - qw // 2, 355
                pad_f = max(4, int(18 * qs))
                rad_q = min(24, qw // 2)
                d.rounded_rectangle([qx - pad_f + 6, qy - pad_f + 10, qx + qw + pad_f + 6, qy + qw + pad_f + 10],
                                    radius=rad_q, fill=(0, 0, 0, 75))
                d.rounded_rectangle([qx - pad_f, qy - pad_f, qx + qw + pad_f, qy + qw + pad_f],
                                    radius=rad_q, fill=(255, 255, 255, 255), outline=INK + (255,), width=6)
                frame.paste(qr.resize((qw, qw), Image.NEAREST), (qx, qy))
                d = ImageDraw.Draw(frame, "RGBA")

                if qs > 0.85:
                    bl, bw_c = 34, 6
                    for cx_c, cy_c, dx, dy in (
                        (qx - 8, qy - 8, 1, 1), (qx + qw + 8, qy - 8, -1, 1),
                        (qx - 8, qy + qw + 8, 1, -1), (qx + qw + 8, qy + qw + 8, -1, -1),
                    ):
                        d.line([(cx_c, cy_c), (cx_c + dx * bl, cy_c)], fill=GOLD_DARK + (255,), width=bw_c)
                        d.line([(cx_c, cy_c), (cx_c, cy_c + dy * bl)], fill=GOLD_DARK + (255,), width=bw_c)
                    ly = qy + int((0.5 + 0.45 * math.sin(t * 4.2)) * qw)
                    d.line([(qx + 6, ly), (qx + qw - 6, ly)], fill=(255, 56, 72, 190), width=4)

                if key == "outro" and qs > 0.9:
                    bpulse = int(4 * math.sin(t * 8.0))
                    pill(d, W // 2, qy + qw + 30 + bpulse, "SCAN KARO | BIO LINK", font(34), INK, GOLD, h=54)
                    ctext(d, W // 2, qy + qw + 98, fit(d, s["url"], f_url, W - 120), f_url, "white", stroke=5, shadow=True)

            blink = (fi % 92) in (0, 1, 2)
            tag_txt, tag_bg, tag_fg, tag_sc = None, GOLD, INK, 0.0
            if key in ("intro", "outro"):
                t_sc, t_by, t_ly = 1.90, 1715.0, 0.0
                if key == "intro":
                    pose = "up" if s["crossed"] and el < 3.0 else "phone"
                    if s["crossed"] and 0.5 < el < 2.8:
                        tag_txt, tag_bg, tag_fg, tag_sc = "BOOM!", GOLD, INK, back((el - 0.5) / 0.3)
                else:
                    pose = "point" if el < 2.4 else "wave"
                    if 0.6 < el < 3.2:
                        tag_txt, tag_bg, tag_fg, tag_sc = "SCAN!", GREEN, "white", back((el - 0.6) / 0.3)
            else:
                t_sc, t_by, t_ly = 0.72, 1795.0, -7.0
                hit = [i for i, rt in enumerate(row_times[:n]) if 0.0 <= t - rt < 0.55]
                pose = "up" if hit and (hit[0] == 0 or don[hit[0]][0] in s["new"]) else ("shock" if hit else "phone")
                if hit:
                    dt_h = t - row_times[hit[0]]
                    tag_txt = "#1 KING!" if hit[0] == 0 else ("NEW!" if don[hit[0]][0] in s["new"] else "WAH!")
                    tag_bg = GOLD if hit[0] == 0 else (GREEN if don[hit[0]][0] in s["new"] else CORAL)
                    tag_fg = INK if tag_bg == GOLD else "white"
                    tag_sc = back(dt_h / 0.25)

            char_state["sc"] = lerp(char_state["sc"], t_sc, 0.22)
            char_state["by"] = lerp(char_state["by"], t_by, 0.22)
            char_state["look_y"] = lerp(char_state["look_y"], t_ly, 0.25)
            draw_char(d, W // 2 - 6, char_state["by"], char_state["sc"], lvl, blink, pose, t, hand_state, look_y=char_state["look_y"])
            if tag_txt and tag_sc > 0.05:
                tx_b = W // 2 + int(165 * char_state["sc"]) if char_state["sc"] > 1.1 else W // 2 + 128
                ty_b = int(char_state["by"] - 295 * char_state["sc"])
                draw_speech_tag(d, min(W - 110, tx_b), max(980, ty_b), tag_txt, bg=tag_bg, fg=tag_fg, sc=min(1.15, tag_sc))

            act = next((g for g in groups if g[0]["s"] <= t <= g[-1]["e"]), None)
            if act:
                txt = [x["w"] for x in act]
                aj = max(0, sum(1 for x in act if t >= x["s"]) - 1)
                w_el = max(0.0, t - act[aj]["s"])
                pop_lift = int(6 * (1.0 - ease(w_el / 0.10)))
                fsz = 44
                while fsz > 28 and sum(tw(d, x, font(fsz)) for x in txt) + 22 * (len(txt) - 1) > W - 160:
                    fsz -= 2
                fc = font(fsz)
                ws = [tw(d, x, fc) for x in txt]
                full = sum(ws) + 22 * (len(txt) - 1)
                x0 = (W - full) // 2
                cy = CAP_Y_BIG if key in ("intro", "outro") else CAP_Y_BOARD

                d.rounded_rectangle([x0 - 30, cy + 5, x0 + full + 30, cy + 79], radius=26, fill=(0, 0, 0, 85))
                d.rounded_rectangle([x0 - 30, cy, x0 + full + 30, cy + 74], radius=26, fill=(20, 22, 38, 240), outline=INK + (255,), width=4)
                cx_ = x0
                for j, x in enumerate(txt):
                    if j == aj:
                        rad_w = min(16, (ws[j] + 20) // 2)
                        d.rounded_rectangle([cx_ - 10, cy + 7 - pop_lift, cx_ + ws[j] + 10, cy + 67 - pop_lift],
                                            radius=rad_w, fill=GOLD + (255,))
                        d.text((cx_, cy + 10 - pop_lift), x, font=fc, fill=INK + (255,))
                    else:
                        d.text((cx_, cy + 10), x, font=fc, fill=(255, 255, 255, 250))
                    cx_ += ws[j] + 22

            proc.stdin.write(frame.tobytes())
    finally:
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass
        rc = proc.wait()
        ff_log.close()
        if rc != 0:
            try:
                err = open("tmp_d_ffmpeg.log", "r", encoding="utf-8", errors="ignore").read()[-400:]
            except Exception:
                err = ""
            raise RuntimeError("ffmpeg failed: " + err)

# ================================================================== verify + main
def verify(path, total):
    sz = os.path.getsize(path) if os.path.exists(path) else 0
    info = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", path, "-af", "volumedetect", "-f", "null", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stderr.decode("utf-8", "ignore")
    has_v = "Video:" in info
    has_a = "Audio:" in info
    dur_ok = True
    dur = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", info)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        dur_ok = abs(dur - total) < 1.2
    mv = re.search(r"max_volume:\s*([-\d.]+)\s*dB", info)
    if mv and float(mv.group(1)) > 0.5:
        print("WARN: audio clipping")
    ok = (sz > 100000) and has_v and has_a and dur_ok
    if not ok:
        print(f"VERIFY DETAILS: size={sz}, video={has_v}, audio={has_a}, dur={dur:.2f}s vs expected={total:.2f}s")
    return ok

def cleanup():
    for f in os.listdir("."):
        if f.startswith("tmp_d_"):
            try:
                os.remove(f)
            except Exception:
                pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data.json")
    ap.add_argument("--out", default="latest_reel.mp4")
    ap.add_argument("--top", type=int, default=int(os.environ.get("REEL_TOP_N", "7")))
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--no-state", action="store_true")
    a = ap.parse_args()
    global VOICE_ON
    VOICE_ON = not a.no_voice
    try:
        s = load_data(a.data, max(1, min(9, a.top)))
        bounds, words, voice, total, row_times = build_timeline(s)
        mouth = mix_audio(s, bounds, voice, total, row_times)
        render(s, bounds, words, mouth, row_times, a.out)
        if not verify(a.out, total):
            raise SystemExit("VERIFY FAILED: video/audio check pass nahi hua")
        try:
            ts = (row_times[len(s["donors"]) - 1] + 0.8) if s["donors"] else bounds[1][0] + 1.0
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", a.out, "-vframes", "1", "-q:v", "2", "donor_thumb.jpg"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            print("thumb note:", e)
        if not a.no_state:
            save_state(s)
        print(
            f"READY: {a.out} ({total:.1f}s) Day {s['day']}/{s['total']} Rs {s['col']}/{s['goal']} "
            f"donors={len(s['donors'])} delta={s['delta']} new={len(s['new'])} milestone={s['crossed']}"
        )
    finally:
        cleanup()

if __name__ == "__main__":
    main()
               
