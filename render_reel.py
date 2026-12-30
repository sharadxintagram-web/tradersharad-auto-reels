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

FONT_HERO = get_font(82, True)
FONT_TITLE = get_font(60, True)
FONT_SUB = get_font(42, True)
FONT_CAP = get_font(54, True)
FONT_BODY = get_font(34, False)
FONT_TAG = get_font(28, True)
FONT_WM = get_font(24, True)

def today_ist():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))

def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3

def gemini_tts_puck(text, out_wav):
    """Generate Hindi voiceover using Gemini TTS 'Puck' voice if GEMINI_API_KEY is set."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False
    import base64
    import urllib.request
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": "Puck"}
                }
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    audio_b64 = None
    for p in parts:
        inline = p.get("inlineData") or {}
        if inline.get("data"):
            audio_b64 = inline["data"]
            break
    if not audio_b64:
        return False
    pcm = base64.b64decode(audio_b64)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(pcm)
    return True

async def tts_to_audio(text, out_path):
    wav_try = out_path.rsplit(".", 1)[0] + "_puck.wav"
    try:
        if gemini_tts_puck(text, wav_try):
            return wav_try
    except Exception as e:
        print(f"Gemini TTS Puck fallback to edge-tts: {e}")
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=VOICE, rate="+15%")
    await comm.save(out_path)
    return out_path

def get_audio_duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]).decode().strip()
    return float(out)

def make_sfx_bed(dur, out_wav, style="dark"):
    sr = 24000
    n = int(dur * sr)
    t = np.linspace(0, dur, n, endpoint=False)
    base_f = 58.0 if style == "dark" else 82.4
    bed = 0.020 * np.sin(2 * np.pi * base_f * t) + 0.012 * np.sin(2 * np.pi * base_f * 1.5 * t)
    bed *= (0.65 + 0.35 * np.sin(2 * np.pi * 0.6 * t))
    # Subtle cut whoosh every 2.5s for retention pacing
    for sec in np.arange(0.0, dur, 2.5):
        idx = int(sec * sr)
        elen = int(0.14 * sr)
        if idx + elen < n:
            lt = np.linspace(0, 1, elen)
            env = np.maximum(0.0, np.sin(np.pi * lt)) ** 1.5
            bed[idx:idx + elen] += 0.075 * env * np.sin(2 * np.pi * np.linspace(380, 820, elen) * lt)
    pcm = np.clip(bed * 32767, -32767, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def chunk_caption(text, size=3):
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)] or [text]

def draw_kinetic_caption(d, chunks, frac, color, bg_box=(10, 12, 18, 220), y=1115):
    idx = min(len(chunks) - 1, int(frac * len(chunks)))
    txt = chunks[idx].upper()
    bbox = d.textbbox((0, 0), txt, font=FONT_CAP)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 34, 18
    x1 = (W - tw) // 2 - pad_x
    x2 = (W + tw) // 2 + pad_x
    d.rounded_rectangle([x1, y - th // 2 - pad_y, x2, y + th // 2 + pad_y], radius=20, fill=bg_box)
    d.text((W // 2, y), txt, font=FONT_CAP, fill=color, anchor="mm")

def draw_gradient_bg(img, c1, c2, t, accent, light_mode=False):
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(0, H, 16):
        f = y / H
        col = tuple(int(c1[i] * (1 - f) + c2[i] * f) for i in range(3)) + (255,)
        d.rectangle([0, y, W, y + 16], fill=col)

    shift = int((t * 42) % 90)
    gc = (210, 200, 185, 255) if light_mode else (min(255, c1[0] + 18), min(255, c1[1] + 22), min(255, c1[2] + 30), 255)
    for x in range(-90 + shift, W + 90, 90):
        d.line([(x, 0), (x, H)], fill=gc, width=1)
    for y in range(-90 + shift, H + 90, 90):
        d.line([(0, y), (W, y)], fill=gc, width=1)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov, "RGBA")
    pulse = 0.5 + 0.5 * math.sin(t * 2.6)
    cx = int(W * (0.24 + 0.52 * pulse))
    alpha = 22 if light_mode else 34
    od.ellipse([cx - 330, 110, cx + 330, 770], fill=accent + (alpha,))
    od.ellipse([W - cx - 220, 1020, W - cx + 220, 1460], fill=accent + (alpha // 2,))
    img.alpha_composite(ov)
    return ImageDraw.Draw(img, "RGBA")

def draw_pill(d, text, bg, fg=(10, 12, 18), y=278):
    bbox = d.textbbox((0, 0), text, font=FONT_TAG)
    pw = (bbox[2] - bbox[0]) + 56
    px = (W - pw) // 2
    d.rounded_rectangle([px, y, px + pw, y + 54], radius=27, fill=bg + (248,))
    d.text((W // 2, y + 27), text, font=FONT_TAG, fill=fg, anchor="mm")

def draw_progress(d, frac, accent):
    d.rectangle([0, 0, W, 12], fill=(255, 255, 255, 65))
    d.rectangle([0, 0, int(W * frac), 12], fill=accent + (255,))

def draw_animated_candles(d, candles, x0, y0, cw, gap, progress=1.0, up_c=(34, 197, 94), dn_c=(239, 68, 68)):
    n = len(candles)
    for i, (o, h, l, c) in enumerate(candles):
        local_p = ease_out((progress * (n + 0.6)) - i)
        if local_p <= 0.01:
            continue
        mid = (o + c) / 2
        cur_o = mid + (o - mid) * local_p
        cur_c = mid + (c - mid) * local_p
        cur_h = mid + (h - mid) * local_p
        cur_l = mid + (l - mid) * local_p
        x = x0 + i * (cw + gap)
        col = up_c if c >= o else dn_c
        d.line([(x + cw // 2, y0 - cur_h), (x + cw // 2, y0 - cur_l)], fill=col, width=7)
        top = y0 - max(cur_o, cur_c)
        bot = y0 - min(cur_o, cur_c)
        if bot - top < 10:
            bot = top + 10
        d.rounded_rectangle([x, top, x + cw, bot], radius=7, fill=col)

def draw_wm(d, color=(185, 195, 215, 210), y=1260):
    d.text((W // 2, y), "@tradersharad2020  |  EDUCATIONAL ONLY", font=FONT_WM, fill=color, anchor="mm")

def build_daily_specs(now):
    d = now.toordinal()
    ds = now.strftime("%b %d").upper()

    # 7 distinct scripts per slot -> ZERO repeat for a full week!
    news_pool = [
        ("9:15 SE PEHLE", "3 BIG MISTAKES", "1. Gap chase entry\n2. Missing SL level\n3. Ignoring Dollar move",
         "Nifty open gap chase mat karo. Pehle 3 cheezein dekho: key level, stop loss, aur dollar trend.",
         "सुबह सवा नौ पर गैप देखकर तुरंत ट्रेड मत लो। पहली गलती है गैप चेज़ करना, दूसरी बिना स्टॉप लॉस घुसना, और तीसरी डॉलर व क्रूड को इग्नोर करना। पहले पंद्रह मिनट शांत बैठो, लेवल्स बनने दो। सेव करो और ट्रेडर दोस्त को भेजो।"),
        ("FIRST 15 MIN", "TRAP ZONE ALERT", "Retail rushes IN\nSmart Money waits\nTrade AFTER range break",
         "First 15 minutes is a trap zone. Wait for range break then enter cleanly.",
         "मार्केट खुलते ही पहले पंद्रह मिनट रिटेल ट्रेडर्स के लिए सबसे बड़ा ट्रैप होते हैं। बड़े प्लेयर इसी समय स्टॉप लॉस साफ़ करते हैं। पहले हाई और लो मार्क करो, फिर कन्फर्म ब्रेकआउट या रीटेस्ट पर ही एंट्री लो। उस दोस्त को भेजो जो सुबह नौ सोलह पर ही ट्रेड मार देता है।"),
        ("NIFTY RULE", "RANGE = NO TRADE", "Big rally yesterday?\nNext morning chops\nProtect your capital",
         "Big move yesterday means sideways morning today. Protect your capital first.",
         "अगर कल मार्केट ने बहुत बड़ी रैली दी थी, तो अगली सुबह अक्सर साइडवेज़ रहकर प्रीमियम खा जाती है। ऐसे दिन ज़्यादा ट्रेड लेना मतलब स्टॉप लॉस दान करना। आज सिर्फ़ क्लियर सेटअप पर छोटा रिस्क लो। सेव कर लो।"),
        ("CHECK THIS", "USD-INR & CRUDE", "Crude spikes hurt Nifty\nWeak Rupee hits banks\nAlways check macro",
         "Watch Crude oil and USD INR before buying Nifty or BankNifty calls.",
         "सिर्फ़ निफ्टी का चार्ट देखकर कॉल मत खरीदो। अगर क्रूड ऑयल तेज़ी से ऊपर जा रहा है और रुपया कमजोर है, तो मार्केट में दबाव आ सकता है। रोज़ सुबह दो सेकंड निकालकर मैक्रो दिशा ज़रूर देखो। दोस्त को भेजो।"),
        ("GAP UP RULE", "DON'T SHORT BLIND", "Gap up + strong close\nBuyers still in control\nWait for structure break",
         "Never short a gap up blindly. Wait for structure break before selling.",
         "गैप अप खुलते ही यह मत सोचो कि मार्केट अब ज़रूर गिरेगा। जब तक पिछले स्विंग लो का ब्रेकआउट न हो, बायर्स कंट्रोल में होते हैं। अनुमान पर नहीं, चार्ट स्ट्रक्चर पर ट्रेड करो। सेव करो।"),
        ("EXPIRY MORNING", "PREMIUM KILLER", "Theta eats buyers alive\nHalf lot size today\nOne clean trade only",
         "Expiry morning kills option buyers with theta decay. Cut your lot size.",
         "एक्सपायरी की सुबह ऑप्शन बायर्स का सबसे बड़ा दुश्मन थीटा डीके होता है। बिना मोमेंटम के कॉल पुट दोनों गलते हैं। आज अपना लॉट साइज़ आधा रखो और सिर्फ़ एक साफ़ सेटअप ट्रेड करो। दोस्त को भेजो।"),
        ("STOP GUESSING", "PRE-MARKET PLAN", "Write 2 levels max\n1 Bullish trigger\n1 Bearish trigger",
         "Write just 2 levels before open. One buy trigger, one sell trigger.",
         "सुबह दस इंडिकेटर लगाने से अच्छा है सिर्फ़ दो लेवल लिखो। एक ऊपर का बाय ट्रिगर और एक नीचे का सेल ट्रिगर। मार्केट वहाँ न आए तो हाथ बांधकर बैठे रहो। यही प्रोफेशनल ट्रेडिंग है। अभी सेव करो।"),
    ]
    quiz_pool = [
        ("FAKE BREAKOUT?", "RES: 25,500", "SELL", "Long wick + low volume = Trap",
         "Buy or sell here? Price broke resistance with a long wick and low volume.",
         [(40, 120, 20, 100), (100, 190, 80, 170), (170, 250, 150, 230), (230, 310, 210, 280), (280, 440, 240, 260)],
         "बताओ यहाँ बाय करोगे या सेल? प्राइस रेजिस्टेंस के ऊपर निकला पर लंबी ऊपर की विक और कम वॉल्यूम है। तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है सेल। यह क्लासिक लिक्विडिटी ट्रैप है। अपना जवाब कमेंट करो।"),
        ("SUPPORT BOUNCE?", "SUP: 25,000", "WAIT", "No green close confirmation yet",
         "Price hits support with heavy red selling. Buy now or wait?",
         [(280, 310, 210, 220), (220, 240, 140, 155), (155, 175, 90, 110), (110, 130, 60, 80), (80, 95, 50, 75)],
         "जल्दी बताओ, यहाँ तुरंत बाय करोगे या रुक जाओगे? प्राइस सपोर्ट पर है लेकिन अभी कोई स्ट्रॉन्ग ग्रीन क्लोज नहीं हुआ। तीन सेकंड... एक, दो, तीन! सही जवाब है वेट। बिना कन्फर्मेशन एंट्री लेना सबसे बड़ी गलती है।"),
        ("DOUBLE TOP?", "ZONE: 25,650", "SELL", "2nd peak failed with lower volume",
         "Second peak rejected at resistance. Buy the dip or sell?",
         [(60, 200, 50, 190), (190, 260, 140, 155), (155, 255, 140, 240), (240, 262, 165, 175), (175, 185, 80, 95)],
         "यहाँ दो बार एक ही लेवल से रिजेक्शन मिला है। बाय या सेल? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है सेल। डबल टॉप के बाद नेकलाइन टूटने पर तेज़ गिरावट आती है। दोस्त को चैलेंज करो।"),
        ("HAMMER TRAP?", "LOW: 24,800", "BUY", "Strong rejection wick + volume spike",
         "Big green hammer at key support after drop. Buy or sell?",
         [(260, 280, 180, 195), (195, 210, 120, 135), (135, 155, 70, 90), (90, 145, 20, 138), (138, 225, 130, 215)],
         "लगातार गिरावट के बाद सपोर्ट पर लंबी नीचे की विक वाला हैमर बना है। क्या करोगे? तीन सेकंड... एक, दो, तीन! सही जवाब है बाय। पर स्टॉप लॉस हैमर के लो के नीचे ही रखना। कमेंट करो।"),
        ("EQUAL LOWS?", "SL POOL BELOW", "WAIT", "Wait for sweep below equal lows",
         "Equal lows formed on chart. Instant buy or wait for sweep?",
         [(220, 240, 110, 130), (130, 190, 120, 180), (180, 195, 108, 125), (125, 165, 115, 155), (155, 168, 55, 135)],
         "चार्ट पर दो बराबर लो दिख रहे हैं। क्या अभी बाय करोगे? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है वेट। पहले स्मार्ट मनी इनके नीचे के स्टॉप लॉस स्वीप करेगी, असली मूव उसके बाद आएगा।"),
        ("MOMENTUM GAP?", "BREAKOUT ZONE", "BUY", "Strong body close + retest held",
         "Strong candle broke resistance and retest held cleanly. Buy or sell?",
         [(60, 130, 50, 120), (120, 170, 105, 160), (160, 275, 150, 265), (265, 280, 225, 245), (245, 330, 240, 320)],
         "बड़ी ग्रीन कैंडल ने रेजिस्टेंस तोड़ा और रीटेस्ट पर टिक गया। अब क्या करोगे? तीन सेकंड... एक, दो, तीन! सही जवाब है बाय। इसे कहते हैं क्लीन ब्रेक एंड रीटेस्ट सेटअप। दोस्त को भेजो।"),
        ("CHOPPY BOX?", "MIDDLE ZONE", "WAIT", "Never trade middle of a range",
         "Price stuck right inside the middle of a range. Buy or sell?",
         [(100, 220, 90, 200), (200, 215, 110, 120), (120, 210, 105, 195), (195, 205, 125, 135), (135, 185, 128, 172)],
         "प्राइस एक बॉक्स के बीच में फंसा है। बाय करोगे या सेल? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है वेट। रेंज के बीच में ट्रेड लेना मतलब सिक्का उछालना। किनारे का इंतज़ार करो।"),
    ]
    smc_pool = [
        ("EQUAL HIGHS", "EQH TRAP", "SWEEP -> SHORT", "Retail stops sit right above EQH",
         "Never short equal highs instantly. Wait for liquidity sweep first.",
         [(40, 155, 30, 145), (145, 165, 80, 95), (95, 158, 70, 148), (148, 290, 135, 160), (160, 175, 30, 45)],
         "अगर चार्ट पर दो बराबर हाई दिखें, तो तुरंत शॉर्ट मत करो। रिटेल ट्रेडर्स ठीक उनके ऊपर स्टॉप लॉस रखते हैं। स्मार्ट मनी पहले स्वीप करेगी, फिर नीचे जाएगी। इस चीट शीट को अभी सेव करो।"),
        ("ORDER BLOCK", "OB RETEST", "WAIT FOR TAP", "Enter on retest, not breakout",
         "Stop chasing breakouts. Real entries come from Order Block retests.",
         [(90, 125, 70, 80), (80, 210, 75, 200), (200, 275, 190, 265), (265, 270, 105, 118), (118, 285, 110, 278)],
         "ब्रेकआउट के पीछे कभी मत भागो। असली सस्ती एंट्री ऑर्डर ब्लॉक के रीटेस्ट पर मिलती है। जहाँ से बड़ा मूव शुरू हुआ था, प्राइस वापस उस ज़ोन को टच करने आता है। धैर्य रखो और सेव कर लो।"),
        ("FVG MAGNET", "IMBALANCE", "PRICE FILLS GAP", "Fair Value Gap pulls price back",
         "Big impulse leaves a Fair Value Gap. Price often returns to fill it.",
         [(40, 105, 35, 95), (95, 265, 90, 255), (255, 320, 240, 305), (305, 310, 175, 185), (185, 330, 180, 322)],
         "जब एक बहुत बड़ी कैंडल बनती है, तो बीच में एक गैप छूट जाता है जिसे फेयर वैल्यू गैप कहते हैं। मार्केट चुंबक की तरह इस गैप को भरने वापस आती है। इसे चार्ट पर मार्क करके रखो।"),
        ("BOS VS CHOCH", "TREND SHIFT", "CHOCH = ALERT", "BOS continues, CHOCH warns reversal",
         "Break of Structure continues trend. Change of Character flips it.",
         [(60, 160, 50, 150), (150, 175, 110, 125), (125, 250, 115, 240), (240, 260, 100, 112), (112, 130, 45, 60)],
         "बी ओ एस का मतलब है ट्रेंड जारी है, लेकिन सी एच ओ सी एच का मतलब है कहानी बदल रही है। जब पहला बड़ा लो टूटता है, तब रिवर्सल का अलर्ट मिलता है। इसे अभी सेव कर लो।"),
        ("STOP HUNT", "WICK GAME", "FOLLOW CLOSE", "Wicks lie. Candle closes tell truth.",
         "Wicks hunt stop losses. Only trust a strong candle close.",
         [(100, 175, 85, 165), (165, 180, 120, 135), (135, 310, 125, 148), (148, 160, 65, 78), (78, 90, 30, 42)],
         "लंबी विक अक्सर सिर्फ़ स्टॉप लॉस खाने के लिए बनाई जाती है। विक को देखकर कभी पैनिक एंट्री मत लो — हमेशा कैंडल क्लोज़ होने का इंतज़ार करो। यह एक नियम पूरा गेम बदल देगा।"),
        ("SESSION SWEEP", "ASIAN HIGH", "SWEEP -> DROP", "London often sweeps Asian range",
         "Key session highs hold liquidity. Watch for clean rejection after sweep.",
         [(90, 155, 75, 145), (145, 160, 95, 110), (110, 158, 90, 150), (150, 275, 140, 162), (162, 175, 45, 58)],
         "फॉरेक्स और गोल्ड में एशियन सेशन के हाई और लो पर खूब स्टॉप लॉस होते हैं। लंदन सेशन खुलते ही अक्सर एक साइड स्वीप होती है और फिर असली मूव शुरू होता है। सेव करो।"),
        ("TRENDLINE TRAP", "3RD TOUCH", "DON'T CHASE", "Retail buys 3rd touch blindly",
         "Everyone sees the trendline. Smart money breaks it for liquidity.",
         [(220, 250, 200, 210), (210, 225, 155, 165), (165, 185, 120, 130), (130, 145, 80, 95), (95, 220, 35, 210)],
         "जो ट्रेंडलाइन सबको दिख रही है, स्मार्ट मनी सबसे पहले उसे तोड़कर स्टॉप लॉस लेती है। तीसरे टच पर आँख बंद करके एंट्री मत लो — पहले फेक ब्रेकआउट का इंतज़ार करो।"),
    ]
    pov_pool = [
        ("SL HIT -> TARGET", "MOST PAINFUL FEELING", "SL wasn't wrong.\nEntry was too early.\nWait for confirmation.",
         "Worst feeling in trading: stop loss hits, then price flies to your target.",
         "ट्रेडिंग का सबसे बड़ा दर्द: पहले आपका स्टॉप लॉस हिट होता है, और अगले ही मिनट मार्केट सीधा आपके टारगेट पर उड़ जाती है। इसका मतलब आइडिया गलत नहीं था, एंट्री बहुत जल्दी थी। उस दोस्त को भेजो जिसके साथ यह रोज़ होता है।"),
        ("STOP CHECKING P&L", "EVERY 30 SECONDS", "SET SL + TP.\nCLOSE THE APP.",
         "Checking P and L every 30 seconds destroys even your best trades.",
         "ट्रेड लेते ही हर तीस सेकंड में पी एंड एल देखना बंद करो। छोटा सा लाल दिखते ही डर लगता है, छोटा हरा दिखते ही जल्दी भाग जाते हो। स्टॉप लॉस और टारगेट लगाओ, और ऐप बंद कर दो।"),
        ("REVENGE TRADING", "KILLS ACCOUNTS", "1 LOSS = PAUSE.\nPROTECT TOMORROW.",
         "Revenge trading turns one small loss into a blown account.",
         "एक छोटा लॉस रिकवर करने की जिद में दूसरा ट्रेड लेना ही अकाउंट खाली करता है। लॉस के बाद मार्केट से लड़ो मत — पंद्रह मिनट का ब्रेक लो या दिन बंद कर दो। उस दोस्त को भेजो।"),
        ("OVERTRADING", "SILENT KILLER", "1-2 CLEAN SETUPS\nBEAT 10 RANDOM TRADES",
         "Taking 10 random trades kills profits faster than one bad day.",
         "ज़्यादा ट्रेड लेने से ज़्यादा प्रॉफिट नहीं, ज़्यादा ब्रोकरेज और ज़्यादा स्ट्रेस मिलता है। दिन में एक या दो साफ़ सेटअप ही काफ़ी हैं। क्वालिटी चुनो, क्वांटिटी नहीं। सेव करो।"),
        ("BIG LOT DREAM", "FAST BLOWUP", "RISK 1% MAX.\nSTAY IN THE GAME.",
         "Oversizing one trade is how traders lose a whole month of profits.",
         "एक ही ट्रेड में पूरा अकाउंट डबल करने का सपना सबसे खतरनाक है। छोटा रिस्क आपको गेम में ज़िंदा रखता है, बड़ा लॉट एक ही झटके में बाहर कर देता है। नियम याद रखो।"),
        ("PROFIT SCREENSHOT", "VS REALITY", "Nobody posts their\n10 red stop losses.\nFocus on YOUR journal.",
         "Ignore fake profit screenshots online. Focus on your own trading journal.",
         "सोशल मीडिया के हरे प्रॉफिट स्क्रीनशॉट देखकर अपना दिमाग खराब मत करो। कोई भी अपने दस लाल स्टॉप लॉस पोस्ट नहीं करता। अपनी जर्नल सुधारो और खुद की स्पीड से आगे बढ़ो।"),
        ("PATIENCE PAYS", "BORING = PROFITABLE", "Good trading feels\nquiet and boring.\nNot like a casino.",
         "Real trading feels calm and boring, not like a rollercoaster.",
         "अगर हर ट्रेड में आपकी धड़कन तेज़ हो रही है, तो आपका लॉट साइज़ बहुत बड़ा है। असली प्रॉफिटेबल ट्रेडिंग शांत और बोरिंग लगती है, कैसीनो जैसी नहीं। यह रील सेव करो।"),
    ]

    n_l1, n_l2, n_body, n_cap, n_vo = news_pool[d % len(news_pool)]
    q_t, q_lvl, q_ans, q_why, q_cap, q_cand, q_vo = quiz_pool[d % len(quiz_pool)]
    s_l1, s_l2, s_rule, s_why, s_cap, s_cand, s_vo = smc_pool[d % len(smc_pool)]
    p_l1, p_l2, p_body, p_cap, p_vo = pov_pool[d % len(pov_pool)]

    return [
        {
            "key": "r1_news", "slot_ist": "08:30", "badge": f"PRE-OPEN RADAR  |  {ds}",
            "title": f"{n_l1} — {n_l2}", "cover_l1": n_l1, "cover_l2": n_l2,
            "accent": (56, 189, 248), "c1": (10, 20, 42), "c2": (4, 8, 18), "light": False,
            "mode": "radar", "body": n_body, "cap_text": n_cap, "vo": n_vo,
            "caption": f"{n_l1}: {n_l2}!\n\n{n_body}\n\nSave & share with a trader friend.\n\n#nifty50 #stockmarketindia #intradaytrading #tradingdiscipline #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r2_quiz", "slot_ist": "13:00", "badge": "LIVE TRAP QUIZ  |  BUY OR SELL?",
            "title": f"{q_t} ({q_lvl})", "cover_l1": q_t, "cover_l2": q_lvl,
            "accent": (250, 204, 21), "c1": (24, 20, 38), "c2": (9, 8, 16), "light": False,
            "mode": "quiz", "level": q_lvl, "answer": q_ans, "why": q_why, "candles": q_cand, "cap_text": q_cap, "vo": q_vo,
            "caption": f"Chart Quiz: {q_t} ({q_lvl})\n\nComment your answer BEFORE the reveal & challenge a trader friend!\n\n#priceaction #chartquiz #stockmarketindia #nifty50 #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r3_smc", "slot_ist": "17:00", "badge": "BLUEPRINT  |  1 SMC CONCEPT",
            "title": f"{s_l1} — {s_l2}", "cover_l1": s_l1, "cover_l2": s_l2,
            "accent": (234, 88, 12), "c1": (250, 245, 236), "c2": (235, 226, 212), "light": True,
            "mode": "blueprint", "rule": s_rule, "why": s_why, "candles": s_cand, "cap_text": s_cap, "vo": s_vo,
            "caption": f"SMC Blueprint: {s_l1} ({s_l2})\n\nRule: {s_rule}\n{s_why}\n\nSave this cheat sheet for your next trade!\n\n#smartmoneyconcepts #priceaction #stockmarketindia #tradingstrategy #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r4_pov", "slot_ist": "19:00", "badge": "TRADER REALITY  |  POV",
            "title": f"{p_l1} — {p_l2}", "cover_l1": p_l1, "cover_l2": p_l2,
            "accent": (244, 114, 182), "c1": (30, 12, 26), "c2": (10, 6, 14), "light": False,
            "mode": "pov", "body": p_body, "cap_text": p_cap, "vo": p_vo,
            "caption": f"{p_l1} — {p_l2}!\n\n{p_body}\n\nSend this to a trader friend who needs this reminder today.\n\n#tradingpsychology #tradingdiscipline #stockmarketindia #riskmanagement #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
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

    vo_path = asyncio.run(tts_to_audio(spec["vo"], mp3_path))
    dur = max(18.0, get_audio_duration(vo_path) + 0.5)
    make_sfx_bed(dur, sfx_path, style="light" if spec["light"] else "dark")
    total_frames = int(dur * FPS)
    accent, c1, c2, light = spec["accent"], spec["c1"], spec["c2"], spec["light"]
    ink = (22, 24, 28) if light else (255, 255, 255)
    muted = (85, 80, 74) if light else (190, 200, 220)
    card_bg = (255, 252, 246, 245) if light else (14, 20, 34, 242)
    card_ol = (205, 192, 175, 220) if light else (72, 92, 128, 185)
    chunks = chunk_caption(spec["cap_text"], 3)

    # Cover PNG (clean 4:5 safe zone)
    cov = Image.new("RGBA", (W, H), c1 + (255,))
    cd = draw_gradient_bg(cov, c1, c2, 0.5, accent, light_mode=light)
    draw_pill(cd, spec["badge"], accent, fg=(255, 255, 255) if light else (10, 12, 18), y=310)
    cd.text((W // 2, 575), spec["cover_l1"], font=FONT_HERO, fill=ink, anchor="mm")
    cd.text((W // 2, 695), spec["cover_l2"], font=FONT_HERO, fill=accent, anchor="mm")
    cd.rounded_rectangle([110, 815, 970, 1020], radius=28, fill=card_bg, outline=card_ol, width=4)
    cd.text((W // 2, 918), spec["badge"].split("|")[0].strip(), font=FONT_SUB, fill=ink, anchor="mm")
    draw_wm(cd, color=muted, y=1260)
    cov.convert("RGB").save(cover_path, "PNG")

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", vo_path, "-i", sfx_path,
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
        img = Image.new("RGBA", (W, H), c1 + (255,))
        d = draw_gradient_bg(img, c1, c2, t, accent, light_mode=light)
        draw_progress(d, frac, accent)
        draw_pill(d, spec["badge"], accent, fg=(255, 255, 255) if light else (10, 12, 18), y=276)

        mode = spec["mode"]
        if mode == "quiz":
            d.rounded_rectangle([90, 390, 990, 990], radius=30, fill=card_bg, outline=card_ol, width=3)
            d.line([(135, 560), (945, 560)], fill=accent, width=5)
            d.text((925, 526), spec["level"], font=FONT_TAG, fill=accent, anchor="rm")
            draw_animated_candles(d, spec["candles"], 200, 925, 78, 56, progress=min(1.0, frac * 2.1))
            if frac < 0.42:
                d.text((W // 2, 465), "BUY OR SELL?", font=FONT_HERO, fill=ink, anchor="mm")
            elif frac < 0.62:
                cnum = max(1, 3 - int((frac - 0.42) / 0.067))
                d.text((W // 2, 465), f"DECIDE... {cnum}", font=FONT_HERO, fill=accent, anchor="mm")
            else:
                ans_c = (34, 197, 94) if spec["answer"] == "BUY" else ((239, 68, 68) if spec["answer"] == "SELL" else (250, 204, 21))
                d.text((W // 2, 465), f"ANSWER: {spec['answer']}", font=FONT_HERO, fill=ans_c, anchor="mm")
                d.text((W // 2, 955), spec["why"], font=FONT_BODY, fill=muted, anchor="mm")
        elif mode == "blueprint":
            d.rounded_rectangle([90, 390, 990, 990], radius=30, fill=card_bg, outline=card_ol, width=4)
            d.line([(145, 650), (935, 650)], fill=accent, width=5)
            draw_animated_candles(d, spec["candles"], 200, 900, 78, 56, progress=min(1.0, frac * 1.9), up_c=(22, 163, 74), dn_c=(220, 38, 38))
            if frac < 0.54:
                d.text((W // 2, 465), spec["cover_l1"], font=FONT_HERO, fill=ink, anchor="mm")
                d.text((W // 2, 945), spec["why"], font=FONT_BODY, fill=muted, anchor="mm")
            else:
                d.text((W // 2, 465), spec["rule"], font=FONT_TITLE, fill=accent, anchor="mm")
                d.text((W // 2, 945), "SAVE THIS BLUEPRINT", font=FONT_SUB, fill=(22, 163, 74), anchor="mm")
        elif mode == "radar":
            # Dynamic radar sweep circle + bold opening hook
            if frac < 0.22:
                d.text((W // 2, 540), spec["cover_l1"], font=FONT_HERO, fill=ink, anchor="mm")
                d.text((W // 2, 660), spec["cover_l2"], font=FONT_HERO, fill=accent, anchor="mm")
                rad = int(140 + 40 * math.sin(t * 7))
                d.ellipse([W // 2 - rad, 860 - rad, W // 2 + rad, 860 + rad], outline=accent, width=5)
            else:
                d.rounded_rectangle([95, 420, 985, 970], radius=30, fill=card_bg, outline=card_ol, width=3)
                d.text((W // 2, 515), spec["cover_l2"], font=FONT_TITLE, fill=accent, anchor="mm")
                lines = spec["body"].split("\n")
                for li, ln in enumerate(lines):
                    alpha = 255 if frac > 0.22 + li * 0.16 else 95
                    d.text((W // 2, 650 + li * 98), ln, font=FONT_SUB, fill=(235, 242, 250, alpha), anchor="mm")
        else:
            # POV: bold emotional opening + pulsing rule card
            if frac < 0.28:
                d.text((W // 2, 560), spec["cover_l1"], font=FONT_HERO, fill=ink, anchor="mm")
                d.text((W // 2, 685), spec["cover_l2"], font=FONT_TITLE, fill=accent, anchor="mm")
            else:
                d.rounded_rectangle([95, 435, 985, 965], radius=30, fill=card_bg, outline=card_ol, width=3)
                lines = spec["body"].split("\n")
                sy = 700 - (len(lines) - 1) * 52
                for li, ln in enumerate(lines):
                    d.text((W // 2, sy + li * 104), ln, font=FONT_TITLE if li == 0 else FONT_SUB, fill=ink if li == 0 else accent, anchor="mm")

        cap_bg = (24, 24, 28, 235) if light else (10, 14, 24, 225)
        cap_fg = (255, 255, 255) if light else accent
        draw_kinetic_caption(d, chunks, frac, color=cap_fg, bg_box=cap_bg, y=1115)
        draw_wm(d, color=muted, y=1260)
        proc.stdin.write(img.convert("RGB").tobytes())

    proc.stdin.close()
    err = proc.stderr.read()
    ret = proc.wait()
    for tmp in (mp3_path, vo_path, sfx_path):
        if os.path.exists(tmp):
            os.remove(tmp)
    if ret != 0:
        raise RuntimeError(f"FFmpeg error ({key}): {err.decode(errors='ignore')[-500:]}")
    return {
        "key": key, "slot_ist": spec["slot_ist"], "title": spec["title"],
        "mp4_path": mp4_path, "cover_path": cover_path,
        "filename": mp4_name, "cover_filename": cover_name,
        "caption": spec["caption"],
        "duration_s": round(dur, 2),
        "size_mb": round(os.path.getsize(mp4_path) / (1024 * 1024), 2),
    }

def main():
    now = today_ist()
    date_slug = now.strftime("%Y%m%d")
    specs = build_daily_specs(now)
    manifest = {"date_ist": now.strftime("%Y-%m-%d"), "version": "v3_viral_engine", "reels": []}
    for spec in specs:
        item = render_one(spec, date_slug)
        manifest["reels"].append(item)
        print(f"BUILT {item['filename']} | {item['duration_s']}s | {item['size_mb']} MB")
    with open(f"{OUT_DIR}/batch_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
