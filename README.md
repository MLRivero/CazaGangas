# AliExpress Price Watcher (CZK) - CLI Version

A professional Python-based bot that monitors specific products on AliExpress. It filters out "fake" low prices (like accessories) and notifies you via Telegram when a real price drop is detected in Czech Koruna (CZK).

## Features
- CLI Support: Run multiple instances for different products without changing the code.
- Dynamic Thresholds: Set a target price or let the bot discover the current market record (Infinity default).
- Session Persistence: Saves your login status so you see your actual member prices.
- Smart Filtering: Only alerts if the product title matches your keywords.
- Coupon Detection: Scans for banner discount text and includes it in the alert.
- Telegram Integration: Instant alerts with direct links.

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

## Usage

You can now configure the bot entirely from the command line:

### Basic usage (Alerts on first find)
python cazagangas.py --product "Xiaomi 13 Ultra"

### Target price (Stay quiet until price drops)
python cazagangas.py --product "Lenovo Y700" --target 7500

### Advanced configuration
python cazagangas.py --product "iPhone 15" --min 15000 --interval 1800 --filter-welcome

## Available Arguments

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| --product | string | "Lenovo Y700..." | The name of the item to search. |
| --target | float | None | If set, the bot only alerts if price < target. |
| --min | float | 4000 | Minimum price to ignore junk (cases/cables). |
| --interval | int | 3600 | Check interval in seconds (default 1 hour). |
| --filter-welcome | flag | False | Add this flag to ignore New Shopper/Welcome Deals. |

## Security Note
The user_data/ folder and .env file are excluded via .gitignore to protect your AliExpress session cookies and Telegram credentials. Never share these files publicly.