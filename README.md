# Energy Scheduler Bot

A Telegram bot for automatic monitoring, smart parsing, and instant broadcasting of hourly electricity outage schedules (targeting data from PJSC "Cherkasyoblenergo").

The bot allows users to subscribe to their specific outage queues and automatically receive notifications as soon as the energy company publishes a new schedule.

## Key Features

* **Automatic monitoring:** Regular website checking for new schedule publications (via `APScheduler`).
* **Hybrid smart parsing:** Uses Google Gemini models (`gemini-3.5-flash-lite` with `gemini-4-hydrogen` as fallback) for accurate extraction of outage hours from news text. If the API is unavailable, a regex-based fallback parser triggers automatically.
* **Queue search:** Allows users to find their queue by entering their personal account number.
* **Subscriptions:** Convenient menu to subscribe/unsubscribe to specific queues/sub-queues.
* **Safe broadcasting:** Smart message broadcasting in batches to avoid Telegram rate limits (Flood Control).
* **Admin panel:** Commands to view statistics, manually broadcast schedules, send messages (spam), and manage administrator privileges.

## Technology Stack

* **Language:** Python 3.13+
* **Framework:** [Aiogram 3.x](https://docs.aiogram.dev/en/latest/)
* **Database:** PostgreSQL + `asyncpg`
* **Parsing:** `primp` (HTTP client), `lxml` (HTML parser)
* **AI Integration:** `google-genai` (async client for Gemini API)
* **Task Scheduling:** `APScheduler`

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/energy_scheduler.git
cd energy_scheduler
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate  # For Linux/macOS
# .venv\Scripts\activate   # For Windows
pip install -r requirements.txt
```

### 3. Database Setup

Ensure you have PostgreSQL installed and running. Create a database for the bot.
Then apply the SQL schema to create the necessary tables:

```bash
psql -U your_user -d your_database -f sql/schema.sql
```

### 4. Configuration (.env)

Create a `.env` file in the root directory of the project and fill it in using the following example:

```env
# Telegram settings
BOT_TOKEN=your_telegram_bot_token

# PostgreSQL settings
PG_HOST=localhost
PG_PORT=5432
PG_USER=postgres
PG_PASSWORD=your_db_password
PG_DATABASE=energy_db

# AI settings (Gemini)
GEMINI_API_KEY=your_gemini_api_key

# Path to the prompt file
PROMPT_PATH=settings/prompt.txt

# Available queues (separated by semicolons)
QUEUES=1.1;1.2;2.1;2.2;3.1;3.2;4.1;4.2;5.1;5.2;6.1;6.2

# Proxy (if needed, otherwise None)
PROXY=None
```

### 5. Run the bot

```bash
python bot.py
```

## Administrator Commands

Administrators have access to special commands (requires the `chat_id` to be present in the `admins` table):

* `/stats` - View general statistics (users, subscriptions, saved schedules).
* `/spam <text>` - Broadcast a custom message to all users in the database.
* `/send <URL>` - Force parse the schedule from the provided link and broadcast it to subscribers.
* `/op <chat_id>` - Grant administrator rights to a user.
* `/deop <chat_id>` - Revoke administrator rights.
* `/admin` - Display the help message for admin commands.

## Project Structure

* `/base` - Base classes, logger initialization, database connection (`pg_db.py`).
* `/handlers` - Command and message handlers (menus, queues, admin panel).
* `/keyboards` - Keyboards (Inline and Reply).
* `/middlewares` - Middlewares (e.g., checking admin rights).
* `/services` - Business logic: scraper (`scheduler_scraper.py`) and checker (`scheduler_checker.py`).
* `/settings` - Configuration (`config.py`) and prompt files.
* `/sql` - Database schema (`schema.sql`).

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for details.
