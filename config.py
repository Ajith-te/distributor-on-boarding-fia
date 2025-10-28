import os

from pymongo import MongoClient
from dotenv import load_dotenv
import redis

load_dotenv()

# List of required environment variables
required_env_vars = ['DS_MONGO_URI', 'DS_AWS_ACCESS_KEY_ID', 'DS_AWS_SECRET_ACCESS_KEY', 'DS_S3_BUCKET_NAME', 'FINVESTA_BASE_URL', 'MONGO_DB_NAME', 
                     'CIPHER_KEY', 'CIPHER_IV', 'DS_REDIS_URL', 'DS_REDIS_PORT', 'DS_REDIS_DB', 'DS_BASE_URL', 'DS_USER_NAME', 'DS_PASSWORD', 'DS_SENDER_ID']

# Check all required environment variables
for var in required_env_vars:
    if os.getenv(var) is None:
        raise ValueError(f"No value found for environment variable '{var}'")

# MongoDB's  connection string
client = MongoClient(os.getenv('DS_MONGO_URI'))
MONGO_DB_NAME = os.getenv('MONGO_DB_NAME')
mongodb = client[MONGO_DB_NAME]


# mongodb collection's
DISTRIBUTOR = mongodb['distributor_users'] 
TERRITORY_MANAGER = mongodb["Territory_Manager"]
DISTRIBUTOR_DETAILS = mongodb['distributor_users_details'] 
DISTRIBUTOR_FILE = mongodb['distributor_users_files']
FINVESTA_USERS = mongodb['finvesta_users'] 
FINVESTA_USERS_DETAILS = mongodb['finvesta_users_details']

AWS_ACCESS_KEY = os.getenv("DS_AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY = os.getenv("DS_AWS_SECRET_ACCESS_KEY")
S3_BUCKET_NAME = os.getenv("DS_S3_BUCKET_NAME")
FINVESTA_BASE_URL = os.getenv("FINVESTA_BASE_URL")

DS_AES_SECRET_KEY = os.getenv('DS_AES_SECRET_KEY')
VIDEO_KYC_FIA = os.getenv('VIDEO_KYC_FIA')
REDIS_URL = os.environ.get("DS_REDIS_URL")
REDIS_PORT = os.environ.get("DS_REDIS_PORT")
REDIS_DB = os.environ.get("DS_REDIS_DB")
BASE_URL = os.getenv("DS_BASE_URL")
USERNAME = os.getenv("DS_USER_NAME")
PASSWORD = os.getenv("DS_PASSWORD")
SENDER_ID = os.getenv("DS_SENDER_ID")


REDIS_CLIENT = redis.Redis(host=REDIS_URL, port=REDIS_PORT, db=REDIS_DB)


POSTGRESQL_LOG_USERNAME = os.environ.get('POSTGRESQL_LOG_USERNAME')
POSTGRESQL_LOG_PASSWORD = os.environ.get('POSTGRESQL_LOG_PASSWORD')
POSTGRESQL_LOG_HOST     = os.environ.get('POSTGRESQL_LOG_HOST')
POSTGRESQL_LOG_PORT     = os.environ.get('POSTGRESQL_LOG_PORT')
POSTGRESQL_LOG_DATABASE = os.environ.get('POSTGRESQL_LOG_DATABASE')
