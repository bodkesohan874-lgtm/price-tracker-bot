import html
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)
from scraper import get_price
import database

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")


def _format_inr(amount: float) -> str:
    try:
        return f"₹{amount:,.0f}" if amount == int(amount) else f"₹{amount:,.2f}"
    except Exception:
        return f"₹{amount}"


def _short_domain(url: str) -> str:
    host = urlparse(url).netloc.lower().replace("www.", "")
    if "amazon" in host or "amzn" in host:
        return "Amazon.in"
    if "flipkart" in host:
        return "Flipkart"
    if "books.toscrape" in host:
        return "Books Demo"
    return host or "Store"


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📦 My Tracked Products", callback_data="menu_list"),
            InlineKeyboardButton("❓ Help Guide", callback_data="menu_help"),
        ]
    ])


def _help_text() -> str:
    return (
        "<b>🛠 DropAlert — Command Guide</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "• <code>/start</code> — Open the main dashboard\n"
        "• <code>/track &lt;url&gt; &lt;target&gt;</code> — Start tracking a product\n"
        "• <code>/list</code> — View all your tracked items\n"
        "• <code>/delete &lt;id&gt;</code> — Remove a tracked item\n"
        "• <code>/help</code> — Show this command guide\n\n"
        "<b>💡 Quick Example</b>\n"
        "<code>/track https://www.amazon.in/dp/B0CHX1W1XY 65000</code>"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "<b>⚡ Welcome to DropAlert</b>\n"
        "<i>Smart price monitoring for Amazon.in &amp; Flipkart.</i>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Send a product link with your target price, and I'll notify you "
        "automatically whenever the price drops.\n\n"
        "<b>Quick Start:</b>\n"
        "<code>/track &lt;url&gt; &lt;target_price&gt;</code>"
    )
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=_main_menu_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        _help_text(),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def track(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text(
            "<b>⚠️ Invalid Format</b>\n"
            "Use: <code>/track &lt;url&gt; &lt;target_price&gt;</code>\n\n"
            "<i>Example:</i>\n"
            "<code>/track https://www.amazon.in/dp/B0CHX1W1XY 65000</code>",
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return

    url = context.args[0]
    try:
        target_price = float(context.args[1].replace(",", ""))
    except ValueError:
        await update.message.reply_text(
            "<b>⚠️ Invalid Price</b>\nPlease enter a numeric target price (e.g. <code>60000</code>).",
            parse_mode=ParseMode.HTML,
        )
        return

    status_msg = await update.message.reply_text("⏳ <i>Fetching latest price...</i>", parse_mode=ParseMode.HTML)
    current_price = get_price(url)

    if current_price is None:
        await status_msg.edit_text(
            "<b>❌ Price Fetch Failed</b>\n"
            "Could not retrieve the price from that link. Please double-check the URL and try again.",
            parse_mode=ParseMode.HTML,
        )
        return

    database.add_product(update.effective_chat.id, url, target_price, current_price)
    store = _short_domain(url)
    diff = current_price - target_price
    status_line = (
        "🎯 <i>Target already met! You'll get alerted on the next check.</i>"
        if diff <= 0
        else f"📉 Needs to drop by <b>{_format_inr(diff)}</b>"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔗 Open Product", url=url),
            InlineKeyboardButton("📦 View List", callback_data="menu_list"),
        ]
    ])

    await status_msg.edit_text(
        f"<b>✅ Tracking Activated</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Store:</b> {html.escape(store)}\n"
        f"<b>Current Price:</b> {_format_inr(current_price)}\n"
        f"<b>Target Price:</b> {_format_inr(target_price)}\n"
        f"{status_line}",
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )


async def _send_product_list(target_message, user_id: int):
    rows = database.get_user_products(user_id)
    if not rows:
        await target_message.reply_text(
            "<b>📭 No Active Trackers</b>\n"
            "You aren't tracking any products yet.\n\n"
            "Start with:\n<code>/track &lt;url&gt; &lt;target_price&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    await target_message.reply_text(
        f"<b>📦 Your Tracked Products ({len(rows)})</b>",
        parse_mode=ParseMode.HTML,
    )

    for p in rows:
        store = _short_domain(p["url"])
        last_price = _format_inr(p["last_price"]) if p.get("last_price") is not None else "N/A"
        target_price = _format_inr(p["target_price"])
        text = (
            f"<b>#{p['id']} • {html.escape(store)}</b>\n"
            f"💰 Last: <b>{last_price}</b>  |  🎯 Target: <b>{target_price}</b>"
        )
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("🔗 Open", url=p["url"]),
                InlineKeyboardButton("🗑 Delete", callback_data=f"del:{p['id']}"),
            ]
        ])
        await target_message.reply_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            disable_web_page_preview=True,
        )


async def list_products(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _send_product_list(update.message, update.effective_chat.id)


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1:
        await update.message.reply_text(
            "<b>⚠️ Usage:</b> <code>/delete &lt;id&gt;</code>\n"
            "Use <code>/list</code> to view product IDs or tap the <b>🗑 Delete</b> button.",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        product_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text(
            "<b>⚠️ Invalid ID</b>\nPlease enter a valid number (e.g. <code>/delete 1</code>).",
            parse_mode=ParseMode.HTML,
        )
        return

    user_id = update.effective_chat.id
    products = database.get_user_products(user_id)
    if not any(p["id"] == product_id for p in products):
        await update.message.reply_text(
            f"<b>❌ Not Found</b>\nNo tracked product found with ID <code>#{product_id}</code>.",
            parse_mode=ParseMode.HTML,
        )
        return

    database.delete_product(product_id)
    await update.message.reply_text(
        f"<b>🗑 Removed</b>\nProduct <code>#{product_id}</code> has been deleted from your tracker.",
        parse_mode=ParseMode.HTML,
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "menu_list":
        await _send_product_list(query.message, user_id)
    elif data == "menu_help":
        await query.message.reply_text(
            _help_text(),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    elif data.startswith("del:"):
        product_id = int(data.split(":")[1])
        products = database.get_user_products(user_id)
        if not any(p["id"] == product_id for p in products):
            await query.edit_message_text(
                f"<i>Product #{product_id} was already removed.</i>",
                parse_mode=ParseMode.HTML,
            )
            return
        database.delete_product(product_id)
        await query.edit_message_text(
            f"<b>🗑 Removed</b> — Product <code>#{product_id}</code> deleted.",
            parse_mode=ParseMode.HTML,
        )


async def check_all_prices(context: ContextTypes.DEFAULT_TYPE):
    for p in database.get_all_products():
        current_price = get_price(p["url"])
        if current_price is not None:
            database.update_price(p["id"], current_price)
            if current_price <= p["target_price"]:
                store = _short_domain(p["url"])
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🛒 Buy Now", url=p["url"])]
                ])
                await context.bot.send_message(
                    chat_id=p["user_id"],
                    text=(
                        f"<b>🚨 Price Drop Alert!</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"<b>Store:</b> {html.escape(store)}\n"
                        f"<b>Current Price:</b> {_format_inr(current_price)}\n"
                        f"<b>Your Target:</b> {_format_inr(p['target_price'])}"
                    ),
                    parse_mode=ParseMode.HTML,
                    reply_markup=keyboard,
                    disable_web_page_preview=True,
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
    app.add_handler(CallbackQueryHandler(button_handler))
    app.job_queue.run_repeating(check_all_prices, interval=3600, first=10)
    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()