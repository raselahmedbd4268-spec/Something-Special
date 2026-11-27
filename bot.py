import os
import asyncio
import threading
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from recorder import StreamRecorder
from detector import BoundaryDetector
from gofile_uploader import upload_to_gofile

BOT_TOKEN = os.getenv("BOT_TOKEN", "9043170769:AAF_8VhLque-77iOQoAT9NLuYnnUfPmGzKo")
GOFILE_TOKEN = os.getenv("GOFILE_TOKEN")  # ঐচ্ছিক

active_sessions: dict[int, dict] = {}


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏏 **Cricket Boundary Auto-Clipper Bot**\n\n"
        "ব্যবহার:\n"
        "`/watch <m3u8_link>` — লাইভ মনিটরিং শুরু করতে\n"
        "`/clip` — ম্যানুয়ালি এখনই শেষ ২০ সেকেন্ড ক্লিপ নিতে\n"
        "`/stop` — মনিটরিং বন্ধ করতে",
        parse_mode="Markdown",
    )


async def watch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id in active_sessions:
        await update.message.reply_text("⚠️ ইতিমধ্যে একটি লাইভ স্ট্রিম চলছে। আগে `/stop` দিন।", parse_mode="Markdown")
        return

    if not context.args:
        await update.message.reply_text("❌ সঠিক ফরম্যাট: `/watch https://example.com/live.m3u8`", parse_mode="Markdown")
        return

    stream_url = context.args[0].strip()
    work_dir = f"temp_{chat_id}"

    recorder = StreamRecorder(stream_url, work_dir=work_dir)
    detector = BoundaryDetector(stream_url)
    loop = asyncio.get_running_loop()

    def handle_boundary(label: str):
        clip_path = recorder.save_recent_clip(label=label)
        if not clip_path:
            return
        try:
            link = upload_to_gofile(clip_path, api_token=GOFILE_TOKEN)
            msg = f"🔥 **{label} Detected!**\n📥 Gofile Link: {link}"
            asyncio.run_coroutine_threadsafe(
                context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="Markdown"),
                loop,
            )
        except Exception as e:
            asyncio.run_coroutine_threadsafe(
                context.bot.send_message(chat_id=chat_id, text=f"❌ Upload Error: {e}"),
                loop,
            )
        finally:
            if os.path.exists(clip_path):
                os.remove(clip_path)

    recorder.start()
    thread = threading.Thread(target=detector.listen, args=(handle_boundary,), daemon=True)
    thread.start()

    active_sessions[chat_id] = {
        "recorder": recorder,
        "detector": detector,
        "thread": thread,
    }

    await update.message.reply_text(
        "✅ লাইভ স্ট্রিম মনিটরিং শুরু হয়েছে! বাউন্ডারি ডিটেক্ট হলেই অটো Gofile লিংক চলে আসবে।"
    )


async def clip_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    session = active_sessions.get(chat_id)
    if not session:
        await update.message.reply_text("❌ কোনো অ্যাক্টিভ স্ট্রিম নেই। আগে `/watch <m3u8>` দিন।", parse_mode="Markdown")
        return

    await update.message.reply_text("⏳ শেষ ২০ সেকেন্ডের ক্লিপ কেটে Gofile-এ আপলোড হচ্ছে...")
    clip_path = session["recorder"].save_recent_clip(label="manual_clip")
    if not clip_path:
        await update.message.reply_text("⚠️ বাফার এখনো তৈরি হয়নি, ১০-১৫ সেকেন্ড পর আবার চেষ্টা করুন।")
        return

    try:
        link = await asyncio.to_thread(upload_to_gofile, clip_path, GOFILE_TOKEN)
        await update.message.reply_text(f"✅ ক্লিপ রেডি!\n📥 Gofile Link: {link}")
    except Exception as e:
        await update.message.reply_text(f"❌ আপলোড ব্যর্থ: {e}")
    finally:
        if os.path.exists(clip_path):
            os.remove(clip_path)


async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    session = active_sessions.pop(chat_id, None)
    if not session:
        await update.message.reply_text("ℹ️ কোনো স্ট্রিম চালু নেই।")
        return

    session["detector"].stop()
    session["recorder"].stop()
    await update.message.reply_text("🛑 মনিটরিং বন্ধ করা হয়েছে এবং টেম্প ফাইল মুছে ফেলা হয়েছে।")


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("watch", watch_cmd))
    app.add_handler(CommandHandler("clip", clip_cmd))
    app.add_handler(CommandHandler("stop", stop_cmd))
    app.run_polling()


if __name__ == "__main__":
    main()
