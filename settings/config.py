import os

from dotenv import load_dotenv

load_dotenv()

class Config:
    def __init__(self):
        self.queues = os.getenv("QUEUES").split(";")
        
        self.bot_token = os.getenv("BOT_TOKEN")
        
        self.pg_host = os.getenv("PG_HOST")
        self.pg_port = os.getenv("PG_PORT")
        self.pg_user = os.getenv("PG_USER")
        self.pg_password = os.getenv("PG_PASSWORD")
        self.pg_database = os.getenv("PG_DATABASE")
        
        self.proxy = os.getenv("PROXY")
        self.proxy = None if self.proxy == "None" else self.proxy
        
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        
        self.prompt = self.read_prompt_from_file(os.getenv("PROMPT_PATH"))
        
    def read_prompt_from_file(self, file_path: str) -> str:
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        except FileNotFoundError:
            raise FileNotFoundError(f"Prompt file not found: {file_path}")