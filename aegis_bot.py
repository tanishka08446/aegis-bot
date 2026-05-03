import os
import time
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types
from flask import Flask
from threading import Thread

# --- 1. CONFIGURATION ---
# These are pulled from your Render Environment Variables
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# --- 2. INITIALIZE SERVICES ---
# We force the client to use a stable configuration
client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = "You are Aegis, a sharp, supportive, data-driven life partner."

# --- 3. HEARTBEAT SERVER ---
app_flask = Flask('')
@app_flask.route('/')
def home(): return "Aegis System: Online"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 4. AI LOGIC ---
async def get_aegis_response(user_text):
    try:
        # VERSIONED FIX: Using 'gemini-1.5-flash' without the 'models/' prefix
        # and ensuring we are sending a clean request.
        response = client.models.generate_content(
            model="gemini-1.5-flash", 
            contents=user_text,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION
            )
        )
        return response.text
    except Exception as api_error:
        print(f"DEBUG - Gemini API Error: {api_error}")
        raise api_error

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    print(f"--- SIGNAL RECEIVED: {user_text} ---")
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    try:
        reply = await get_aegis_response(user_text)
        await update.message.reply_text(reply)
    except Exception as e:
        print(f"AI Error: {e}")
        await update.message.reply_text("System check: Still hitting a Google API wall. Check logs.")

# --- 5. MAIN ---
def main():
    keep_alive()
    print("Buffer: Waiting for old sessions to clear...")
    time.sleep(10)
    
    print("Step 2: Initializing Telegram...")
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Step 3: CIRCUIT COMPLETE.")
    application.run_polling(drop_pending_updates=True, close_loop=False)

if __name__ == "__main__":
    main()