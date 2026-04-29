import time
import random
import re
import requests
import os
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

print("--- DEBUG: Bot CazaGangas CZK ---")

# --- CONFIGURACIÓN ---
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
PRODUCTO_A_BUSCAR = "Lenovo Y700 Snapdragon"

# 🛒 CONFIGURACIÓN DE FILTROS
PRECIO_MINIMO_REAL = 4000  # CZK
INTERVALO_REVISION = 3600  # 1 hora
FILTRAR_WELCOME_DEAL = False  # <--- CAMBIA A True si quieres ignorarlos, False para verlos

def enviar_telegram(mensaje):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, json={"chat_id": CHAT_ID, "text": mensaje}, timeout=10)
        print("--- Telegram: Notificación enviada ---")
    except:
        print("--- Telegram: Error al enviar ---")

def buscar_en_aliexpress():
    print(f"\n🔍 Buscando {PRODUCTO_A_BUSCAR}...")
    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                './user_data',
                headless=True, # Ponlo en False si necesitas entrar a mano otra vez
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
            )
            page = context.pages[0]
            page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            url = f"https://www.aliexpress.com/wholesale?SearchText={PRODUCTO_A_BUSCAR.replace(' ', '+')}&gl=CZ&cur=CZK"
            page.goto(url)
            
            time.sleep(8) 

            items = page.query_selector_all('div[class*="list--item"], a[href*="/item/"]')
            
            mejor_p = float('inf')
            mejor_l = ""
            cupon_encontrado = "No detectado"

            keywords = PRODUCTO_A_BUSCAR.lower().split()

            for item in items[:15]:
                try:
                    texto_completo = item.inner_text()
                    texto_lower = texto_completo.lower()

                    # --- LÓGICA DEL INTERRUPTOR ---
                    es_welcome = "welcome deal" in texto_lower or "new shopper" in texto_lower
                    if FILTRAR_WELCOME_DEAL and es_welcome:
                        print("Ignorando Welcome Deal por configuración.")
                        continue
                    
                    # Filtro de nombre
                    if not all(word in texto_lower for word in keywords):
                        continue
                    
                    link = item.get_attribute('href')
                    if not link or "item/" not in link: continue
                    if not link.startswith('http'): link = 'https:' + link

                    # Extracción de precio
                    match = re.search(r'CZK\s?([\d,.]+)', texto_completo)
                    if match:
                        precio_raw = match.group(1)
                        p_limpio = float(precio_raw.replace(',', ''))
                        
                        if PRECIO_MINIMO_REAL < p_limpio < mejor_p:
                            mejor_p = p_limpio
                            mejor_l = link
                            
                            # Buscar cupones en el texto
                            match_cupon = re.search(r'CZK\s?[\d,.]+\s?off\s?on\s?CZK\s?[\d,.]+', texto_completo)
                            if match_cupon:
                                cupon_encontrado = match_cupon.group(0)

                except:
                    continue

            context.close()
            return mejor_p, mejor_l, cupon_encontrado
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return float('inf'), "", ""

# --- MOTOR ---
if __name__ == "__main__":
    precio_record = float('inf')
    while True:
        actual_precio, actual_link, actual_cupon = buscar_en_aliexpress()
        
        if actual_precio < precio_record and actual_precio != float('inf'):
            print(f"🎯 ¡OFERTA! {actual_precio} CZK")
            mensaje = (
                f"✅ ¡OFERTA ENCONTRADA!\n"
                f"📦 {PRODUCTO_A_BUSCAR}\n"
                f"💰 Precio: {actual_precio} CZK\n"
                f"🎟️ Cupón: {actual_cupon}\n"
                f"🔗 {actual_link}"
            )
            enviar_telegram(mensaje)
            precio_record = actual_precio
        
        time.sleep(INTERVALO_REVISION)