import os
import asyncio
import datetime
import pytz  # Run 'pip install pytz'
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types
from tinydb import TinyDB

# --- 1. YOUR API KEYS ---
TELEGRAM_TOKEN = "8684473602:AAGVOY9Ms97qtru52IgCv1BGbVYauYJiO8s"
GEMINI_API_KEY = "AIzaSyAAoHaaz7UrPHVuXaSvE1WPShGDPPUU3CQ"

# --- 2. INITIALIZE SERVICES ---
client = genai.Client(api_key=GEMINI_API_KEY)
db = TinyDB('db.json')

# --- 3. AEGIS IDENTITY ---
SYSTEM_INSTRUCTION = """
Identity: You are "Aegis," a high-agency life partner... [Full Instruction Here]
"""

# --- 4. DAILY NOTIFICATION FUNCTION ---
async def send_daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    """This function runs at the scheduled time to ping you."""
    job = context.job
    message = "Hey, Aegis here. Time for our daily check-in. How was the mood today? Let's get the data."
    await context.bot.send_message(chat_id=job.chat_id, text=message)

async def get_aegis_response(user_text):
    config = types.GenerateContentConfig(
        system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
    )
    response = client.models.generate_content(
        model="gemini-3-flash-preview",
        contents=user_text,
        config=config,
    )
    return response.text

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"DEBUG: Received message '{user_text}' from {chat_id}") # ADD THIS LINE

    # Save to database
    db.insert({'date': timestamp, 'text': user_text, 'chat_id': chat_id})
    
    # Check for existing reminder job, if none, set one up for 8:00 PM
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    if not current_jobs:
        # Schedule for 8:00 PM IST
        target_time = datetime.time(hour=19, minute=20, second=0, tzinfo=pytz.timezone('Asia/Kolkata'))
        context.job_queue.run_daily(send_daily_reminder, time=target_time, chat_id=chat_id, name=str(chat_id))
        print(f"Daily reminder scheduled for {chat_id} at 19:20 IST.")

    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    if "report" in user_text.lower() or "analyze" in user_text.lower():
        recent_logs = db.all()[-10:] 
        history_string = "\n".join([f"{log['date']}: {log['text']}" for log in recent_logs])
        input_for_gemini = f"HISTORY DATA REVIEW:\n{history_string}\n\nUSER CURRENT REQUEST: {user_text}"
    else:
        input_for_gemini = user_text

    aegis_reply = await get_aegis_response(input_for_gemini)
    await update.message.reply_text(aegis_reply)

if __name__ == "__main__":
    print("Aegis is waking up... Timezone: Asia/Kolkata")
    
    # Note: JobQueue requires 'python-telegram-bot[job-queue]'
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Go to Telegram and send a message to activate the daily timer!")
    app.run_polling()