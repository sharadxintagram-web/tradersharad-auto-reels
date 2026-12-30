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
    "r1_news": ("Charon", "Crisp, informative morning market news anchor in fluent natural Hindi, energetic moderate pace."),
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
    try:
        if gemini_tts_voice(text, wav_try, voice_name=voice_name, style_hint=style_hint):
            return wav_try, f"gemini:{voice_name}"
    except Exception as e:
        print(f"[TTS WARN] Gemini TTS '{voice_name}' failed, falling back to edge-tts: {e}")

    print(f"[TTS WARN] GEMINI_API_KEY missing or unavailable — using edge-tts ({EDGE_FALLBACK_VOICE})")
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
    smc_pool = [
        ("EQUAL HIGHS", "EQH TRAP", "SWEEP → SHORT", "Stops sit above EQH",
         "Never short equal highs instantly. Wait for liquidity sweep first.",
         [(40, 155, 30, 145), (145, 165, 80, 95), (95, 158, 70, 148), (148, 290, 135, 160), (160, 175, 30, 45)],
         "अगर चार्ट पर दो बराबर हाई दिखें, तो तुरंत शॉर्ट मत करो। रिटेल ट्रेडर्स ठीक उनके ऊपर स्टॉप लॉस रखते हैं। स्मार्ट मनी पहले स्वीप करेगी, फिर नीचे जाएगी। इस चीट शीट को अभी सेव करो।"),
        ("ORDER BLOCK", "OB RETEST", "TAP & ENTER", "Retest, not breakout",
         "Stop chasing breakouts. Real entries come from Order Block retests.",
         [(90, 125, 70, 80), (80, 210, 75, 200), (200, 275, 190, 265), (265, 270, 105, 118), (118, 285, 110, 278)],
         "ब्रेकआउट के पीछे कभी मत भागो। असली सस्ती एंट्री ऑर्डर ब्लॉक के रीटेस्ट पर मिलती है। जहाँ से बड़ा मूव शुरू हुआ था, प्राइस वापस उस ज़ोन को टच करने आता है। धैर्य रखो और सेव कर लो।"),
        ("FVG MAGNET", "IMBALANCE", "FILL THE GAP", "Fair Value Gap pulls price",
         "Big impulse leaves a Fair Value Gap. Price often returns to fill it.",
         [(40, 105, 35, 95), (95, 265, 90, 255), (255, 320, 240, 305), (305, 310, 175, 185), (185, 330, 180, 322)],
         "जब एक बहुत बड़ी कैंडल बनती है, तो बीच में एक गैप छूट जाता है जिसे फेयर वैल्यू गैप कहते हैं। मार्केट चुंबक की तरह इस गैप को भरने वापस आती है। इसे चार्ट पर मार्क करके रखो।"),
        ("BOS VS CHOCH", "TREND SHIFT", "CHOCH = ALERT", "BOS continues trend",
         "Break of Structure continues trend. Change of Character flips it.",
         [(60, 160, 50, 150), (150, 175, 110, 125), (125, 250, 115, 240), (240, 260, 100, 112), (112, 130, 45, 60)],
         "बी ओ एस का मतलब है ट्रेंड जारी है, लेकिन सी एच ओ सी एच का मतलब है कहानी बदल रही है। जब पहला बड़ा लो टूटता है, तब रिवर्सल का अलर्ट मिलता है। इसे अभी सेव कर लो।"),
        ("STOP HUNT", "WICK GAME", "CLOSE WINS", "Wicks hunt stop losses",
         "Wicks hunt stop losses. Only trust a strong candle close.",
         [(100, 175, 85, 165), (165, 180, 120, 135), (135, 310, 125, 148), (148, 160, 65, 78), (78, 90, 30, 42)],
         "लंबी विक अक्सर सिर्फ़ स्टॉप लॉस खाने के लिए बनाई जाती है। विक को देखकर कभी पैनिक एंट्री मत लो — हमेशा कैंडल क्लोज़ होने का इंतज़ार करो। यह एक नियम पूरा गेम बदल देगा।"),
        ("SESSION SWEEP", "ASIAN HIGH", "SWEEP → DROP", "London hunts Asian range",
         "Key session highs hold liquidity. Watch for clean rejection after sweep.",
         [(90, 155, 75, 145), (145, 160, 95, 110), (110, 158, 90, 150), (150, 275, 140, 162), (162, 175, 45, 58)],
         "फॉरेक्स और गोल्ड में एशियन सेशन के हाई और लो पर खूब स्टॉप लॉस होते हैं। लंदन सेशन खुलते ही अक्सर एक साइड स्वीप होती है और फिर असली मूव शुरू होता है। सेव करो।"),
        ("TRENDLINE TRAP", "3RD TOUCH", "WAIT SWEEP", "Retail buys 3rd touch",
         "Everyone sees the trendline. Smart money breaks it for liquidity.",
         [(220, 250, 200, 210), (210, 225, 155, 165), (165, 185, 120, 130), (130, 145, 80, 95), (95, 220, 35, 210)],
         "जो ट्रेंडलाइन सबको दिख रही है, स्मार्ट मनी सबसे पहले उसे तोड़कर स्टॉप लॉस लेती है। तीसरे टच पर आँख बंद करके एंट्री मत लो — पहले फेक ब्रेकआउट का इंतज़ार करो।"),
    ]
    pov_pool = [
        ("SL HIT → TARGET", "TRADER REALITY", "SL wasn't wrong\nEntry was too early\nWait for confirmation",
         "Worst feeling in trading: stop loss hits, then price flies to your target.",
         "ट्रेडिंग का सबसे बड़ा दर्द: पहले आपका स्टॉप लॉस हिट होता है, और अगले ही मिनट मार्केट सीधा आपके टारगेट पर उड़ जाती है। इसका मतलब आइडिया गलत नहीं था, एंट्री बहुत जल्दी थी। उस दोस्त को भेजो जिसके साथ यह रोज़ होता है।"),
        ("CHECK P&L LESS", "30 SEC HABIT", "Set SL + TP clearly\nClose the broker app\nLet probability work",
         "Checking P and L every 30 seconds destroys even your best trades.",
         "ट्रेड लेते ही हर तीस सेकंड में पी एंड एल देखना बंद करो। छोटा सा लाल दिखते ही डर लगता है, छोटा हरा दिखते ही जल्दी भाग जाते हो। स्टॉप लॉस और टारगेट लगाओ, और ऐप बंद कर दो।"),
        ("REVENGE TRADE", "KILLS ACCOUNTS", "1 Loss = Pause 15m\nNever fight the market\nProtect tomorrow's trade",
         "Revenge trading turns one small loss into a blown account.",
         "एक छोटा लॉस रिकवर करने की जिद में दूसरा ट्रेड लेना ही अकाउंट खाली करता है। लॉस के बाद मार्केट से लड़ो मत — पंद्रह मिनट का ब्रेक लो या दिन बंद कर दो। उस दोस्त को भेजो।"),
        ("OVERTRADING", "SILENT KILLER", "1-2 clean setups win\n10 random trades drain\nQuality over quantity",
         "Taking 10 random trades kills profits faster than one bad day.",
         "ज़्यादा ट्रेड लेने से ज़्यादा प्रॉफिट नहीं, ज़्यादा ब्रोकरेज और ज़्यादा स्ट्रेस मिलता है। दिन में एक या दो साफ़ सेटअप ही काफ़ी हैं। क्वालिटी चुनो, क्वांटिटी नहीं। सेव करो।"),
        ("BIG LOT DREAM", "FAST BLOWUP", "Risk 1% max per trade\nBig lots end careers\nStay in the game",
         "Oversizing one trade is how traders lose a whole month of profits.",
         "एक ही ट्रेड में पूरा अकाउंट डबल करने का सपना सबसे खतरनाक है। छोटा रिस्क आपको गेम में ज़िंदा रखता है, बड़ा लॉट एक ही झटके में बाहर कर देता है। नियम याद रखो।"),
        ("PROFIT SCREENSHOT", "VS REALITY", "Nobody shows 10 red SLs\nFocus on your journal\nRun your own race",
         "Ignore fake profit screenshots online. Focus on your own trading journal.",
         "सोशल मीडिया के हरे प्रॉफिट स्क्रीनशॉट देखकर अपना दिमाग खराब मत करो। कोई भी अपने दस लाल स्टॉप लॉस पोस्ट नहीं करता। अपनी जर्नल सुधारो और खुद की स्पीड से आगे बढ़ो।"),
        ("PATIENCE PAYS", "BORING = PROFIT", "High heart rate = oversized\nGood trading feels calm\nNot like a casino",
         "Real trading feels calm and boring, not like a rollercoaster.",
         "अगर हर ट्रेड में आपकी धड़कन तेज़ हो रही है, तो आपका लॉट साइज़ बहुत बड़ा है। असली प्रॉफिटेबल ट्रेडिंग शांत और बोरिंग लगती है, कैसीनो जैसी नहीं। यह रील सेव करो।"),
    ]

    n_l1, n_l2, n_body, n_cap, n_vo, n_pct, n_mlbl = news_pool[d % len(news_pool)]
    q_t, q_lvl, q_ans, q_why, q_cap, q_cand, q_vo = quiz_pool[d % len(quiz_pool)]
    s_l1, s_l2, s_rule, s_why, s_cap, s_cand, s_vo = smc_pool[d % len(smc_pool)]
    p_l1, p_l2, p_body, p_cap, p_vo = pov_pool[d % len(pov_pool)]

    return [
        {
            "key": "r1_news", "slot_ist": "08:30", "theme": "", "badge_short": f"RADAR • {ds}",
            "badge": f"PRE-OPEN RADAR | {ds}", "kicker": "PRE-OPEN RADAR",
            "title": f"{n_l1} — {n_l2}", "cover_l1": n_l1, "cover_l2": n_l2,
            "mode": "radar", "body": n_body, "cap_text": n_cap, "vo": n_vo,
            "matrix_pct": n_pct, "matrix_lbl": n_mlbl,
            "caption": f"{n_l1}: {n_l2}!\n\n{n_body}\n\nSave & share with a trader friend.\n\n#nifty50 #stockmarketindia #intradaytrading #tradingdiscipline #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r2_quiz", "slot_ist": "13:00", "theme": "light", "badge_short": "TRAP QUIZ",
            "badge": "LIVE TRAP QUIZ | BUY OR SELL?", "kicker": "MULTI-TIMEFRAME QUIZ",
            "title": f"{q_t} ({q_lvl})", "cover_l1": q_t, "cover_l2": q_lvl,
            "mode": "quiz", "level": q_lvl, "answer": q_ans, "why": q_why,
            "candles": q_cand, "cap_text": q_cap, "vo": q_vo,
            "caption": f"Chart Quiz: {q_t} ({q_lvl})\n\nComment your answer BEFORE the reveal & challenge a trader friend!\n\n#priceaction #chartquiz #stockmarketindia #nifty50 #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r3_smc", "slot_ist": "17:00", "theme": "cream", "badge_short": "BLUEPRINT",
            "badge": "BLUEPRINT | 1 SMC CONCEPT", "kicker": "SMC BLUEPRINT",
            "title": f"{s_l1} — {s_l2}", "cover_l1": s_l1, "cover_l2": s_l2,
            "mode": "blueprint", "rule": s_rule, "why": s_why,
            "candles": s_cand, "cap_text": s_cap, "vo": s_vo,
            "caption": f"SMC Blueprint: {s_l1} ({s_l2})\n\nRule: {s_rule}\n{s_why}\n\nSave this cheat sheet for your next trade!\n\n#smartmoneyconcepts #priceaction #stockmarketindia #tradingstrategy #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
        },
        {
            "key": "r4_pov", "slot_ist": "19:00", "theme": "", "badge_short": "REALITY POV",
            "badge": "TRADER REALITY | POV", "kicker": "TRADER PSYCHOLOGY",
            "title": f"{p_l1} — {p_l2}", "cover_l1": p_l1, "cover_l2": p_l2,
            "mode": "pov", "body": p_body, "cap_text": p_cap, "vo": p_vo,
            "caption": f"{p_l1} — {p_l2}!\n\n{p_body}\n\nSend this to a trader friend who needs this reminder today.\n\n#tradingpsychology #tradingdiscipline #stockmarketindia #riskmanagement #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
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

    dur = max(18.0, get_audio_duration(vo_path) + 0.6)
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
        "-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        "-t", f"{dur:.2f}", mp4_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for fi in range(total_frames):
        t = fi / FPS
        page.evaluate("args => window.renderAt(args.t, args.dur)", {"t": t, "dur": dur})
        png_bytes = page.screenshot(type="png")
        proc.stdin.write(png_bytes)

    proc.stdin.close()
    err = proc.stderr.read()
    ret = proc.wait()
    for tmp in (mp3_path, vo_path, sfx_path):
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
