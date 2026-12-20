import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from scraper import get_price
import database

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to DropAlert!\n\n"
        "Use the following commands to track product prices:\n"
        "/track <url> <target_price> - Start tracking a product\n"
        "/list - View your tracked products\n"
        "/delete <id> - Stop tracking a product\n"
        "/help - Show this help message"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "DropAlert Bot Commands:\n\n"
        "/start - Start the bot\n"
        "/track <url> <target_price> - Track a product's price\n"
        "/list - View your tracked products\n"
        "/delete <id> - Remove a product from tracking\n"
        "/help - Show this help menu"
    )
    await update.message.reply_text(help_text)


async def track(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Usage: /track <url> <target_price>")
        return

    url = context.args[0]
    try:
        target_price = float(context.args[1])
    except ValueError:
        await update.message.reply_text("Please enter a valid number for the target price.")
        return

    current_price = get_price(url)
    if current_price is None:
        await update.message.reply_text("Could not fetch the price. Please check the link and try again.")
        return

    database.add_product(update.effective_chat.id, url, target_price, current_price)
    await update.message.reply_text(
        f"✅ Tracking started!\nCurrent Price: {current_price}\nTarget Price: {target_price}"
    )


async def list_products(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = database.get_user_products(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("You are not tracking any products right now.")
        return

    msg = "📦 Your tracked products:\n\n"
    for p in rows:
        msg += f"ID: {p['id']} | Target: {p['target_price']} | Last: {p['last_price']}\n{p['url']}\n\n"
    await update.message.reply_text(msg)


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /delete <product_id>\n(Use /list to find the product ID)")
        return

    try:
        product_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Please enter a valid numeric ID. Example: /delete 1")
        return

    user_id = update.effective_chat.id
    products = database.get_user_products(user_id)
    if not any(p["id"] == product_id for p in products):
        await update.message.reply_text(f"Product with ID {product_id} was not found.")
        return

    database.delete_product(product_id)
    await update.message.reply_text(f"🗑️ Product ID {product_id} has been removed from tracking.")


async def check_all_prices(context: ContextTypes.DEFAULT_TYPE):
    for p in database.get_all_products():
        current_price = get_price(p["url"])
        if current_price is not None:
            database.update_price(p["id"], current_price)
            if current_price <= p["target_price"]:
                await context.bot.send_message(
                    chat_id=p["user_id"],
                    text=(
                        f"🚨 Price Drop Alert!\n"
                        f"Current Price: {current_price} (Target: {p['target_price']})\n"
                        f"Link: {p['url']}"
                    ),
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
    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()