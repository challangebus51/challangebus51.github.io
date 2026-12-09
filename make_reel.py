import os, re, json, math, glob, time, wave, base64, shutil, random, asyncio, datetime, subprocess, urllib.request
import numpy as np
import edge_tts
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100

THEMES = [
    {"name": "Cyber Cyan & Gold", "bg": (10, 18, 34), "r1": (20, 42, 74), "r2": (12, 25, 46), "acc": (34, 211, 238)},
    {"name": "Emerald & Royal Gold", "bg": (9, 24, 22), "r1": (18, 52, 46), "r2": (11, 32, 28), "acc": (52, 211, 153)},
]

def get_font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def load_stats():
    start_dt = datetime.date(2026, 12, 9)
    s = {"day": 1, "collected": 0, "goal": 70000, "count": 0, "top": []}
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d.get("start_date"), str):
                try:
                    start_dt = datetime.date.fromisoformat(d["start_date"][:10])
                except Exception:
                    pass
            for k in ("collected", "total_amount", "raised", "amount"):
                if isinstance(d.get(k), (int, float)):
                    s["collected"] = int(d[k]); break
            for k in ("goal", "target"):
                if isinstance(d.get(k), (int, float)):
                    s["goal"] = int(d[k]); break
            donors = d.get("top_20") or d.get("supporters") or d.get("donors") or []
            if isinstance(donors, list):
                s["count"] = len(donors)
                summed = 0
                for item in donors:
                    if isinstance(item, dict):
                        am = int(item.get("amount") or item.get("total") or 0)
                        summed += max(0, am)
                        if len(s["top"]) < 3:
                            nm = str(item.get("handle") or item.get("name") or "@supporter")
                            s["top"].append(f"{nm} (Rs {am})" if am > 0 else nm)
                    elif isinstance(item, str) and len(s["top"]) < 3:
                        s["top"].append(item)
                if s["collected"] == 0 and summed > 0:
                    s["collected"] = summed
            if isinstance(d.get("day"), int):
                s["day"] = max(1, min(60, d["day"]))
            else:
                s["day"] = max(1, min(60, (datetime.date.today() - start_dt).days + 1))
        except Exception as e:
            print("data.json note:", e)
            s["day"] = max(1, min(60, (datetime.date.today() - start_dt).days + 1))
    else:
        s["day"] = max(1, min(60, (datetime.date.today() - start_dt).days + 1))
    return s

def load_history():
    if os.path.exists("reel_history.json"):
        try:
            with open("reel_history.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"past_hooks": [], "runs": 0}

def save_history(hist, hook_line, score):
    hist["runs"] = int(hist.get("runs", 0)) + 1
    hooks = hist.get("past_hooks", [])
    hooks.append({"date": str(datetime.date.today()), "hook": hook_line, "score": score})
    hist["past_hooks"] = hooks[-30:]
    try:
        with open("reel_history.json", "w", encoding="utf-8") as f:
            json.dump(hist, f, indent=2)
    except Exception as e:
        print("History save note:", e)

def extract_json_obj(raw_txt):
    txt = re.sub(r"^```json\s*|\s*```$", "", raw_txt.strip())
    m = re.search(r"\{.*\}", txt, flags=re.DOTALL)
    return json.loads(m.group(0) if m else txt)

def gemini_json(prompt, images_b64=None, temp=0.9):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    parts = [{"text": prompt}]
    for b64 in (images_b64 or []):
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
    body = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": temp,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }).encode("utf-8")
    for m in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        for attempt in range(2):
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=50) as r:
                    txt = json.loads(r.read().decode("utf-8"))["candidates"][0]["content"]["parts"][0]["text"]
                    return extract_json_obj(txt)
            except Exception as e:
                print(f"{m} attempt {attempt+1}:", e)
                time.sleep(2.0 * (attempt + 1))
    return None

def sanitize_scenes(scenes, s):
    stages = ["hook", "emotion", "twist", "reward", "cta"]
    valid_poses = {"excited", "emotional", "shock", "point"}
    defaults = [
        ("NO LAPTOP • 60 DAYS", f"Day {s['day']} Ka Asli Junoon", "excited"),
        ("PHONE SE CODE • LIVE PROOF", f"Rs {s['collected']:,} / Rs {s['goal']:,} Jama", "emotional"),
        ("ASLI TWIST YEH HAI", "Sabke Liye Free AI Apps", "shock"),
        ("RS 1+ WALL • TOP 20 VIP", "Lifetime Free AI + Shoutout", "excited"),
        ("SHARE • COMMENT • CLICK", "challangebus51.github.io", "point"),
    ]
    out = []
    for i, stg in enumerate(stages):
        raw = scenes[i] if i < len(scenes) and isinstance(scenes[i], dict) else {}
        d_title, d_sub, d_pose = defaults[i]
        voice = str(raw.get("voice") or "").strip()
        if len(voice) < 12:
            voice = "Bina laptop ke 60 din mein AI apps banane ka mission shuru ho chuka hai!"
        pose = str(raw.get("pose") or d_pose).lower()
        if pose not in valid_poses:
            pose = d_pose
        emo = str(raw.get("emotion") or stg).lower()
        out.append({
            "stage": stg,
            "emotion": emo,
            "voice": voice,
            "title": str(raw.get("title") or d_title)[:26],
            "sub": str(raw.get("sub") or d_sub)[:34],
            "pose": pose,
        })
    return out

def get_top_2_scripts(s, hist):
    day, col, goal, left = s["day"], s["collected"], s["goal"], max(0, 20 - s["count"])
    past = [x.get("hook", "") for x in hist.get("past_hooks", [])[-10:]]
    gen_prompt = (
        f"You are an elite viral Indian Reels director (20+ years experience). Generate 10 COMPLETELY DIFFERENT high-retention Hinglish script takes "
        f"(82-95 words each) for Manav's 60-Day Laptop Mission (Day {day}/60, Goal Rs {goal:,}, Collected Rs {col:,}, "
        f"Top 20 Donors get Lifetime Free Pro AI Apps, {left} VIP spots left). "
        f"AVOID repeating these past hooks: {json.dumps(past)}. "
        f"Every take MUST have 5 scenes with an open-loop hook and seamless loop ending: "
        f"1.hook (emotion='hook': 3-sec scroll-stopping curiosity shock, zero 'Hello friends'), "
        f"2.emotion (emotion='emotion': relatable underdog truth - coding on a small phone without a laptop, Day {day}/60 live Rs {col:,} transparency), "
        f"3.twist (emotion='shock': plot twist - AI apps built on this laptop will be FREE public tools for everyone!), "
        f"4.reward (emotion='excited': even Rs 1 puts your name on the live wall, and Top 20 VIP Donors get Lifetime Free AI Apps!), "
        f"5.cta (emotion='cta': MUST include all 3 actions: apne dost ko share karo, comment mein apna Insta ID likho shoutout ke liye, aur bio link par click karke live proof dekho!). "
        f"Rules: Natural spoken Hinglish in Roman script only, NO emojis, write numbers in spoken words like '70 hazaar rupaye' and 'ek rupaya'. "
        f'Return ONLY JSON: {{"takes":[{{"id":1,"scenes":['
        f'{{"stage":"hook","emotion":"hook","voice":"...","title":"NO LAPTOP • 60 DAYS","sub":"Day {day} Ka Asli Junoon","pose":"excited"}},'
        f'{{"stage":"emotion","emotion":"emotion","voice":"...","title":"PHONE SE CODE • LIVE PROOF","sub":"Rs {col:,} / Rs {goal:,} Jama","pose":"emotional"}},'
        f'{{"stage":"twist","emotion":"shock","voice":"...","title":"ASLI TWIST YEH HAI","sub":"Sabke Liye Free AI Apps","pose":"shock"}},'
        f'{{"stage":"reward","emotion":"excited","voice":"...","title":"RS 1+ WALL • TOP 20 VIP","sub":"Lifetime Free AI + Shoutout","pose":"excited"}},'
        f'{{"stage":"cta","emotion":"cta","voice":"...","title":"SHARE • COMMENT • CLICK","sub":"challangebus51.github.io","pose":"point"}}]}},...]}}'
    )
    gen_res = gemini_json(gen_prompt, temp=0.95)
    takes = (gen_res or {}).get("takes", [])

    if takes:
        jury_prompt = (
            "Act as a 100-Expert Retention, Emotion & Donation Conversion Panel. Audit EVERY SINGLE WORD of these 10 takes on a 100-point rubric: "
            "3-sec Hook Shock (20), Underdog Emotion & Trust (25), Twist + Rs 1/Top-20 VIP Donation Trigger (25), "
            "Friend Share + Insta ID Comment Trigger (15), Bio-Link Click CTA & Loop Flow (15). "
            "Pick the TOP 2 distinct takes (Take 1 = Deep Underdog Emotion, Take 2 = Shock Twist & VIP FOMO), polish weak words so both score 98/100, "
            'and return ONLY JSON: {"top_2":[{"take_num":1,"score":98,"scenes":[...]},{"take_num":2,"score":98,"scenes":[...]}]}. '
            f"Takes: {json.dumps(takes[:10])}"
        )
        jury_res = gemini_json(jury_prompt, temp=0.2)
        top2 = (jury_res or {}).get("top_2", [])
        valid = [sanitize_scenes(t["scenes"], s) for t in top2 if isinstance(t.get("scenes"), list) and len(t["scenes"]) >= 4]
        if valid:
            print(f"100-Expert Script Jury approved {len(valid)} top takes!")
            return valid[:2]

    base = sanitize_scenes([
        {"voice": "Bina laptop ke AI apps banana sabko namumkin lagta hai, par 60 din mein main yeh karke dikhaunga!"},
        {"voice": f"Roz kaam ke baad sirf ek chhote phone par code likhta hoon, aaj Day {day} hai aur website par {col} rupaye live jama hue hain."},
        {"voice": "Par asli twist yeh hai ki is laptop se banne wale saare AI tools sirf mere nahi, aap sabke bilkul free kaam aayenge!"},
        {"voice": "Sirf ek rupaye se bhi aapka naam live wall par aayega, aur Top 20 donors ko saare AI apps lifetime free milenge!"},
        {"voice": "Apne us dost ko share karo jise free AI apps chahiye, comment mein apna Insta ID likho, aur bio link par click karke live proof dekho!"},
    ], s)
    return [base]

def clean_tts(txt):
    txt = txt.replace("₹", "Rs ")
    txt = re.sub(r"(\d),(\d)", r"\1\2", txt)
    txt = re.sub(r"Rs\.?\s*70000\b", "70 hazaar rupaye", txt, flags=re.I)
    txt = re.sub(r"Rs\.?\s*1\b", "ek rupaya", txt, flags=re.I)
    txt = re.sub(r"Rs\.?\s*(\d+)000\b", r"\1 hazaar rupaye", txt, flags=re.I)
    txt = re.sub(r"Rs\.?\s*(\d+)", r"\1 rupaye", txt, flags=re.I)
    txt = re.sub(r"\b60[-\s]?days?\b", "60 din", txt, flags=re.I)
    txt = re.sub(r"\bAI\b", "A.I.", txt)
    txt = re.sub(r"\bVIP\b", "V.I.P.", txt)
    txt = re.sub(r"@?insta[_\s-]*id", "Insta ID", txt, flags=re.I)
    txt = txt.replace("challangebus51.github.io", "meri website").replace("-", " ")
    txt = re.sub(r"[^\w\s,!.?]", "", txt)
    return re.sub(r"\s+", " ", txt).strip()

async def synth_scene_tts(text, emo, mp3_path):
    prosody = {
        "hook": ("+13%", "+3Hz"),
        "emotion": ("-1%", "-2Hz"),
        "shock": ("+10%", "+3Hz"),
        "excited": ("+14%", "+4Hz"),
        "cta": ("+10%", "+2Hz"),
    }
    rate, pitch = prosody.get(emo, ("+11%", "+2Hz"))
    try:
        comm = edge_tts.Communicate(text, voice="hi-IN-MadhurNeural", rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, voice="hi-IN-MadhurNeural", rate=rate, pitch=pitch)
    ev = []
    with open(mp3_path, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                st = ch["offset"] / 1e7
                ev.append({"w": ch["text"], "s": st, "e": st + max(0.10, ch["duration"] / 1e7)})
    return ev

def build_emotional_audio(scenes, take_idx):
    all_words, bounds, chunks = [], [], []
    cur_t = 0.0
    gap_sec = 0.05
    gap = np.zeros(int(gap_sec * SR), dtype=np.float32)

    for idx, sc in enumerate(scenes):
        txt = clean_tts(sc["voice"])
        mp3_p, wav_p = f"tmp_s_{take_idx}_{idx}.mp3", f"tmp_s_{take_idx}_{idx}.wav"
        ev = asyncio.run(synth_scene_tts(txt, sc.get("emotion", "hook"), mp3_p))
        subprocess.run(["ffmpeg", "-y", "-i", mp3_p, "-ar", str(SR), "-ac", "1", wav_p], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with wave.open(wav_p, "rb") as wf:
            sig_s = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        s_dur = len(sig_s) / float(SR)
        scene_words = []

        if len(ev) < 2:
            toks = txt.split()
            tc = sum(max(1, len(w)) for w in toks)
            c_loc = 0.03
            for w in toks:
                wd = (max(1, len(w)) / tc) * max(0.35, s_dur - 0.06)
                disp = re.sub(r"^[^\w@]+|[^\w]+$", "", w) or w
                scene_words.append({"w": disp, "s": cur_t + c_loc, "e": cur_t + c_loc + wd})
                c_loc += wd
        else:
            for item in ev:
                disp = re.sub(r"^[^\w@]+|[^\w]+$", "", item["w"]) or item["w"]
                scene_words.append({"w": disp, "s": cur_t + item["s"], "e": min(cur_t + s_dur, cur_t + item["e"])})

        for wi in range(len(scene_words) - 1):
            scene_words[wi]["e"] = min(scene_words[wi]["e"], max(scene_words[wi]["s"] + 0.06, scene_words[wi + 1]["s"] - 0.01))
        all_words.extend(scene_words)

        end_t = cur_t + s_dur + (gap_sec if idx < len(scenes) - 1 else 0.35)
        bounds.append((cur_t, end_t))
        chunks.append(sig_s)
        if idx < len(scenes) - 1:
            chunks.append(gap)
        cur_t = end_t

    raw_concat = np.concatenate(chunks)
    raw_wav, clean_wav = f"tmp_raw_{take_idx}.wav", f"tmp_clean_{take_idx}.wav"
    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(np.int16(np.clip(raw_concat, -1, 1) * 32767).tobytes())

    subprocess.run([
        "ffmpeg", "-y", "-i", raw_wav,
        "-af", "highpass=f=85,equalizer=f=200:t=q:w=1.2:g=3.5,equalizer=f=3500:t=q:w=1.4:g=3.8,loudnorm=I=-15:TP=-1.5:LRA=8",
        "-ar", str(SR), "-ac", "1", clean_wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    with wave.open(clean_wav, "rb") as wf:
        sig = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

    dur = max(cur_t, len(sig) / float(SR) + 0.25)
    n_total = int(math.ceil(dur * SR))
    t = np.arange(n_total, dtype=np.float64) / SR

    # Phase-integrated emotional chords (Am -> F -> C -> G) + warm sub-bass
    prog = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    step = (t // 2.0).astype(np.int32) % 4
    f_root = np.choose(step, [p[0] for p in prog])
    ph_sub = 2.0 * np.pi * np.cumsum(f_root * 0.5) / SR
    ph1 = 2.0 * np.pi * np.cumsum(f_root) / SR
    ph2 = 2.0 * np.pi * np.cumsum(np.choose(step, [p[1] for p in prog])) / SR
    ph3 = 2.0 * np.pi * np.cumsum(np.choose(step, [p[2] for p in prog])) / SR
    swell = np.sin(np.pi * ((t % 2.0) / 2.0)) ** 0.35
    pad = (0.28 * np.sin(ph_sub) + 0.32 * np.sin(ph1) + 0.26 * np.sin(ph2) + 0.22 * np.sin(ph3)) * swell

    beat_hz = 2.25
    bp = (t * beat_hz) % 1.0
    kick = np.sin(2.0 * np.pi * (95.0 * np.exp(-bp * 14.0)) * t) * np.exp(-bp * 10.0)
    bgm = (0.055 * pad + 0.068 * kick).astype(np.float32)

    # Smooth 120ms studio sidechain envelope
    env_pad = np.zeros(n_total, dtype=np.float32)
    v_len = min(n_total, len(sig))
    env_pad[:v_len] = np.abs(sig[:v_len])
    win = max(1, int(0.12 * SR))
    smooth_env = np.convolve(env_pad, np.ones(win, dtype=np.float32) / win, mode="same")
    duck = np.clip(1.15 - smooth_env * 14.0, 0.42, 1.15)
    mix = bgm * duck
    mix[:v_len] += sig[:v_len] * 1.06

    for idx, (st_s, _) in enumerate(bounds):
        p0, sn = int(st_s * SR), int(0.28 * SR)
        if p0 + sn < n_total:
            st = np.arange(sn, dtype=np.float32) / SR
            if idx == 0:
                sfx = np.sin(2 * np.pi * (135 * np.exp(-st * 9)) * st) * np.exp(-st * 7) * 0.35
            elif idx in (1, 3):
                fq = 880.0 if idx == 1 else 1318.5
                sfx = (np.sin(2 * np.pi * fq * st) + 0.5 * np.sin(2 * np.pi * fq * 1.5 * st)) * np.exp(-st * 10) * 0.28
            elif idx == 4:
                c1 = np.sin(2 * np.pi * 1150 * st) * np.exp(-st * 36)
                c2 = np.sin(2 * np.pi * 1620 * np.maximum(0, st - 0.11)) * np.exp(-np.maximum(0, st - 0.11) * 36) * (st >= 0.11)
                sfx = (c1 + c2) * 0.34
            else:
                sfx = np.sin(2 * np.pi * (190 + 1150 * (st / 0.28)) * st) * (np.sin(np.pi * st / 0.28) ** 1.3) * 0.26
            mix[p0:p0 + sn] += sfx

    # Smooth fade-in and fade-out to eliminate clicks
    fi_n, fo_n = min(n_total, int(0.05 * SR)), min(n_total, int(0.30 * SR))
    if fi_n > 0:
        mix[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)
    if fo_n > 0:
        mix[-fo_n:] *= np.linspace(1.0, 0.0, fo_n, dtype=np.float32)

    pk = float(np.max(np.abs(mix))) if n_total else 1.0
    if pk > 0.95:
        mix *= (0.95 / pk)
    out_wav = f"tmp_final_{take_idx}.wav"
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(np.int16(np.clip(mix, -1, 1) * 32767).tobytes())

    spf = SR // FPS
    n_frames = int(math.ceil(dur * FPS))
    mouth = [min(1.0, float(np.sqrt(np.mean(sig[i*spf:min(len(sig),(i+1)*spf)]**2))) * 6.8) if i*spf < len(sig) else 0.0 for i in range(n_frames)]
    return all_words, bounds, mouth, dur, out_wav, beat_hz

ALL_THEMES = THEMES + [
    {"name": "Royal Crimson & Gold", "bg": (24, 10, 22), "r1": (52, 20, 46), "r2": (32, 12, 28), "acc": (251, 146, 60)},
    {"name": "Electric Sapphire & Gold", "bg": (10, 14, 38), "r1": (22, 34, 82), "r2": (13, 20, 50), "acc": (96, 165, 250)},
]

def clean_display_text(txt):
    txt = str(txt or "").replace("•", "|").replace("₹", "Rs ")
    txt = re.sub(r"[^\x20-\x7E]", "", txt)
    return re.sub(r"\s+", " ", txt).strip()

def draw_centered_text(draw, cx, y, text, font, fill, stroke_w=0):
    txt = clean_display_text(text)
    bb = draw.textbbox((0, 0), txt, font=font)
    tw = bb[2] - bb[0]
    kw = {"stroke_width": stroke_w, "stroke_fill": (0, 0, 0)} if stroke_w > 0 else {}
    draw.text((cx - tw // 2 - bb[0], y), txt, font=font, fill=fill, **kw)

def make_wheel(theme, sz=1620):
    im = Image.new("RGB", (sz, sz), theme["bg"])
    d = ImageDraw.Draw(im)
    c, r = sz // 2, int(sz * 0.75)
    for i in range(28):
        a1, a2 = (2 * math.pi * i) / 28, (2 * math.pi * (i + 0.5)) / 28
        d.polygon([(c, c), (c + r * math.cos(a1), c + r * math.sin(a1)), (c + r * math.cos(a2), c + r * math.sin(a2))], fill=theme["r1"] if i % 2 == 0 else theme["r2"])
    return im

def make_vignette():
    y, x = np.ogrid[:H, :W]
    nx = (x - W / 2.0) / (W / 2.0)
    ny = (y - H / 2.0) / (H / 2.0)
    dist = np.clip(np.sqrt(nx * nx + ny * ny) - 0.52, 0.0, 1.0)
    alpha = (dist * dist * 145.0).astype(np.uint8)
    vig = np.zeros((H, W, 4), dtype=np.uint8)
    vig[:, :, 3] = alpha
    return Image.fromarray(vig, "RGBA")

def make_particles():
    rng = random.Random(70)
    tags = ["Rs 1+", "AI", "60D", "VIP", "SHARE", "LIVE"]
    return [(rng.randint(65, W - 160), rng.randint(250, 1380), rng.uniform(55, 135), rng.randint(22, 34), rng.choice(tags)) for _ in range(20)]

def make_sprites(acc):
    sp = {}
    fade_mask = np.linspace(1.0, 0.0, 70, dtype=np.float32)[:, None]
    for m in ("closed", "half", "wide", "smile"):
        for pose in ("point", "excited", "shock", "emotional"):
            for bl in (False, True):
                im = Image.new("RGBA", (640, 600), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.ellipse([105, 65, 535, 505], fill=(acc[0], acc[1], acc[2], 45))
                d.rounded_rectangle([165, 355, 475, 570], radius=88, fill=(20, 28, 44, 255), outline=(acc[0], acc[1], acc[2], 255), width=6)
                d.polygon([(285, 360), (355, 360), (320, 445)], fill=(12, 18, 34, 255))
                d.line([(292, 385), (292, 475)], fill=(250, 204, 21, 255), width=7)
                d.line([(348, 385), (348, 475)], fill=(250, 204, 21, 255), width=7)
                d.rounded_rectangle([288, 300, 352, 372], radius=20, fill=(235, 182, 142, 255))
                d.ellipse([200, 200, 236, 258], fill=(235, 182, 142, 255), outline=(45, 30, 20, 255), width=4)
                d.ellipse([404, 200, 440, 258], fill=(235, 182, 142, 255), outline=(45, 30, 20, 255), width=4)
                d.rounded_rectangle([218, 118, 422, 332], radius=95, fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=5)
                d.ellipse([240, 240, 274, 258], fill=(244, 143, 143, 95))
                d.ellipse([366, 240, 400, 258], fill=(244, 143, 143, 95))
                d.polygon([(210, 198), (202, 130), (232, 78), (265, 98), (298, 50), (325, 85), (365, 54), (392, 92), (428, 82), (436, 142), (426, 198), (405, 152), (355, 136), (295, 140), (232, 156)], fill=(22, 26, 36, 255))
                if pose == "emotional":
                    d.line([(246, 168), (296, 180)], fill=(22, 26, 36, 255), width=8)
                    d.line([(344, 180), (394, 168)], fill=(22, 26, 36, 255), width=8)
                else:
                    dy_b = -12 if pose in ("excited", "shock") else 0
                    d.line([(246, 178 + dy_b), (296, 172 + dy_b)], fill=(22, 26, 36, 255), width=8)
                    d.line([(344, 172 + dy_b), (394, 178 + dy_b)], fill=(22, 26, 36, 255), width=8)
                if bl:
                    d.arc([248, 198, 296, 224], 0, 180, fill=(22, 26, 36, 255), width=6)
                    d.arc([344, 198, 392, 224], 0, 180, fill=(22, 26, 36, 255), width=6)
                else:
                    er = 26 if pose == "shock" else 23
                    py_off = -5 if pose == "point" else (4 if pose == "emotional" else 0)
                    px_off = 3 if pose == "point" else 0
                    for x0 in (248, 344):
                        d.ellipse([x0, 190, x0 + er * 2, 190 + er * 2], fill=(255, 255, 255, 255), outline=(22, 26, 36, 255), width=4)
                        d.ellipse([x0 + 13 + px_off, 200 + py_off, x0 + 35 + px_off, 222 + py_off], fill=(18, 22, 32, 255))
                        d.ellipse([x0 + 17 + px_off, 203 + py_off, x0 + 24 + px_off, 210 + py_off], fill=(255, 255, 255, 255))
                        if pose == "emotional":
                            d.ellipse([x0 + 26, 216, x0 + 33, 223], fill=(125, 211, 252, 255))
                d.arc([308, 228, 332, 258], 270, 90, fill=(185, 125, 88, 255), width=5)
                if m == "closed":
                    d.arc([292, 270, 348, 292], 10, 170, fill=(60, 25, 25, 255), width=6)
                elif m == "smile":
                    d.chord([284, 262, 356, 304], 0, 180, fill=(255, 255, 255, 255), outline=(60, 25, 25, 255), width=5)
                elif m == "half":
                    d.rounded_rectangle([292, 268, 348, 298], radius=14, fill=(145, 35, 45, 255), outline=(50, 20, 20, 255), width=4)
                    d.rectangle([300, 270, 340, 278], fill=(255, 255, 255, 255))
                else:
                    d.rounded_rectangle([286, 264, 354, 310], radius=18, fill=(135, 28, 40, 255), outline=(50, 20, 20, 255), width=5)
                    d.rectangle([296, 267, 344, 276], fill=(255, 255, 255, 255))
                    d.ellipse([302, 292, 338, 307], fill=(235, 95, 105, 255))
                if pose == "excited":
                    d.line([(175, 400), (102, 280)], fill=(20, 28, 44, 255), width=36)
                    d.ellipse([72, 240, 132, 300], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                    d.line([(465, 400), (538, 280)], fill=(20, 28, 44, 255), width=36)
                    d.ellipse([508, 240, 568, 300], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                elif pose == "shock":
                    d.line([(175, 405), (145, 270)], fill=(20, 28, 44, 255), width=34)
                    d.ellipse([120, 235, 175, 290], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                    d.line([(465, 405), (495, 270)], fill=(20, 28, 44, 255), width=34)
                    d.ellipse([465, 235, 520, 290], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                elif pose == "emotional":
                    # Holding glowing smartphone while coding without a laptop
                    d.rounded_rectangle([282, 385, 358, 492], radius=14, fill=(15, 23, 42, 255), outline=(56, 189, 248, 255), width=4)
                    d.line([(296, 406), (344, 406)], fill=(250, 204, 21, 255), width=4)
                    d.line([(296, 422), (334, 422)], fill=(52, 211, 153, 255), width=4)
                    d.line([(296, 438), (340, 438)], fill=(56, 189, 248, 255), width=4)
                    d.line([(175, 410), (268, 445)], fill=(20, 28, 44, 255), width=34)
                    d.ellipse([255, 420, 305, 470], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                    d.line([(465, 410), (372, 445)], fill=(20, 28, 44, 255), width=34)
                    d.ellipse([335, 420, 385, 470], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                else:
                    d.line([(175, 410), (142, 495)], fill=(20, 28, 44, 255), width=34)
                    d.ellipse([118, 474, 166, 520], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                    d.line([(465, 405), (535, 260)], fill=(20, 28, 44, 255), width=36)
                    d.ellipse([506, 230, 562, 284], fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)
                    d.rounded_rectangle([524, 178, 546, 244], radius=10, fill=(248, 198, 158, 255), outline=(45, 30, 20, 255), width=4)

                arr = np.array(im)
                arr[505:575, :, 3] = (arr[505:575, :, 3].astype(np.float32) * fade_mask).astype(np.uint8)
                arr[575:, :, 3] = 0
                sp[(m, pose, bl)] = Image.fromarray(arr)
    return sp

def fit_text_line(draw, text, font, max_w):
    txt = clean_display_text(text)
    bb = draw.textbbox((0, 0), txt, font=font)
    if (bb[2] - bb[0]) <= max_w:
        return txt
    out = txt
    while len(out) > 6:
        b2 = draw.textbbox((0, 0), out + "...", font=font)
        if (b2[2] - b2[0]) <= max_w:
            break
        out = out[:-1].rstrip()
    return out + "..."

def smooth_caption_groups(words, bounds):
    clean = [dict(w) for w in words if re.search(r"[A-Za-z0-9@]", w.get("w", ""))]
    groups = []
    for a, b in bounds:
        sc_w = [w for w in clean if (a - 0.02) <= ((w["s"] + w["e"]) * 0.5) <= (b + 0.02)]
        for i in range(0, len(sc_w), 3):
            grp = sc_w[i:i + 3]
            if grp:
                grp[0]["s"] = max(a, grp[0]["s"] - 0.04)
                grp[-1]["e"] = min(b, grp[-1]["e"] + 0.14)
                groups.append(grp)
    for gi in range(len(groups) - 1):
        if groups[gi + 1][0]["s"] - groups[gi][-1]["e"] < 0.25:
            groups[gi][-1]["e"] = groups[gi + 1][0]["s"]
    return groups if groups else [clean[i:i + 3] for i in range(0, len(clean), 3)]

def audit_timeline_sync(words, bounds, dur):
    if not (14.0 <= dur <= 55.0) or len(bounds) < 4 or len(words) < 10:
        return False
    return all(b > a for a, b in bounds)

def scene_fingerprint(sc_list):
    return "|".join(re.sub(r"\W+", "", x.get("voice", "").lower())[:35] for x in sc_list)

def offline_script_vault(s):
    day, col, goal, left = s["day"], s["collected"], s["goal"], max(0, 20 - s["count"])
    cta_line = "Apne us dost ko share karo jise free AI apps chahiye, comment mein apna Insta ID likho, aur bio link par click karke live proof dekho!"
    vault = [
        [
            {"voice": f"Log kehte hain bina laptop ke AI apps banana pagalpan hai, par aaj Day {day} par main wahi karke dikha raha hoon!"},
            {"voice": f"Roz kaam ke baad sirf ek chhote phone par code likhta hoon, website par abhi tak {col} rupaye live jama hue hain."},
            {"voice": "Par asli twist yeh hai ki is laptop se banne wale saare AI apps sirf mere nahi, aap sabke bilkul free kaam aayenge!"},
            {"voice": f"Sirf ek rupaye se bhi aapka naam live wall par hamesha dikhega, aur Top 20 VIP mein abhi {left} spots khali hain!"},
            {"voice": cta_line},
        ],
        [
            {"voice": f"60 din, zero laptop, aur ek bada sapna — aaj hai Day {day} mere 70 hazaar laptop mission ka!"},
            {"voice": f"Jab aapka ek rupaya bhi website par judta hai toh dil ko himmat milti hai, abhi tak {col} rupaye live dikh rahe hain."},
            {"voice": "Sabse bada twist yeh hai ki is mission se banne wale saare AI tools aap sabke liye bilkul free honge!"},
            {"voice": "Jo Top 20 donors honge unhe lifetime free pro access milega, aur comment karne walon ko agle video mein shoutout!"},
            {"voice": cta_line},
        ],
        [
            {"voice": "99 percent log laptop na hone ka bahana banate hain, par main phone se hi AI revolution shuru kar raha hoon!"},
            {"voice": f"Aaj Day {day} hai, aur website par har ek rupaye ka hisaab live chal raha hai jahan {col} rupaye jama ho chuke hain."},
            {"voice": "Twist yeh hai ki yeh laptop sirf mera nahi, isse banne wale saare AI apps aap sabke kaam aayenge!"},
            {"voice": "Sirf ek rupaye se apna naam live wall par likhwao aur Top 20 VIP list mein apni jagah pakki karo!"},
            {"voice": cta_line},
        ],
    ]
    return [sanitize_scenes(v, s) for v in vault]

def get_emotional_donation_scripts(s, hist, fix_note=""):
    day, col, goal, left = s["day"], s["collected"], s["goal"], max(0, 20 - s["count"])
    rem = max(0, goal - col)
    past = [x.get("hook", "") for x in hist.get("past_hooks", [])[-10:]]
    time.sleep(2.5)
    prompt = (
        f"You are a 20+ year viral Indian Reels director. Write 10 deeply emotional, high-trust Hinglish takes (80-92 words each) "
        f"that inspire viewers to support Manav's 60-Day Laptop Mission (Day {day}/60, Collected Rs {col:,}, Remaining Rs {rem:,}, "
        f"Goal Rs {goal:,}, Top 20 VIP Donors get Lifetime Free AI Apps, {left} VIP spots left). "
        f"Avoid repeating: {json.dumps(past)}. {'Fix this issue: ' + fix_note if fix_note else ''} "
        f"Every take MUST have 5 scenes: 1.hook (emotion='hook'), 2.emotion (emotion='emotion': heartfelt struggle coding on a small phone + live website proof), "
        f"3.twist (emotion='shock': all AI apps built will be FREE public tools), 4.reward (emotion='excited': Rs 1+ puts name on live wall forever + Top 20 VIP Lifetime Free AI), "
        f"5.cta (emotion='cta': apne dost ko share karo, comment mein apna Insta ID likho, aur bio link par click karke live proof dekho). "
        f"Audit every word with a 100-Expert Panel and return the TOP 2 distinct takes scoring 98+/100 in ONLY JSON: "
        f'{{"top_2":[{{"score":99,"scenes":['
        f'{{"stage":"hook","emotion":"hook","voice":"...","title":"BINA LAPTOP | 60 DIN","sub":"Day {day} Ka Asli Junoon","pose":"excited"}},'
        f'{{"stage":"emotion","emotion":"emotion","voice":"...","title":"PHONE SE CODE | LIVE PROOF","sub":"Rs {col:,} / Rs {goal:,} Jama","pose":"emotional"}},'
        f'{{"stage":"twist","emotion":"shock","voice":"...","title":"ASLI TWIST YEH HAI","sub":"Public Ke Liye Free AI Apps","pose":"shock"}},'
        f'{{"stage":"reward","emotion":"excited","voice":"...","title":"RS 1+ WALL | TOP 20 VIP","sub":"Lifetime Free AI + Shoutout","pose":"excited"}},'
        f'{{"stage":"cta","emotion":"cta","voice":"...","title":"SHARE | COMMENT | CLICK","sub":"challangebus51.github.io","pose":"point"}}]}},...]}}'
    )
    res = gemini_json(prompt, temp=0.95)
    top2 = (res or {}).get("top_2", [])
    valid = [sanitize_scenes(t["scenes"], s) for t in top2 if isinstance(t.get("scenes"), list) and len(t["scenes"]) >= 4]
    if valid:
        return valid[:2]
    return offline_script_vault(s)

def render_take(s, scenes, words, bounds, mouth, audio_wav, beat_hz, theme, out_mp4):
    acc = theme["acc"]
    wheel, vig, sp, parts = make_wheel(theme), make_vignette(), make_sprites(acc), make_particles()
    f_tiny, f_badge, f_goal, f_ct, f_cs, f_sm = get_font(20), get_font(26), get_font(41), get_font(39), get_font(29), get_font(24)
    p_fonts = {sz: get_font(sz) for sz in range(22, 36)}
    pct = min(1.0, s["collected"] / float(max(1, s["goal"])))
    rem_amt = max(0, s["goal"] - s["collected"])
    filled_vip = min(20, max(0, s["count"]))
    spots_left = max(0, 20 - filled_vip)
    cap_groups = smooth_caption_groups(words, bounds)
    chapter_names = ["HOOK", "STORY", "TWIST", "VIP", "LINK"]
    total_dur = max(bounds[-1][1] if bounds else 25.0, len(mouth) / float(FPS))
    prev_lvl = 0.0

    proc = subprocess.Popen([
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{W}x{H}",
        "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-", "-i", audio_wav,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out_mp4
    ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    try:
        for fi, raw_lvl in enumerate(mouth):
            lvl = 0.65 * raw_lvl + 0.35 * prev_lvl
            prev_lvl = lvl
            t = fi / float(FPS)
            sc_idx, sc, el, sc_dur = len(scenes) - 1, scenes[-1], 0.0, 4.0
            for idx, (a, b) in enumerate(bounds):
                if a <= t <= b:
                    sc_idx, sc, el, sc_dur = idx, scenes[idx], t - a, max(0.5, b - a); break

            stage = sc.get("stage", "hook")
            dyn_acc = (250, 204, 21) if stage in ("emotion", "reward") else acc
            beat_phase = (t * beat_hz) % 1.0
            beat_kick = math.exp(-beat_phase * 7.0)

            shake_x, shake_y = 0, 0
            if el < 0.16:
                amp = int((1.0 - el / 0.16) * 10)
                shake_x = int(math.sin(fi * 2.7) * amp)
                shake_y = int(math.cos(fi * 3.1) * amp)

            zoom = 1.0 + 0.025 * (0.5 + 0.5 * math.sin(t * 4.2)) + 0.018 * beat_kick
            rot = wheel.rotate((t * 16.0) % 360.0, resample=Image.Resampling.BILINEAR)
            cw, ch_z = int(W / zoom), int(H / zoom)
            cx, cy = rot.width // 2 + shake_x, rot.height // 2 + shake_y
            bg = rot.crop((cx - cw // 2, cy - ch_z // 2, cx + cw // 2, cy + ch_z // 2)).resize((W, H), Image.Resampling.BILINEAR)
            bg.paste(vig, (0, 0), vig)
            d = ImageDraw.Draw(bg, "RGBA")

            for px, py0, spd, psz, tag in parts:
                py = int((py0 - t * spd) % 1160) + 240
                d.text((px + shake_x, py), tag, font=p_fonts[psz], fill=(dyn_acc[0], dyn_acc[1], dyn_acc[2], 44))

            if el < 0.12:
                fa = int((1.0 - el / 0.12) * 48)
                d.rectangle([0, 0, W, H], fill=(255, 255, 255, fa))

            # 5-Chapter Retention Bar
            seg_w = (W - 92 - 4 * 10) // 5
            for ci_bar in range(5):
                sx1 = 46 + ci_bar * (seg_w + 10)
                sx2 = sx1 + seg_w
                fill_c = (250, 204, 21, 245) if ci_bar == sc_idx else ((acc[0], acc[1], acc[2], 210) if ci_bar < sc_idx else (30, 41, 59, 210))
                d.rounded_rectangle([sx1, 52, sx2, 82], radius=12, fill=fill_c)
                txt_c = (10, 15, 28, 255) if ci_bar <= sc_idx else (148, 163, 184, 255)
                draw_centered_text(d, (sx1 + sx2) // 2, 57, chapter_names[ci_bar], f_tiny, txt_c)

            # Live Mission Progress Banner + Shimmer Spark + Loop Bridge
            d.rounded_rectangle([46, 96, W - 46, 284], radius=30, fill=(10, 18, 32, 242), outline=(acc[0], acc[1], acc[2], 240), width=4)
            d.text((80, 118), f"DAY {s['day']} / 60  |  {spots_left}/20 VIP SPOTS LEFT", font=f_badge, fill=(acc[0], acc[1], acc[2], 255))
            if (total_dur - t) <= 1.1:
                next_d = min(60, s["day"] + 1)
                d.rounded_rectangle([W - 295, 112, W - 72, 148], radius=14, fill=(250, 204, 21, 245))
                draw_centered_text(d, W - 183, 118, f"DAY {next_d} LOADING...", f_tiny, (10, 15, 28, 255))
            d.text((80, 158), f"Rs {s['collected']:,} / Rs {s['goal']:,}  ({pct*100:.1f}%)", font=f_goal, fill=(255, 255, 255, 255))
            bar_pad = int(beat_kick * 3)
            fill_x = 80 + max(30, int((W - 160) * pct))
            d.rounded_rectangle([80, 224 - bar_pad, W - 80, 254 + bar_pad], radius=15, fill=(30, 41, 59, 255))
            d.rounded_rectangle([80, 224 - bar_pad, fill_x, 254 + bar_pad], radius=15, fill=(250, 204, 21, 255))
            shim_x = 80 + int(((t * 1.4) % 1.0) * max(1, fill_x - 80))
            d.ellipse([shim_x - 12, 239 - 9, shim_x + 12, 239 + 9], fill=(255, 255, 255, 180))
            d.ellipse([fill_x - 10, 239 - 10, fill_x + 10, 239 + 10], fill=(255, 255, 255, 245))

            # Dynamic Stage Card
            ps = 1.0 if el >= 0.20 else 1.0 - (1.0 - el / 0.20) ** 3
            cy_card = int(306 + (1.0 - ps) * -45) + shake_y

            if stage == "cta":
                cta_step = min(2, int((el / sc_dur) * 3.0))
                d.rounded_rectangle([54, cy_card, W - 54, cy_card + 286], radius=30, fill=(12, 22, 40, 248), outline=(acc[0], acc[1], acc[2], 255), width=5)
                c1_col = (250, 204, 21, 255) if cta_step == 0 else (203, 213, 225, 220)
                c2_col = (250, 204, 21, 255) if cta_step == 1 else (acc[0], acc[1], acc[2], 235)
                d.text((88, cy_card + 18), "1. COMMENT MEIN APNA @INSTA_ID LIKHO", font=f_badge, fill=c1_col)
                d.text((88, cy_card + 58), "2. APNE DOST KO SHARE KAREIN", font=f_badge, fill=c2_col)
                link_bdr = (250, 204, 21, 255) if cta_step == 2 else (acc[0], acc[1], acc[2], 200)
                d.rounded_rectangle([86, cy_card + 104, W - 86, cy_card + 178], radius=18, fill=(22, 42, 68, 255), outline=link_bdr, width=4)
                d.text((114, cy_card + 123), fit_text_line(d, "3. challangebus51.github.io", f_cs, W - 210), font=f_cs, fill=(255, 255, 255, 255))
                tap = abs(math.sin(t * 7.5))
                btn_y = cy_card + 198 + int(tap * 6)
                btn_x1, btn_x2 = 185, W - 265
                d.rounded_rectangle([btn_x1, btn_y, btn_x2, btn_y + 56], radius=26, fill=(250, 204, 21, 255))
                draw_centered_text(d, (btn_x1 + btn_x2) // 2, btn_y + 12, "YAHAN CLICK KAREIN", f_badge, (10, 15, 28, 255))
                fx, fy = W - 210 - int(tap * 12), btn_y + 28 - int(tap * 8)
                rip = int(16 + (1.0 - tap) * 20)
                d.ellipse([fx - rip, fy - rip, fx + rip, fy + rip], outline=(250, 204, 21, int(tap * 220)), width=3)
                d.ellipse([fx - 14, fy - 14, fx + 18, fy + 18], fill=(255, 255, 255, 245), outline=(15, 23, 42, 255), width=4)
                d.polygon([(fx, fy), (fx + 30, fy + 14), (fx + 14, fy + 30)], fill=(255, 255, 255, 255))
            elif stage == "emotion":
                d.rounded_rectangle([62, cy_card, W - 62, cy_card + 228], radius=28, fill=(16, 26, 46, 245), outline=(250, 204, 21, 255), width=5)
                d.rounded_rectangle([W - 292, cy_card + 16, W - 82, cy_card + 48], radius=12, fill=(34, 197, 94, 235))
                draw_centered_text(d, W - 187, cy_card + 21, "100% LIVE HISAB", f_tiny, (10, 15, 28, 255))
                d.text((98, cy_card + 20), "PHONE SE CODE", font=f_ct, fill=(acc[0], acc[1], acc[2], 255))
                if s["top"]:
                    raw_top = "SUPPORTERS: " + " | ".join(s["top"][:2])
                    if d.textbbox((0, 0), clean_display_text(raw_top), font=f_sm)[2] > W - 196:
                        raw_top = "TOP #1: " + s["top"][0]
                elif s["collected"] == 0:
                    raw_top = "BE #1 FOUNDER DONOR | RS 1+ LIVE WALL"
                else:
                    raw_top = f"GOAL SE Rs {rem_amt:,} BAAKI | RS 1+ SUPPORT"
                d.text((98, cy_card + 88), fit_text_line(d, raw_top, f_sm, W - 196), font=f_sm, fill=(250, 204, 21, 255))
                d.text((98, cy_card + 140), f"Live Proof: Rs {s['collected']:,} / Rs {s['goal']:,}", font=f_cs, fill=(241, 245, 249, 255))
            elif stage == "reward":
                d.rounded_rectangle([58, cy_card, W - 58, cy_card + 252], radius=28, fill=(38, 28, 12, 248), outline=(250, 204, 21, 255), width=6)
                d.rounded_rectangle([W - 295, cy_card + 16, W - 82, cy_card + 52], radius=14, fill=(250, 204, 21, 240))
                draw_centered_text(d, W - 188, cy_card + 22, "GOLDEN VIP PASS", f_tiny, (10, 15, 28, 255))
                d.text((94, cy_card + 22), "RS 1+ = LIVE WALL", font=f_ct, fill=(250, 204, 21, 255))
                d.text((94, cy_card + 86), f"Top 20 VIP ({spots_left} Left) = Free AI Apps", font=f_cs, fill=(255, 255, 255, 255))
                slot_w = (W - 188 - 19 * 6) // 20
                for si in range(20):
                    sx = 94 + si * (slot_w + 6)
                    sc_col = (100, 116, 139, 180) if si < filled_vip else (250, 204, 21, 245)
                    d.rounded_rectangle([sx, cy_card + 140, sx + slot_w, cy_card + 160], radius=5, fill=sc_col)
                d.text((94, cy_card + 180), "Comment @InstaID = Live Shoutout!", font=f_sm, fill=(acc[0], acc[1], acc[2], 255))
            else:
                border = (250, 204, 21, 255) if stage == "hook" else (acc[0], acc[1], acc[2], 255)
                tag_lbl = "LIVE CHALLENGE" if stage == "hook" else "PUBLIC UNLOCK"
                d.rounded_rectangle([66, cy_card, W - 66, cy_card + 192], radius=28, fill=(18, 28, 48, 244), outline=border, width=5)
                d.rounded_rectangle([102, cy_card + 16, 315, cy_card + 48], radius=12, fill=border)
                draw_centered_text(d, 208, cy_card + 21, tag_lbl, f_tiny, (10, 15, 28, 255))
                d.text((102, cy_card + 62), fit_text_line(d, sc["title"], f_ct, W - 204), font=f_ct, fill=border)
                d.text((102, cy_card + 124), fit_text_line(d, sc["sub"], f_cs, W - 204), font=f_cs, fill=(241, 245, 249, 255))

            bob_y = int(math.sin(t * 5.8) * 10 - lvl * 15)
            char_cx = (W // 2) - 20 + shake_x
            ring_cy = 890 + bob_y + shake_y
            ring_r = int(245 + lvl * 32 + beat_kick * 12)
            d.ellipse([char_cx - ring_r, ring_cy - ring_r, char_cx + ring_r, ring_cy + ring_r], outline=(dyn_acc[0], dyn_acc[1], dyn_acc[2], 105), width=6)

            ms = "wide" if lvl > 0.40 else ("half" if lvl > 0.15 else ("smile" if stage == "cta" and lvl <= 0.05 else "closed"))
            ch = sp[(ms, sc.get("pose", "point"), (fi % 88) in (0, 1, 2))]
            tilt_deg = math.sin(t * 6.0) * 1.4 + beat_kick * 1.6 * (1 if (fi // 15) % 2 == 0 else -1)
            ch_rot = ch.rotate(tilt_deg, resample=Image.Resampling.BILINEAR)
            bg.paste(ch_rot, (char_cx - ch_rot.width // 2, 595 + bob_y + shake_y), ch_rot)

            num_bars, bar_gap = 24, 14
            wf_start_x = (W - (num_bars * bar_gap)) // 2
            for bi in range(num_bars):
                dist_c = 1.0 - abs(bi - (num_bars - 1) / 2.0) / (num_bars / 2.0)
                bh = int(8 + (lvl * 42 + beat_kick * 14) * (0.4 + 0.6 * dist_c) * abs(math.sin(t * 14.0 + bi * 0.7)))
                bx = wf_start_x + bi * bar_gap
                d.rounded_rectangle([bx, 1255 - bh, bx + 7, 1255], radius=4, fill=(dyn_acc[0], dyn_acc[1], dyn_acc[2], 215))

            active_chk, active_j = None, -1
            for grp in cap_groups:
                if grp and grp[0]["s"] <= t <= grp[-1]["e"]:
                    active_chk = grp
                    for j, w in enumerate(grp):
                        if w["s"] <= t <= w["e"]:
                            active_j = j; break
                    if active_j == -1:
                        active_j = max(0, sum(1 for w in grp if t >= w["s"]) - 1)
                    break

            if active_chk:
                sz = 60
                f_cap = get_font(sz)
                while sz > 30:
                    bbs = [d.textbbox((0, 0), clean_display_text(x["w"]).upper(), font=f_cap) for x in active_chk]
                    ww = [max(1, b[2] - b[0]) for b in bbs]
                    if sum(ww) + 26 * max(0, len(active_chk) - 1) <= W - 180:
                        break
                    sz -= 4; f_cap = get_font(sz)
                bbs = [d.textbbox((0, 0), clean_display_text(x["w"]).upper(), font=f_cap) for x in active_chk]
                ww = [max(1, b[2] - b[0]) for b in bbs]
                line_w = sum(ww) + 26 * max(0, len(active_chk) - 1)
                box_x1 = max(48, (W - line_w) // 2 - 38)
                box_x2 = min(W - 48, (W + line_w) // 2 + 38)
                d.rounded_rectangle([box_x1, 1273, box_x2, 1412], radius=28, fill=(8, 13, 24, 236), outline=(dyn_acc[0], dyn_acc[1], dyn_acc[2], 135), width=2)
  d.rounded_rectangle([box_x1, 1273, box_x2, 1412], radius=28, fill=(8, 13, 24, 236), outline=(dyn_acc[0], dyn_acc[1], dyn_acc[2], 135), width=2)
                cur_x = (W - line_w) // 2
                for j, x in enumerate(active_chk):
                    txt_u = clean_display_text(x["w"]).upper()
                    gh = max(1, bbs[j][3] - bbs[j][1])
                    gx = cur_x - bbs[j][0]
                    gy = 1342 - (gh // 2) - bbs[j][1]
                    if j == active_j:
                        d.rounded_rectangle([cur_x - 14, 1294, cur_x + ww[j] + 14, 1390], radius=16, fill=(255, 230, 0, 255))
                        d.text((gx, gy - 2), txt_u, font=f_cap, fill=(10, 15, 28, 255))
                    else:
                        d.text((gx, gy), txt_u, font=f_cap, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0))
                    cur_x += ww[j] + 26

            d.rounded_rectangle([110, 1435, W - 110, 1498], radius=28, fill=(15, 23, 42, 232), outline=(acc[0], acc[1], acc[2], 200), width=3)
            draw_centered_text(d, W // 2, 1450, "Comment @InstaID | Share Dost Ko | Bio Link", f_sm, (226, 232, 240, 255))
            proc.stdin.write(bg.tobytes())
    finally:
        if proc.stdin:
            try:
                proc.stdin.close()
            except Exception:
                pass
        rc = proc.wait()
        err_msg = proc.stderr.read().decode("utf-8", errors="ignore")[-400:] if proc.stderr else ""
        if proc.stderr:
            proc.stderr.close()
        if rc != 0:
            raise RuntimeError(f"FFmpeg failed ({rc}): {err_msg}")

def verify_av_quality(mp4_path, expected_dur):
    if expected_dur < 14.0 or not os.path.exists(mp4_path) or os.path.getsize(mp4_path) < 150000:
        return False, -99.0
    res = subprocess.run(["ffmpeg", "-hide_banner", "-i", mp4_path, "-af", "volumedetect", "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    info = res.stderr.decode("utf-8", errors="ignore")
    if ("Video:" not in info) or ("Audio:" not in info):
        return False, -99.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", info)
    if m_dur:
        enc_dur = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
        if enc_dur < 13.5:
            return False, -99.0
    m_vol = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", info)
    m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", info)
    mean_db = float(m_vol.group(1)) if m_vol else -16.0
    max_db = float(m_max.group(1)) if m_max else -1.0
    return (-30.0 <= mean_db <= -7.0) and (max_db <= 1.5), mean_db

def offline_technical_score(dur, mean_db, frame_stds, sc_list):
    sc = 88
    if 20.0 <= dur <= 38.0:
        sc += 4
    if -19.0 <= mean_db <= -12.0:
        sc += 4
    if frame_stds and min(frame_stds) > 35.0:
        sc += 2
    full_txt = " ".join(x.get("voice", "").lower() for x in sc_list)
    if ("share" in full_txt) and ("comment" in full_txt or "insta" in full_txt):
        sc += 1
    return min(99, sc)
  
def judge_rendered_takes(candidates):
    valid_cands = []
    for c in candidates:
        ok, db = verify_av_quality(c[0], c[1])
        if ok:
            valid_cands.append((c[0], c[1], c[2], c[3], db))
    if not valid_cands:
        raise RuntimeError("No valid rendered video passed A/V loudness verification")

    best_item = valid_cands[0]
    best_score, fix_note = 96, ""
    frames_b64, meta, local_scores = [], [], []
    for t_idx, (mp4_p, dur, sc_list, t_lbl, mean_db) in enumerate(valid_cands):
        stds = []
        meta.append({
            "choice_num": t_idx + 1,
            "label": t_lbl,
            "images_range": f"Images {t_idx * 4 + 1} to {t_idx * 4 + 4} (Hook, Emotion, VIP Reward, Click CTA)",
            "duration": round(dur, 1),
            "audio_mean_db": mean_db,
            "script": [x["voice"] for x in sc_list],
        })
        for f_i, pct in enumerate((0.06, 0.30, 0.66, 0.93)):
            jp = f"tmp_qc_t{t_idx}_{f_i}.jpg"
            subprocess.run(["ffmpeg", "-y", "-ss", f"{dur * pct:.2f}", "-i", mp4_p, "-vframes", "1", "-vf", "scale=320:568", "-q:v", "6", jp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(jp):
                with Image.open(jp) as im_chk:
                    arr = np.asarray(im_chk.convert("RGB"))
                    if float(arr.mean()) < 16.0:
                        continue
                    stds.append(float(arr.std()))
                with open(jp, "rb") as f:
                    frames_b64.append(base64.b64encode(f.read()).decode("utf-8"))
        local_scores.append(offline_technical_score(dur, mean_db, stds, sc_list))

    if local_scores:
        loc_best = int(np.argmax(local_scores))
        best_item = valid_cands[loc_best]
        best_score = local_scores[loc_best]

    if frames_b64:
        time.sleep(2.0)
        vis_prompt = (
            "Act as a 100-Expert Visual, Emotional & Conversion Watch Board inspecting 4 sequential frames per rendered Reel take. "
            "Score each take on a 100-point scale: Emotional Storytelling & Trust (30), Visual Contrast & Instagram Safe-Zone Layout (25), "
            "Donation Trigger ('Rs 1+ Live Wall' + 'Top 20 VIP') (25), and Viral CTA ('Comment @InstaID', 'Share Dost Ko', 'YAHAN CLICK KAREIN') (20). "
            'Pick the #1 highest-scoring take and return ONLY JSON: {"winner_take": 1, "score": 99, "fix_note": "", "reason": "..."}. '
            f"Takes metadata: {json.dumps(meta)}"
        )
        res = gemini_json(vis_prompt, images_b64=frames_b64, temp=0.2)
        if res:
            w_idx = max(0, min(len(valid_cands) - 1, int(res.get("winner_take", 1)) - 1))
            best_score = int(res.get("score", 98))
            fix_note = str(res.get("fix_note") or "")
            best_item = valid_cands[w_idx]
            print(f"100-Expert Watch Board Winner: {best_item[3]} | Score: {best_score}/100 | {res.get('reason', '')}")
        else:
            print(f"100-Expert Offline Technical Board Winner: {best_item[3]} | Score: {best_score}/100")

    best_path, best_dur, w_sc, best_lbl, _ = best_item
    return best_path, best_score, w_sc[0]["voice"], fix_note, (best_path, best_dur, w_sc, best_lbl)
  
def cleanup_temp_files():
    for fp in glob.glob("tmp_*"):
        try:
            os.remove(fp)
        except Exception:
            pass

if __name__ == "__main__":
    try:
        st = load_stats()
        hist = load_history()
        raw_scripts = get_top_2_scripts(st, hist) + get_emotional_donation_scripts(st, hist)
        seen_fps, unique_scripts = set(), []
        for sc_item in raw_scripts:
            fp = scene_fingerprint(sc_item)
            if fp not in seen_fps:
                seen_fps.add(fp)
                unique_scripts.append(sc_item)

        rendered = []
        for idx, sc_list in enumerate(unique_scripts[:4]):
            theme = ALL_THEMES[idx % len(ALL_THEMES)]
            mp4_name = f"tmp_take_{idx + 1}.mp4"
            lbl = f"Take #{idx + 1} ({theme['name']})"
            print(f"=== SHOOTING {lbl} ===")
            w, b, m, dur, wav_p, b_hz = build_emotional_audio(sc_list, idx + 1)
            if not audit_timeline_sync(w, b, dur):
                print(f"{lbl} skipped by pre-render timeline gate")
                continue
            render_take(st, sc_list, w, b, m, wav_p, b_hz, theme, mp4_name)
            rendered.append((mp4_name, dur, sc_list, lbl))

        win_mp4, win_score, win_hook, note, best_tuple = judge_rendered_takes(rendered)
        reshoot_idx = len(rendered) + 1
        while win_score < 98 and note and reshoot_idx <= 6:
            dc_lbl = f"Director's Cut #{reshoot_idx}"
            print(f"100-Expert Board requested {dc_lbl}: {note}")
            dc_list = get_emotional_donation_scripts(st, hist, fix_note=note)
            dc_sc = dc_list[0]
            if scene_fingerprint(dc_sc) in seen_fps:
                break
            seen_fps.add(scene_fingerprint(dc_sc))
            dc_mp4 = f"tmp_take_{reshoot_idx}.mp4"
            w, b, m, dur, wav_p, b_hz = build_emotional_audio(dc_sc, reshoot_idx)
            if audit_timeline_sync(w, b, dur):
                render_take(st, dc_sc, w, b, m, wav_p, b_hz, ALL_THEMES[(reshoot_idx - 1) % len(ALL_THEMES)], dc_mp4)
                win_mp4, win_score, win_hook, note, best_tuple = judge_rendered_takes([best_tuple, (dc_mp4, dur, dc_sc, dc_lbl)])
            reshoot_idx += 1

        if os.path.abspath(win_mp4) != os.path.abspath("latest_reel.mp4"):
            shutil.copyfile(win_mp4, "latest_reel.mp4")
        save_history(hist, win_hook, win_score)
        print(f"FINAL MASTER READY (Score: {win_score}/100): latest_reel.mp4")
    finally:
        cleanup_temp_files()
  
