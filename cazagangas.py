import time
import random
import re
import requests
import os
import argparse
import json
from datetime import datetime, timedelta
import threading
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# Load credentials
load_dotenv()

HISTORY_FILE = "price_history.json"

def get_arguments():
    parser = argparse.ArgumentParser(description="AliExpress Price Tracker - Professional Consultant Version")
    parser.add_argument("--product", type=str, default="Lenovo Y700 Snapdragon", help="Product name to search")
    parser.add_argument("--target", type=float, help="Target price: overrides history file if set")
    parser.add_argument("--min", type=float, default=4000, help="Min price to filter out accessories")
    parser.add_argument("--interval", type=int, default=1800, help="Check interval in seconds (default 30m)")
    parser.add_argument("--filter-welcome", action="store_true", help="Include to ignore New User deals")
    parser.add_argument("--max-strikes", type=int, default=24, help="Consecutive checks before record reset")
    return parser.parse_args()

def send_telegram_msg(token, chat_id, message):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        response = requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
        if response.json().get("ok"):
            print(f"--- Telegram: Notification sent! Message: '{message[:50]}...' ---")
        else:
            print(f"--- Telegram Error: {response.json().get('description')}. Message: '{message[:50]}...' ---")
    except Exception as e:
        print(f"--- Telegram Connection Error: {e}. Message: '{message[:50]}...' ---")

# --- PERSISTENCE LOGIC ---
def load_history(product_name):
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            try:
                data = json.load(f)
                return data.get(product_name, {"price": float('inf'), "strikes": 0})
            except Exception:
                return {"price": float('inf'), "strikes": 0}
    return {"price": float('inf'), "strikes": 0}

def save_history(product_name, price, strikes=0):
    data = {}
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            try:
                data = json.load(f)
            except Exception:
                data = {}
    data[product_name] = {
        "price": price, 
        "strikes": strikes, 
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(HISTORY_FILE, 'w') as f:
        json.dump(data, f, indent=4)

# --- WEB SCRAPING ---
def verify_product_page(browser_context, link):
    print(f"🕵️ Deep-scanning product page for hidden coupons...")
    coupon_detail = "No coupons"
    try:
        page = browser_context.new_page()
        page.goto(link, wait_until="domcontentloaded", timeout=60000)
        time.sleep(random.uniform(5, 8))
        page_content = page.content()
        match = re.search(r'(CZK\s*[\d,.]+\s*off(?:\s*on\s*CZK\s*[\d,.]+)?|[\d,.]+\s*%\s*off)', page_content, re.IGNORECASE)
        if match:
            coupon_detail = match.group(0).strip()
        page.close()
        return coupon_detail
    except Exception as e:
        print(f"⚠️ Error verifying product page: {e}")
        return "No coupons"

def search_aliexpress(product, min_price, filter_welcome, browser_context):
    try:
        # Use the provided browser_context
        page = browser_context.new_page()
        
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        url = f"https://www.aliexpress.com/wholesale?SearchText={product.replace(' ', '+')}&gl=CZ&cur=CZK"
        page.goto(url)
        
        time.sleep(10)
        for _ in range(3):
            page.mouse.wheel(0, 800)
            time.sleep(1)
        
        items = page.query_selector_all('div[class*="item"], div[class*="product"], div[class*="search-card"]')
        best_p, best_l, best_c = float('inf'), "", "No coupons"
        keywords = product.lower().split()

        for item in items:
            try:
                raw_text = item.inner_text()
                if "CZK" not in raw_text: continue
                text_lower = raw_text.lower()
                if filter_welcome and any(x in text_lower for x in ["welcome deal", "new shopper", "first order"]): continue
                if not all(word in text_lower for word in keywords): continue
                
                link = item.get_attribute('href') or (item.query_selector('a').get_attribute('href') if item.query_selector('a') else None)
                if not link or "item/" not in link: continue
                if not link.startswith('http'): link = 'https:' + link

                price_match = re.search(r'CZK\s?([\d,.]+)', raw_text)
                if price_match:
                    val = float(price_match.group(1).replace(',', ''))
                    if min_price < val < best_p:
                        best_p = val
                        best_l = link
                        m_c = re.search(r'([^\n]*?(?:CZK\s*[\d,.]+|[\d,.]+\s*%)\s*off[^\n]*)', raw_text, re.IGNORECASE)
                        best_c = " ".join(m_c.group(1).split()) if m_c else "No coupons"
            except Exception:
                continue
        page.close() # Close the page after use
        return best_p, best_l, best_c
    except Exception as e:
        print(f"❌ Search Error: {e}")
        return float('inf'), "", ""

# --- SHARED STATE FOR THREADS ---
class SharedTrackerState:
    def __init__(self, price_record, strikes, daily_best_price, next_report_time):
        self.price_record = price_record
        self.strikes = strikes
        self.daily_best_price = daily_best_price
        self.next_report_time = next_report_time

# --- DAILY REPORT THREAD ---
class DailyReportThread(threading.Thread):
    def __init__(self, token, chat_id, product_name, max_strikes, shared_state, lock):
        super().__init__()
        self.token = token
        self.chat_id = chat_id
        self.product_name = product_name
        self.max_strikes = max_strikes
        self.shared_state = shared_state
        self.lock = lock
        self.running = True

    def run(self):
        while self.running:
            time.sleep(10) # Check every 10 seconds
            
            with self.lock:
                if datetime.now() >= self.shared_state.next_report_time:
                    report_msg = (
                        f"📝 DAILY MARKET SUMMARY\n📦 {self.product_name}\n"
                        f"📉 Lowest seen today: {self.shared_state.daily_best_price} CZK\n"
                        f"🏆 Current record: {self.shared_state.price_record} CZK\n"
                        f"⚠️ Strikes: {self.shared_state.strikes}/{self.max_strikes}"
                    )
                    send_telegram_msg(self.token, self.chat_id, report_msg)
                    
                    # Reset daily tracker and set the next midnight
                    self.shared_state.daily_best_price = float('inf')
                    now = datetime.now()
                    self.shared_state.next_report_time = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                    print(f"--- Daily report sent. Next one scheduled for: {self.shared_state.next_report_time.strftime('%Y-%m-%d %H:%M:%S')} ---")

    def stop(self):
        self.running = False

# --- MAIN LOOP ---
if __name__ == "__main__":
    args = get_arguments()
    token, chat_id = os.getenv("TELEGRAM_TOKEN"), os.getenv("CHAT_ID")
    
    history = load_history(args.product)
    # Initialize shared state
    initial_price_record = args.target if args.target else history["price"] # This was already correct
    initial_strikes = history["strikes"]
    initial_daily_best_price = float('inf')
    
    # Calculate initial next_report_time
    now = datetime.now()
    target_midnight_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    initial_next_report_time = target_midnight_today if now < target_midnight_today else target_midnight_today + timedelta(days=1)
    shared_state = SharedTrackerState(
        price_record=initial_price_record,
        strikes=initial_strikes,
        daily_best_price=initial_daily_best_price,
        next_report_time=initial_next_report_time
    )
    state_lock = threading.Lock()
    
    # Start the daily report thread
    daily_report_thread = DailyReportThread(token, chat_id, args.product, args.max_strikes, shared_state, state_lock)
    daily_report_thread.start()

    print(f"--- Smart Tracker Started ---")
    print(f"Product: {args.product}")
    print(f"Target/Record: {shared_state.price_record} CZK | Max Strikes: {args.max_strikes}")
    print(f"Interval: {args.interval} seconds | Filter Welcome Deals: {'ON' if args.filter_welcome else 'OFF'}")
    print(f"Next Daily Summary scheduled for: {shared_state.next_report_time.strftime('%Y-%m-%d %H:%M:%S')}")

    p = None
    context = None
    try:
        p = sync_playwright().start()
        context = p.chromium.launch_persistent_context('./user_data', headless=True)

        while True:
            try:
                curr_p, curr_l, curr_c = search_aliexpress(args.product, args.min, args.filter_welcome, context)

                with state_lock:
                    if curr_p < shared_state.daily_best_price:
                        shared_state.daily_best_price = curr_p

                    # A. Better price found
                    if curr_p < shared_state.price_record and curr_p != float('inf'):
                        deep_c = verify_product_page(context, curr_l)
                        final_c = deep_c if "No coupons" not in deep_c else curr_c
                        
                        # Net Price Calculation
                        net_p = curr_p
                        czk_m = re.search(r'CZK\s*([\d,.]+)\s*off', final_c, re.IGNORECASE)
                        if czk_m: net_p = curr_p - float(czk_m.group(1).replace(',', ''))
        
                        msg = f"✅ NEW PRICE RECORD!\n📦 {args.product}\n💰 List: {curr_p} CZK\n🔥 NET: {net_p:.2f} CZK\n"
                        if not args.filter_welcome: msg += "🛍️ (Includes Welcome Deals)\n"
                        msg += f"🎟️ Coupon: {final_c}\n🔗 {curr_l}"
                        
                        send_telegram_msg(token, chat_id, msg)
                        shared_state.price_record, shared_state.strikes = curr_p, 0
                        save_history(args.product, shared_state.price_record, shared_state.strikes)
                        
                    # B. Higher price found (Market shifted up)
                    elif curr_p > shared_state.price_record and curr_p != float('inf'):
                        shared_state.strikes += 1
                        print(f"📊 Market Report: {curr_p} CZK (Strike {shared_state.strikes}/{args.max_strikes})")

                        if shared_state.strikes >= args.max_strikes:
                            reset_msg = f"🔄 Record Invalidated. Old record ({shared_state.price_record} CZK) is dead. New baseline: {curr_p} CZK."
                            send_telegram_msg(token, chat_id, reset_msg)
                            shared_state.price_record, shared_state.strikes = curr_p, 0

                        save_history(args.product, shared_state.price_record, shared_state.strikes)
                    
                    # C. Price is stable
                    else:
                        shared_state.strikes = 0
                        save_history(args.product, shared_state.price_record, shared_state.strikes)
                        print(f"📊 Market Report: Price stable at {curr_p} CZK.")
            except Exception as e:
                print(f"❌ Main loop encountered an error: {e}")
            
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n--- Shutdown signal (CTRL+C) received. Cleaning up... ---")
    finally:
        # Ensure Playwright resources are closed
        if context:
            try:
                context.close()
            except Exception as e:
                if "Connection closed" not in str(e):
                    print(f"Error closing Playwright context: {e}")
        if p:
            try: p.stop()
            except Exception as e: print(f"Error stopping Playwright: {e}")

        # Ensure the daily report thread is stopped gracefully
        print("--- Stopping daily report thread... ---")
        daily_report_thread.stop()
        daily_report_thread.join()
        print("--- Tracker has been shut down. ---")