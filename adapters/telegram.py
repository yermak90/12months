from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters
from telegram.error import NetworkError, TimedOut
import logging
import time

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class TelegramAdapter:
    def __init__(self, agent, token: str):
        self.agent = agent
        self.token = token
        
        # Создаем приложение с настройками для обработки сетевых ошибок
        self.app = (ApplicationBuilder()
                   .token(token)
                   .connect_timeout(30)
                   .read_timeout(30)
                   .write_timeout(30)
                   .pool_timeout(30)
                   .build())
        
        # Register handlers
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.on_text))
    
    async def start(self, update: Update, context):
        try:
            msg = self.agent.reply(update.effective_chat.id, "/start", is_start=True)
            await update.message.reply_text(msg)
        except Exception as e:
            logger.error(f"Error in start handler: {e}")
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
    
    async def on_text(self, update: Update, context):
        try:
            user_message = update.message.text or ""
            chat_id = update.effective_chat.id
            logger.info(f"Received message from chat {chat_id}: '{user_message}'")
            
            msg = self.agent.reply(chat_id, user_message)
            logger.info(f"Sending response to chat {chat_id}: '{msg}'")
            await update.message.reply_text(msg)
        except Exception as e:
            logger.error(f"Error in text handler: {e}")
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
    
    def run(self):
        print("🤖 Bot is running...")
        max_retries = 5
        retry_delay = 10
        
        for attempt in range(max_retries):
            try:
                self.app.run_polling(
                    drop_pending_updates=True,
                    allowed_updates=["message"]
                )
                break
            except (NetworkError, TimedOut) as e:
                logger.warning(f"Network error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    logger.error("Max retries reached. Bot stopped.")
                    raise
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                raise