import time
import random
import re
import requests
import os
import argparse
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# Load credentials from .env
load_dotenv()

def get_arguments():
    parser = argparse.ArgumentParser(description="AliExpress Price Tracker CLI - Professional Version")
    parser.add_argument("--product", type=str, default="Lenovo Y700 Snapdragon", help="Product name to search")
    parser.add_argument("--target", type=float, help="Target price: Bot stays quiet until price is below this")
    parser.add_argument("--min", type=float, default=4000, help="Minimum price to filter out junk (cases/cables)")
    parser.add_argument("--interval", type=int, default=3600, help="Check interval in seconds")
    parser.add_argument("--filter-welcome", action="store_true", help="Include this flag to IGNORE welcome deals")
    return parser.parse_args()

def send_telegram_msg(token, chat_id, message):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
        print("--- Telegram: Notification sent! ---")
    except Exception as e:
        print(f"--- Telegram Error: {e} ---")

def verify_product_page(browser_context, link):
    """Enters the specific product page to find coupons hidden from the search results."""
    print(f"🕵️ Entering product page for deep coupon scan...")
    coupon_detail = "No coupons found on page"
    try:
        page = browser_context.new_page()
        # Navigate and wait for content
        page.goto(link, wait_until="domcontentloaded", timeout=60000)
        time.sleep(random.uniform(5, 8)) # Give the pink banners time to pop up
        
        # Look for coupon text patterns anywhere on the page
        page_content = page.content()
        # This regex looks for the specific 'CZK XXX off on CZK YYY' format
        match = re.search(r'(CZK\s*[\d,.]+\s*off(?:\s*on\s*CZK\s*[\d,.]+)?|[\d,.]+\s*%\s*off)', page_content, re.IGNORECASE)
        
        if match:
            coupon_detail = match.group(0).strip()
            print(f"✨ Deep Scan found: {coupon_detail}")
        
        page.close()
        return coupon_detail
    except Exception as e:
        print(f"⚠️ Could not verify product page: {e}")
        return "Error reading coupons"

def search_aliexpress(product, min_price, filter_welcome):
    """Scans the search results page using dynamic scrolling."""
    print(f"\n🔍 Scanning search results for: {product}...")
    try:
        p = sync_playwright().start()
        # Use persistent context to keep the AliExpress login session
        context = p.chromium.launch_persistent_context(
            './user_data',
            headless=True,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
        )
        page = context.pages[0]
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        url = f"https://www.aliexpress.com/wholesale?SearchText={product.replace(' ', '+')}&gl=CZ&cur=CZK"
        page.goto(url)
        
        try:
            page.wait_for_selector('div[class*="item"], div[class*="product"]', timeout=15000)
        except:
            print("⚠️ Page taking a long time to load...")

        # Human-like scrolling to trigger 'Super Deals' loading
        for _ in range(3):
            page.mouse.wheel(0, 800)
            time.sleep(1.5)

        items = page.query_selector_all('div[class*="list--item"], div[class*="search-card"], a[href*="/item/"], div[class*="product"]')
        
        best_price = float('inf')
        best_link = ""
        coupon_text = "No coupons"
        keywords = product.lower().split()

        for item in items:
            try:
                raw_text = item.inner_text()
                if not raw_text or "CZK" not in raw_text: continue
                
                text_lower = raw_text.lower()
                
                # Filters
                is_welcome = any(x in text_lower for x in ["welcome deal", "new shopper", "first order"])
                if filter_welcome and is_welcome: continue
                
                if not all(word in text_lower for word in keywords): continue
                
                link = item.get_attribute('href')
                if not link:
                    anchor = item.query_selector('a')
                    link = anchor.get_attribute('href') if anchor else None
                
                if not link or "item/" not in link: continue
                if not link.startswith('http'): link = 'https:' + link

                price_match = re.search(r'CZK\s?([\d,.]+)', raw_text)
                if price_match:
                    clean_price = float(price_match.group(1).replace(',', ''))
                    
                    if min_price < clean_price < best_price:
                        best_price = clean_price
                        best_link = link
                        # Initial coupon attempt from search page
                        match_c = re.search(r'([^\n]*?(?:CZK\s*[\d,.]+|[\d,.]+\s*%)\s*off[^\n]*)', raw_text, re.IGNORECASE)
                        coupon_text = " ".join(match_c.group(1).split()) if match_c else "No coupons"
            except:
                continue

        # Return the data AND the context/playwright objects so we can keep the session open for verification
        return best_price, best_link, coupon_text, context, p
            
    except Exception as e:
        print(f"❌ Search Error: {e}")
        return float('inf'), "", "", None, None

if __name__ == "__main__":
    args = get_arguments()
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("CHAT_ID")

    price_record = args.target if args.target else float('inf')
    
    print(f"--- Tracker Started ---")
    print(f"Product: {args.product} | Initial Record: {price_record} CZK")

    while True:
        current_p, current_l, current_c, ctx, pw = search_aliexpress(args.product, args.min, args.filter_welcome)
        
        if current_p < price_record and current_p != float('inf'):
            deep_coupon = verify_product_page(ctx, current_l)
            final_coupon = deep_coupon if "No coupons" not in deep_coupon else current_c

            # 🧮 CALCULATE NET PRICE
            net_price = current_p
            discount_info = ""
            
            try:
                # 1. Try to find a CZK discount (e.g., "CZK 1,000 off")
                czk_match = re.search(r'CZK\s*([\d,.]+)\s*off', final_coupon, re.IGNORECASE)
                # 2. Try to find a percentage discount (e.g., "5% off")
                pct_match = re.search(r'([\d,.]+)\s*%\s*off', final_coupon, re.IGNORECASE)
                
                if czk_match:
                    discount_val = float(czk_match.group(1).replace(',', ''))
                    net_price = current_p - discount_val
                    discount_info = f" (Saved {discount_val} CZK)"
                elif pct_match:
                    pct_val = float(pct_match.group(1).replace(',', ''))
                    net_price = current_p * (1 - (pct_val / 100))
                    discount_info = f" ({pct_val}% off applied)"
            except Exception as e:
                print(f"⚠️ Calculation error: {e}")

            print(f"🎯 NEW RECORD: {current_p} CZK (Net: {net_price:.2f})")
            
            # 📱 TELEGRAM MESSAGE
            msg = f"✅ PRICE ALERT!\n📦 {args.product}\n"
            msg += f"💰 List Price: {current_p} CZK\n"
            
            if net_price < current_p:
                msg += f"🔥 NET PRICE: {net_price:.2f} CZK{discount_info}\n"
            
            if not args.filter_welcome:
                msg += "🛍️ (Includes Welcome Deals)\n"
            
            msg += f"🎟️ Coupon: {final_coupon}\n🔗 {current_l}"
            
            send_telegram_msg(token, chat_id, msg)
            price_record = current_p
        else:
            print(f"Best found: {current_p} CZK. No improvement.")

        if ctx: ctx.close()
        if pw: pw.stop()
            
        print(f"Sleeping for {args.interval} seconds...")
        time.sleep(args.interval)