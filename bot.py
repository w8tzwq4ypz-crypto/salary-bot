#!/usr/bin/env python3
import json
import os
import logging
from datetime import datetime
from collections import defaultdict

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")

AMOUNT, DATE, NOTE = range(3)

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        ["➕ Начисление", "💸 Выплата"],
        ["📋 История", "📊 Статистика", "💼 Баланс"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)


def load_records(user_id: int) -> list:
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        all_data = json.load(f)
    return all_data.get(str(user_id), [])


def append_record(user_id: int, record: dict) -> None:
    all_data: dict = {}
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            all_data = json.load(f)
    key = str(user_id)
    all_data.setdefault(key, []).append(record)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)


def fmt(n: float) -> str:
    return f"{n:,.0f}\u202f₽".replace(",", "\u202f")


def parse_date(text: str) -> str | None:
    text = text.strip()
    for fmt_str in ("%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text, fmt_str).strftime("%d.%m.%Y")
        except ValueError:
            continue
    return None


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Привет! Я помогу отслеживать зарплату.\n\nВыбери действие:",
        reply_markup=MAIN_KEYBOARD,
    )


async def begin_accrual(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["rec_type"] = "accrual"
    await update.message.reply_text("💰 Введи сумму начисления (₽):")
    return AMOUNT


async def begin_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["rec_type"] = "payment"
    await update.message.reply_text("💸 Введи сумму выплаты (₽):")
    return AMOUNT


async def receive_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = update.message.text.strip().replace(" ", "").replace(",", ".")
    try:
        amount = float(raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("⚠️ Введи числовую сумму больше нуля:")
        return AMOUNT

    context.user_data["amount"] = amount
    today = datetime.now().strftime("%d.%m.%Y")
    await update.message.reply_text(
        f"📅 Введи дату в формате ДД.ММ.ГГГГ\n(или просто напиши «{today}» — сегодня):"
    )
    return DATE


async def receive_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    date_str = parse_date(update.message.text)
    if date_str is None:
        await update.message.reply_text(
            "⚠️ Не могу разобрать дату. Используй формат ДД.ММ.ГГГГ:"
        )
        return DATE

    context.user_data["date"] = date_str
    await update.message.reply_text(
        "📝 Добавь заметку (например: «Аванс», «Премия»)\nИли отправь «-» чтобы пропустить:"
    )
    return NOTE


async def receive_note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    note = update.message.text.strip()
    if note == "-":
        note = ""

    record = {
        "type": context.user_data["rec_type"],
        "amount": context.user_data["amount"],
        "date": context.user_data["date"],
        "note": note,
        "created_at": datetime.now().isoformat(),
    }

    append_record(update.effective_user.id, record)

    type_label = "Начисление" if record["type"] == "accrual" else "Выплата"
    note_line = f"\n📝 {note}" if note else ""

    await update.message.reply_text(
        f"✅ {type_label} сохранено!\n"
        f"💰 {fmt(record['amount'])}\n"
        f"📅 {record['date']}{note_line}",
        reply_markup=MAIN_KEYBOARD,
    )
    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("❌ Отменено.", reply_markup=MAIN_KEYBOARD)
    return ConversationHandler.END


async def cmd_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    records = load_records(update.effective_user.id)
    if not records:
        await update.message.reply_text("📋 Записей пока нет.")
        return

    last10 = records[-10:][::-1]
    lines = ["📋 *Последние записи:*\n"]
    for r in last10:
        icon = "📈" if r["type"] == "accrual" else "💸"
        label = "Начисление" if r["type"] == "accrual" else "Выплата"
        note_part = f" — {r['note']}" if r.get("note") else ""
        lines.append(f"{icon} *{label}*{note_part}\n    {fmt(r['amount'])}  •  {r['date']}")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    records = load_records(update.effective_user.id)
    if not records:
        await update.message.reply_text("📊 Данных пока нет.")
        return

    monthly: dict = defaultdict(lambda: {"accrual": 0.0, "payment": 0.0})
    for r in records:
        try:
            dt = datetime.strptime(r["date"], "%d.%m.%Y")
        except ValueError:
            continue
        monthly[dt.strftime("%m.%Y")][r["type"]] += r["amount"]

    sorted_months = sorted(
        monthly.keys(), key=lambda x: datetime.strptime(x, "%m.%Y"), reverse=True
    )

    lines = ["📊 *Статистика по месяцам:*\n"]
    for month in sorted_months:
        acc = monthly[month]["accrual"]
        pay = monthly[month]["payment"]
        bal = acc - pay
        sign = "+" if bal >= 0 else ""
        lines.append(
            f"📅 *{month}*\n"
            f"  📈 Начислено: {fmt(acc)}\n"
            f"  💸 Выплачено: {fmt(pay)}\n"
            f"  💼 Баланс: {sign}{fmt(bal)}\n"
        )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    records = load_records(update.effective_user.id)
    total_acc = sum(r["amount"] for r in records if r["type"] == "accrual")
    total_pay = sum(r["amount"] for r in records if r["type"] == "payment")
    bal = total_acc - total_pay
    sign = "+" if bal >= 0 else ""

    await update.message.reply_text(
        f"💼 *Баланс*\n\n"
        f"📈 Начислено: {fmt(total_acc)}\n"
        f"💸 Выплачено: {fmt(total_pay)}\n"
        f"──────────────\n"
        f"💰 Итого: *{sign}{fmt(bal)}*",
        parse_mode="Markdown",
    )


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(r"^➕ Начисление$"), begin_accrual),
            MessageHandler(filters.Regex(r"^💸 Выплата$"), begin_payment),
        ],
        states={
            AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_amount)],
            DATE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_date)],
            NOTE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_note)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", cmd_start),
        ],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.Regex(r"^📋 История$"), cmd_history))
    app.add_handler(MessageHandler(filters.Regex(r"^📊 Статистика$"), cmd_statistics))
    app.add_handler(MessageHandler(filters.Regex(r"^💼 Баланс$"), cmd_balance))

    logger.info("Bot is running…")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
