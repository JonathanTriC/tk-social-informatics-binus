import re
import time
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

def preprocess_text(text, stemmer, stop_words):
    text = text.lower()
    text = re.sub(r'[^a-zA-Z\s]', '', text)
    tokens = word_tokenize(text)
    filtered_tokens = [token for token in tokens if token not in stop_words]
    stemmed_tokens = [stemmer.stem(token) for token in filtered_tokens]
    return stemmed_tokens

def analyze_sentiment(tokens):
    positive_words = ['bagus', 'cepat', 'puas', 'baik', 'rekomendasi', 'ori', 'asli', 'bantu', 'ramah', 'aman']
    negative_words = ['kecewa', 'rusak', 'jelek', 'lambat', 'masalah', 'buruk', 'lama', 'kurang']
    score = 0
    for token in tokens:
        if token in positive_words:
            score += 1
        elif token in negative_words:
            score -= 1
    if score > 0: return "Positif 👍"
    elif score < 0: return "Negatif 👎"
    else: return "Netral 😐"

def scrape_tokopedia_reviews(url):
    print("\nMemulai browser dan membuka URL...")
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    options.add_argument('--log-level=3')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    driver = None
    try:
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.get(url)
        
        print("Menunggu halaman memuat...")
        time.sleep(5)
        
        # Scroll ke bagian review
        print("Mencari bagian review...")
        try:
            # Coba scroll ke elemen review
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(3)
            
            # Tunggu elemen review muncul
            wait = WebDriverWait(driver, 15)
            wait.until(EC.presence_of_element_located((By.ID, "pdp_comp-review")))
            print("Bagian review ditemukan!")
            
            # Scroll lagi untuk memastikan konten dimuat
            driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(3)
            
        except Exception as e:
            print(f"Peringatan saat mencari review section: {e}")
        
        # Ambil page source
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Debugging: Simpan HTML untuk analisis
        print("\n[DEBUG] Menyimpan HTML untuk debugging...")
        with open('tokopedia_page_debug.html', 'w', encoding='utf-8') as f:
            f.write(soup.prettify())
        print("[DEBUG] HTML disimpan ke 'tokopedia_page_debug.html'")
        
    finally:
        if driver:
            driver.quit()
    
    reviews = []
    
    # Strategi 1: Cari dengan data-testid
    print("\n[Strategi 1] Mencari dengan data-testid='lblItemUlasan'...")
    review_elements = soup.find_all('span', {'data-testid': 'lblItemUlasan'})
    if review_elements:
        reviews = [elem.get_text(strip=True) for elem in review_elements]
        print(f"✓ Ditemukan {len(reviews)} ulasan")
        return reviews
    
    # Strategi 2: Cari di dalam kontainer review
    print("[Strategi 2] Mencari dalam kontainer pdp_comp-review...")
    main_container = soup.find('div', {'id': 'pdp_comp-review'})
    if main_container:
        # Coba berbagai selector
        possible_selectors = [
            ('span', {'data-testid': 'lblItemUlasan'}),
            ('div', {'class': re.compile(r'.*review.*text.*', re.I)}),
            ('p', {'class': re.compile(r'.*review.*', re.I)}),
            ('span', {'class': re.compile(r'.*review.*content.*', re.I)}),
        ]
        
        for tag, attrs in possible_selectors:
            elements = main_container.find_all(tag, attrs)
            if elements:
                reviews = [elem.get_text(strip=True) for elem in elements if len(elem.get_text(strip=True)) > 20]
                if reviews:
                    print(f"✓ Ditemukan {len(reviews)} ulasan dengan selector {tag} {attrs}")
                    return reviews
    
    # Strategi 3: Cari semua teks yang panjang dalam review section
    print("[Strategi 3] Mencari teks panjang dalam review section...")
    if main_container:
        all_text_elements = main_container.find_all(['p', 'span', 'div'])
        for elem in all_text_elements:
            text = elem.get_text(strip=True)
            # Filter: teks harus cukup panjang dan tampak seperti ulasan
            if 50 < len(text) < 1000 and not text.startswith('http'):
                reviews.append(text)
        
        if reviews:
            # Deduplikasi
            reviews = list(dict.fromkeys(reviews))
            print(f"✓ Ditemukan {len(reviews)} kandidat ulasan")
            return reviews[:20]  # Batasi 20 ulasan pertama
    
    print("\n✗ Tidak ada ulasan ditemukan dengan semua strategi")
    print("Silakan periksa file 'tokopedia_page_debug.html' untuk analisis manual")
    
    return reviews

# Program Utama
if __name__ == "__main__":
    product_url = ""
    while not product_url:
        product_url = input("Silakan masukkan URL produk Tokopedia: ").strip()
        if not product_url:
            print("URL tidak boleh kosong. Silakan coba lagi.")
    
    print("\n" + "="*60)
    print("ANALISIS SENTIMEN ULASAN PRODUK TOKOPEDIA")
    print("="*60)
    print(f"URL Target: {product_url}\n")
    
    factory = StemmerFactory()
    stemmer = factory.create_stemmer()
    stop_words = set(stopwords.words('indonesian'))
    custom_stopwords = {'dgn', 'yg', 'ga', 'gak', 'nya', 'sih', 'deh', 'kak', 'gan', 'tokopedia', 'seller', 'produk'}
    stop_words.update(custom_stopwords)

    scraped_reviews = scrape_tokopedia_reviews(product_url)
    
    if scraped_reviews:
        print(f"\n{'='*60}")
        print(f"BERHASIL MENGAMBIL {len(scraped_reviews)} ULASAN")
        print(f"{'='*60}\n")
        
        sentiment_count = {"Positif 👍": 0, "Negatif 👎": 0, "Netral 😐": 0}
        
        for i, review in enumerate(scraped_reviews, 1):
            processed_tokens = preprocess_text(review, stemmer, stop_words)
            sentiment = analyze_sentiment(processed_tokens)
            sentiment_count[sentiment] += 1
            
            print(f"\n{'─'*60}")
            print(f"ULASAN #{i}")
            print(f"{'─'*60}")
            print(f"Teks:\n{review[:200]}{'...' if len(review) > 200 else ''}")
            print(f"\nSentimen: {sentiment}")
        
        print(f"\n{'='*60}")
        print("RINGKASAN SENTIMEN")
        print(f"{'='*60}")
        for sentiment, count in sentiment_count.items():
            percentage = (count / len(scraped_reviews)) * 100
            print(f"{sentiment}: {count} ulasan ({percentage:.1f}%)")
        print(f"{'='*60}")
        print("ANALISIS SELESAI")
        print(f"{'='*60}\n")
    else:
        print("\n" + "!"*60)
        print("TIDAK ADA ULASAN YANG BERHASIL DIAMBIL")
        print("!"*60)
        print("\nSaran:")
        print("1. Periksa file 'tokopedia_page_debug.html'")
        print("2. Pastikan produk memiliki ulasan")
        print("3. Coba URL produk yang berbeda")
        print("4. Tokopedia mungkin menggunakan struktur HTML baru")
        print("!"*60 + "\n")