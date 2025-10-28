import logging
import os

from logging.handlers import TimedRotatingFileHandler
from flask import Flask, request
from distributor.db_logging import database_logging

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
formatter = logging.Formatter('%(asctime)s --- {%(pathname)s:%(lineno)d} --- %(levelname)s --- %(message)s')
log_file = "distributor_logs/DS.logs"
log_dir = os.path.dirname(log_file)
 
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
    
file_handler = TimedRotatingFileHandler(log_file, when="D", interval=1, backupCount=5)
file_handler.setFormatter(formatter)
app.logger.addHandler(file_handler)


def log_data(message, event_type, log_level, additional_context=None):

    browser_info = request.headers.get('User-Agent')
    ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)

    log_message = (f"message: {message}  --- Event: {event_type} --- browser_info: {browser_info}"
                   f" --- ip_address: {ip_address} --- {additional_context}")
    
    database_logging(message, event_type, additional_context)
    app.logger.log(log_level, log_message, stacklevel=2)

