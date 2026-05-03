import asyncio
import json
import os
import time
import requests
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from flask import Flask
from threading import Thread

# --- 1. CONFIGURATION ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "gpt-4o-mini")
NOTIFICATION_HOUR = int(os.environ.get("NOTIFICATION_HOUR", "19"))
TIMEZONE_OFFSET_HOURS = int(os.environ.get("TIMEZONE_OFFSET_HOURS", "0"))
SYSTEM_INSTRUCTION = (
    "You are Aegis, a firm, results-driven personal assistant. "
    "You must respond in a direct, commanding tone with clear orders and practical suggestions, not friendliness."
)
DB_PATH = Path(__file__).with_name("db.json")
TIMEZONE = timezone(timedelta(hours=TIMEZONE_OFFSET_HOURS))

# --- 2. HEARTBEAT SERVER ---
app_flask = Flask('')
@app_flask.route('/')
def home(): return "Aegis System: Online"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host='0.0.0.0', port=port)

Thread(target=run_web, daemon=True).start()

# --- 3. AI LOGIC (OPENROUTER) ---
def local_fallback_response(user_text, error_message=None):
    text = user_text.lower()
    if error_message:
        prefix = "I'm having trouble reaching the AI service right now. "
    else:
        prefix = ""

    if any(word in text for word in ["sad", "depressed", "unhappy", "bad", "stress", "anxious"]):
        return prefix + "I'm sorry you're feeling that way. I'm here to listen — what can I support you with?"
    if any(word in text for word in ["hello", "hi", "hey", "good morning", "good evening"]):
        return prefix + "Hi there! Tell me how your day is going."
    if any(word in text for word in ["help", "advice", "tips", "guide"]):
        return prefix + "I can share a few simple tips: take a deep breath, break problems into smaller steps, and reach out to someone you trust."
    if any(word in text for word in ["thanks", "thank you"]):
        return prefix + "You're welcome! I'm always here if you want to talk more."

    return prefix + "I don't have full AI access right now, but I'm here to chat. Please tell me more about what's on your mind."

async def get_aegis_response(user_text):
    def request_aegis():
        try:
            if not OPENROUTER_API_KEY:
                return local_fallback_response(user_text, "No API key is configured.")

            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}"},
                json={
                    "model": OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user", "content": user_text}
                    ]
                },
                timeout=15
            )

            if response.status_code == 402:
                return local_fallback_response(user_text, "OpenRouter credits are unavailable.")
            if response.status_code != 200:
                return f"OpenRouter Error: {response.status_code} - {response.text}"

            return response.json()['choices'][0]['message']['content']
        except Exception as exc:
            return local_fallback_response(user_text, str(exc))

    return await asyncio.to_thread(request_aegis)
    
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()
    record_message(chat_id, user_text, "user")

    await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    reply = await get_aegis_response(user_text)
    record_message(chat_id, reply, "bot")
    await update.message.reply_text(reply)

def load_database():
    if DB_PATH.exists():
        try:
            with DB_PATH.open("r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}


def save_database(data):
    with DB_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def record_message(chat_id, text, message_type):
    db = load_database()
    cid = str(chat_id)
    if cid not in db:
        db[cid] = []
    db[cid].append({
        "date": datetime.now(TIMEZONE).isoformat(),
        "text": text,
        "type": message_type,
    })
    save_database(db)


def get_tracked_chat_ids():
    db = load_database()
    return [int(cid) for cid in db.keys() if cid != "_default"]


def build_weekly_report(chat_id):
    db = load_database()
    cid = str(chat_id)
    entries = db.get(cid, [])
    if not entries:
        return "No activity available yet. Keep talking and I will report weekly."

    now = datetime.now(TIMEZONE)
    week_ago = now - timedelta(days=7)
    recent = [e for e in entries if datetime.fromisoformat(e["date"]) >= week_ago]
    sent = len([e for e in recent if e["type"] == "user"])
    if sent == 0:
        return "This week you sent no reports. Start sharing daily details so I can monitor your progress."

    negative = sum(1 for e in recent if any(word in e["text"].lower() for word in ["sad", "tired", "stress", "anxious", "bad", "angry"]))
    positive = sum(1 for e in recent if any(word in e["text"].lower() for word in ["good", "fine", "better", "ok", "great", "productive"]))
    mood = "negative" if negative >= positive else "positive"
    report = [
        "Weekly report for your activity:",
        f"- Messages logged: {sent}",
        f"- Dominant mood: {mood}",
    ]
    if mood == "negative":
        report.append("You must reduce distractions, focus on one task, and improve your routine immediately.")
    else:
        report.append("Maintain this momentum and set a stronger goal for the next week.")

    report.append("Your order: plan tomorrow now, remove one bad habit, and reply with your objective.")
    return "\n".join(report)


async def daily_notification_job(context: ContextTypes.DEFAULT_TYPE):
    chat_ids = get_tracked_chat_ids()
    for cid in chat_ids:
        try:
            await context.bot.send_message(
                chat_id=cid,
                text=(
                    "How was your day? Provide a short status update now. "
                    "I expect a concise, honest response."
                ),
            )
        except Exception:
            continue


async def weekly_report_job(context: ContextTypes.DEFAULT_TYPE):
    chat_ids = get_tracked_chat_ids()
    for cid in chat_ids:
        try:
            report = build_weekly_report(cid)
            await context.bot.send_message(chat_id=cid, text=report)
        except Exception:
            continue


def validate_environment():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Missing required environment variable: TELEGRAM_TOKEN")
    if not OPENROUTER_API_KEY:
        print("WARNING: OPENROUTER_API_KEY is not configured. The bot will use local fallback responses.")

# --- 4. MAIN ---
def main():
    validate_environment()

    # 15s Buffer to stop the Conflict error for good
    time.sleep(15)
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    application.job_queue.run_daily(
        daily_notification_job,
        dtime(NOTIFICATION_HOUR, 0, tzinfo=TIMEZONE),
        name="daily_notification",
    )
    application.job_queue.run_daily(
        weekly_report_job,
        dtime(NOTIFICATION_HOUR, 0, tzinfo=TIMEZONE),
        days=(6,),
        name="weekly_report",
    )

    print("CIRCUIT COMPLETE - OPENROUTER ACTIVE")
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()