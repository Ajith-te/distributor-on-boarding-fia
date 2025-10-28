import os
import pytz
import boto3
import base64
import secrets
import binascii
import requests

from datetime import datetime, timezone
from botocore.exceptions import NoCredentialsError
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


from config import AWS_ACCESS_KEY, AWS_SECRET_KEY, BASE_URL, PASSWORD, S3_BUCKET_NAME, SENDER_ID, USERNAME

# <---------------------------------------  Helper Function --------------------------------------------------------------->

def add_time():
    ist_timezone = pytz.timezone('Asia/Kolkata')
    return datetime.now(ist_timezone).strftime('%Y-%m-%dT%H:%M:%S%z')

# Upload file s3 bucket
def upload_file_to_s3(file_object):

    try:
        s3 = boto3.client('s3', aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY)
        file_name = f"DistributorDocument_{file_object.filename}"
        s3.upload_fileobj(file_object, S3_BUCKET_NAME, file_name)
        file_url = f"https://{S3_BUCKET_NAME}.s3.amazonaws.com/{file_name}"
        return file_url

    except NoCredentialsError:
        return {"Credentials not available"}

    except Exception as e:
        return {f"Error uploading file to S3: {str(e)}"}

 
KEY = os.getenv("CIPHER_KEY")
IV = os.getenv("CIPHER_IV")
KEY = KEY.encode('utf-8')
IV = IV.encode('utf-8')

def validate_key_size(key):
    if len(key) not in {16, 24, 32}:
        print(len(key))
        raise ValueError("Invalid key size for AES. Must be 16, 24, or 32 bytes.")

validate_key_size(KEY)

def encrypt_data(data):
    
    cipher = Cipher(algorithms.AES(KEY), modes.CBC(IV), backend=default_backend())
    encryptor = cipher.encryptor()
    padder = padding.PKCS7(algorithms.AES.block_size).padder()
    padded_data = padder.update(data.encode()) + padder.finalize()
    encrypted = encryptor.update(padded_data) + encryptor.finalize()
    return base64.b64encode(encrypted).decode()

def decrypt_data(encrypted_data):
    
    try:
        cipher = Cipher(algorithms.AES(KEY), modes.CBC(IV), backend=default_backend())
        decryptor = cipher.decryptor()
        encrypted_data_bytes = base64.b64decode(encrypted_data)
        decrypted_padded = decryptor.update(encrypted_data_bytes) + decryptor.finalize()
        unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
        decrypted = unpadder.update(decrypted_padded) + unpadder.finalize()
        return decrypted.decode()
    
    except (binascii.Error, ValueError):
        return encrypted_data


# SMS send to user for verification (OTP) and (LINK,Reference_no)
def send_sms_otp(mobile_number, message):

    try:
        url = (f"{BASE_URL}?username={USERNAME}&pass={PASSWORD}&senderid={SENDER_ID}"
               f"&dest_mobileno={mobile_number}&"
               f"message={ds_message(message)}&response=Y")
        response = requests.post(url)
        response.raise_for_status()

    except Exception as e:
        raise Exception(f"Error sending SMS to {'mobile_number', ''}: {str(e)}")


def generate_otp():
    return str(secrets.randbelow(1000000)).zfill(6)


def ds_message(message):
    message_encoded = requests.utils.quote(message)
    return message_encoded
