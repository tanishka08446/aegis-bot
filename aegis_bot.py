import asyncio
import os
import time
import requests
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from flask import Flask
from threading import Thread

# --- 1. CONFIGURATION ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
SYSTEM_INSTRUCTION = "You are Aegis, a sharp, supportive, data-driven life partner."

# --- 2. HEARTBEAT SERVER ---
app_flask = Flask('')
@app_flask.route('/')
def home(): return "Aegis System: Online"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host='0.0.0.0', port=port)

Thread(target=run_web, daemon=True).start()

# --- 3. AI LOGIC (OPENROUTER) ---
async def get_aegis_response(user_text):
    def request_aegis():
        try:
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY.strip()}"},
                json={
                    # This ID is the 'Universal' free model path
                    "model": "google/gemini-flash-1.5-8b",
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user", "content": user_text}
                    ]
                },
                timeout=15
            )

            if response.status_code != 200:
                return f"OpenRouter Error: {response.status_code} - {response.text}"

            return response.json()['choices'][0]['message']['content']
        except Exception as exc:
            return f"Error: {str(exc)}"

    return await asyncio.to_thread(request_aegis)
    
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    reply = await get_aegis_response(update.message.text)
    await update.message.reply_text(reply)

def validate_environment():
    missing = []
    if not TELEGRAM_TOKEN:
        missing.append("TELEGRAM_TOKEN")
    if not OPENROUTER_API_KEY:
        missing.append("OPENROUTER_API_KEY")
    if missing:
        raise RuntimeError(
            "Missing required environment variables: " + ", ".join(missing)
        )

# --- 4. MAIN ---
def main():
    validate_environment()

    # 15s Buffer to stop the Conflict error for good
    time.sleep(15)
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("CIRCUIT COMPLETE - OPENROUTER ACTIVE")
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()