from typing import Dict, Any, List
import math

class Tools:
    def __init__(self, sheets_client, kb_client, domain_meta):
        self.sheets = sheets_client
        self.kb = kb_client
        self.meta = domain_meta
    
    def sheets_search(self, payload: Dict) -> List[Dict]:
        """Search product catalog with improved filtering"""
        try:
            results = self.sheets.search(
                self.meta["sources"]["sheets"]["range"],
                payload.get("query", {})
            )
            
            # Фильтруем результаты по доступности если есть информация о складе
            filtered_results = []
            for item in results:
                # Проверяем базовые поля товара
                if item.get("Name") and item.get("Price"):
                    # Добавляем информацию о наличии если доступна
                    stock = item.get("Stock", 0)
                    if isinstance(stock, str):
                        try:
                            stock = int(stock)
                        except ValueError:
                            stock = 0
                    
                    item["Stock"] = stock
                    item["Available"] = stock > 0
                    filtered_results.append(item)
            
            return filtered_results
        except Exception as e:
            print(f"Error in sheets_search: {e}")
            return []
    
    def kb_search(self, payload: Dict) -> List[Dict]:
        """Search knowledge base"""
        try:
            return self.kb.search(
                payload.get("query", ""),
                payload.get("k", 3)
            )
        except Exception as e:
            print(f"Error in kb_search: {e}")
            return []
    
    def calc_paint(self, area_m2: float, coats: int = 2, coverage: float = None) -> Dict:
        """Calculate paint needed"""
        if coverage:
            total_l = area_m2 * coats / coverage
            return {
                "liters": round(total_l, 2),
                "note": "по паспортной норме"
            }
        
        # Fallback from domain config
        fallback = self.meta.get("fallbacks", {}).get("paint_coverage_m2_per_gallon", [32, 37])
        mid = sum(fallback) / 2
        gallons = (area_m2 * coats) / mid
        
        return {
            "liters": round(gallons * 3.785, 2),
            "gallons": round(gallons, 2),
            "note": f"оценка (фолбэк {fallback[0]}-{fallback[1]} м²/гал)"
        }
    
    def calc_adhesive(self, tile_size_mm: int, area_m2: float) -> Dict:
        """Calculate tile adhesive needed"""
        # Trowel size based on tile size
        trowel = 6 if tile_size_mm < 300 else 8 if tile_size_mm < 500 else 10
        
        # Consumption rate
        rate = self.meta.get("fallbacks", {}).get("tile_adhesive_kg_per_m2_mm", 1.2)
        kg_per_m2 = rate * trowel
        
        total_kg = area_m2 * kg_per_m2
        bags_25kg = math.ceil(total_kg / 25)
        
        return {
            "kg": round(total_kg, 1),
            "bags_25kg": bags_25kg,
            "trowel_mm": trowel,
            "note": f"шпатель {trowel}мм, ~{kg_per_m2:.1f} кг/м²"
        }
    
    def check_stock(self, sku: str) -> Dict:
        """Check product availability with enhanced validation"""
        try:
            products = self.sheets_search({"query": {"sku": sku}})
            if not products:
                return {"available": False, "message": "Товар не найден в каталоге"}
            
            product = products[0]
            stock = product.get("Stock", 0)
            
            # Дополнительная проверка статуса товара
            status = product.get("Status", "").lower()
            discontinued = status in ["discontinued", "снят с производства", "не поставляется"]
            
            if discontinued:
                return {
                    "available": False,
                    "message": "Товар снят с производства",
                    "name": product.get("Name"),
                    "status": status
                }
            
            return {
                "available": stock > 0 and not discontinued,
                "quantity": stock,
                "name": product.get("Name"),
                "price": product.get("Price"),
                "status": status or "в наличии" if stock > 0 else "нет в наличии"
            }
        except Exception as e:
            return {"available": False, "message": f"Ошибка проверки наличия: {str(e)}"}
    
    def get_category_products(self, category: str, limit: int = 10) -> List[Dict]:
        """Получить товары по категории с проверкой наличия"""
        try:
            products = self.sheets_search({"query": {"category": category}})
            
            # Фильтруем только доступные товары
            available_products = []
            for product in products:
                if product.get("Available", False) and product.get("Stock", 0) > 0:
                    available_products.append(product)
            
            return available_products[:limit]
        except Exception as e:
            print(f"Error getting category products: {e}")
            return []
    
    def validate_product_recommendation(self, products: List[Dict]) -> Dict:
        """Валидация рекомендаций товаров"""
        if not products:
            return {
                "valid": False,
                "message": "Нет товаров для проверки",
                "available_count": 0
            }
        
        available_products = []
        unavailable_products = []
        
        for product in products:
            sku = product.get("SKU") or product.get("sku")
            if sku:
                stock_info = self.check_stock(sku)
                if stock_info.get("available", False):
                    product.update(stock_info)
                    available_products.append(product)
                else:
                    unavailable_products.append(product)
        
        return {
            "valid": len(available_products) > 0,
            "available_products": available_products,
            "unavailable_products": unavailable_products,
            "available_count": len(available_products),
            "total_count": len(products),
            "message": f"Доступно {len(available_products)} из {len(products)} товаров"
        }