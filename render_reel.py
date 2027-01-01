import asyncio
import base64
import datetime as dt
import json
import os
import subprocess
import urllib.request
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

OUT_DIR = "out"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1080, 1920
FPS = 30
TEMPLATE_PATH = Path(__file__).resolve().parent / "reel_engine.html"

# Slot-matched natural Gemini TTS voices (Puck locked as favorite + contextual match)
GEMINI_VOICES = {
    "r1_news": ("Orus", "Calm, crisp, minimal Hindi storyteller delivering a punchy 13-second lesson with clean pauses."),
    "r2_quiz": ("Puck", "Upbeat, engaging, natural Hindi creator asking a live trading quiz question, crisp pauses."),
    "r3_smc": ("Puck", "Clear, friendly, upbeat Hindi trading educator explaining a chart blueprint smoothly."),
    "r4_pov": ("Orus", "Calm, grounded, firm Hindi storyteller sharing real trader psychology with warmth."),
}
EDGE_FALLBACK_VOICE = "hi-IN-MadhurNeural"


def today_ist():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))


def gemini_tts_voice(text, out_wav, voice_name="Puck", style_hint=""):
    """Generate natural Hindi voiceover using Gemini TTS if GEMINI_API_KEY is set."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False
    prompt = f"{style_hint}\n\n{text}" if style_hint else text
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name}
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
    with urllib.request.urlopen(req, timeout=60) as resp:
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
    print(f"[TTS] Generated Gemini TTS voice '{voice_name}' -> {out_wav}")
    return True


async def tts_to_audio(text, out_path, slot_key="r2_quiz"):
    voice_name, style_hint = GEMINI_VOICES.get(slot_key, ("Puck", ""))
    wav_try = out_path.rsplit(".", 1)[0] + f"_{voice_name.lower()}.wav"
    api_key_present = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    if api_key_present:
        try:
            if gemini_tts_voice(text, wav_try, voice_name=voice_name, style_hint=style_hint):
                return wav_try, f"gemini:{voice_name}"
            print(f"::warning::Gemini TTS '{voice_name}' returned no audio for {slot_key}; falling back to edge-tts")
        except Exception as e:
            print(f"::warning::Gemini TTS '{voice_name}' failed for {slot_key}, falling back to edge-tts: {e}")
    else:
        print(f"::warning::GEMINI_API_KEY is not set; using edge-tts ({EDGE_FALLBACK_VOICE}) for {slot_key}")
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=EDGE_FALLBACK_VOICE, rate="+12%")
    await comm.save(out_path)
    return out_path, f"edge:{EDGE_FALLBACK_VOICE}"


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
    base_f = 55.0 if style == "dark" else 82.4
    bed = 0.016 * np.sin(2 * np.pi * base_f * t) + 0.010 * np.sin(2 * np.pi * base_f * 1.5 * t)
    bed *= (0.65 + 0.35 * np.sin(2 * np.pi * 0.55 * t))
    # Clean tactile UI tick/whoosh transitions
    for sec in np.arange(0.2, dur, 2.8):
        idx = int(sec * sr)
        elen = int(0.11 * sr)
        if idx + elen < n:
            lt = np.linspace(0, 1, elen)
            env = np.maximum(0.0, np.sin(np.pi * lt)) ** 1.6
            bed[idx:idx + elen] += 0.06 * env * np.sin(2 * np.pi * np.linspace(420, 920, elen) * lt)
    pcm = np.clip(bed * 32767, -32767, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_daily_specs(now):
    d = now.toordinal()
    ds = now.strftime("%b %d").upper()

    # 13-Second Two Stick-Figures Lesson Series (@thequietfixx style)
    stickman_pool = [
        ("FOMO VS PATIENCE", "1 TINY LESSON", "MOST TRADERS", "PRO TRADER",
         "Bhai jaldi buy kar!", "Setup aane do.", "Chasing = SL Hit",
         "Wait for your level, never chase",
         "दो ट्रेडर्स की कहानी तेरह सेकंड में। एक चलता है फोमो में और हाई पर बाय करता है। दूसरा शांति से अपने लेवल का इंतज़ार करता है। असली पैसा इंतज़ार में बनता है। सेव करो।"),
        ("BIG LOSS VS 1%", "1 TINY LESSON", "EMOTIONAL", "DISCIPLINED",
         "Loss recover karunga!", "1% risk, done.", "Survival Beats Ego",
         "Cut losers fast, come back tomorrow",
         "एक लॉस के बाद एक ट्रेडर डबल लॉट मारता है और अकाउंट साफ करता है। दूसरा एक प्रतिशत रिस्क पर स्क्रीन बंद कर देता है। गेम में टिके रहना सबसे बड़ी जीत है।"),
        ("10 TRADES VS 2", "1 TINY LESSON", "OVERTRADER", "SNIPER",
         "Aur ek trade leta hoon", "2 clean trades max", "Quality > Quantity",
         "Overtrading pays brokers, not you",
         "एक दिन में दस ट्रेड लेने वाला ब्रोकर को अमीर बनाता है। सिर्फ़ दो साफ़ सेटअप लेने वाला खुद का अकाउंट बढ़ाता है। कम ट्रेड करो, बेहतर कमाओ।"),
        ("WICK VS CLOSE", "1 TINY LESSON", "IMPATIENT", "PATIENT",
         "Breakout ho gaya!", "Close ka wait karo", "Candle Close Wins",
         "Long wicks trap early entries",
         "पहला ट्रेडर सिर्फ़ लंबी विक देखकर कूद जाता है और फंस जाता है। दूसरा कैंडल क्लोज़ का इंतज़ार करता है और असली मूव पकड़ता है। सेव करो।"),
        ("HOPE VS STOP-LOSS", "1 TINY LESSON", "NO SL", "WITH SL",
         "Wapas upar aa jayega", "SL pehle laga diya", "SL = Safety Belt",
         "Never hope a losing trade back",
         "बिना स्टॉप लॉस वाला ट्रेडर उम्मीद पर बैठा रहता है और बड़ा लॉस खाता है। स्टॉप लॉस वाला ट्रेडर छोटा लॉस लेकर अगला साफ ट्रेड पकड़ता है।"),
        ("SCREEN VS RULE", "1 TINY LESSON", "GAMBLER", "TRADER",
         "Aaj double karna hai", "Rule follow karunga", "Process > Profit",
         "Boring discipline builds consistency",
         "गैंबलर रोज़ डबल करने का सपना देखता है। असली ट्रेडर रोज़ एक ही बोरिंग नियम दोहराता है। एक साल बाद वही आगे निकलता है।"),
        ("TIP VS CHART", "1 TINY LESSON", "FOLLOWER", "THINKER",
         "Telegram pe call aaya", "Apna chart dekho", "Own Your Entry",
         "Borrowed conviction exits in panic",
         "जो दूसरों की टिप पर ट्रेड लेता है, वह डर के सबसे पहले लॉस में निकलता है। जो खुद का चार्ट पढ़कर घुसता है, वही टारगेट तक टिकता है।"),
    ]
    st_l1, st_l2, st_ll, st_rl, st_lb, st_rb, st_rule, st_why, st_vo = stickman_pool[d % len(stickman_pool)]

    news_pool = [
        ("9:15 SE PEHLE", "3 BIG MISTAKES", "Gap chase mat karo\nStop loss level pehle mark karo\nDollar & Crude trend check karo",
         "Nifty open gap chase mat karo. Pehle 3 cheezein dekho: key level, stop loss, aur dollar trend.",
         "सुबह सवा नौ पर गैप देखकर तुरंत ट्रेड मत लो। पहली गलती है गैप चेज़ करना, दूसरी बिना स्टॉप लॉस घुसना, और तीसरी डॉलर व क्रूड को इग्नोर करना। पहले पंद्रह मिनट शांत बैठो, लेवल्स बनने दो। सेव करो और ट्रेडर दोस्त को भेजो।", 72, "Retail traders chase the first candle"),
        ("FIRST 15 MIN", "TRAP ZONE ALERT", "Retail rushes in blindly\nSmart money sweeps stops\nEnter only after range break",
         "First 15 minutes is a trap zone. Wait for range break then enter cleanly.",
         "मार्केट खुलते ही पहले पंद्रह मिनट रिटेल ट्रेडर्स के लिए सबसे बड़ा ट्रैप होते हैं। बड़े प्लेयर इसी समय स्टॉप लॉस साफ़ करते हैं। पहले हाई और लो मार्क करो, फिर कन्फर्म ब्रेकआउट या रीटेस्ट पर ही एंट्री लो। उस दोस्त को भेजो जो सुबह नौ सोलह पर ही ट्रेड मार देता है।", 68, "Fakeouts happen in opening 15 min"),
        ("NIFTY RULE", "RANGE = NO TRADE", "Big rally yesterday?\nNext morning chops\nProtect your capital first",
         "Big move yesterday means sideways morning today. Protect your capital first.",
         "अगर कल मार्केट ने बहुत बड़ी रैली दी थी, तो अगली सुबह अक्सर साइडवेज़ रहकर प्रीमियम खा जाती है। ऐसे दिन ज़्यादा ट्रेड लेना मतलब स्टॉप लॉस दान करना। आज सिर्फ़ क्लियर सेटअप पर छोटा रिस्क लो। सेव कर लो।", 64, "Days after big trend stay choppy"),
        ("CHECK THIS", "USD-INR & CRUDE", "Crude spikes hurt Nifty\nWeak Rupee hits banks\nAlways check macro direction",
         "Watch Crude oil and USD INR before buying Nifty or BankNifty calls.",
         "सिर्फ़ निफ्टी का चार्ट देखकर कॉल मत खरीदो। अगर क्रूड ऑयल तेज़ी से ऊपर जा रहा है और रुपया कमजोर है, तो मार्केट में दबाव आ सकता है। रोज़ सुबह दो सेकंड निकालकर मैक्रो दिशा ज़रूर देखो। दोस्त को भेजो।", 58, "Macros drive institutional flows"),
        ("GAP UP RULE", "DON'T SHORT BLIND", "Gap up + strong close\nBuyers still in control\nWait for structure break",
         "Never short a gap up blindly. Wait for structure break before selling.",
         "गैप अप खुलते ही यह मत सोचो कि मार्केट अब ज़रूर गिरेगा। जब तक पिछले स्विंग लो का ब्रेकआउट न हो, बायर्स कंट्रोल में होते हैं। अनुमान पर नहीं, चार्ट स्ट्रक्चर पर ट्रेड करो। सेव करो।", 74, "Blind gap-up shorts get trapped"),
        ("EXPIRY MORNING", "PREMIUM KILLER", "Theta eats buyers alive\nHalf your lot size today\nTake one clean setup only",
         "Expiry morning kills option buyers with theta decay. Cut your lot size.",
         "एक्सपायरी की सुबह ऑप्शन बायर्स का सबसे बड़ा दुश्मन थीटा डीके होता है। बिना मोमेंटम के कॉल पुट दोनों गलते हैं। आज अपना लॉट साइज़ आधा रखो और सिर्फ़ एक साफ़ सेटअप ट्रेड करो। दोस्त को भेजो।", 81, "Option buyers lose on expiry chop"),
        ("STOP GUESSING", "PRE-MARKET PLAN", "Write 2 levels max\n1 Bullish trigger above\n1 Bearish trigger below",
         "Write just 2 levels before open. One buy trigger, one sell trigger.",
         "सुबह दस इंडिकेटर लगाने से अच्छा है सिर्फ़ दो लेवल लिखो। एक ऊपर का बाय ट्रिगर और एक नीचे का सेल ट्रिगर। मार्केट वहाँ न आए तो हाथ बांधकर बैठे रहो। यही प्रोफेशनल ट्रेडिंग है। अभी सेव करो।", 45, "Less indicators, clearer execution"),
    ]
    quiz_pool = [
        ("FAKE BREAKOUT?", "RES 25,500", "SELL", "Long wick + low vol",
         "Buy or sell here? Price broke resistance with a long wick and low volume.",
         [(40, 120, 20, 100), (100, 190, 80, 170), (170, 250, 150, 230), (230, 310, 210, 280), (280, 440, 240, 260)],
         "बताओ यहाँ बाय करोगे या सेल? प्राइस रेजिस्टेंस के ऊपर निकला पर लंबी ऊपर की विक और कम वॉल्यूम है। तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है सेल। यह क्लासिक लिक्विडिटी ट्रैप है। अपना जवाब कमेंट करो।"),
        ("SUPPORT BOUNCE?", "SUP 25,000", "WAIT", "No green close yet",
         "Price hits support with heavy red selling. Buy now or wait?",
         [(280, 310, 210, 220), (220, 240, 140, 155), (155, 175, 90, 110), (110, 130, 60, 80), (80, 95, 50, 75)],
         "जल्दी बताओ, यहाँ तुरंत बाय करोगे या रुक जाओगे? प्राइस सपोर्ट पर है लेकिन अभी कोई स्ट्रॉन्ग ग्रीन क्लोज नहीं हुआ। तीन सेकंड... एक, दो, तीन! सही जवाब है वेट। बिना कन्फर्मेशन एंट्री लेना सबसे बड़ी गलती है।"),
        ("DOUBLE TOP?", "ZONE 25,650", "SELL", "2nd peak rejected",
         "Second peak rejected at resistance. Buy the dip or sell?",
         [(60, 200, 50, 190), (190, 260, 140, 155), (155, 255, 140, 240), (240, 262, 165, 175), (175, 185, 80, 95)],
         "यहाँ दो बार एक ही लेवल से रिजेक्शन मिला है। बाय या सेल? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है सेल। डबल टॉप के बाद नेकलाइन टूटने पर तेज़ गिरावट आती है। दोस्त को चैलेंज करो।"),
        ("HAMMER TRAP?", "LOW 24,800", "BUY", "Strong rejection wick",
         "Big green hammer at key support after drop. Buy or sell?",
         [(260, 280, 180, 195), (195, 210, 120, 135), (135, 155, 70, 90), (90, 145, 20, 138), (138, 225, 130, 215)],
         "लगातार गिरावट के बाद सपोर्ट पर लंबी नीचे की विक वाला हैमर बना है। क्या करोगे? तीन सेकंड... एक, दो, तीन! सही जवाब है बाय। पर स्टॉप लॉस हैमर के लो के नीचे ही रखना। कमेंट करो।"),
        ("EQUAL LOWS?", "SL POOL", "WAIT", "Wait for sweep",
         "Equal lows formed on chart. Instant buy or wait for sweep?",
         [(220, 240, 110, 130), (130, 190, 120, 180), (180, 195, 108, 125), (125, 165, 115, 155), (155, 168, 55, 135)],
         "चार्ट पर दो बराबर लो दिख रहे हैं। क्या अभी बाय करोगे? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है वेट। पहले स्मार्ट मनी इनके नीचे के स्टॉप लॉस स्वीप करेगी, असली मूव उसके बाद आएगा।"),
        ("MOMENTUM GAP?", "BREAKOUT", "BUY", "Clean retest held",
         "Strong candle broke resistance and retest held cleanly. Buy or sell?",
         [(60, 130, 50, 120), (120, 170, 105, 160), (160, 275, 150, 265), (265, 280, 225, 245), (245, 330, 240, 320)],
         "बड़ी ग्रीन कैंडल ने रेजिस्टेंस तोड़ा और रीटेस्ट पर टिक गया। अब क्या करोगे? तीन सेकंड... एक, दो, तीन! सही जवाब है बाय। इसे कहते हैं क्लीन ब्रेक एंड रीटेस्ट सेटअप। दोस्त को भेजो।"),
        ("CHOPPY BOX?", "MID RANGE", "WAIT", "Skip middle zone",
         "Price stuck right inside the middle of a range. Buy or sell?",
         [(100, 220, 90, 200), (200, 215, 110, 120), (120, 210, 105, 195), (195, 205, 125, 135), (135, 185, 128, 172)],
         "प्राइस एक बॉक्स के बीच में फंसा है। बाय करोगे या सेल? तीन सेकंड सोचो... एक, दो, तीन! सही जवाब है वेट। रेंज के बीच में ट्रेड लेना मतलब सिक्का उछालना। किनारे का इंतज़ार करो।"),
    ]
    # 14-topic 20-Second Comparison Series (X vs Y)
    smc_pool = [
        ("FVG VS OB", "20-SEC COMPARE", "GAP VS CANDLE", "Overlap = A+ Zone",
         "FVG vs Order Block in 20 seconds: Fair Value Gap is imbalance, Order Block is origin candle.",
         [(40, 105, 35, 95), (95, 265, 90, 255), (255, 320, 240, 305), (305, 310, 175, 185), (185, 330, 180, 322)],
         "बीस सेकंड में एफवीजी और ऑर्डर ब्लॉक का फर्क समझो। एफवीजी तीन कैंडल के बीच का खाली गैप है, और ऑर्डर ब्लॉक बड़े मूव से पहले की आखिरी उल्टी कैंडल। जहाँ दोनों मिल जाएँ, वही सबसे मजबूत ज़ोन है। सेव करो।"),
        ("BOS VS CHOCH", "20-SEC COMPARE", "TREND VS FLIP", "BOS continues, CHOCH warns",
         "BOS vs CHOCH in 20 seconds: BOS continues trend, CHOCH alerts reversal.",
         [(60, 160, 50, 150), (150, 175, 110, 125), (125, 250, 115, 240), (240, 260, 100, 112), (112, 130, 45, 60)],
         "बीस सेकंड में बीओएस और सीएचओसीएच समझो। बीओएस का मतलब है ट्रेंड जारी है, जबकि सीएचओसीएच का मतलब है कहानी पलटने वाली है। पहला बड़ा स्विंग लो टूटे तो रिवर्सल अलर्ट मानो। सेव करो।"),
        ("BREAKOUT VS FAKE", "20-SEC COMPARE", "CLOSE VS WICK", "Body close confirms move",
         "Breakout vs Fakeout: Strong body close confirms, long wick traps retail.",
         [(40, 120, 20, 100), (100, 190, 80, 170), (170, 250, 150, 230), (230, 310, 210, 280), (280, 440, 240, 260)],
         "असली ब्रेकआउट और फेकआउट का फर्क बीस सेकंड में। फेकआउट में सिर्फ लंबी विक बाहर जाती है और क्लोज़ अंदर होता है। असली ब्रेकआउट में मजबूत कैंडल बॉडी बाहर क्लोज़ करती है। सेव करो।"),
        ("SL VS TRAIL SL", "20-SEC COMPARE", "PROTECT VS LOCK", "Move SL only in profit",
         "Fixed SL protects capital. Trailing SL locks profits as price moves.",
         [(60, 130, 50, 120), (120, 180, 110, 170), (170, 240, 160, 230), (230, 290, 220, 280), (280, 340, 270, 325)],
         "फिक्स्ड स्टॉप लॉस और ट्रेलिंग स्टॉप लॉस का फर्क। फिक्स्ड एसएल आपका शुरुआती रिस्क लिमिट करता है, और ट्रेलिंग एसएल ट्रेड प्रॉफिट में जाते ही आपका मुनाफा लॉक करता है। कभी एसएल को उल्टा मत खिसकाओ।"),
        ("WICK VS CLOSE", "20-SEC COMPARE", "NOISE VS TRUTH", "Wait for candle close",
         "Wicks hunt stop losses. Candle closes reveal real institutional intent.",
         [(100, 175, 85, 165), (165, 180, 120, 135), (135, 310, 125, 148), (148, 160, 65, 78), (78, 90, 30, 42)],
         "विक और कैंडल क्लोज़ में जमीन आसमान का फर्क है। विक सिर्फ स्टॉप लॉस खाने के लिए बनाई जाती है, जबकि कैंडल क्लोज़ असली बड़े पैसों की दिशा दिखाता है। हमेशा क्लोज़ का इंतज़ार करो।"),
        ("INTRADAY VS SWING", "20-SEC COMPARE", "SPEED VS CALM", "Pick one style first",
         "Intraday needs fast focus. Swing gives time and cleaner trends.",
         [(70, 120, 60, 110), (110, 165, 100, 155), (155, 190, 140, 150), (150, 245, 145, 235), (235, 305, 225, 295)],
         "इंट्राडे या स्विंग ट्रेडिंग? इंट्राडे में तेज़ डिसीजन और हाई स्ट्रेस होता है, जबकि स्विंग में बड़े ट्रेंड और शांत दिमाग मिलता है। जॉब करते हो तो स्विंग से शुरुआत करो। सेव करो।"),
        ("MARKET VS LIMIT", "20-SEC COMPARE", "FOMO VS PATIENCE", "Limit = better price",
         "Market order pays spread and slippage. Limit order waits for your level.",
         [(90, 125, 70, 80), (80, 210, 75, 200), (200, 275, 190, 265), (265, 270, 105, 118), (118, 285, 110, 278)],
         "मार्केट ऑर्डर बनाम लिमिट ऑर्डर। मार्केट ऑर्डर फोमो में तुरंत महंगी एंट्री देता है, जबकि लिमिट ऑर्डर प्राइस को आपके लेवल पर आने देता है। सस्ती एंट्री का मतलब है छोटा स्टॉप लॉस।"),
        ("SUPPORT VS DEMAND", "20-SEC COMPARE", "LINE VS ZONE", "Institutions use zones",
         "Support is a retail line. Demand is an institutional buying zone.",
         [(220, 240, 110, 130), (130, 190, 120, 180), (180, 195, 108, 125), (125, 165, 115, 155), (155, 235, 95, 220)],
         "सपोर्ट और डिमांड ज़ोन में फर्क समझो। सपोर्ट एक पतली लाइन है जिसे बड़े प्लेयर आसानी से तोड़ देते हैं। डिमांड एक पूरा ज़ोन होता है जहाँ से संस्थागत खरीदारी शुरू हुई थी।"),
        ("RES VS SUPPLY", "20-SEC COMPARE", "LINE VS ZONE", "Supply rejects aggressively",
         "Resistance is a price line. Supply is where big sellers stepped in.",
         [(80, 175, 70, 165), (165, 245, 155, 235), (235, 270, 180, 190), (190, 215, 120, 130), (130, 145, 50, 65)],
         "रेजिस्टेंस और सप्लाई ज़ोन का फर्क। रेजिस्टेंस सबको दिखने वाली एक लाइन है, जबकि सप्लाई वह एरिया है जहाँ से तेज़ सेलिंग कैंडल बनी थी। दोनों को मिलाकर देखो, बेहतर ट्रेड मिलेगा।"),
        ("BSL VS SSL", "20-SEC COMPARE", "HIGH VS LOW", "Smart money targets stops",
         "Buy-side liquidity sits above highs. Sell-side sits below lows.",
         [(40, 155, 30, 145), (145, 165, 80, 95), (95, 158, 70, 148), (148, 290, 135, 160), (160, 175, 30, 45)],
         "बाय-साइड और सेल-साइड लिक्विडिटी। पुराने हाई के ऊपर रिटेल के स्टॉप लॉस को बाय-साइड, और पुराने लो के नीचे सेल-साइड लिक्विडिटी कहते हैं। मार्केट हमेशा एक से दूसरी लिक्विडिटी तक चलती है।"),
        ("PREMIUM VS DISC", "20-SEC COMPARE", "HIGH VS LOW 50%", "Buy cheap, sell high",
         "Below 50 percent range is discount. Above 50 percent is premium.",
         [(50, 100, 40, 90), (90, 200, 80, 190), (190, 310, 180, 295), (295, 305, 160, 175), (175, 280, 165, 270)],
         "प्रीमियम और डिस्काउंट ज़ोन बीस सेकंड में। किसी भी रेंज के पचास प्रतिशत से ऊपर का हिस्सा प्रीमियम है जहाँ सिर्फ सेल ढूँढो, और नीचे का हिस्सा डिस्काउंट है जहाँ सिर्फ बाय ढूँढो।"),
        ("IMPULSE VS CORR", "20-SEC COMPARE", "FAST VS SLOW", "Trade the impulse wave",
         "Impulse moves fast with big candles. Correction drifts slowly.",
         [(50, 150, 40, 140), (140, 260, 130, 250), (250, 265, 210, 220), (220, 235, 185, 195), (195, 330, 185, 315)],
         "इम्पल्स और करेक्शन का फर्क। बड़ी कैंडल के साथ तेज़ मूव इम्पल्स है जहाँ स्मार्ट मनी है। छोटी-छोटी धीमी कैंडल करेक्शन है जहाँ सिर्फ इंतज़ार करना है। इम्पल्स के साथ चलो।"),
        ("RR VS WIN RATE", "20-SEC COMPARE", "MATH VS EGO", "1:3 needs just 25% wins",
         "High win rate feeds ego. Good Risk-Reward actually grows accounts.",
         [(60, 110, 50, 100), (100, 145, 90, 135), (135, 160, 115, 125), (125, 240, 115, 230), (230, 335, 220, 325)],
         "विन रेट बनाम रिस्क-रिवॉर्ड। नब्बे प्रतिशत विन रेट से ईगो बढ़ता है, लेकिन अगर एक लॉस बड़ा हो तो सब खत्म। एक अनुपात तीन के रिस्क-रिवॉर्ड में सिर्फ पच्चीस प्रतिशत जीत से भी प्रॉफिट बनता है।"),
        ("TREND VS RANGE", "20-SEC COMPARE", "FOLLOW VS SKIP", "Chop eats option buyers",
         "Trend pays breakout traders. Range traps everyone inside.",
         [(100, 220, 90, 200), (200, 215, 110, 120), (120, 210, 105, 195), (195, 205, 125, 135), (135, 185, 128, 172)],
         "ट्रेंडिंग मार्केट बनाम रेंजिंग मार्केट। ट्रेंड में छोटे स्टॉप लॉस के साथ बड़े टारगेट मिलते हैं। साइडवेज़ रेंज में ऑप्शन बायर्स का थीटा डीके पैसा खाता है—बीच में ट्रेड छोड़ दो।"),
    ]

    # 365-Day Trading Challenge (Starts 2027-01-01 = Day 1/365, auto-increments every day!)
    challenge_start = dt.date(2027, 1, 1)
    day_num = min(365, max(1, (now.date() - challenge_start).days + 1))

    challenge_lessons = [
        ("MARKET BASICS", "Buy low, sell high\nNot random guessing\nProtect capital first",
         "Day {d} of 365: Trading starts with protecting capital, not chasing quick profit.",
         "आज ट्रेडिंग सीखने का दिन {d} है और हम पूरे एक साल तक रोज़ एक नियम सीखेंगे। सबसे बड़ा सबक: मार्केट में पैसा कमाने से पहले पैसा बचाना सीखो। एक ही दिन में डबल करने के पीछे मत भागो। फॉलो करो।"),
        ("RISK 1% RULE", "Max 1% risk per trade\n10 losses = still alive\nSurvival beats ego",
         "Day {d} of 365: Never risk more than 1 percent on a single trade.",
         "आज ट्रेडिंग सीखने का दिन {d} है। एक ट्रेड में अपने कुल कैपिटल का एक प्रतिशत से ज़्यादा रिस्क कभी मत लो। इससे लगातार दस लॉस के बाद भी आप गेम में बने रहोगे। सेव कर लो।"),
        ("STOP-LOSS RULE", "SL = safety belt\nSet it before entry\nNever move SL wider",
         "Day {d} of 365: Set your stop loss before pressing buy or sell.",
         "आज ट्रेडिंग सीखने का दिन {d} है। स्टॉप लॉस आपकी सीट बेल्ट है। एंट्री लेने से पहले अपना स्टॉप लॉस तय करो और लॉस देखकर उसे कभी नीचे मत खिसकाओ। अगले दिन के लिए फॉलो करो।"),
        ("CANDLE ANATOMY", "Open, High, Low, Close\nBody = real momentum\nWick = rejection proof",
         "Day {d} of 365: Read what each candle body and wick actually tells you.",
         "आज ट्रेडिंग सीखने का दिन {d} है। कैंडलस्टिक की बॉडी असली ताकत दिखाती है और लंबी विक बताती है कि वहाँ से प्राइस को रिजेक्ट किया गया है। सिर्फ कलर नहीं, कहानी पढ़ना सीखो।"),
        ("TREND FIRST", "Higher High = Uptrend\nLower Low = Downtrend\nNever fight momentum",
         "Day {d} of 365: Always check trend direction before looking for entries.",
         "आज ट्रेडिंग सीखने का दिन {d} है। अपट्रेंड में हायर हाई बनते हैं और डाउनट्रेंड में लोअर लो। जब तक ट्रेंड साफ न पलटे, उसके खिलाफ ट्रेड मत लो। रोज़ सीखने के लिए फॉलो करो।"),
        ("SUPPORT ZONES", "Zones, not thin lines\nPrice loves to sweep\nWait for confirmation",
         "Day {d} of 365: Mark zones instead of single razor-thin lines.",
         "आज ट्रेडिंग सीखने का दिन {d} है। चार्ट पर पतली लाइन की जगह पूरा ज़ोन मार्क करो, क्योंकि मार्केट हल्का नीचे ऊपर जाकर स्टॉप लॉस साफ़ करती है। कन्फर्मेशन के बाद ही एंट्री लो।"),
        ("PATIENCE EDGE", "No setup = No trade\nCash is a position\nWait for A+ setups",
         "Day {d} of 365: Not taking a bad trade is also a winning trade.",
         "आज ट्रेडिंग सीखने का दिन {d} है। अगर चार्ट पर आपका सेटअप नहीं बन रहा तो ट्रेड न लेना भी एक शानदार ट्रेड है। कैश में बैठना भी एक पोज़ीशन है। सेव करो।"),
        ("RISK TO REWARD", "Target 2x your risk\n1:2 beats 50% luck\nMath builds consistency",
         "Day {d} of 365: Aim for at least 1 to 2 risk to reward on every setup.",
         "आज ट्रेडिंग सीखने का दिन {d} है। हमेशा अपने रिस्क से कम से कम दोगुना टारगेट रखो। एक अनुपात दो के नियम से आप आधे ट्रेड गलत होने पर भी प्रॉफिट में रहोगे।"),
        ("LOT SIZE MATH", "Calculate qty from SL\nNever pick fixed lots\nSmall lot = calm mind",
         "Day {d} of 365: Size your position from your stop loss distance.",
         "आज ट्रेडिंग सीखने का दिन {d} है। हर ट्रेड में एक जैसा लॉट मत मारो। जितना बड़ा स्टॉप लॉस हो, लॉट साइज़ उतना छोटा रखो ताकि लॉस हमेशा फिक्स्ड रहे।"),
        ("TRADING JOURNAL", "Log every single trade\nWrite your emotion\nReview every weekend",
         "Day {d} of 365: Your trading journal is your real mentor.",
         "आज ट्रेडिंग सीखने का दिन {d} है। जो चीज़ आप लिखते नहीं उसे सुधार नहीं सकते। हर ट्रेड की एंट्री, गलती और अपनी फीलिंग नोट करो और वीकेंड पर उसे पढ़ो।"),
        ("NO REVENGE", "1 loss = pause 15 min\nMarket owes you nothing\nProtect tomorrow's mind",
         "Day {d} of 365: Revenge trading turns small losses into blown accounts.",
         "आज ट्रेडिंग सीखने का दिन {d} है। एक लॉस के तुरंत बाद मार्केट से बदला लेने की कोशिश मत करो। पंद्रह मिनट स्क्रीन से हट जाओ—यही आदत आपका पूरा अकाउंट बचाएगी।"),
        ("LIQUIDITY TRAP", "Equal highs hold stops\nSmart money sweeps first\nEnter after rejection",
         "Day {d} of 365: Learn to spot where retail stop losses are hiding.",
         "आज ट्रेडिंग सीखने का दिन {d} है। जहाँ दो बराबर हाई या लो बनते हैं, वहीं रिटेल के स्टॉप लॉस जमा होते हैं। स्मार्ट मनी पहले वहाँ स्वीप करती है, असली मूव बाद में आता है।"),
        ("KILL OVERTRADING", "Max 2 trades a day\nBrokerage eats profits\nQuality beats quantity",
         "Day {d} of 365: Two clean trades beat ten emotional trades every day.",
         "आज ट्रेडिंग सीखने का दिन {d} है। दिन में अधिकतम दो साफ सेटअप ही ट्रेड करो। ज़्यादा ट्रेड लेने से प्रॉफिट नहीं, सिर्फ ब्रोकरेज और मानसिक थकान बढ़ती है।"),
        ("LONG-TERM MIND", "1 year beats 1 week\nProcess over screenshot\nConsistency compounds",
         "Day {d} of 365: Real trading mastery is built one boring rule at a time.",
         "आज ट्रेडिंग सीखने का दिन {d} है। अमीर बनने के लिए एक हफ्ते का तुक्का नहीं, एक साल की लगातार डिसिप्लिन चाहिए। रोज़ एक प्रतिशत बेहतर बनो और फॉलो करो।"),
    ]
    cl_title, cl_body, cl_cap_t, cl_vo_t = challenge_lessons[(day_num - 1) % len(challenge_lessons)]
    pov_pool = [(f"DAY {day_num} / 365", cl_title, cl_body, cl_cap_t.format(d=day_num), cl_vo_t.format(d=day_num))]

    n_l1, n_l2, n_body, n_cap, n_vo, n_pct, n_mlbl = news_pool[d % len(news_pool)]
    q_t, q_lvl, q_ans, q_why, q_cap, q_cand, q_vo = quiz_pool[d % len(quiz_pool)]
    s_l1, s_l2, s_rule, s_why, s_cap, s_cand, s_vo = smc_pool[d % len(smc_pool)]
    p_l1, p_l2, p_body, p_cap, p_vo = pov_pool[0]

    return [
        {
            "key": "r1_news", "slot_ist": "08:30", "theme": "cream", "badge_short": "13s LESSON",
            "badge": f"13-SEC STORY | {ds}", "kicker": st_l2,
            "title": st_l1, "cover_l1": st_l1, "cover_l2": st_rule,
            "mode": "stickman", "left_lbl": st_ll, "right_lbl": st_rl,
            "left_bubble": st_lb, "right_bubble": st_rb,
            "rule": st_rule, "why": st_why, "cap_text": st_vo, "vo": st_vo,
            "caption": f"{st_l1} — 13-Second Trading Lesson!\n\n{st_ll}: \"{st_lb}\"\n{st_rl}: \"{st_rb}\"\n\nRule: {st_rule}.\nSave & send to a trader friend who needs this today!\n\n#tradingpsychology #tradingdiscipline #stockmarketindia #priceaction #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r2_quiz", "slot_ist": "13:00", "theme": "light", "badge_short": "TRAP QUIZ",
            "badge": "LIVE TRAP QUIZ | BUY OR SELL?", "kicker": "MULTI-TIMEFRAME QUIZ",
            "title": f"{q_t} ({q_lvl})", "cover_l1": q_t, "cover_l2": q_lvl,
            "mode": "quiz", "level": q_lvl, "answer": q_ans, "why": q_why,
            "candles": q_cand, "cap_text": q_vo, "vo": q_vo,
            "caption": f"Chart Quiz: {q_t} ({q_lvl})\n\nComment your answer BEFORE the reveal & challenge a trader friend!\n\n#priceaction #chartquiz #stockmarketindia #nifty50 #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r3_smc", "slot_ist": "17:00", "theme": "cream", "badge_short": "20s COMPARE",
            "badge": "X VS Y | 20-SEC SERIES", "kicker": "20-SECOND COMPARISON",
            "title": f"{s_l1} — {s_l2}", "cover_l1": s_l1, "cover_l2": s_l2,
            "mode": "blueprint", "rule": s_rule, "why": s_why,
            "candles": s_cand, "cap_text": s_vo, "vo": s_vo,
            "caption": f"20-Second Comparison: {s_l1}\n\n{s_rule}\n{s_why}\n\nSave karo & comment next comparison you want!\n\n#smartmoneyconcepts #priceaction #stockmarketindia #tradingstrategy #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r4_pov", "slot_ist": "19:00", "theme": "", "badge_short": f"DAY {day_num}/365",
            "badge": f"365-DAY CHALLENGE | DAY {day_num}", "kicker": "1-YEAR TRADING SERIES",
            "title": f"{p_l1} — {p_l2}", "cover_l1": p_l1, "cover_l2": p_l2,
            "mode": "pov", "body": p_body, "cap_text": p_vo, "vo": p_vo,
            "caption": f"{p_l1}: {p_l2} (1-Year Trading Challenge)\n\n{p_body}\n\nFollow @tradersharad2020 to learn trading step-by-step for 365 days!\n\n#tradingchallenge #stockmarketindia #tradingdiscipline #priceaction #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
    ]


def render_one(page, spec, date_slug, vo_path, voice_used):
    key = spec["key"]
    mp3_path = f"{OUT_DIR}/{key}.mp3"
    sfx_path = f"{OUT_DIR}/{key}_sfx.wav"
    mp4_name = f"{key}_{date_slug}.mp4"
    cover_name = f"{key}_{date_slug}_cover.png"
    mp4_path = f"{OUT_DIR}/{mp4_name}"
    cover_path = f"{OUT_DIR}/{cover_name}"

    dur = max(13.0, min(15.5, get_audio_duration(vo_path) + 0.4)) if spec["mode"] == "stickman" else max(18.0, get_audio_duration(vo_path) + 0.6)
    make_sfx_bed(dur, sfx_path, style="light" if spec["theme"] in ("light", "cream") else "dark")
    total_frames = int(dur * FPS)

    page.goto(TEMPLATE_PATH.as_uri(), wait_until="load")
    page.evaluate("spec => window.setupReel(spec)", spec)

    # Save crisp cover frame at 35% progress
    page.evaluate("args => window.renderAt(args.t, args.dur)", {"t": dur * 0.35, "dur": dur})
    page.screenshot(path=cover_path, type="png")

    cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS), "-i", "-",
        "-i", vo_path, "-i", sfx_path,
        "-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:normalize=0:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        "-t", f"{dur:.2f}", mp4_path,
    ]
    err_path = f"{OUT_DIR}/{key}_ffmpeg.log"
    with open(err_path, "wb") as err_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err_f)
        for fi in range(total_frames):
            t = fi / FPS
            page.evaluate("args => window.renderAt(args.t, args.dur)", {"t": t, "dur": dur})
            png_bytes = page.screenshot(type="png")
            proc.stdin.write(png_bytes)
        proc.stdin.close()
        ret = proc.wait()
    err = Path(err_path).read_bytes() if os.path.exists(err_path) else b""
    for tmp in (mp3_path, vo_path, sfx_path, err_path):
        if os.path.exists(tmp):
            os.remove(tmp)
    if ret != 0:
        raise RuntimeError(f"FFmpeg error ({key}): {err.decode(errors='ignore')[-500:]}")

    return {
        "key": key,
        "slot_ist": spec["slot_ist"],
        "title": spec["title"],
        "voice_used": voice_used,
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
    manifest = {"date_ist": now.strftime("%Y-%m-%d"), "version": "v4_apple_ui_playwright", "reels": []}

    # Generate all 4 voiceovers BEFORE launching sync_playwright (avoids nested asyncio event loop error)
    audio_map = {}
    for spec in specs:
        key = spec["key"]
        mp3_path = f"{OUT_DIR}/{key}.mp3"
        vo_path, voice_used = asyncio.run(tts_to_audio(spec["vo"], mp3_path, slot_key=key))
        audio_map[key] = (vo_path, voice_used)
        print(f"[TTS READY] {key} -> {voice_used}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
        page = context.new_page()
        for spec in specs:
            vo_path, voice_used = audio_map[spec["key"]]
            item = render_one(page, spec, date_slug, vo_path, voice_used)
            manifest["reels"].append(item)
            print(f"BUILT {item['filename']} | {item['duration_s']}s | {item['size_mb']} MB | voice={item['voice_used']}")
        browser.close()

    with open(f"{OUT_DIR}/batch_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
