from typing import List, Dict, Any
import gspread
from google.oauth2.service_account import Credentials

class SheetsClient:
    def __init__(self, credentials_path: str, spreadsheet_id: str):
        self.spreadsheet_id = spreadsheet_id
        scopes = ['https://www.googleapis.com/auth/spreadsheets.readonly']
        creds = Credentials.from_service_account_file(credentials_path, scopes=scopes)
        self.client = gspread.authorize(creds)
        
        # Доступные категории товаров (листы)
        self.category_sheets = {
            "краски": "Краски",
            "клей": "Клей", 
            "цемент": "Цемент",
            "плитка": "Плитка",
            "грунтовка": "Грунтовка"
        }
    
    def search(self, range_name: str, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search products in Google Sheets"""
        try:
            sheet = self.client.open_by_key(self.spreadsheet_id)
            
            # Определяем, в каких листах искать
            search_sheets = []
            
            if "category" in query and query["category"] != "*":
                # Ищем в конкретной категории
                category_lower = query["category"].lower()
                if category_lower in self.category_sheets:
                    search_sheets = [self.category_sheets[category_lower]]
                else:
                    # Пробуем найти по точному названию
                    for sheet_name in self.category_sheets.values():
                        if sheet_name.lower() == category_lower:
                            search_sheets = [sheet_name]
                            break
            else:
                # Ищем во всех категориях
                search_sheets = list(self.category_sheets.values())
            
            # Если не нашли подходящие листы, используем указанный в range_name
            if not search_sheets:
                sheet_name = range_name.split("!")[0]
                search_sheets = [sheet_name]
            
            results = []
            
            for sheet_name in search_sheets:
                try:
                    worksheet = sheet.worksheet(sheet_name)
                    records = worksheet.get_all_records()
                    
                    for record in records:
                        # Simple filtering logic
                        match = True
                        
                        if "category" in query and query["category"] != "*":
                            if record.get("Category", "").lower() != query["category"].lower():
                                match = False
                        
                        if "name" in query:
                            if query["name"].lower() not in record.get("Name", "").lower():
                                match = False
                        
                        if "max_price" in query:
                            if record.get("Price", 0) > query["max_price"]:
                                match = False
                        
                        if match:
                            results.append(record)
                            
                except Exception as sheet_error:
                    print(f"Error accessing sheet '{sheet_name}': {sheet_error}")
                    continue
            
            return results
            
        except Exception as e:
            print(f"Sheets search error: {e}")
            return []


class KnowledgeBase:
    def __init__(self, index_path: str):
        self.index_path = index_path
        # Simplified - in production use Chroma/FAISS
        self.documents = []
    
    def search(self, query: str, k: int = 3) -> List[Dict[str, str]]:
        """Search knowledge base (simplified version)"""
        # In production: vector similarity search
        results = []
        query_lower = query.lower()
        
        for doc in self.documents:
            if any(word in doc["text"].lower() for word in query_lower.split()):
                results.append({
                    "chunk": doc["text"][:500],
                    "source": doc["source"]
                })
        
        return results[:k]
    
    def index_documents(self, docs: List[Dict[str, str]]):
        """Index documents for search"""
        self.documents = docs