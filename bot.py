import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from scraper import get_price
import database
from database import init_db, add_product, get_user_products, get_all_products, update_price, delete_product
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Namaskar! Product track karnyasathi commands vapra:\n"
        "/track <url> <target_price>\n"
        "/list - Active products bagha\n"
        "/delete <id> - Tracking band kara"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "DropAlert Bot Commands:\n\n"
        "/start - Bot suru kara\n"
        "/track <url> <target_price> - Product chi price track kara\n"
        "/list - Tumche tracked products bagha\n"
        "/delete <id> - Tracking band karun product delete kara\n"
        "/help - Hi madat yadi bagha"
    )
    await update.message.reply_text(help_text)


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /delete <product_id>\n(ID baghnyasathi /list pathva)")
        return

    try:
        product_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Krupaya valid number ID taka. Udaharan: /delete 1")
        return

    user_id = update.effective_user.id
    products = get_user_products(user_id)
    # Fakt tyach user cha product ahe ka te check kara
    if not any(p["id"] == product_id for p in products):
        await update.message.reply_text(f"ID {product_id} cha product sapadla nahi.")
        return

    delete_product(product_id)
    await update.message.reply_text(f"Product ID {product_id} tracking madhun kadhun takla!")
    
async def track(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Format: /track <url> <target_price>")
        return
    url = context.args[0]
    try:
        target_price = float(context.args[1])
    except ValueError:
        await update.message.reply_text("Target price fakt number madhe taka.")
        return

    current_price = get_price(url)
    if current_price is None:
        await update.message.reply_text("Price fetch nahi karta ali. Link check kara.")
        return

    database.add_product(update.effective_chat.id, url, target_price, current_price)
    await update.message.reply_text(
        f"✅ Tracking suru jhali!\nCurrent Price: {current_price}\nTarget Price: {target_price}"
    )

async def list_products(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = database.get_user_products(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("Tumche sadhya ekhi product track hot nahiye.")
        return
    msg = "📦 Tumche tracked products:\n\n"
    for p in rows:
        msg += f"ID: {p['id']} | Target: {p['target_price']} | Last: {p['last_price']}\n{p['url']}\n\n"
    await update.message.reply_text(msg)

async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Format: /remove <product_id>")
        return
    try:
        pid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Valid ID number taka.")
        return
    if database.remove_product(pid, update.effective_chat.id):
        await update.message.reply_text(f"🗑️ Product ID {pid} kadhun takla.")
    else:
        await update.message.reply_text("Product ID sapadla nahi.")

async def check_all_prices(context: ContextTypes.DEFAULT_TYPE):
    for p in database.get_all_products():
        current_price = get_price(p["url"])
        if current_price is not None:
            database.update_price(p["id"], current_price)
            if current_price <= p["target_price"]:
                await context.bot.send_message(
                    chat_id=p["user_id"],
                    text=f"🚨 Price Drop Alert!\nCurrent: {current_price} (Target: {p['target_price']})\nLink: {p['url']}"
                )

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

def start_health_server():
    port = int(os.getenv("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()
def main():
    threading.Thread(target=start_health_server, daemon=True).start()
    database.init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("track", track))
    app.add_handler(CommandHandler("list", list_products))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("delete", delete_command))
    app.job_queue.run_repeating(check_all_prices, interval=3600, first=10)
    print("Bot chalu ahe...")
    app.run_polling()

if __name__ == "__main__":
    main()
