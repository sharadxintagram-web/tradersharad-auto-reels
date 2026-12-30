import asyncio
import datetime as dt
import json
import math
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = "out"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1080, 1920
FPS = 30
VOICE = "hi-IN-MadhurNeural"

def get_font(size, bold=True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

FONT_HERO = get_font(76, True)
FONT_TITLE = get_font(56, True)
FONT_SUB = get_font(40, True)
FONT_BODY = get_font(34, False)
FONT_TAG = get_font(28, True)
FONT_WM = get_font(24, True)

def today_ist():
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    return dt.datetime.now(ist)

async def tts_to_mp3(text, out_mp3):
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=VOICE, rate="+12%")
    await comm.save(out_mp3)

def get_audio_duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]).decode().strip()
    return float(out)

def make_sfx_bed(dur, out_wav):
    sr = 24000
    n = int(dur * sr)
    t = np.linspace(0, dur, n, endpoint=False)
    bed = 0.022 * np.sin(2 * np.pi * 65.4 * t) + 0.014 * np.sin(2 * np.pi * 98.0 * t)
    bed *= (0.7 + 0.3 * np.sin(2 * np.pi * 0.5 * t))
    for sec in np.arange(0.0, dur, 3.0):
        idx = int(sec * sr)
        elen = int(0.18 * sr)
        if idx + elen < n:
            lt = np.linspace(0, 1, elen)
            env = np.maximum(0.0, np.sin(np.pi * lt)) ** 1.5
            bed[idx:idx + elen] += 0.075 * env * np.sin(2 * np.pi * np.linspace(420, 740, elen) * lt)
    pcm = np.clip(bed * 32767, -32767, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def draw_bg(img, t, accent, bg_top, bg_bot):
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(0, H, 16):
        frac = y / H
        r = int(bg_top[0] * (1 - frac) + bg_bot[0] * frac)
        g = int(bg_top[1] * (1 - frac) + bg_bot[1] * frac)
        b = int(bg_top[2] * (1 - frac) + bg_bot[2] * frac)
        d.rectangle([0, y, W, y + 16], fill=(r, g, b, 255))

    shift = int((t * 36) % 90)
    gc = (min(255, bg_top[0] + 18), min(255, bg_top[1] + 22), min(255, bg_top[2] + 30), 255)
    for x in range(-90 + shift, W + 90, 90):
        d.line([(x, 0), (x, H)], fill=gc, width=1)
    for y in range(-90 + shift, H + 90, 90):
        d.line([(0, y), (W, y)], fill=gc, width=1)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    pulse = 0.5 + 0.5 * math.sin(t * 2.2)
    cx = int(W * (0.28 + 0.44 * pulse))
    od.ellipse([cx - 320, 80, cx + 320, 720], fill=accent + (30,))
    od.ellipse([W - cx - 220, 1050, W - cx + 220, 1490], fill=accent + (18,))
    img.alpha_composite(overlay)
    return ImageDraw.Draw(img, "RGBA")

def draw_pill(d, text, accent, y=280):
    bbox = d.textbbox((0, 0), text, font=FONT_TAG)
    pw = (bbox[2] - bbox[0]) + 56
    px = (W - pw) // 2
    d.rounded_rectangle([px, y, px + pw, y + 54], radius=27, fill=accent + (245,))
    d.text((W // 2, y + 27), text, font=FONT_TAG, fill=(10, 12, 18), anchor="mm")

def draw_card(d, x1, y1, x2, y2):
    d.rounded_rectangle([x1, y1, x2, y2], radius=28, fill=(16, 22, 36, 240), outline=(70, 90, 120, 180), width=3)

def draw_candles(d, candles, x0, y0, cw, gap, up_c=(34, 197, 94), dn_c=(239, 68, 68)):
    for i, (o, h, l, c) in enumerate(candles):
        x = x0 + i * (cw + gap)
        col = up_c if c >= o else dn_c
        d.line([(x + cw // 2, y0 - h), (x + cw // 2, y0 - l)], fill=col, width=6)
        top = y0 - max(o, c)
        bot = y0 - min(o, c)
        if bot - top < 8:
            bot = top + 8
        d.rounded_rectangle([x, top, x + cw, bot], radius=6, fill=col)

def draw_progress(d, frac, accent):
    d.rectangle([0, 0, W, 12], fill=(255, 255, 255, 55))
    d.rectangle([0, 0, int(W * frac), 12], fill=accent + (255,))

def draw_watermark(d, y=1305):
    d.text((W // 2, y), "@tradersharad2020  |  EDUCATIONAL ONLY", font=FONT_WM, fill=(180, 192, 212, 210), anchor="mm")

def build_daily_specs(now):
    d_idx = now.toordinal()
    date_str = now.strftime("%b %d").upper()

    news_items = [
        ("MARKET CHECKLIST", "BEFORE 9:15 AM", "1. Nifty Key Levels\n2. Gold & Crude Move\n3. USD-INR Trend",
         "सुबह सवा नौ से पहले ये तीन चीजें जरूर चेक करो। निफ्टी के की-लेवल्स, गोल्ड और क्रूड ऑयल की दिशा, और डॉलर के मुकाबले रुपया। अगर तीनों एक दिशा में हैं तो ट्रेड आसान है, नहीं तो साइडवेज मार्केट में ओवरट्रेड मत करो। सेव करो और ट्रेडर दोस्त को भेजो।"),
        ("OPENING BELL RULE", "FIRST 15 MINUTES", "NO FOMO ENTRY\nWait For Range\nLet Liquidity Clear",
         "सुबह मार्केट खुलते ही पहले पंद्रह मिनट में ट्रेड मत लो। इस समय रिटेल और बड़े प्लेयर्स के ऑर्डर आपस में टकराते हैं। पहले हाई और लो बनने दो, फिर ब्रेकआउट या रीटेस्ट देखो। यह नियम आपके कई फालतू स्टॉप लॉस बचाएगा। दोस्त को भेजो।"),
    ]
    n_l1, n_l2, n_body, n_vo = news_items[d_idx % len(news_items)]

    quizzes = [
        ("FAKEOUT OR REAL?", "RES: 25,500", "SELL", "Long wick + low volume = Trap",
         "बताओ यहाँ बाय करोगे या सेल? प्राइस रेजिस्टेंस के ऊपर गया लेकिन लंबी विक और कम वॉल्यूम है। तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है सेल। यह क्लासिक लिक्विडिटी ट्रैप है। आपने क्या सोचा था? कमेंट करो और दोस्त को चैलेंज करो।"),
        ("SUPPORT BOUNCE?", "SUP: 25,000", "WAIT", "Wait for green close confirmation",
         "जल्दी बताओ, यहाँ तुरंत बाय करोगे या रुक जाओगे? प्राइस सपोर्ट पर है लेकिन अभी तक कोई स्ट्रॉन्ग ग्रीन कैंडल क्लोज नहीं हुई। तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है वेट। बिना कन्फर्मेशन एंट्री लेना सबसे बड़ी गलती है। दोस्त को भेजो।"),
    ]
    q_title, q_lvl, q_ans, q_why, q_vo = quizzes[d_idx % len(quizzes)]

    smcs = [
        ("EQUAL HIGHS", "EQH TRAP", "SWEEP -> ENTRY", "Smart money hunts stops above EQH",
         "अगर चार्ट पर दो बराबर हाई दिखें, तो तुरंत शॉर्ट मत करो। इसे इक्वल हाई लिक्विडिटी कहते हैं। पहले स्मार्ट मनी ऊपर जाकर स्टॉप लॉस स्वीप करती है, फिर असली गिरावट शुरू होती है। पहले स्वीप होने दो, फिर एंट्री लो। अभी सेव करो।"),
        ("ORDER BLOCK", "OB ZONE", "RETEST -> GO", "Wait for price to tap OB before entry",
         "ब्रेकआउट के पीछे कभी मत भागो। असली एंट्री अक्सर ऑर्डर ब्लॉक के रीटेस्ट पर मिलती है। स्मार्ट मनी जहाँ से बड़ा मूव शुरू करती है, प्राइस वापस उस ज़ोन में आता है। धैर्य रखो और रीटेस्ट का इंतज़ार करो। यह चीट शीट सेव कर लो।"),
    ]
    s_l1, s_l2, s_rule, s_why, s_vo = smcs[d_idx % len(smcs)]

    povs = [
        ("STOP CHECKING P&L", "EVERY 30s", "SET SL + TP\nCLOSE THE APP.",
         "क्या आप भी ट्रेड लेते ही हर तीस सेकंड में पी एंड एल देखते रहते हो? छोटा सा रेड दिखते ही डर और छोटा ग्रीन दिखते ही जल्दी एग्जिट। रूल सिंपल है: स्टॉप लॉस और टारगेट लगाओ, और ऐप बंद कर दो। उस दोस्त को भेजो जो बार-बार चार्ट देखता है।"),
        ("REVENGE TRADING", "KILLS ACCOUNTS", "1 LOSS = PAUSE\nCOME BACK TOMORROW.",
         "एक लॉस के बाद तुरंत उसे रिकवर करने के लिए दूसरा ट्रेड मत लो। इसे रिवेंज ट्रेडिंग कहते हैं और यह आपका पूरा प्रॉफिट साफ कर देती है। लॉस के बाद पंद्रह मिनट ब्रेक लो या दिन बंद कर दो। यह रील सेव करो और अपने दोस्त को भेजो।"),
    ]
    p_l1, p_l2, p_rule, p_vo = povs[d_idx % len(povs)]

    return [
        {
            "key": "r1_news",
            "slot_ist": "08:30",
            "badge": f"MORNING BRIEFING  |  {date_str}",
            "title": f"{n_l1} — {n_l2}",
            "cover_l1": n_l1, "cover_l2": n_l2, "cover_sub": f"{date_str} Pre-Market Checklist",
            "accent": (56, 189, 248), "bg_top": (10, 18, 36), "bg_bot": (5, 8, 18),
            "vo": n_vo,
            "mode": "text_card", "card_title": n_l2, "card_body": n_body,
            "caption": f"{date_str} morning market checklist before 9:15 AM!\n\n{n_body}\n\nSave & share with a trader friend.\n\n#nifty50 #stockmarketindia #intradaytrading #tradingdiscipline #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r2_quiz",
            "slot_ist": "13:00",
            "badge": "CHART QUIZ  |  BUY OR SELL?",
            "title": q_title,
            "cover_l1": "BUY OR SELL?", "cover_l2": q_lvl, "cover_sub": "Comment before reveal!",
            "accent": (250, 204, 21), "bg_top": (20, 18, 34), "bg_bot": (8, 8, 16),
            "vo": q_vo,
            "mode": "quiz", "level": q_lvl, "answer": q_ans, "why": q_why,
            "caption": f"Chart Quiz: {q_title} ({q_lvl})\n\nComment your answer BEFORE the reveal & challenge a trader friend!\n\n#priceaction #chartquiz #stockmarketindia #nifty50 #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r3_smc",
            "slot_ist": "17:00",
            "badge": "SMC CHEAT SHEET  |  1 CONCEPT",
            "title": f"{s_l1} — {s_l2}",
            "cover_l1": s_l1, "cover_l2": s_l2, "cover_sub": s_rule,
            "accent": (34, 197, 94), "bg_top": (10, 26, 22), "bg_bot": (6, 10, 12),
            "vo": s_vo,
            "mode": "smc", "l1": s_l1, "rule": s_rule, "why": s_why,
            "caption": f"SMC Cheat Sheet: {s_l1} ({s_l2})\n\nRule: {s_rule}\n{s_why}\n\nSave this for your next trade!\n\n#smartmoneyconcepts #priceaction #stockmarketindia #tradingstrategy #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r4_pov",
            "slot_ist": "19:00",
            "badge": "TRADING PSYCHOLOGY  |  POV",
            "title": f"{p_l1} {p_l2}",
            "cover_l1": p_l1, "cover_l2": p_l2, "cover_sub": "Discipline Beats Strategy",
            "accent": (244, 114, 182), "bg_top": (26, 14, 28), "bg_bot": (9, 7, 15),
            "vo": p_vo,
            "mode": "text_card", "card_title": f"{p_l1} {p_l2}", "card_body": p_rule,
            "caption": f"{p_l1} {p_l2}!\n\n{p_rule}\n\nSend this to a trader friend who needs this reminder today.\n\n#tradingpsychology #tradingdiscipline #stockmarketindia #riskmanagement #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
    ]

def render_one(spec, date_slug):
    key = spec["key"]
    mp3_path = f"{OUT_DIR}/{key}.mp3"
    sfx_path = f"{OUT_DIR}/{key}_sfx.wav"
    mp4_name = f"{key}_{date_slug}.mp4"
    cover_name = f"{key}_{date_slug}_cover.png"
    mp4_path = f"{OUT_DIR}/{mp4_name}"
    cover_path = f"{OUT_DIR}/{cover_name}"

    asyncio.run(tts_to_mp3(spec["vo"], mp3_path))
    dur = max(20.0, get_audio_duration(mp3_path) + 0.5)
    make_sfx_bed(dur, sfx_path)
    total_frames = int(dur * FPS)
    accent, bg_top, bg_bot = spec["accent"], spec["bg_top"], spec["bg_bot"]

    # Cover PNG
    cov = Image.new("RGBA", (W, H), bg_top + (255,))
    cd = draw_bg(cov, 0.5, accent, bg_top, bg_bot)
    draw_pill(cd, spec["badge"], accent, y=310)
    cd.text((W // 2, 570), spec["cover_l1"], font=FONT_HERO, fill=(255, 255, 255), anchor="mm")
    cd.text((W // 2, 690), spec["cover_l2"], font=FONT_HERO, fill=accent, anchor="mm")
    draw_card(cd, 120, 820, 960, 1020)
    cd.text((W // 2, 920), spec["cover_sub"], font=FONT_SUB, fill=(225, 232, 245), anchor="mm")
    draw_watermark(cd, y=1260)
    cov.convert("RGB").save(cover_path, "PNG")

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", mp3_path, "-i", sfx_path,
        "-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        "-t", f"{dur:.2f}", mp4_path
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for fi in range(total_frames):
        t = fi / FPS
        frac = fi / max(1, total_frames - 1)
        img = Image.new("RGBA", (W, H), bg_top + (255,))
        d = draw_bg(img, t, accent, bg_top, bg_bot)
        draw_progress(d, frac, accent)
        draw_pill(d, spec["badge"], accent, y=275)

        if spec["mode"] == "quiz":
            draw_card(d, 90, 410, 990, 1010)
            d.line([(130, 560), (950, 560)], fill=accent, width=5)
            d.text((930, 526), spec["level"], font=FONT_TAG, fill=accent, anchor="rm")
            candles = [(40, 120, 20, 100), (100, 190, 80, 170), (170, 250, 150, 230), (230, 310, 210, 280), (280, 420, 240, 260)]
            draw_candles(d, candles, 200, 930, 75, 55)
            if t < dur * 0.42:
                d.text((W // 2, 468), "BUY OR SELL?", font=FONT_HERO, fill=(255, 255, 255), anchor="mm")
            elif t < dur * 0.62:
                cnum = max(1, 3 - int((t - dur * 0.42) / max(0.5, (dur * 0.2) / 3)))
                d.text((W // 2, 468), f"THINK... {cnum}", font=FONT_HERO, fill=accent, anchor="mm")
            else:
                d.text((W // 2, 468), f"ANSWER: {spec['answer']}", font=FONT_HERO, fill=(239, 68, 68), anchor="mm")
                d.text((W // 2, 975), spec["why"], font=FONT_BODY, fill=(225, 232, 245), anchor="mm")
        elif spec["mode"] == "smc":
            draw_card(d, 90, 410, 990, 1010)
            d.line([(150, 660), (930, 660)], fill=(250, 204, 21), width=4)
            c = [(30, 150, 20, 140), (140, 160, 80, 90), (90, 155, 70, 145), (145, 290, 130, 160), (160, 175, 20, 40)]
            draw_candles(d, c, 190, 880, 75, 55)
            if t < dur * 0.55:
                d.text((W // 2, 470), spec["l1"], font=FONT_HERO, fill=(255, 255, 255), anchor="mm")
                d.text((W // 2, 945), spec["why"], font=FONT_BODY, fill=(220, 228, 240), anchor="mm")
            else:
                d.text((W // 2, 470), spec["rule"], font=FONT_TITLE, fill=accent, anchor="mm")
                d.text((W // 2, 945), "SAVE THIS CHEAT SHEET", font=FONT_SUB, fill=(34, 197, 94), anchor="mm")
        else:
            d.text((W // 2, 480), spec["cover_l1"], font=FONT_HERO, fill=(255, 255, 255), anchor="mm")
            d.text((W // 2, 580), spec["cover_l2"], font=FONT_TITLE, fill=accent, anchor="mm")
            draw_card(d, 100, 670, 980, 1040)
            lines = spec["card_body"].split("\n")
            start_y = 855 - (len(lines) - 1) * 42
            for li, line in enumerate(lines):
                d.text((W // 2, start_y + li * 84), line, font=FONT_SUB, fill=(235, 240, 248), anchor="mm")

        draw_watermark(d, y=1305)
        proc.stdin.write(img.convert("RGB").tobytes())

    proc.stdin.close()
    err = proc.stderr.read()
    ret = proc.wait()
    for tmp in (mp3_path, sfx_path):
        if os.path.exists(tmp):
            os.remove(tmp)
    if ret != 0:
        raise RuntimeError(f"FFmpeg error ({key}): {err.decode(errors='ignore')[-500:]}")
    return {
        "key": key,
        "slot_ist": spec["slot_ist"],
        "title": spec["title"],
        "mp4_path": mp4_path,
        "cover_path": cover_path,
        "filename": mp4_name,
        "cover_filename": cover_name,
        "caption": spec["caption"],
        "duration_s": round(dur, 2),
        "size_mb": round(os.path.getsize(mp4_path) / (1024 * 1024), 2),
    }

def main():
    now = today_ist()
    date_slug = now.strftime("%Y%m%d")
    specs = build_daily_specs(now)
    manifest = {"date_ist": now.strftime("%Y-%m-%d"), "reels": []}
    for spec in specs:
        item = render_one(spec, date_slug)
        manifest["reels"].append(item)
        print(f"BUILT {item['filename']} | {item['duration_s']}s | {item['size_mb']} MB")
    with open(f"{OUT_DIR}/batch_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
