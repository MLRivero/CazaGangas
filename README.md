# AliExpress Price Watcher (CZK) - Consultant Version

A professional Python-based bot that monitors specific products on AliExpress. It filters out "fake" low prices (like accessories) and notifies you via Telegram when a real price drop is detected in Czech Koruna (CZK).

## Features
- Smart Persistent Memory: Saves the best price to price_history.json so the record survives bot restarts.
- Auto-Correction (Strike System): If a record-low deal expires, the bot detects the higher market price and "invalidates" the old record after a configurable number of consecutive checks.
- Daily Market Summaries: Sends a 24-hour report to Telegram showing the lowest price seen that day vs. the all-time record.
- Net Price Calculation: Automatically calculates the final price if a "CZK OFF" or "% OFF" coupon is detected on the product page.
- Second-Look Verification: Only enters the product page when a potential record is found to scrape hidden pink banner coupons.

## Setup

1. Clone the repository:
   git clone https://github.com/MLRivero/CazaGangas.git
   cd CazaGangas

2. Install dependencies:
   pip install playwright python-dotenv requests
   python -m playwright install chromium

3. Configure Environment Variables:
   Create a .env file in the root folder:
   TELEGRAM_TOKEN=your_telegram_bot_token
   CHAT_ID=your_telegram_chat_id

## Usage Examples

### Basic Tracking (30-minute intervals)
python cazagangas.py --product "Lenovo Y700 Snapdragon" --interval 1800

### High-Frequency Tracking with 12h Auto-Reset
If you check every 30 minutes, 24 strikes equals 12 hours of higher prices before the record resets.
python cazagangas.py --product "Lenovo Y700" --interval 1800 --max-strikes 24 --filter-welcome

### Aggressive Target Hunting
python cazagangas.py --product "iPhone 15" --target 15000 --min 10000

## Available Arguments

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| --product | string | "Lenovo Y700..." | The name of the item to search. |
| --target | float | None | Manual target. Overrides the history file if set. |
| --min | float | 4000 | Minimum price to ignore junk (cases/cables). |
| --interval | int | 3600 | Check interval in seconds (default 1 hour). |
| --max-strikes | int | 24 | Number of "higher price" checks before the record resets. |
| --filter-welcome | flag | False | Add this flag to ignore New Shopper/Welcome Deals. |

## Data Files
- price_history.json: Stores the best price, strike count, and last update time for each product.
- user_data/: Stores your browser session (cookies) to maintain your login status.

## Security Note
The user_data/, price_history.json, and .env files are excluded via .gitignore to protect your session and credentials. Never share these files publicly.