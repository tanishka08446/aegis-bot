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

# --- 2. HEARTBEAT SERVER (RENDER KEEP-ALIVE) ---
app_flask = Flask('')
@app_flask.route('/')
def home(): return "Aegis System: Online"

def run_web():
    # Render specifically uses port 10000
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 3. AI LOGIC (VIA OPENROUTER) ---
async def get_aegis_response(user_text):
    try:
        response = requests.post(
            url="https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "HTTP-Referer": "https://render.com", # Optional for OpenRouter
            },
            json={
                "model": "google/gemini-2.0-flash-lite-preview:free",
                "messages": [
                    {"role": "system", "content": SYSTEM_INSTRUCTION},
                    {"role": "user", "content": user_text}
                ]
            }
        )
        data = response.json()
        return data['choices'][0]['message']['content']
    except Exception as e:
        print(f"DEBUG - API Error: {e}")
        return "My connection is a bit unstable. Try that again?"

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    print(f"--- SIGNAL: {user_text} ---")
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    reply = await get_aegis_response(user_text)
    await update.message.reply_text(reply)

# --- 4. MAIN EXECUTION ---
def main():
    keep_alive()
    # 10s Buffer to prevent 'Conflict' errors
    time.sleep(10)
    
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("CIRCUIT COMPLETE. AEGIS IS LIVE.")
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()