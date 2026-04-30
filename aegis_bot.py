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
# FIXED: Moving DB to /tmp/ so Render allows writing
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
async def send_daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    await context.bot.send_message(chat_id=job.chat_id, text="Hey, Aegis here. Time for our daily check-in.")

async def get_aegis_response(user_text):
    config = types.GenerateContentConfig(
        system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
    )
    response = client.models.generate_content(
        model="models/gemini-1.5-flash",
        contents=user_text,
        config=config,
    )
    return response.text

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # CRITICAL DEBUG: This should print as soon as you text the bot
    print(f"--- INCOMING SIGNAL DETECTED ---")
    user_text = update.message.text
    chat_id = update.effective_chat.id
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    print(f"Message: {user_text} | From: {chat_id}")

    try:
        db.insert({'date': timestamp, 'text': user_text, 'chat_id': chat_id})
    except Exception as e:
        print(f"Database Error: {e}")
    
    # Simple typing action
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    aegis_reply = await get_aegis_response(user_text)
    await update.message.reply_text(aegis_reply)

# --- 6. MAIN EXECUTION ---
if __name__ == "__main__":
    print("Heartbeat signal: INITIATING...")
    keep_alive()
    
    # Wait for Render to be happy
    time.sleep(5)
    
    print("Aegis Identity: ONLINE")
    
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("CIRCUIT COMPLETE. LISTENING NOW...")
    application.run_polling()