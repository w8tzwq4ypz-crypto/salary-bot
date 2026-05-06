# Salary Monitor Bot

Telegram bot for tracking salary accruals and payments.

## Features

- Add accruals and payments step-by-step (amount → date → note)
- View last 10 records
- Monthly statistics (accrued, paid, balance per month)
- Overall balance summary
- Reply keyboard interface in Russian
- Per-user JSON storage

## Setup

### 1. Create a bot via @BotFather

Get your `TELEGRAM_BOT_TOKEN` from [@BotFather](https://t.me/BotFather).

### 2. Set environment variable

```
TELEGRAM_BOT_TOKEN=your_token_here
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run

```bash
python bot.py
```

## Deploy to Railway

1. Push this folder to a GitHub repository
2. Create a new project on [Railway](https://railway.app)
3. Connect the GitHub repo
4. Add `TELEGRAM_BOT_TOKEN` in Railway → Variables
5. Railway will deploy automatically using `railway.toml`

## Keyboard buttons

| Button | Action |
|--------|--------|
| ➕ Начисление | Add an accrual |
| 💸 Выплата | Add a payment |
| 📋 История | Last 10 records |
| 📊 Статистика | Monthly breakdown |
| 💼 Баланс | Total balance |
