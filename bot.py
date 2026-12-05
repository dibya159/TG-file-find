import os
import time
import random
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.environ["9048182953:AAGZqJuw3Ks58zaxrj1Ih8pC1OcfVFyxHto"]
STORAGE_CHANNEL_ID = int(os.environ["STORAGE_CHANNEL_ID"])
FIREBASE_DB_URL = os.environ["// Import the functions you need from the SDKs you need
import { initializeApp } from "firebase/app";
import { getAnalytics } from "firebase/analytics";
// TODO: Add SDKs for Firebase products that you want to use
// https://firebase.google.com/docs/web/setup#available-libraries

// Your web app's Firebase configuration
// For Firebase JS SDK v7.20.0 and later, measurementId is optional
const firebaseConfig = {
  apiKey: "AIzaSyB8kRVhA9ELK_0p01GGkEwKNFoMiSIfP70",
  authDomain: "nova-e4714.firebaseapp.com",
  projectId: "nova-e4714",
  storageBucket: "nova-e4714.firebasestorage.app",
  messagingSenderId: "460539155416",
  appId: "1:460539155416:web:ab7b2e215110f845d298ad",
  measurementId: "G-3EL2H3M37R"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const analytics = getAnalytics(app);"].rstrip("/")
OWNER_USER_ID = int(os.environ.get("@Madara_X_uchiha", "0"))
PAGE_SIZE = 3


def is_authorized(user_id: int | None) -> bool:
    if OWNER_USER_ID == 0:
        return True
    return user_id == OWNER_USER_ID


def extract_media(msg) -> tuple[str | None, str | None, str | None]:
    if not msg:
        return None, None, None
    if msg.photo:
        return msg.photo[-1].file_id, "photo", None
    if msg.video:
        return msg.video.file_id, "video", msg.video.file_name
    if msg.document:
        return msg.document.file_id, "document", msg.document.file_name
    if msg.audio:
        return msg.audio.file_id, "audio", msg.audio.file_name
    return None, None, None


def get_channel_link(chat_id: int, message_id: int) -> str | None:
    s = str(chat_id)
    if s.startswith("-100"):
        internal_id = s[4:]
        return f"https://t.me/c/{internal_id}/{message_id}"
    return None


def save_new_record(record: dict) -> bool:
    res = requests.post(f"{FIREBASE_DB_URL}/media_vault.json", json=record, timeout=15)
    return res.status_code in (200, 201)


def update_record_by_message_id(message_id: int, new_caption: str) -> None:
    res = requests.get(f"{FIREBASE_DB_URL}/media_vault.json", timeout=15)
    if res.status_code != 200 or not isinstance(res.json(), dict):
        return
    for key, val in res.json().items():
        if isinstance(val, dict) and val.get("message_id") == message_id:
            patch_data = {
                "caption": new_caption,
                "caption_lower": new_caption.lower(),
                "updated_at": int(time.time()),
            }
            requests.patch(f"{FIREBASE_DB_URL}/media_vault/{key}.json", json=patch_data, timeout=15)
            break


def fetch_all_records() -> list[dict]:
    res = requests.get(f"{FIREBASE_DB_URL}/media_vault.json", timeout=15)
    if res.status_code != 200 or not isinstance(res.json(), dict):
        return []
    records = [v for v in res.json().values() if isinstance(v, dict)]
    records.sort(key=lambda x: x.get("saved_at", 0), reverse=True)
    return records


def filter_records(records: list[dict], query: str = "", media_type: str | None = None) -> list[dict]:
    words = [w.strip().lower() for w in query.split() if w.strip()]
    out = []
    for item in records:
        if media_type and item.get("media_type") != media_type:
            continue
        searchable = " ".join([
            item.get("caption_lower", ""),
            (item.get("file_name") or "").lower(),
            item.get("media_type", ""),
        ])
        if all(w in searchable for w in words):
            out.append(item)
    return out


async def send_single_record(bot, chat_id: int, item: dict):
    mtype = item.get("media_type")
    fid = item.get("file_id")
    caption_parts = []
    if item.get("caption"):
        caption_parts.append(item["caption"])
    if item.get("file_name") and mtype in ("document", "audio"):
        caption_parts.append(f"File: {item['file_name']}")
    link = get_channel_link(STORAGE_CHANNEL_ID, item.get("message_id", 0))
    if link:
        caption_parts.append(f"Source: {link}")
    cap = "\n".join(caption_parts) if caption_parts else None

    if mtype == "photo":
        await bot.send_photo(chat_id=chat_id, photo=fid, caption=cap)
    elif mtype == "video":
        await bot.send_video(chat_id=chat_id, video=fid, caption=cap)
    elif mtype == "document":
        await bot.send_document(chat_id=chat_id, document=fid, caption=cap)
    elif mtype == "audio":
        await bot.send_audio(chat_id=chat_id, audio=fid, caption=cap)


async def send_page(update: Update, context: ContextTypes.DEFAULT_TYPE, query: str, media_type: str | None, page: int, chat_id: int):
    all_recs = fetch_all_records()
    matched = filter_records(all_recs, query=query, media_type=media_type)

    if not matched:
        label = f"'{query}'" if query else (media_type or "items")
        await context.bot.send_message(chat_id=chat_id, text=f"{label} ke liye koi matching file nahi mili.")
        return

    total = len(matched)
    max_page = max(0, (total - 1) // PAGE_SIZE)
    page = max(0, min(page, max_page))
    start_idx = page * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    slice_items = matched[start_idx:end_idx]

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"Results: {start_idx + 1}-{min(end_idx, total)} of {total}" + (f" | Query: '{query}'" if query else ""),
    )

    for item in slice_items:
        await send_single_record(context.bot, chat_id, item)

    buttons = []
    type_token = media_type or "all"
    if page > 0:
        buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"pg|{type_token}|{page - 1}|{query[:30]}"))
    if end_idx < total:
        buttons.append(InlineKeyboardButton("Next ➡️", callback_data=f"pg|{type_token}|{page + 1}|{query[:30]}"))

    if buttons:
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"Page {page + 1}/{max_page + 1}",
            reply_markup=InlineKeyboardMarkup([buttons]),
        )


async def index_new_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.channel_post
    if not msg or msg.chat_id != STORAGE_CHANNEL_ID:
        return
    fid, mtype, fname = extract_media(msg)
    if not fid or not mtype:
        return

    caption = (msg.caption or "").strip()
    record = {
        "file_id": fid,
        "media_type": mtype,
        "file_name": fname,
        "caption": caption,
        "caption_lower": caption.lower(),
        "message_id": msg.message_id,
        "saved_at": int(time.time()),
    }
    save_new_record(record)


async def index_edited_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.edited_channel_post
    if not msg or msg.chat_id != STORAGE_CHANNEL_ID:
        return
    new_caption = (msg.caption or "").strip()
    update_record_by_message_id(msg.message_id, new_caption)


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id if update.effective_user else None):
        return
    help_text = (
        "Personal Media Vault Bot Ready!\n\n"
        "• Keyword search: koi bhi word/tag bhejo (e.g. asta sketch)\n"
        "• /photo <keyword> — sirf photos\n"
        "• /video <keyword> — sirf videos\n"
        "• /doc <keyword> — sirf documents/PDFs\n"
        "• /recent — latest 3 files\n"
        "• /random — random saved file\n"
        "• /stats — vault summary"
    )
    await update.message.reply_text(help_text)


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id if update.effective_user else None):
        return
    recs = fetch_all_records()
    counts = {"photo": 0, "video": 0, "document": 0, "audio": 0}
    for r in recs:
        t = r.get("media_type")
        if t in counts:
            counts[t] += 1
    await update.message.reply_text(
        f"Vault Stats:\n"
        f"• Total Indexed: {len(recs)}\n"
        f"• Photos: {counts['photo']}\n"
        f"• Videos: {counts['video']}\n"
        f"• Documents: {counts['document']}\n"
        f"• Audio: {counts['audio']}"
    )


async def recent_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id if update.effective_user else None):
        return
    await send_page(update, context, query="", media_type=None, page=0, chat_id=update.effective_chat.id)


async def random_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id if update.effective_user else None):
        return
    recs = fetch_all_records()
    if not recs:
        await update.message.reply_text("Vault abhi khali hai.")
        return
    chosen = random.choice(recs)
    await send_single_record(context.bot, update.effective_chat.id, chosen)


async def typed_search_factory(media_type: str):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not is_authorized(update.effective_user.id if update.effective_user else None):
            return
        q = " ".join(context.args) if context.args else ""
        await send_page(update, context, query=q, media_type=media_type, page=0, chat_id=update.effective_chat.id)
    return handler


async def text_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update.effective_user.id if update.effective_user else None):
        return
    q = (update.message.text or "").strip()
    if not q:
        return
    await send_page(update, context, query=q, media_type=None, page=0, chat_id=update.effective_chat.id)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query_obj = update.callback_query
    if not query_obj:
        return
    if not is_authorized(query_obj.from_user.id if query_obj.from_user else None):
        await query_obj.answer("Unauthorized", show_alert=True)
        return

    await query_obj.answer()
    data = query_obj.data or ""
    parts = data.split("|", 3)
    if len(parts) == 4 and parts[0] == "pg":
        _, type_token, page_str, search_q = parts
        mtype = None if type_token == "all" else type_token
        page = int(page_str)
        await send_page(update, context, query=search_q, media_type=mtype, page=page, chat_id=query_obj.message.chat_id)


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(MessageHandler(filters.Chat(STORAGE_CHANNEL_ID) & (~filters.UpdateType.EDITED_CHANNEL_POST), index_new_post))
    app.add_handler(MessageHandler(filters.Chat(STORAGE_CHANNEL_ID) & filters.UpdateType.EDITED_CHANNEL_POST, index_edited_post))

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("recent", recent_cmd))
    app.add_handler(CommandHandler("random", random_cmd))
    app.add_handler(CommandHandler("photo", typed_search_factory("photo")))
    app.add_handler(CommandHandler("video", typed_search_factory("video")))
    app.add_handler(CommandHandler("doc", typed_search_factory("document")))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_search))
    app.add_handler(CallbackQueryHandler(callback_handler))

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
  
