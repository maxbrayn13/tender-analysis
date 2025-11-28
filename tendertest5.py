import requests
from bs4 import BeautifulSoup
import re
import time
import os
from urllib.parse import urljoin
import pdfplumber
from dataclasses import dataclass
from typing import List, Optional
import json

@dataclass
class Lot:
    lot_number: str
    announce_id: str
    lot_url: str
    name: str
    price_per_unit: float
    quantity: int
    total_price: float
    unit: str
    customer: str
    
@dataclass
class TenderAnalysis:
    lot: Lot
    market_price: Optional[float]
    profit_margin: Optional[float]
    recommendation: str

class GoszakupParser:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.base_url = 'https://goszakup.gov.kz'
        
    def get_lot_list(self, page=1, max_pages=2):
        """Получить список лотов"""
        all_lots = []
        
        for page_num in range(1, max_pages + 1):
            url = f'{self.base_url}/ru/search/lots?count_record=50&page={page_num}'
            print(f"\n📄 Загружаю страницу {page_num}: {url}")
            
            try:
                response = self.session.get(url)
                response.raise_for_status()
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Найти все строки с лотами
                rows = soup.select('#search-result tbody tr')
                print(f"Найдено строк на странице: {len(rows)}")
                
                for row in rows:
                    try:
                        cells = row.find_all('td')
                        if len(cells) < 3:
                            continue
                        
                        # Номер лота
                        lot_number_elem = cells[0].find('strong')
                        if not lot_number_elem:
                            continue
                            
                        lot_number = lot_number_elem.text.strip()
                        
                        # Ссылка на объявление
                        announce_link = cells[1].find('a')
                        if not announce_link:
                            continue
                            
                        announce_url = announce_link.get('href')
                        announce_id = None
                        if announce_url:
                            parts = announce_url.split('/')
                            if len(parts) >= 5:
                                announce_id = parts[4]
                        
                        # Название лота
                        lot_link = cells[2].find('a')
                        lot_name = lot_link.text.strip() if lot_link else ""
                        lot_url = lot_link.get('href') if lot_link else ""
                        
                        if announce_id:
                            all_lots.append({
                                'lot_number': lot_number,
                                'announce_id': announce_id,
                                'announce_url': urljoin(self.base_url, announce_url),
                                'lot_name': lot_name,
                                'lot_url': urljoin(self.base_url, lot_url) if lot_url else ""
                            })
                        
                    except Exception as e:
                        print(f"⚠️ Ошибка обработки строки: {e}")
                        continue
                
                time.sleep(2)
                
            except Exception as e:
                print(f"❌ Ошибка загрузки страницы {page_num}: {e}")
                
        print(f"\n✅ Всего найдено лотов: {len(all_lots)}")
        return all_lots
    
    def get_lot_details(self, announce_id):
        """Получить детальную информацию о лотах в объявлении"""
        url = f'{self.base_url}/ru/announce/index/{announce_id}?tab=lots'
        print(f"\n🔍 Анализирую объявление: {announce_id}")
        print(f"   URL: {url}")
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            lots = []
            
            # Найти таблицу с лотами
            table = soup.find('table', class_='table-bordered')
            
            if not table:
                print("⚠️ Таблица с лотами не найдена")
                return []
            
            rows = table.find('tbody').find_all('tr') if table.find('tbody') else table.find_all('tr')[1:]
            
            print(f"   Найдено строк в таблице: {len(rows)}")
            
            for idx, row in enumerate(rows, 1):
                try:
                    cells = row.find_all('td')
                    
                    # Пропустить заголовок
                    if cells[0].find('th'):
                        continue
                    
                    if len(cells) < 9:
                        print(f"   ⚠️ Строка {idx}: недостаточно ячеек ({len(cells)})")
                        continue
                    
                    # Номер лота - cells[1]
                    lot_number_elem = cells[1].find('a')
                    if not lot_number_elem:
                        print(f"   ⚠️ Строка {idx}: номер лота не найден")
                        continue
                    
                    lot_number = lot_number_elem.text.strip()
                    lot_url = f"{self.base_url}/ru/announce/index/{announce_id}?tab=lots"
                    
                    # Заказчик - cells[2]
                    customer = cells[2].text.strip()
                    
                    # Наименование - cells[3]
                    name = cells[3].text.strip()
                    
                    # Цена за ед. - cells[5]
                    price_text = cells[5].text.strip().replace(' ', '').replace(',', '.')
                    try:
                        price_per_unit = float(price_text) if price_text else 0
                    except ValueError:
                        print(f"   ⚠️ Строка {idx}: невалидная цена '{price_text}'")
                        price_per_unit = 0
                    
                    # Количество - cells[6]
                    qty_cell = cells[6]
                    qty_text = qty_cell.text.strip()
                    
                    quantity = 0
                    numbers = re.findall(r'\d+', qty_text.replace(' ', ''))
                    if numbers:
                        try:
                            quantity = int(numbers[0])
                        except:
                            pass
                    
                    # Единица измерения - cells[7]
                    unit = cells[7].text.strip()
                    
                    # Плановая сумма - cells[8]
                    total_text = cells[8].text.strip().replace(' ', '').replace(',', '.')
                    try:
                        total_price = float(total_text) if total_text else 0
                    except ValueError:
                        print(f"   ⚠️ Строка {idx}: невалидная сумма '{total_text}'")
                        total_price = 0
                    
                    lot = Lot(
                        lot_number=lot_number,
                        announce_id=announce_id,
                        lot_url=lot_url,
                        name=name,
                        price_per_unit=price_per_unit,
                        quantity=quantity,
                        total_price=total_price,
                        unit=unit,
                        customer=customer
                    )
                    
                    lots.append(lot)
                    print(f"   ✅ Лот {idx}: {name[:50]}...")
                    print(f"      💰 {price_per_unit:,.2f} тг x {quantity} {unit}")
                    
                except Exception as e:
                    print(f"   ❌ Ошибка обработки строки {idx}: {e}")
                    continue
            
            print(f"✅ Найдено {len(lots)} лотов в объявлении")
            return lots
            
        except Exception as e:
            print(f"❌ Ошибка получения деталей: {e}")
            return []
    
    def download_tech_spec(self, announce_id, save_dir='tech_specs'):
        """Скачать техническую спецификацию"""
        print(f"\n📄 Скачиваю техспецификацию для объявления {announce_id}")
        
        # Получаем страницу с документами
        url = f'{self.base_url}/ru/announce/index/{announce_id}?tab=documents'
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            os.makedirs(save_dir, exist_ok=True)
            
            # Найти кнопку "Перейти" для технической спецификации
            tech_spec_row = None
            rows = soup.select('table tr')
            
            for row in rows:
                if 'Техническая спецификация' in row.text:
                    tech_spec_row = row
                    break
            
            if not tech_spec_row:
                print("⚠️ Техническая спецификация не найдена")
                return None
            
            # Получить doc_type из кнопки
            button = tech_spec_row.select_one('button[onclick*="actionModalShowFiles"]')
            if not button:
                print("⚠️ Кнопка загрузки не найдена")
                return None
            
            onclick = button.get('onclick', '')
            match = re.search(r'actionModalShowFiles\((\d+),(\d+)\)', onclick)
            if not match:
                print("⚠️ Не удалось извлечь параметры")
                return None
            
            doc_type = match.group(2)
            print(f"   📋 Doc type: {doc_type}")
            
            # Запросить список файлов через AJAX
            files_url = f'{self.base_url}/ru/announce/ajax_load_docs/{announce_id}'
            print(f"   🔄 Запрашиваю: {files_url}")
            
            files_response = self.session.post(
                files_url,
                data={'doc_type': doc_type},
                headers={
                    'X-Requested-With': 'XMLHttpRequest',
                    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                    'Referer': url
                }
            )
            
            if files_response.status_code != 200:
                print(f"⚠️ Ошибка AJAX запроса: {files_response.status_code}")
                print(f"   Response: {files_response.text[:200]}")
                return None
            
            # Парсим ответ
            files_soup = BeautifulSoup(files_response.text, 'html.parser')
            
            # Ищем ссылки на PDF
            pdf_links = files_soup.select('a[href*=".pdf"]')
            
            if not pdf_links:
                # Возможно файлы в другом формате
                all_links = files_soup.find_all('a', href=True)
                print(f"   🔍 Найдено ссылок: {len(all_links)}")
                for link in all_links[:5]:
                    print(f"      - {link.get('href')}")
                return None
            
            print(f"   📥 Найдено PDF файлов: {len(pdf_links)}")
            
            downloaded_files = []
            for link in pdf_links:
                pdf_url = link.get('href')
                if not pdf_url.startswith('http'):
                    pdf_url = urljoin(self.base_url, pdf_url)
                
                filename = f"techspec_{announce_id}_{len(downloaded_files)+1}.pdf"
                filepath = os.path.join(save_dir, filename)
                
                print(f"   💾 Скачиваю: {pdf_url}")
                
                try:
                    pdf_response = self.session.get(pdf_url, timeout=30)
                    pdf_response.raise_for_status()
                    
                    with open(filepath, 'wb') as f:
                        f.write(pdf_response.content)
                    
                    downloaded_files.append(filepath)
                    print(f"   ✅ Сохранено: {filepath} ({len(pdf_response.content)} bytes)")
                    
                except Exception as e:
                    print(f"   ❌ Ошибка скачивания: {e}")
            
            return downloaded_files if downloaded_files else None
            
        except Exception as e:
            print(f"❌ Ошибка: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def extract_text_from_pdf(self, pdf_path):
        """Извлечь текст из PDF"""
        try:
            print(f"   📖 Читаю PDF: {pdf_path}")
            with pdfplumber.open(pdf_path) as pdf:
                text = ""
                for page_num, page in enumerate(pdf.pages, 1):
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                
                print(f"   ✅ Извлечено {len(text)} символов из {len(pdf.pages)} страниц")
                # Показать первые 500 символов для проверки
                if text:
                    print(f"   📄 Превью текста:\n{text[:500]}...")
                return text
        except Exception as e:
            print(f"   ❌ Ошибка чтения PDF: {e}")
            return ""
    
    def search_market_price(self, product_name, tech_spec_text=""):
        """
        Поиск рыночной цены товара
        TODO: Интегрировать реальные API маркетплейсов
        - Kaspi.kz API
        - Wildberries API  
        - Google Shopping
        """
        print(f"   🔍 Ищу рыночную цену для: '{product_name[:60]}...'")
        
        # Если есть техспек - показываем его содержимое
        if tech_spec_text:
            print(f"   📋 Доступен текст техспецификации ({len(tech_spec_text)} символов)")
            
            # Попытка найти название товара в техспеке
            product_names = re.findall(r'Наименование[:\s]+([^\n]+)', tech_spec_text, re.IGNORECASE)
            if product_names:
                print(f"   🏷️ Найдено в техспеке: {product_names[0]}")
            
            # Попытка найти характеристики
            specs = re.findall(r'Характеристик[аи][:\s]+([^\n]+)', tech_spec_text, re.IGNORECASE)
            if specs:
                print(f"   📊 Характеристики: {specs[0][:100]}")
        
        # ВРЕМЕННАЯ СИМУЛЯЦИЯ - НУЖНО ЗАМЕНИТЬ НА РЕАЛЬНЫЙ ПОИСК!
        import random
        simulated_price = random.uniform(50, 150)
        print(f"   ⚠️ СИМУЛЯЦИЯ рыночной цены: {simulated_price:.2f} тг")
        print(f"   ⚠️ TODO: Интегрировать реальный поиск по маркетплейсам!")
        
        return simulated_price
    
    def analyze_profitability(self, lot: Lot, market_price: Optional[float]):
        """Анализ прибыльности"""
        if not market_price or lot.price_per_unit == 0:
            return TenderAnalysis(
                lot=lot,
                market_price=market_price,
                profit_margin=None,
                recommendation="❓ Недостаточно данных для анализа"
            )
        
        profit_margin = ((lot.price_per_unit - market_price) / market_price) * 100
        
        if profit_margin > 20:
            recommendation = f"✅ ОЧЕНЬ ВЫГОДНО! Маржа: {profit_margin:.1f}%"
        elif profit_margin > 10:
            recommendation = f"👍 ВЫГОДНО! Маржа: {profit_margin:.1f}%"
        elif profit_margin > 0:
            recommendation = f"🆗 Прибыльно. Маржа: {profit_margin:.1f}%"
        else:
            recommendation = f"❌ Невыгодно. Убыток: {abs(profit_margin):.1f}%"
        
        return TenderAnalysis(
            lot=lot,
            market_price=market_price,
            profit_margin=profit_margin,
            recommendation=recommendation
        )

def main():
    parser = GoszakupParser()
    
    print("=" * 80)
    print("🤖 БОТ АНАЛИЗА ГОСУДАРСТВЕННЫХ ЗАКУПОК КАЗАХСТАНА")
    print("=" * 80)
    
    # Получить список лотов
    lot_list = parser.get_lot_list(max_pages=1)
    
    if not lot_list:
        print("❌ Не удалось получить список лотов")
        return
    
    # Анализ каждого объявления
    all_analyses = []
    
    # Группировка по announce_id
    unique_announces = {}
    for item in lot_list:
        announce_id = item['announce_id']
        if announce_id not in unique_announces:
            unique_announces[announce_id] = item
    
    print(f"\n📋 Уникальных объявлений для анализа: {len(unique_announces)}")
    
    # Анализируем первые 3 объявления
    for announce_id, item in list(unique_announces.items())[:3]:
        
        # Получить детали лотов
        lots = parser.get_lot_details(announce_id)
        
        if not lots:
            print(f"⚠️ Пропускаю объявление {announce_id} - нет лотов")
            continue
        
        # Скачать техспецификацию
        pdf_files = parser.download_tech_spec(announce_id)
        
        tech_spec_text = ""
        if pdf_files:
            for pdf_file in pdf_files:
                text = parser.extract_text_from_pdf(pdf_file)
                tech_spec_text += text
        
        # Анализ каждого лота
        for lot in lots[:5]:
            print(f"\n📦 Анализирую: {lot.name[:60]}...")
            print(f"   🔗 Ссылка: {lot.lot_url}")
            print(f"   💰 Цена: {lot.price_per_unit:,.2f} тг x {lot.quantity} {lot.unit}")
            print(f"   💵 Сумма: {lot.total_price:,.2f} тг")
            
            # Поиск рыночной цены С ИСПОЛЬЗОВАНИЕМ ТЕХСПЕКА
            market_price = parser.search_market_price(lot.name, tech_spec_text)
            
            # Анализ прибыльности
            analysis = parser.analyze_profitability(lot, market_price)
            all_analyses.append(analysis)
        
        time.sleep(3)
    
    # Вывод рекомендаций
    print("\n" + "=" * 80)
    print("📊 ИТОГОВЫЕ РЕКОМЕНДАЦИИ")
    print("=" * 80)
    
    profitable = [a for a in all_analyses if a.profit_margin and a.profit_margin > 0]
    profitable.sort(key=lambda x: x.profit_margin, reverse=True)
    
    print(f"\n🎯 Найдено прибыльных тендеров: {len(profitable)}")
    print(f"📉 Убыточных: {len([a for a in all_analyses if a.profit_margin and a.profit_margin < 0])}")
    print(f"❓ Нет данных: {len([a for a in all_analyses if not a.profit_margin])}")
    
    if profitable:
        print("\n" + "=" * 80)
        print("🏆 ТОП-10 САМЫХ ВЫГОДНЫХ ТЕНДЕРОВ")
        print("=" * 80)
        
        for i, analysis in enumerate(profitable[:10], 1):
            print(f"\n{i}. {analysis.recommendation}")
            print(f"   📋 Лот: {analysis.lot.lot_number}")
            print(f"   🔗 Ссылка: {analysis.lot.lot_url}")
            print(f"   📦 Товар: {analysis.lot.name}")
            print(f"   🏢 Заказчик: {analysis.lot.customer[:60]}...")
            print(f"   💰 Цена закупки: {analysis.lot.price_per_unit:,.2f} тг")
            print(f"   🛒 Рыночная цена: {analysis.market_price:,.2f} тг")
            print(f"   📊 Количество: {analysis.lot.quantity} {analysis.lot.unit}")
            print(f"   💵 Общая сумма: {analysis.lot.total_price:,.2f} тг")
            if analysis.profit_margin:
                potential_profit = analysis.lot.total_price * (analysis.profit_margin / 100)
                print(f"   💎 Потенциальная прибыль: {potential_profit:,.2f} тг")
    
    # Сохранить результаты
    results = []
    for analysis in profitable:
        results.append({
            'lot_number': analysis.lot.lot_number,
            'lot_url': analysis.lot.lot_url,
            'announce_id': analysis.lot.announce_id,
            'name': analysis.lot.name,
            'customer': analysis.lot.customer,
            'price_per_unit': analysis.lot.price_per_unit,
            'quantity': analysis.lot.quantity,
            'unit': analysis.lot.unit,
            'total_price': analysis.lot.total_price,
            'market_price': analysis.market_price,
            'profit_margin': analysis.profit_margin,
            'recommendation': analysis.recommendation
        })
    
    with open('tender_analysis.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 Результаты сохранены в tender_analysis.json")
    print(f"\n⚠️ ВАЖНО: Сейчас используется СИМУЛЯЦИЯ цен!")
    print(f"📌 Следующий шаг: интегрировать API Kaspi.kz, Wildberries, Google Shopping")

if __name__ == "__main__":
    main()