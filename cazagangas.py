import time
import random
import re
import requests
import os
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# Load credentials from .env file
load_dotenv()

print("--- DEBUG: AliExpress Price Tracker Started ---")

# --- CONFIGURATION ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
PRODUCT_TO_SEARCH = "Lenovo Y700 Snapdragon"

# FILTER SETTINGS
MIN_REAL_PRICE = 4000      # CZK (Ignores cases/cables)
CHECK_INTERVAL = 3600      # 1 hour (in seconds)
FILTER_WELCOME_DEALS = False  # Set to True if you want to ignore new-user prices

def send_telegram_msg(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        response = requests.post(url, json={"chat_id": CHAT_ID, "text": message}, timeout=10)
        if response.json().get("ok"):
            print("--- Telegram: Notification sent! ---")
        else:
            print(f"--- Telegram Error: {response.json().get('description')} ---")
    except Exception as e:
        print(f"--- Telegram Connection Error: {e} ---")

def search_aliexpress():
    print(f"\n🔍 Searching for: {PRODUCT_TO_SEARCH}...")
    try:
        with sync_playwright() as p:
            # Persistent context keeps your session (Cookies/Login)
            context = p.chromium.launch_persistent_context(
                './user_data',
                headless=True, # Set to False if you need to solve a Captcha manually
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            )
            
            page = context.pages[0]
            
            # Anti-bot hack: Hide the 'webdriver' flag
            page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            # URL forcing Czech Region and CZK Currency
            url = f"https://www.aliexpress.com/wholesale?SearchText={PRODUCT_TO_SEARCH.replace(' ', '+')}&gl=CZ&cur=CZK"
            page.goto(url)
            
            print("Page loaded. Waiting for results...")
            time.sleep(random.uniform(8, 12)) 

            # Simulating human scroll
            page.mouse.wheel(0, random.randint(500, 1000))
            time.sleep(2)

            items = page.query_selector_all('div[class*="list--item"], a[href*="/item/"]')
            
            best_price = float('inf')
            best_link = ""
            coupon_text = "No coupons detected"

            keywords = PRODUCT_TO_SEARCH.lower().split()

            for item in items[:15]:
                try:
                    raw_text = item.inner_text()
                    text_lower = raw_text.lower()

                    # 1. WELCOME DEAL FILTER
                    is_welcome = "welcome deal" in text_lower or "new shopper" in text_lower
                    if FILTER_WELCOME_DEALS and is_welcome:
                        continue
                    
                    # 2. STRICT NAME FILTER
                    if not all(word in text_lower for word in keywords):
                        continue
                    
                    link = item.get_attribute('href')
                    if not link or "item/" not in link: continue
                    if not link.startswith('http'): link = 'https:' + link

                    # 3. PRICE EXTRACTION (CZK)
                    price_match = re.search(r'CZK\s?([\d,.]+)', raw_text)
                    if price_match:
                        raw_val = price_match.group(1)
                        clean_price = float(raw_val.replace(',', ''))
                        
                        if MIN_REAL_PRICE < clean_price < best_price:
                            best_price = clean_price
                            best_link = link
                            
                            # 4. COUPON DETECTION
                            coupon_match = re.search(r'CZK\s?[\d,.]+\s?off\s?on\s?CZK\s?[\d,.]+', raw_text)
                            if coupon_match:
                                coupon_text = coupon_match.group(0)

                except:
                    continue

            context.close()
            return best_price, best_link, coupon_text
            
    except Exception as e:
        print(f"❌ Search function failed: {e}")
        return float('inf'), "", ""

# --- MAIN LOOP ---
if __name__ == "__main__":
    print("--- System Ready. Starting watch loop ---")
    price_record = float('inf')

    while True:
        current_price, current_link, current_coupon = search_aliexpress()
        
        if current_price < price_record and current_price != float('inf'):
            print(f"🎯 NEW RECORD! {current_price} CZK")
            
            alert_msg = (
                f"✅ PRICE DROP ALERT!\n"
                f"📦 {PRODUCT_TO_SEARCH}\n"
                f"💰 Price: {current_price} CZK\n"
                f"🎟️ Coupon: {current_coupon}\n"
                f"🔗 {current_link}"
            )
            
            send_telegram_msg(alert_msg)
            price_record = current_price
        else:
            print(f"No updates. Best price remains: {price_record} CZK")

        print(f"Waiting {CHECK_INTERVAL} seconds for next check...")
        time.sleep(CHECK_INTERVAL)