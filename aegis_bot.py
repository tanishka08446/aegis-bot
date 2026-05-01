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
GEMINI_API_KEY = "AIzaSyBZPGsjpfXQIIFA1ARXQnmQZB2Tedf0a2A"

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
    # Render uses port 10000 by default, 8080 is a safe fallback
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 5. AI RESPONSE LOGIC ---
async def get_aegis_response(user_text):
    try:
        # VERSIONED MODEL: gemini-1.5-flash-001 is the most stable path for v1beta
        response = client.models.generate_content(
            model="gemini-1.5-flash-001", 
            contents=user_text,
            config=types.GenerateContentConfig(
                system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
            )
        )
        return response.text
    except Exception as api_error:
        # This will print the EXACT error in Render Logs if it fails
        print(f"DEBUG - Gemini API Error: {api_error}")
        raise api_error

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    
    print(f"--- INCOMING SIGNAL: {user_text} ---")

    # Visual feedback in Telegram
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    try:
        aegis_reply = await get_aegis_response(user_text)
        await update.message.reply_text(aegis_reply)
        print(f"Reply sent to {chat_id}")
    except Exception as e:
        print(f"AI Error: {e}")
        # The 'jammed' message now includes a hint for you to check logs
        await update.message.reply_text("My circuits are a bit jammed. Check my logs if this keeps happening.")

# --- 6. MAIN EXECUTION ---
def main():
    print("Step 1: Starting Heartbeat...")
    keep_alive()
    
    # This 10-second buffer is CRITICAL for Render deployments
    print("Buffer: Waiting 10 seconds for old sessions to clear...")
    time.sleep(10)
    
    print("Step 2: Initializing Aegis...")
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Step 3: CIRCUIT COMPLETE. LISTENING NOW...")
    # drop_pending_updates prevents the 'Conflict' error from old messages
    application.run_polling(drop_pending_updates=True, close_loop=False)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"CRITICAL SYSTEM ERROR: {e}")