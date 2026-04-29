# AliExpress Price Watcher (CZK)

A Python-based bot that monitors specific products on AliExpress. It filters out "fake" low prices (like accessories or specific new-user deals) and notifies you via Telegram when a real price drop is detected in Czech Koruna (CZK).

## Features
- **Session Persistence:** Saves your login status so you see your actual member prices.
- **Smart Filtering:** Only alerts if the product title matches your keywords (ignores related junk).
- **Coupon Detection:** Scans for "CZK OFF" banner text and includes it in the alert.
- **Stealth Mode:** Uses custom User-Agents and human-like delays to avoid Captchas.
- **Telegram Integration:** Instant alerts with direct links to the product.

## Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/MLRivero/CazaGangas.git
   cd CazaGangas
   ```

2. **Install dependencies:**
   ```bash
   pip install playwright python-dotenv requests
   python -m playwright install chromium
   ```

3. **Configure Environment Variables:**
   Create a `.env` file in the root folder:
   ```env
   TELEGRAM_TOKEN=your_telegram_bot_token
   CHAT_ID=your_telegram_chat_id
   ```

4. **Run the bot:**
   ```bash
   python cazagangas.py
   ```

## Configuration
Inside `cazagangas.py`, you can adjust:
- `PRODUCT_TO_SEARCH`: The name of the item.
- `MIN_REAL_PRICE`: Minimum price to filter out accessories (in CZK).
- `CHECK_INTERVAL`: How often the bot checks (default is 1 hour).
- `FILTER_WELCOME_DEALS`: Set to `True` to ignore prices only available for new accounts.