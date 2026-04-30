import os
import asyncio
import datetime
import pytz
import time
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types
from tinydb import TinyDB
from flask import Flask
from threading import Thread

# --- 1. YOUR API KEYS ---
TELEGRAM_TOKEN = "8684473602:AAGVOY9Ms97qtru52IgCv1BGbVYauYJiO8s"
GEMINI_API_KEY = "AIzaSyA5qKyZfpItVvj2z_lljZhwuW43lBR2o9k"

# --- 2. INITIALIZE SERVICES ---
client = genai.Client(api_key=GEMINI_API_KEY)
db = TinyDB('/tmp/db.json')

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

# --- 5. BOT LOGIC ---
async def get_aegis_response(user_text):
    # This remains ready for when the quota resets
    config = types.GenerateContentConfig(
        system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
    )
    response = client.models.generate_content(
        model="models/gemini-1.5-flash-latest",
        contents=user_text,
        config=config,
    )
    return response.text

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # CRITICAL DEBUG: This confirms the signal reached the cloud
    print(f"--- HARDWARE TEST SIGNAL ---")
    user_text = update.message.text
    chat_id = update.effective_chat.id
    
    print(f"Message Received: {user_text} | From: {chat_id}")

    # Step 1: Send typing indicator
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    # Step 2: TEST BYPASS 
    # We are sending a manual reply first to see if the "wire" is working.
    try:
        test_message = "Circuit Test: Signal Received! Cloud is working. Aegis is listening."
        await update.message.reply_text(test_message)
        print(f"Success: Test reply sent to {chat_id}")
    except Exception as e:
        print(f"Error sending reply: {e}")

# --- 6. MAIN EXECUTION ---
async def start_bot():
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    await application.initialize()
    await application.start()
    print("CIRCUIT COMPLETE. LISTENING NOW...")
    await application.updater.start_polling()
    
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    print("Heartbeat signal: INITIATING...")
    keep_alive()
    
    time.sleep(2) # Short buffer for Flask
    
    print("Aegis Identity: ONLINE")
    
    try:
        asyncio.run(start_bot())
    except Exception as e:
        print(f"CRITICAL SYSTEM ERROR: {e}")