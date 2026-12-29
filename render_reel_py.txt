#!/usr/bin/env python3
"""
Zero-Touch Daily Instagram Reels Renderer for @tradersharad2020
Specs: 1080x1920 (9:16), 24 fps, H.264 (CRF 23, yuv420p, +faststart), AAC 128k 48kHz stereo
Output: out/<slug>.mp4, out/cover.png (center 4:5 safe zone), out/metadata.json
"""
import asyncio
import datetime
import json
import math
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 24
OUT_DIR = Path("out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Theme palette
BG_DARK = (9, 13, 22)
PANEL = (18, 25, 42)
CYAN = (0, 212, 255)
GREEN = (0, 230, 138)
RED = (255, 77, 94)
GOLD = (255, 204, 64)
ORANGE = (255, 145, 48)
WHITE = (245, 248, 255)
MUTED = (150, 165, 190)

# Rotating 10-topic bank (Indian markets, trading psychology, business margin math)
TOPICS = [
    {
        "slug": "rule_of_2_trades_psychology",
        "title": "MAX 2 TRADES RULE",
        "hook": "1 WIN = BLOWN ACCOUNT?",
        "tag": "TRADING PSYCHOLOGY",
        "accent": "GREEN",
        "voice": "en-IN-PrabhatNeural",
        "stats": [("TRADE 1", "+5,000", "GREEN"), ("TRADE 2", "NO SETUP", "ORANGE"), ("TRADE 3", "EGO LOSS", "RED")],
        "takeaway": "TARGET HIT = CLOSE TERMINAL",
        "script": (
            "Wait. Ek jeet ke baad poora profit kyon ud jaata hai? "
            "Trade one mein paanch hazaar aate hi dopamine spike karta hai. "
            "Bina setup ke aap trade two aur trade three ego se lete ho, "
            "aur shaam tak capital laal ho jaata hai. "
            "Pro traders ka simple rule yaad rakho: max two trades per day. "
            "Target hit hote hi terminal band karo. Save karo aur apne trading dost ko bhejo."
        ),
        "hashtags": "#tradingpsychology #intradaytrading #riskmanagement #nifty50 #tradersharad2020",
    },
    {
        "slug": "chai_vs_saas_margin_math",
        "title": "MARGIN MATH SECRET",
        "hook": "WHO MAKES MORE MONEY?",
        "tag": "BUSINESS MATH",
        "accent": "GOLD",
        "voice": "en-IN-NeerjaNeural",
        "stats": [("CHAI STALL", "15% MARGIN", "ORANGE"), ("CAFE BRAND", "55% MARGIN", "GOLD"), ("SAAS APP", "82% MARGIN", "GREEN")],
        "takeaway": "REVENUE IS VANITY. MARGIN IS REAL.",
        "script": (
            "Ek crore revenue ka matlab ek crore profit nahi hota. "
            "Chai stall par volume bada hai par net margin lagbhag fifteen percent. "
            "Branded cafe par fifty-five percent. Aur SaaS software par eighty-two percent margin. "
            "Agli baar kisi bhi business ya stock ko judge karo, toh sales nahi — net margin dekho. "
            "Save this reel aur comment karo apna favorite business model."
        ),
        "hashtags": "#businessmath #stockmarketindia #financialeducation #investingindia #tradersharad2020",
    },
    {
        "slug": "fvg_vs_orderblock_smc",
        "title": "FVG vs ORDER BLOCK",
        "hook": "STOP CONFUSING THESE 2",
        "tag": "SMC CHEAT SHEET",
        "accent": "CYAN",
        "voice": "en-IN-PrabhatNeural",
        "stats": [("FVG", "3-CANDLE GAP", "GREEN"), ("ORDER BLOCK", "LAST OPP CANDLE", "ORANGE"), ("OVERLAP", "SNIPER ZONE", "CYAN")],
        "takeaway": "CONFLUENCE BEATS GUESSING",
        "script": (
            "Stop confusing FVG and Order Block. Twenty seconds mein difference samjho. "
            "FVG yani Fair Value Gap teen candles ke beech ki khaali imbalance jagah hai. "
            "Order Block badi move se pehle ki aakhri opposite candle hoti hai. "
            "Jab yeh dono ek hi price par overlap karein, tab institutional confluence zone banta hai. "
            "Save karo aur comment karo SMC."
        ),
        "hashtags": "#smartmoneyconcepts #priceaction #tradingeducation #forexindia #tradersharad2020",
    },
    {
        "slug": "stop_loss_double_math",
        "title": "LOSS RECOVERY MATH",
        "hook": "50% LOSS != 50% GAIN",
        "tag": "RISK MANAGEMENT",
        "accent": "RED",
        "voice": "en-IN-NeerjaNeural",
        "stats": [("-10% LOSS", "NEED +11%", "GREEN"), ("-25% LOSS", "NEED +33%", "ORANGE"), ("-50% LOSS", "NEED +100%", "RED")],
        "takeaway": "PROTECT CAPITAL FIRST",
        "script": (
            "Fifty percent loss ko recover karne ke liye fifty percent nahi, poore hundred percent profit chahiye. "
            "Ten percent loss par eleven percent. Twenty-five percent loss par thirty-three percent. "
            "Aur fifty percent drawdown par seedha double karna padta hai. "
            "Isliye pro traders sabse pehle risk ko one percent par lock karte hain. "
            "Save karo aur doston ko share karo."
        ),
        "hashtags": "#riskmanagement #stockmarketindia #tradingdiscipline #nifty50 #tradersharad2020",
    },
    {
        "slug": "bos_vs_choch_structure",
        "title": "BOS vs CHOCH",
        "hook": "CONTINUATION OR REVERSAL?",
        "tag": "MARKET STRUCTURE",
        "accent": "CYAN",
        "voice": "en-IN-PrabhatNeural",
        "stats": [("BOS", "BREAKS HIGH -> UP", "GREEN"), ("CHOCH", "BREAKS LOW -> FLIP", "RED"), ("ENTRY", "WAIT FOR RETEST", "GOLD")],
        "takeaway": "READ STRUCTURE, NOT NEWS",
        "script": (
            "Market structure read karna hai toh BOS aur CHOCH ka farq rat lo. "
            "Uptrend mein jab price pichla high tode, woh Break of Structure yani BOS hai — matlab trend jaari hai. "
            "Jab price pichla low tode, woh Change of Character yani CHOCH hai — matlab trend palat sakta hai. "
            "BOS par trend ke saath raho, CHOCH par retest ka wait karo. Save kar lo."
        ),
        "hashtags": "#marketstructure #smc #priceaction #intradaytrading #tradersharad2020",
    },
    {
        "slug": "liquidity_sweep_trap",
        "title": "FAKE BREAKOUT TRAP",
        "hook": "90% BUY AT THE TOP",
        "tag": "LIQUIDITY QUIZ",
        "accent": "GOLD",
        "voice": "en-IN-NeerjaNeural",
        "stats": [("STEP 1", "RESISTANCE SWEPT", "ORANGE"), ("STEP 2", "CLOSE BELOW", "RED"), ("ACTION", "SELL ON RETEST", "GREEN")],
        "takeaway": "WAIT FOR CANDLE CLOSE",
        "script": (
            "Resistance ke upar badi green candle dekhkar FOMO buy karte ho? "
            "Smart money pehle retail buyers ka stop-loss sweep karti hai, phir candle wapas neeche close hoti hai. "
            "Ise liquidity sweep kehte hain. Breakout candle par mat koodo — retest aur confirmation ka wait karo. "
            "Comment mein likho BUY ya SELL."
        ),
        "hashtags": "#liquiditysweep #fakebreakout #priceaction #goldtrading #tradersharad2020",
    },
    {
        "slug": "revenge_trading_3_loss_rule",
        "title": "3 LOSSES = STOP",
        "hook": "5 STOP-LOSSES IN A ROW?",
        "tag": "DISCIPLINE RULE",
        "accent": "RED",
        "voice": "en-IN-PrabhatNeural",
        "stats": [("LOSS 1-2", "STAY CALM", "GOLD"), ("LOSS 3", "CLOSE CHARTS", "RED"), ("NEXT DAY", "CUT RISK 50%", "GREEN")],
        "takeaway": "SURVIVE FIRST. PROFIT SECOND.",
        "script": (
            "Lagatar teen stop-loss hit hone ke baad ninety percent traders lot size double kar dete hain. "
            "Yahi revenge trading ek hi din mein account wipe karti hai. "
            "Survival rule simple hai: teen loss matlab chart band. Agle din risk half karke wapas aao. "
            "Capital bachega tabhi compounding hogi. Save this rule."
        ),
        "hashtags": "#revengeTrading #tradingmindset #riskmanagement #optionstrading #tradersharad2020",
    },
    {
        "slug": "compounding_1_pct_power",
        "title": "1% DAILY MYTH VS REAL",
        "hook": "SMALL EDGES COMPOUND",
        "tag": "QUANT MATH",
        "accent": "GREEN",
        "voice": "en-IN-NeerjaNeural",
        "stats": [("CONSISTENT", "2% PER WEEK", "GREEN"), ("RUSHING", "20% LOT RISK", "RED"), ("YEAR END", "SURVIVAL WINS", "GOLD")],
        "takeaway": "AIM FOR PROCESS, NOT JACKPOT",
        "script": (
            "Har din ten percent banane ke peeche mat bhaago. "
            "Jo trader steady two percent per week nikalta hai aur apna drawdown control karta hai, "
            "saal ke end mein woh jackpot hunters se kaafi aage nikalta hai. "
            "Trading sprint nahi, marathon hai. Comment karo MARATHON agar agree karte ho."
        ),
        "hashtags": "#compounding #tradingmath #investingindia #disciplinedtrader #tradersharad2020",
    },
]

COLOR_MAP = {
    "CYAN": CYAN,
    "GREEN": GREEN,
    "RED": RED,
    "GOLD": GOLD,
    "ORANGE": ORANGE,
    "WHITE": WHITE,
    "MUTED": MUTED,
}


def find_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def safe_slug(text: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")


def ease_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def draw_centered_text(draw: ImageDraw.ImageDraw, text: str, y: int, fnt, fill, shadow: bool = True):
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw = bbox[2] - bbox[0]
    x = (W - tw) // 2
    if shadow:
        draw.text((x + 3, y + 3), text, font=fnt, fill=(0, 0, 0))
    draw.text((x, y), text, font=fnt, fill=fill)


def draw_animated_bg(draw: ImageDraw.ImageDraw, t: float, accent):
    # Subtle animated grid + diagonal sweep glow
    for gx in range(0, W, 90):
        draw.line([(gx, 0), (gx, H)], fill=(18, 25, 40), width=1)
    for gy in range(0, H, 90):
        offset = int((t * 18) % 90)
        y = (gy + offset) % H
        draw.line([(0, y), (W, y)], fill=(18, 25, 40), width=1)
    # Sweeping ambient bar
    sx = int(((t * 140) % (W + 400)) - 200)
    col = tuple(int(BG_DARK[i] * 0.85 + accent[i] * 0.15) for i in range(3))
    draw.polygon([(sx, 0), (sx + 160, 0), (sx - 220, H), (sx - 380, H)], fill=col)


def draw_cover_png(topic: dict, cover_path: Path):
    """1080x1920 vertical cover with bold typography strictly inside center 4:5 safe zone (y=285..1635)."""
    accent = COLOR_MAP[topic["accent"]]
    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)
    draw_animated_bg(draw, 1.2, accent)

    # Top badge inside 4:5 safe zone
    draw.rounded_rectangle([300, 420, W - 300, 495], radius=36, fill=PANEL, outline=accent, width=4)
    draw_centered_text(draw, topic["tag"], 438, find_font(32, True), accent, shadow=False)

    # Main Title
    draw_centered_text(draw, topic["title"], 640, find_font(82, True), WHITE)
    draw_centered_text(draw, topic["hook"], 780, find_font(48, True), accent)

    # Highlight bar
    draw.rounded_rectangle([110, 960, W - 110, 1220], radius=36, fill=PANEL, outline=GOLD, width=4)
    draw_centered_text(draw, topic["stats"][0][0] + "  •  " + topic["stats"][0][1], 1015, find_font(42, True), WHITE)
    draw_centered_text(draw, topic["takeaway"], 1110, find_font(36, True), GOLD)

    # Brand handle
    draw_centered_text(draw, "@TRADERSHARAD2020", 1420, find_font(40, True), MUTED)
    img.save(cover_path, "PNG")


async def generate_voiceover(text: str, voice: str, out_mp3: Path):
    import edge_tts
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="+8%")
    await communicate.save(str(out_mp3))


def get_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def synth_sfx_bed(duration: float, wav_path: Path):
    """Synthesize subtle royalty-free stereo ambient pulse bed (safe against negative pow NaN)."""
    sr = 48000
    n = int(sr * duration)
    t = np.linspace(0.0, duration, n, endpoint=False)
    lt = (t % 2.0) / 2.0
    # SAFE pow: clamp with np.maximum(0.0, ...) to avoid float NaN errors!
    env = np.maximum(0.0, np.sin(np.pi * lt)) ** 1.5
    pad = 0.035 * env * (np.sin(2.0 * np.pi * 110.0 * t) + 0.5 * np.sin(2.0 * np.pi * 165.0 * t))
    stereo = np.stack([pad, pad * 0.96], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def render_frame(topic: dict, t: float, dur: float) -> Image.Image:
    accent = COLOR_MAP[topic["accent"]]
    img = Image.new("RGB", (W, H), BG_DARK)
    draw = ImageDraw.Draw(img)
    draw_animated_bg(draw, t, accent)

    # Top progress bar
    prog = max(0.0, min(1.0, t / max(0.1, dur)))
    draw.rectangle([0, 0, int(W * prog), 14], fill=accent)
    draw_centered_text(draw, topic["tag"], 110, find_font(34, True), accent, shadow=False)

    seg = dur / 4.0
    if t < seg:
        # Scene 1: Bold 0-2s Hook + Rising/Falling indicator
        p = ease_out(t / 1.0)
        draw_centered_text(draw, topic["hook"], 380, find_font(62, True), accent)
        draw_centered_text(draw, topic["title"], 520, find_font(78, True), WHITE)
        # Animated candle bars
        for i in range(5):
            bx = 180 + i * 160
            bh = int((140 + (i % 3) * 90) * p)
            col = GREEN if i % 2 == 0 else RED
            draw.line([(bx, 950 - bh - 45), (bx, 950 + 40)], fill=col, width=8)
            draw.rounded_rectangle([bx - 34, 950 - bh, bx + 34, 950], radius=10, fill=col)
    elif t < seg * 2.8:
        # Scene 2: 3 Kinetic Data Cards
        lt = t - seg
        draw_centered_text(draw, topic["title"], 270, find_font(64, True), WHITE)
        for i, (k, v, cname) in enumerate(topic["stats"]):
            col = COLOR_MAP[cname]
            p = ease_out((lt - i * 0.45) / 0.5)
            ox = int((1.0 - p) * 180)
            y = 480 + i * 270
            draw.rounded_rectangle([90 + ox, y, W - 90 + ox, y + 200], radius=32, fill=PANEL, outline=col, width=5)
            draw.text((145 + ox, y + 36), k, font=find_font(38, True), fill=MUTED)
            draw.text((145 + ox, y + 96), v, font=find_font(62, True), fill=col)
    elif t < seg * 3.55:
        # Scene 3: Takeaway Punch
        draw_centered_text(draw, "KEY RULE", 540, find_font(44, True), GOLD)
        draw.rounded_rectangle([90, 680, W - 90, 960], radius=38, fill=PANEL, outline=accent, width=6)
        draw_centered_text(draw, topic["takeaway"], 780, find_font(46, True), WHITE)
    else:
        # Scene 4: Strong DM Share / Save CTA
        draw_centered_text(draw, "SAVE & SEND", 520, find_font(76, True), GOLD)
        draw_centered_text(draw, "TO A TRADER FRIEND", 640, find_font(46, True), WHITE)
        draw.rounded_rectangle([150, 820, W - 150, 945], radius=62, fill=GREEN)
        draw_centered_text(draw, "FOLLOW @TRADERSHARAD2020", 856, find_font(42, True), BG_DARK, shadow=False)

    # Subtle bottom disclaimer
    draw_centered_text(draw, "Educational only  •  Not SEBI-registered financial advice", H - 150, find_font(26, False), MUTED, shadow=False)
    return img


def main():
    day_idx = datetime.datetime.now(datetime.timezone.utc).toordinal()
    topic = TOPICS[day_idx % len(TOPICS)]
    slug = safe_slug(topic["slug"])
    mp3_path = OUT_DIR / f"{slug}_vo.mp3"
    sfx_path = OUT_DIR / f"{slug}_sfx.wav"
    mp4_path = OUT_DIR / f"{slug}.mp4"
    cover_path = OUT_DIR / "cover.png"

    print(f"Selected topic [{day_idx % len(TOPICS)}]: {topic['title']} | voice={topic['voice']}")
    asyncio.run(generate_voiceover(topic["script"], topic["voice"], mp3_path))
    dur = max(20.0, min(45.0, get_duration(mp3_path) + 0.6))
    synth_sfx_bed(dur, sfx_path)
    draw_cover_png(topic, cover_path)

    total_frames = int(math.ceil(dur * FPS))
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-i", str(mp3_path), "-i", str(sfx_path),
        "-filter_complex", "[1:a]aresample=48000,volume=1.0[vo];[2:a]volume=0.35[bg];[vo][bg]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-t", f"{dur:.2f}", str(mp4_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fi in range(total_frames):
        t = fi / FPS
        frame = render_frame(topic, t, dur)
        proc.stdin.write(frame.tobytes())
    # Python 3.11 safe close (NEVER call proc.communicate() after proc.stdin.close()!)
    proc.stdin.close()
    err = proc.stderr.read()
    rc = proc.wait()
    if rc != 0:
        sys.stderr.write(err.decode("utf-8", errors="ignore"))
        sys.exit(rc)

    caption = (
        f"{topic['hook']} — {topic['title']}\n\n"
        f"{topic['takeaway']}\n\n"
        f"Save karo aur ek trading dost ko send karo!\n"
        f"Follow @tradersharad2020 for daily market psychology & price action.\n\n"
        f"For educational & informational purposes only. Not SEBI-registered financial advice.\n\n"
        f"{topic['hashtags']}"
    )
    meta = {
        "caption": caption,
        "mp4_path": str(mp4_path),
        "cover_path": str(cover_path),
        "filename": mp4_path.name,
        "duration_seconds": round(dur, 2),
        "isAiGenerated": True,
        "topic": topic["title"],
    }
    (OUT_DIR / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"DONE: {mp4_path} ({dur:.2f}s) | cover: {cover_path}")


if __name__ == "__main__":
    main()
