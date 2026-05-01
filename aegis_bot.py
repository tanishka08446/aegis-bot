import os
import asyncio
import datetime
import time
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types
from flask import Flask
from threading import Thread

# --- 1. YOUR API KEYS ---
TELEGRAM_TOKEN = "8684473602:AAExeDpJo3OSKZnF3-4tBqzm3un56YtWHpU"
GEMINI_API_KEY = "AIzaSyBr02AJGe2IOtTNFOQZKUseU58lLEBiJDw"

# --- 2. INITIALIZE SERVICES ---
client = genai.Client(api_key=GEMINI_API_KEY)

# --- 3. AEGIS IDENTITY ---
SYSTEM_INSTRUCTION = """
Identity: You are "Aegis," a high-agency life partner. You are sharp, 
supportive, and data-driven. Your goal is to track the user's mood, 
provide insights, and ensure they stay on track with their goals.
"""

# --- 4. FLASK WEB SERVER (THE HEARTBEAT) ---
app_flask = Flask('')

@app_flask.route('/')
def home():
    return "Aegis System: Online and Active"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 5. AI RESPONSE LOGIC ---
async def get_aegis_response(user_text):
    try:
        config = types.GenerateContentConfig(
            system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
        )
        # CHANGED: Using 'gemini-1.5-flash' (most stable for free tier)
        response = client.models.generate_content(
            model="gemini-1.5-flash", 
            contents=user_text,
            config=config,
        )
        return response.text
    except Exception as api_error:
        # This will show us the EXACT reason in the Render logs
        print(f"DEBUG - Gemini API Error: {api_error}")
        raise api_error

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    
    print(f"--- INCOMING SIGNAL: {user_text} ---")

    # Step 1: Visual Feedback
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    # Step 2: Process with Gemini
    try:
        aegis_reply = await get_aegis_response(user_text)
        await update.message.reply_text(aegis_reply)
        print(f"Reply sent to {chat_id}")
    except Exception as e:
        print(f"AI Error: {e}")
        await update.message.reply_text("My circuits are a bit jammed. Try that again in a second?")

# --- 6. MAIN EXECUTION ---
def main():
    print("Step 1: Starting Heartbeat...")
    keep_alive()
    
    # Increase buffer to 10 seconds to let old Render instances die
    print("Buffer: Waiting for old sessions to clear...")
    time.sleep(10)
    
    print("Step 2: Initializing Aegis...")
    # Add a longer timeout and drop pending updates to clear the 'Conflict'
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Step 3: CIRCUIT COMPLETE. LISTENING NOW...")
    # These extra settings help prevent the crash seen in image_57892c.png
    application.run_polling(drop_pending_updates=True, close_loop=False)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"CRITICAL SYSTEM ERROR: {e}")