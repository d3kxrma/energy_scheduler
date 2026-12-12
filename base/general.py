import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from base.pg_db import PGDB
from settings.config import Config


class General:
    def __init__(self, logger_name:str, backups:int=10):
        
        self.logger = logging.getLogger(logger_name)
        if not self.logger.handlers:
            formatter = logging.Formatter('%(asctime)s # %(filename)s # %(funcName)s(%(lineno)d) # %(levelname)s # %(message)s')

            file_handler = RotatingFileHandler(os.path.join(os.getcwd(), 'logs', f'{logger_name}.log'), encoding='utf-8', maxBytes=10*1024*1024, backupCount=backups)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
            
            handler = logging.StreamHandler()
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            
            self.logger.setLevel(logging.INFO)
        
        self.config = Config()
        
        self.pgdb = PGDB(logger=self.logger)
        
    async def async_setup(self):
        self.logger.info("Initializing async setup...")
        await PGDB.init_pool(
            host=self.config.pg_host, 
            port=self.config.pg_port, 
            user=self.config.pg_user, 
            password=self.config.pg_password, 
            database=self.config.pg_database
        )
        self.logger.info("Database pool setup complete.")
        