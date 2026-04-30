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
GEMINI_API_KEY = "AIzaSyAAoHaaz7UrPHVuXaSvE1WPShGDPPUU3CQ"

# --- 2. INITIALIZE SERVICES ---
client = genai.Client(api_key=GEMINI_API_KEY)
# TinyDB creates a fresh database on the server
db = TinyDB('db.json')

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
    # Render provides the PORT environment variable automatically
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 5. BOT LOGIC ---
async def send_daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    message = "Hey, Aegis here. Time for our daily check-in. How was the mood today? Let's get the data."
    await context.bot.send_message(chat_id=job.chat_id, text=message)

async def get_aegis_response(user_text):
    config = types.GenerateContentConfig(
        system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
    )
    # Using 2.0-flash for high performance
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=user_text,
        config=config,
    )
    return response.text

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Log incoming traffic to Render console
    print(f"DEBUG: Received message '{user_text}' from {chat_id}")

    # Save to database
    db.insert({'date': timestamp, 'text': user_text, 'chat_id': chat_id})
    
    # Set up reminder for 19:20 IST
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    if not current_jobs:
        target_time = datetime.time(hour=19, minute=20, second=0, tzinfo=pytz.timezone('Asia/Kolkata'))
        context.job_queue.run_daily(send_daily_reminder, time=target_time, chat_id=chat_id, name=str(chat_id))
        print(f"Daily reminder scheduled for {chat_id} at 19:20 IST.")

    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    if any(word in user_text.lower() for word in ["report", "analyze", "summary"]):
        recent_logs = db.all()[-10:] 
        history_string = "\n".join([f"{log['date']}: {log['text']}" for log in recent_logs])
        input_for_gemini = f"HISTORY DATA REVIEW:\n{history_string}\n\nUSER CURRENT REQUEST: {user_text}"
    else:
        input_for_gemini = user_text

    aegis_reply = await get_aegis_response(input_for_gemini)
    await update.message.reply_text(aegis_reply)

# --- 6. MAIN EXECUTION ---
if __name__ == "__main__":
    # 1. Start the Flask heartbeat first
    print("Heartbeat signal: INITIATING...")
    keep_alive()
    
    # 2. Give the web server a 5-second head start to satisfy Render's port check
    time.sleep(5)
    
    print("Aegis Identity: ONLINE (Timezone: Asia/Kolkata)")
    
    # 3. Build the Application
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Circuit Complete. Aegis is listening for Telegram traffic...")
    
    # 4. Start the bot (Polling mode)
    application.run_polling()