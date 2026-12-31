import datetime as dt
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT_DIR = "out"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1080, 1350
ROOT = Path(__file__).resolve().parent
TEMPLATE_PATH = ROOT / "carousel_engine.html"
MASCOT_PATH = ROOT / "mascot.png"


def today_ist():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))


def build_carousel_pool(year=2027):
    return [
        {
            "key": "sl_recovery_math",
            "theme": "",
            "title": "Stop-Loss Recovery Math",
            "caption": "50% loss recover karne ke liye 50% nahi, 100% profit chahiye!\n\nYeh simple math har trader ko yaad hona chahiye:\n• 10% loss → 11% gain\n• 30% loss → 43% gain\n• 50% loss → 100% gain\n• 80% loss → 400% gain\n\nSave kar lo aur us trader dost ko DM karo jo bina Stop-Loss trade karta hai!\n\n#riskmanagement #stockmarketindia #tradingdiscipline #nifty50 #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "TRADING MATH", "title": "Ek Bada Loss Account Kaise Khatam Karta Hai?", "sub": "Stop-loss recovery table jo 90% retail traders ignore karte hain"},
                {"kind": "stat", "tag": "LEVEL 1 • SAFE", "title": "10% Loss Recover Karna", "stat": "+11.1%", "body": "₹1,00,000 se ₹90,000 par aane ke baad break-even ke liye sirf +11.1% chahiye.", "bar_pct": 14, "note": "Small losses are normal business costs."},
                {"kind": "stat", "tag": "LEVEL 2 • WARNING", "title": "30% Loss Recover Karna", "stat": "+42.9%", "body": "₹70,000 ko wapas ₹1,00,000 banane mein lagbhag aadha account double karna padta hai.", "bar_pct": 43, "note": "Iske baad revenge trading shuru hoti hai."},
                {"kind": "stat", "tag": "LEVEL 3 • DANGER", "title": "50% Loss Recover Karna", "stat": "+100%", "body": "Aadha capital gaya toh break-even ke liye poora double profit chahiye.", "bar_pct": 68, "note": "Recovery ke chakkar mein log lot size double kar dete hain."},
                {"kind": "stat", "tag": "LEVEL 4 • GAME OVER", "title": "80% Loss Recover Karna", "stat": "+400%", "body": "₹20,000 ko ₹1,00,000 banane ke liye 5× return chahiye — near impossible.", "bar_pct": 96, "note": "Capital bachana profit banane se bada skill hai."},
                {"kind": "table", "tag": "FULL CHEAT SHEET", "title": "Loss vs Recovery Table", "rows": [["-10% Loss", "+11.1% Needed"], ["-20% Loss", "+25.0% Needed"], ["-40% Loss", "+66.7% Needed"], ["-50% Loss", "+100% Needed"], ["-90% Loss", "+900% Needed"]]},
                {"kind": "cta", "title": "Rule #1: Max 1% Risk Per Trade", "sub": "Is table ko save kar lo aur apne trading buddy ko send karo!"},
            ],
        },
        {
            "key": "gold_lot_math",
            "theme": "light",
            "title": "Gold Lot Size Cheat Sheet",
            "caption": "Gold (XAUUSD) mein 0.01 lot ka matlab chhota risk nahi hota!\n\nActual exposure dekho:\n• 0.01 lot = 1 oz Gold (~₹3.5L–₹4L value)\n• 0.10 lot = 10 oz Gold (~₹35L–₹40L value)\n• 1.00 lot = 100 oz Gold (~₹3.5Cr–₹4Cr value)\n\nSave karo aur gold trader dost ko bhejo!\n\n#goldtrading #xauusd #riskmanagement #forexindia #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "GOLD REALITY CHECK", "title": "0.01 Lot Kitna Bada Hota Hai?", "sub": "Leverage ka sach jo beginners ko koi nahi batata"},
                {"kind": "stat", "tag": "MICRO LOT", "title": "0.01 Lot = 1 Ounce Gold", "stat": "1 oz", "body": "Chhota number dikhta hai, par contract value lagbhag ₹3.5 Lakh se ₹4 Lakh ke aas-paas hoti hai.", "bar_pct": 18, "note": "Example estimate based on global spot prices."},
                {"kind": "stat", "tag": "MINI LOT", "title": "0.10 Lot = 10 Ounce Gold", "stat": "10 oz", "body": "₹1 Lakh ke account par 0.10 lot lagana matlab 35× se 40× effective leverage.", "bar_pct": 52, "note": "Ek sharp wick account ko red zone mein daal sakti hai."},
                {"kind": "stat", "tag": "STANDARD LOT", "title": "1.00 Lot = 100 Ounce Gold", "stat": "100 oz", "body": "Lagbhag ₹3.5 Crore se ₹4 Crore ka contract exposure — sirf $10 move = $1,000 P&L.", "bar_pct": 95, "note": "Zero room for guesswork without a strict SL."},
                {"kind": "myth", "title": "Leverage Ka Sabse Bada Myth", "myth": "1:500 leverage se mera profit 500 guna tezi se badhega.", "reality": "Leverage profit nahi, sirf risk aur liquidation speed badhata hai."},
                {"kind": "table", "tag": "EXPOSURE SUMMARY", "title": "Gold Lot Comparison", "rows": [["0.01 Lot", "1 oz (~₹4L)"], ["0.05 Lot", "5 oz (~₹20L)"], ["0.10 Lot", "10 oz (~₹40L)"], ["0.50 Lot", "50 oz (~₹2Cr)"], ["1.00 Lot", "100 oz (~₹4Cr)"]]},
                {"kind": "cta", "title": "Position Size > Strategy", "sub": "Trade lene se pehle hamesha lot size check karo. Save & Share!"},
            ],
        },
        {
            "key": "rr_winrate_table",
            "theme": "",
            "title": "Risk-Reward vs Win Rate",
            "caption": "90% accuracy ki zaroorat nahi hai — sirf Risk-Reward sahi rakho!\n\nBreak-even win rate dekho:\n• 1:1 RR = 50% wins needed\n• 1:2 RR = 33.3% wins needed\n• 1:3 RR = 25% wins needed\n\nSave karo aur comment mein apna favorite RR likho!\n\n#riskreward #priceaction #stockmarketindia #tradingstrategy #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "PROBABILITY EDGE", "title": "Sirf 35% Win Rate Se Bhi Profit Kaise Banta Hai?", "sub": "Win-rate nahi, Risk-to-Reward asli game changer hai"},
                {"kind": "stat", "tag": "1:1 RATIO", "title": "₹100 Risk = ₹100 Target", "stat": "50%", "body": "Break-even rehne ke liye kam se kam har 10 mein se 5 trade jeetne zaroori hain.", "bar_pct": 50, "note": "Brokerage ke baad 55%+ chahiye."},
                {"kind": "stat", "tag": "1:2 RATIO", "title": "₹100 Risk = ₹200 Target", "stat": "33.3%", "body": "10 mein se sirf 4 trade sahi hon toh bhi aap profitable rehte ho.", "bar_pct": 33, "note": "Most swing & intraday pros target 1:2 minimum."},
                {"kind": "stat", "tag": "1:3 RATIO", "title": "₹100 Risk = ₹300 Target", "stat": "25%", "body": "7 trade galat hone ke baad bhi 3 clean winners account ko green rakhte hain.", "bar_pct": 25, "note": "Patience is required to hold winners."},
                {"kind": "myth", "title": "Accuracy Trap", "myth": "Mujhe 90% win-rate wala indicator chahiye.", "reality": "90% win-rate wale systems ek bada loss dekar saara profit uda dete hain."},
                {"kind": "table", "tag": "BREAK-EVEN GUIDE", "title": "RR vs Required Win Rate", "rows": [["1 : 0.5 RR", "66.7% Win Rate"], ["1 : 1 RR", "50.0% Win Rate"], ["1 : 2 RR", "33.3% Win Rate"], ["1 : 3 RR", "25.0% Win Rate"], ["1 : 4 RR", "20.0% Win Rate"]]},
                {"kind": "cta", "title": "Cut Losers Fast, Hold Winners", "sub": "Is probability sheet ko save karke desk ke paas rakho!"},
            ],
        },
        {
            "key": "trading_myths_vs_reality",
            "theme": "light",
            "title": "5 Trading Myths vs Reality",
            "caption": f"Jo galtiyan 90% naye traders {year} mein bhi repeat kar rahe hain!\n\nHar myth ke peeche ki asli sachai swipe karke dekho.\n\nComment mein likho kaun sa myth aapne pehle mana tha!\n\n#tradingmyths #tradingpsychology #stockmarketindia #intradaytrading #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "REALITY CHECK", "title": "5 Trading Myths Jo Capital Jalate Hain", "sub": "Red = Jo sab sochte hain • Teal = Jo market karta hai"},
                {"kind": "myth", "tag": "MYTH #1", "title": "Indicators Ka Khel", "myth": "Zyada indicators = zyada accurate entry signal.", "reality": "Clean price action + key liquidity levels hi kaafi hain."},
                {"kind": "myth", "tag": "MYTH #2", "title": "Roz Trade Lena", "myth": "Har din trade lena zaroori hai profit kamane ke liye.", "reality": "No-trade days hi sabse bada profit protect karte hain."},
                {"kind": "myth", "tag": "MYTH #3", "title": "Cheap Option Trap", "myth": "Sasta OTM option jaldi double ho jayega.", "reality": "Theta decay saste options ko sabse tezi se zero karta hai."},
                {"kind": "myth", "tag": "MYTH #4", "title": "News Trading", "myth": "Good news aayi toh market upar hi jayega.", "reality": "Big players aksar good news par retail ko trap karke sell karte hain."},
                {"kind": "myth", "tag": "MYTH #5", "title": "Profit Screenshot", "myth": "Social media ke green P&L sab real daily profit hain.", "reality": "Koi bhi apne 10 red Stop-Loss aur blown accounts post nahi karta."},
                {"kind": "cta", "title": "Focus On Process, Not Noise", "sub": "Apne trader friend ko bhejo aur Save kar lo!"},
            ],
        },
        {
            "key": "smc_entry_checklist",
            "theme": "",
            "title": "5-Step SMC Entry Checklist",
            "caption": "Koi bhi trade lene se pehle yeh 5 box tick karo!\n\n1. Higher Timeframe Bias (4H/1H)\n2. Liquidity Sweep confirm hua?\n3. CHOCH / Structure shift hua?\n4. Clean OB ya FVG zone mila?\n5. Minimum 1:2 Risk-Reward hai?\n\nSave karo aur kal morning setup par use karo!\n\n#smartmoneyconcepts #priceaction #smc #stockmarketindia #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "SMC BLUEPRINT", "title": "Trade Lene Se Pehle 5-Step Checklist", "sub": "Ek bhi step missing = No Trade. Simple rule."},
                {"kind": "stat", "tag": "STEP 01", "title": "Higher Timeframe Bias", "stat": "4H → 1H", "body": "Bade trend ke against scalping mat karo. Pehle market ki asli direction lock karo.", "bar_pct": 20, "note": "Trend is your probability edge."},
                {"kind": "stat", "tag": "STEP 02", "title": "Liquidity Sweep", "stat": "SWEEP", "body": "Equal Highs ya Equal Lows ke upar/neeche stop-loss sweep hone ka wait karo.", "bar_pct": 40, "note": "Sweep ke bina breakout aksar fake hota hai."},
                {"kind": "stat", "tag": "STEP 03", "title": "Change of Character", "stat": "CHOCH", "body": "Strong candle close ke saath micro structure flip hone do — sirf wick par mat ghuso.", "bar_pct": 60, "note": "Candle close tells the truth."},
                {"kind": "stat", "tag": "STEP 04", "title": "OB / FVG Retest", "stat": "RETEST", "body": "Impulse ke baad price ko Order Block ya Fair Value Gap tak wapas aane do.", "bar_pct": 80, "note": "Sasti entry = chhota stop-loss."},
                {"kind": "table", "tag": "FINAL GATE", "title": "Pre-Entry Quick Check", "rows": [["HTF Bias Clear?", "YES / NO"], ["Liquidity Swept?", "YES / NO"], ["CHOCH Close?", "YES / NO"], ["OB/FVG Overlap?", "YES / NO"], ["Min 1:2 RR?", "YES / NO"]]},
                {"kind": "cta", "title": "5/5 Ticks = Clean Execution", "sub": "Is checklist ko save karke har session se pehle dekho!"},
            ],
        },
        {
            "key": "overtrading_cost_math",
            "theme": "light",
            "title": "Hidden Cost of Overtrading",
            "caption": "Market se zyada brokerage & charges account kha jaate hain!\n\nSirf ₹100/trade total cost (brokerage + STT + GST + slippage) maan lo:\n• 2 trades/day = ₹4,000/month\n• 10 trades/day = ₹20,000/month\n• 20 trades/day = ₹40,000/month!\n\nSave karo aur ek overtrader dost ko send karo!\n\n#overtrading #intradaytrading #stockmarketindia #tradingdiscipline #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "SILENT KILLER", "title": "Overtrading Kitna Paisa Uda Deti Hai?", "sub": "Sirf ₹100 per trade cost maan kar monthly math dekho"},
                {"kind": "stat", "tag": "DISCIPLINED PRO", "title": "2 Clean Trades Per Day", "stat": "₹4,000", "body": "20 trading days mein total 40 trades — friction kam aur dimaag fresh.", "bar_pct": 15, "note": "Illustrative estimate at ₹100/round-trip."},
                {"kind": "stat", "tag": "AVERAGE TRADER", "title": "10 Trades Per Day", "stat": "₹20,000", "body": "Saal ka ₹2,40,000 sirf fees & slippage mein chala jaata hai.", "bar_pct": 52, "note": "Before even counting market losses."},
                {"kind": "stat", "tag": "OVERTRADER", "title": "20 Trades Per Day", "stat": "₹40,000", "body": "₹1 Lakh ke account par har mahine 40% capital sirf churning mein khatam!", "bar_pct": 95, "note": "More trades never equal more profit."},
                {"kind": "myth", "title": "Screen Time Trap", "myth": "Zyada trade lunga toh jaldi seekhunga aur kamaunga.", "reality": "Quality 1–2 A+ setups hi consistent equity curve banate hain."},
                {"kind": "table", "tag": "ANNUAL IMPACT", "title": "Yearly Cost (₹100/Trade)", "rows": [["1 Trade / Day", "₹24,000 / yr"], ["2 Trades / Day", "₹48,000 / yr"], ["5 Trades / Day", "₹1,20,000 / yr"], ["10 Trades / Day", "₹2,40,000 / yr"], ["20 Trades / Day", "₹4,80,000 / yr"]]},
                {"kind": "cta", "title": "Trade Less. Earn Cleaner.", "sub": "Apne overtrading buddy ko aaj hi bhejo!"},
            ],
        },
        {
            "key": "survive_5_losses",
            "theme": "",
            "title": "Survive 5 Losses in a Row",
            "caption": "Lagataar 5 stop-loss hit hona har trader ke saath hota hai!\n\nDifference sirf risk % ka hai:\n• 1% risk → 95% capital safe\n• 5% risk → 77% bachta hai\n• 10% risk → 59% hi bachta hai!\n\nSave karo aur rule lock kar lo!\n\n#riskmanagement #tradingpsychology #stockmarketindia #forexindia #tradersharad2020\n\nFor educational & informational purposes only. Not SEBI-registered financial advice.",
            "slides": [
                {"kind": "cover", "kicker": "SURVIVAL GUIDE", "title": "5 Losses In A Row: Kaun Bachta Hai?", "sub": "Risk % decide karta hai ki aap game mein rahoge ya bahar"},
                {"kind": "stat", "tag": "1% RISK RULE", "title": "5 Straight Losses @ 1%", "stat": "95.1%", "body": "Capital almost untouched rehta hai. Agle 2 clean 1:3 trades mein account naye high par.", "bar_pct": 95, "note": "Compounded remaining equity."},
                {"kind": "stat", "tag": "5% RISK RULE", "title": "5 Straight Losses @ 5%", "stat": "77.4%", "body": "23% drawdown — confidence hil jaata hai aur panic entries shuru hoti hain.", "bar_pct": 77, "note": "Needs +29% just to break even."},
                {"kind": "stat", "tag": "10% RISK RULE", "title": "5 Straight Losses @ 10%", "stat": "59.0%", "body": "41% capital gayab! Break-even ke liye +69.5% profit chahiye.", "bar_pct": 59, "note": "Most traders quit right here."},
                {"kind": "myth", "title": "Martingale Trap", "myth": "Loss hua toh agle trade mein lot double kar dunga.", "reality": "Sirf 5–6 losses mein poora account zero ho sakta hai."},
                {"kind": "table", "tag": "DRAWDOWN TABLE", "title": "Equity Left After 5 Losses", "rows": [["0.5% Risk", "97.5% Left"], ["1.0% Risk", "95.1% Left"], ["2.0% Risk", "90.4% Left"], ["5.0% Risk", "77.4% Left"], ["10.0% Risk", "59.0% Left"]]},
                {"kind": "cta", "title": "Survive First. Thrive Next.", "sub": "Save karo & kal se max 1% risk lock karo!"},
            ],
        },
    ]


def main():
    now = today_ist()
    pool = build_carousel_pool(now.year)
    chosen = pool[now.toordinal() % len(pool)]
    slides = chosen["slides"]
    total = len(slides)
    mascot_uri = MASCOT_PATH.as_uri() if MASCOT_PATH.exists() else ""

    files = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
        page = context.new_page()
        page.goto(TEMPLATE_PATH.as_uri(), wait_until="load")

        for idx, s in enumerate(slides, start=1):
            payload = dict(s)
            payload["theme"] = chosen["theme"]
            payload["page_idx"] = idx
            payload["total_pages"] = total
            payload["mascot_uri"] = mascot_uri
            page.evaluate("d => window.renderSlide(d)", payload)
            fname = f"carousel_{idx:02d}.png"
            out_path = f"{OUT_DIR}/{fname}"
            page.screenshot(path=out_path, type="png")
            files.append(fname)
            print(f"SLIDE {fname} | {os.path.getsize(out_path)//1024} KB")

        browser.close()

    manifest = {
        "date_ist": now.strftime("%Y-%m-%d"),
        "key": chosen["key"],
        "title": chosen["title"],
        "slot_ist": "11:00",
        "caption": chosen["caption"],
        "slides": files,
    }
    with open(f"{OUT_DIR}/carousel_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"BUILT CAROUSEL {chosen['key']} ({len(files)} slides)")


if __name__ == "__main__":
    main()
