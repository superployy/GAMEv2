# 🎮 Discord Mini-Games PvP Bot

A fully-featured Discord bot with PvP mini-games: Rock Paper Scissors, Tic-Tac-Toe, and Trivia — deployable to Railway in minutes.

---

## Features

- ✂️ **Rock Paper Scissors** — Button-based, secret choices revealed simultaneously
- ❌ **Tic-Tac-Toe** — Interactive grid with Discord buttons
- ❓ **Trivia** — Multi-round quiz with configurable round count (1–10)
- 🏆 **Leaderboard** — Global win/loss/draw tracking per player
- ⚙️ **Admin Controls** — Per-server prefix, game channel, enable/disable games
- 🐘 **PostgreSQL** — Persistent stats via SQLAlchemy async

---

## Project Structure

```
├── bot/
│   ├── cogs/
│   │   ├── games/
│   │   │   ├── __init__.py
│   │   │   ├── rock_paper_scissors.py
│   │   │   ├── tic_tac_toe.py
│   │   │   └── trivia.py
│   │   ├── __init__.py
│   │   ├── admin.py
│   │   └── general.py
│   ├── database/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   └── db_utils.py
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── embeds.py
│   │   ├── matchmaking.py
│   │   └── game_logic.py
│   ├── __init__.py
│   └── main.py
├── requirements.txt
├── Procfile
├── railway.json
└── .env.example
```

---

## 🚀 Deploy to Railway

### 1. Create a Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Click **New Application** → give it a name
3. Go to **Bot** tab → click **Add Bot**
4. Under **Privileged Gateway Intents**, enable:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
5. Click **Reset Token** → copy your token
6. **Invite the bot** to your server:
   ```
   https://discord.com/api/oauth2/authorize?client_id=YOUR_CLIENT_ID&permissions=277025459200&scope=bot
   ```

### 2. Deploy on Railway

1. Fork this repository on GitHub
2. Go to [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
3. Select your forked repo
4. Add a **PostgreSQL** database: click **+ New** → **Database** → **PostgreSQL**
5. In your bot service → **Variables**, add:

| Variable | Value |
|---|---|
| `DISCORD_TOKEN` | Your bot token |
| `DATABASE_URL` | Auto-set by Railway PostgreSQL |
| `PREFIX` | `!` (or your preferred prefix) |

Railway auto-deploys on push. Your bot will be online within ~2 minutes.

---

## Commands

### 🎮 Games
| Command | Description |
|---|---|
| `!rps @user` | Challenge to Rock Paper Scissors |
| `!ttt @user` | Challenge to Tic-Tac-Toe |
| `!trivia @user [rounds]` | Challenge to Trivia (1–10 rounds, default 5) |

### 📊 Stats
| Command | Description |
|---|---|
| `!stats [@user]` | View your or another player's stats |
| `!leaderboard` | Top 10 global leaderboard |
| `!ping` | Check bot latency |

### ⚙️ Admin (Manage Server required)
| Command | Description |
|---|---|
| `!setprefix <prefix>` | Change command prefix |
| `!setgamechannel [#channel]` | Restrict games to a channel |
| `!togglegame <rps\|ttt\|trivia>` | Enable/disable a game |
| `!serversettings` | View server configuration |
| `!resetstats @user` | Reset a player's stats (Admin only) |

---

## Local Development

```bash
git clone https://github.com/your-username/RAAxGAME
cd RAAxGAME

pip install -r requirements.txt

cp .env.example .env
# Edit .env with your DISCORD_TOKEN and DATABASE_URL

python -m bot.main
```
