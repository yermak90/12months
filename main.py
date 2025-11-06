def main():
    from config import Config
    from state.store import Store
    from agent.rag import SheetsClient, KnowledgeBase
    from agent.engine import Agent
    from adapters.telegram import TelegramAdapter
    
    # Initialize components
    config = Config()
    store = Store(config.DB_PATH)
    
    # Initialize data sources
    sheets_client = None
    if config.SHEETS_CREDENTIALS_PATH and config.SHEETS_SPREADSHEET_ID:
        try:
            sheets_client = SheetsClient(
                config.SHEETS_CREDENTIALS_PATH,
                config.SHEETS_SPREADSHEET_ID
            )
        except Exception as e:
            print(f"Warning: Sheets not configured: {e}")
    
    kb_client = KnowledgeBase(config.VECTOR_DB_PATH)
    
    # Initialize agent
    agent = Agent(store, config.DOMAIN_PACK, sheets_client, kb_client, config)
    
    # Start Telegram bot
    bot = TelegramAdapter(agent, config.TELEGRAM_TOKEN)
    bot.run()

if __name__ == "__main__":
    main()