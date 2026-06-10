import os
import time
import threading
import telebot
from telebot import types
from PIL import Image

BOT_TOKEN = "8960641191:AAHQt8cMpyWp9-2uG5S-p15enELOhKovVHY"
bot = telebot.TeleBot(BOT_TOKEN)

# User data store karne ke liye dictionary
user_data = {}

# 48 Hours tak backup rakhne aur fir delete karne ka function (Background Thread)
def delay_delete(file_path, delay=172800):  # 172800 seconds = 48 hours
    def delete_job():
        time.sleep(delay)
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"🗑️ Backup cleaned up: {file_path}")
    
    threading.Thread(target=delete_job, daemon=True).start()

# /start command handler (Professional English Message)
@bot.message_handler(commands=['start'])
def send_welcome(message):
    welcome_text = (
        "Welcome! Please upload the photo you would like to resize."
    )
    bot.reply_to(message, welcome_text)

# Image receive karne ka handler
@bot.message_handler(content_types=['photo', 'document'])
def handle_image(message):
    chat_id = message.chat.id
    
    try:
        if message.content_type == 'document':
            if not message.document.mime_type.startswith('image/'):
                bot.reply_to(message, "❌ Please upload a valid image file.")
                return
            file_id = message.document.file_id
        else:
            file_id = message.photo[-1].file_id

        # File download karna
        file_info = bot.get_file(file_id)
        downloaded_file = bot.download_file(file_info.file_path)

        # File ko unique naam se save karna backup ke liye
        os.makedirs('backup', exist_ok=True)
        backup_path = f"backup/{chat_id}_{int(time.time())}.jpg"
        
        with open(backup_path, 'wb') as f:
            f.write(downloaded_file)

        # 48 hours baad automatic delete karne ke liye schedule karna
        delay_delete(backup_path)

        # User ka data save karna
        user_data[chat_id] = {'backup_path': backup_path}

        # Resize options ke liye Inline Buttons
        markup = types.InlineKeyboardMarkup(row_width=2)
        btn25 = types.InlineKeyboardButton("25%", callback_data="resize_25")
        btn50 = types.InlineKeyboardButton("50%", callback_data="resize_50")
        btn75 = types.InlineKeyboardButton("75%", callback_data="resize_75")
        btn_custom = types.InlineKeyboardButton("⚙️ Custom Size", callback_data="resize_custom")
        markup.add(btn25, btn50, btn75, btn_custom)

        bot.reply_to(message, "📸 Photo received! Please choose a resize percentage or select 'Custom Size':", reply_markup=markup)

    except Exception as e:
        bot.reply_to(message, "⚠️ Something went wrong while processing the image. Please try again.")

# Buttons ke click ko handle karne ka function
@bot.callback_query_handler(func=lambda call: call.data.startswith('resize_'))
def callback_resize(call):
    chat_id = call.message.chat.id
    
    if chat_id not in user_data or not os.path.exists(user_data[chat_id]['backup_path']):
        bot.answer_callback_query(call.id, "❌ Session expired or image not found. Please upload again.")
        return

    action = call.data.split('_')[1]
    backup_path = user_data[chat_id]['backup_path']

    # Custom choice handle karna
    if action == "custom":
        bot.answer_callback_query(call.id)
        bot.send_message(chat_id, "📐 Please enter your custom dimensions.\nFormat: `Width Height` (Min: 50, Max: 5000)\nExample: `800 600`")
        bot.register_next_step_handler(call.message, process_custom_dimensions)
        return

    # Percentage choice (25%, 50%, 75%) handle karna
    bot.answer_callback_query(call.id, "Processing...")
    processing_msg = bot.send_message(chat_id, "🔄 Processing... Your image is being resized.")

    try:
        percentage = int(action)
        output_path = f"backup/resized_{chat_id}.jpg"

        with Image.open(backup_path) as img:
            width, height = img.size
            new_width = int(width * (percentage / 100))
            new_height = int(height * (percentage / 100))
            
            new_width = max(1, new_width)
            new_height = max(1, new_height)

            resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            resized_img.save(output_path, 'JPEG', quality=95)

        # Final result bhejna
        with open(output_path, 'rb') as doc:
            bot.send_document(chat_id, doc, caption=f"✅ Result: Resized to {percentage}%! ({new_width}x{new_height})")

        if os.path.exists(output_path):
            os.remove(output_path)
            
        bot.delete_message(chat_id, processing_msg.message_id)

    except Exception as e:
        bot.send_message(chat_id, "⚠️ Error occurred during resizing.")

# Custom dimensions process karne ka function
def process_custom_dimensions(message):
    chat_id = message.chat.id
    text = message.text

    if chat_id not in user_data:
        bot.reply_to(message, "❌ Please upload an image first!")
        return

    try:
        parts = text.split()
        if len(parts) != 2:
            raise ValueError
        
        width = int(parts[0])
        height = int(parts[1])
        
        # Validation: Min 50, Max 5000
        if not (50 <= width <= 5000) or not (50 <= height <= 5000):
            bot.reply_to(message, "❌ Invalid dimensions! Both Width and Height must be between **50 and 5000** pixels.\n\nPlease enter again (e.g., `1280 720`):")
            bot.register_next_step_handler(message, process_custom_dimensions)
            return

        processing_msg = bot.send_message(chat_id, "🔄 Processing... Your image is being resized to custom dimensions.")
        backup_path = user_data[chat_id]['backup_path']
        output_path = f"backup/custom_{chat_id}.jpg"

        with Image.open(backup_path) as img:
            resized_img = img.resize((width, height), Image.Resampling.LANCZOS)
            resized_img.save(output_path, 'JPEG', quality=95)

        with open(output_path, 'rb') as doc:
            bot.send_document(chat_id, doc, caption=f"✅ Result: Custom resize complete! ({width}x{height})")

        if os.path.exists(output_path):
            os.remove(output_path)
            
        bot.delete_message(chat_id, processing_msg.message_id)

    except (ValueError, IndexError):
        bot.reply_to(message, "❌ Incorrect format! Please provide two numbers separated by space.\nExample: `800 600` \n\nPlease try again:")
        bot.register_next_step_handler(message, process_custom_dimensions)
    except Exception as e:
        bot.send_message(chat_id, "⚠️ Error occurred during custom resizing.")

if __name__ == '__main__':
    print("Bot is running...")
    bot.infinity_polling()

