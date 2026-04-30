import os
import asyncio
import datetime
import time
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types
from tinydb import TinyDB
from flask import Flask
from threading import Thread

# --- 1. YOUR API KEYS ---
# Updated with your new token to kill ghost sessions
TELEGRAM_TOKEN = "8684473602:AAExeDpJo3OSKZnF3-4tBqzm3un56YtWHpU"
GEMINI_API_KEY = "AIzaSyA5qKyZfpItVvj2z_lljZhwuW43lBR2o9k"

# --- 2. INITIALIZE SERVICES ---
client = genai.Client(api_key=GEMINI_API_KEY)
# Using /tmp/ ensures write permissions on Render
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
    # Render requires binding to the PORT environment variable
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

# --- 5. BOT LOGIC ---
async def get_aegis_response(user_text):
    config = types.GenerateContentConfig(
        system_instruction=[types.Part.from_text(text=SYSTEM_INSTRUCTION)],
    )
    # Using models/ prefix to prevent 404 errors
    response = client.models.generate_content(
        model="models/gemini-1.5-flash-latest",
        contents=user_text,
        config=config,
    )
    return response.text

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # This confirms the signal reached the cloud in your Render logs
    print(f"--- INCOMING SIGNAL DETECTED ---")
    user_text = update.message.text
    chat_id = update.effective_chat.id
    
    print(f"Message Received: {user_text} | From: {chat_id}")

    # Step 1: Send typing indicator
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    # Step 2: HARDWARE TEST BYPASS
    # Keeping this manual reply to verify the connection is clear
    try:
        test_message = "Circuit Test: Signal Received! Cloud is working. Aegis is listening."
        await update.message.reply_text(test_message)
        print(f"Success: Test reply sent to {chat_id}")
    except Exception as e:
        print(f"Error sending reply: {e}")

# --- 6. MAIN EXECUTION ---
def main():
    print("Step 1: Starting Heartbeat...")
    keep_alive()
    
    # Small buffer to let Flask initialize
    time.sleep(2)
    
    print("Step 2: Initializing Telegram Bot...")
    # Built-in run_polling is more stable for Render's environment
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("Step 3: CIRCUIT COMPLETE. LISTENING NOW...")
    # drop_pending_updates=True prevents the bot from being flooded with old messages
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"CRITICAL SYSTEM ERROR: {e}")