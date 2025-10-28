import logging
import os
import requests

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from config import DISTRIBUTOR, FINVESTA_BASE_URL
from distributor.log import log_data
from distributor.utils import add_time

cca_bp = Blueprint('cca_bp', __name__)


@cca_bp.route('/generate/invoice', methods=['POST'])
def ds_generate_invoice_():
    try:
        profile_id = request.headers.get('Profile')
        if not profile_id:
            return jsonify({'error': 'Profile ID not provided in headers'}), 400

        ds_payment_data = request.json
        if not ds_payment_data:
            return jsonify({'error': 'Invoice data not provided'}), 400

        if ds_payment_data['user_type'] not in ['ds', 'mds']:
            return jsonify({'error': 'Invalid user type provided'}), 400

        distributor = DISTRIBUTOR.find_one({
            'user_type': ds_payment_data['user_type'], 
            'mobile_number': ds_payment_data['customer_mobile_no'], 
            'email_address': ds_payment_data['customer_email_id']
        })

        if not distributor:
            return jsonify({"error": f"{ds_payment_data['user_type']} not found via provided credentials"}), 404

        headers = {
            'Profile': profile_id,
            'Content-Type': 'application/json'
        }

        json_data = {
            "customer_name": ds_payment_data.get("customer_name"),
            "bill_delivery_type":ds_payment_data.get("bill_delivery_type"),
            "customer_mobile_no":ds_payment_data.get("customer_mobile_no"),
            "customer_email_id":ds_payment_data.get("customer_email_id"),
            "customer_email_subject":ds_payment_data.get("customer_email_subject"),
            "invoice_description":ds_payment_data.get("invoice_description"),
            "valid_for":ds_payment_data.get("valid_for"),
            "valid_type":ds_payment_data.get("valid_type"),
            "amount":ds_payment_data.get("total_amount")
        }
       
        response = requests.post(f"{FINVESTA_BASE_URL}/ccavenue/generate/invoice", headers=headers, json=json_data, verify=False)
        payment_data = response.json()
       
        if response.status_code == 200:
            if payment_data.get('invoice_status') == '1':
                log_data(message="Invoice status error 1", event_type='/generate/invoice', log_level=logging.ERROR, 
                            additional_context={"payment_data": payment_data})
                return jsonify({"Error": payment_data})
            
            if payment_data.get("invoice_status") == 0:
                DISTRIBUTOR.update_one(
                    {'_id': distributor['_id'], 'mobile_number': ds_payment_data['customer_mobile_no']},
                    {
                        '$set': {
                            "payment_status": "pending",
                            "payment_invoice_generate_time": add_time(),
                            "payment_details": {
                                "ds_request_data": ds_payment_data,  # json data
                                "response_data": {
                                    "invoice_id": payment_data.get("invoice_id", ""),
                                    "tiny_url": payment_data.get("tiny_url", ""),
                                    "invoice_status": payment_data.get("invoice_status", 0),
                                    "merchant_reference_no": payment_data.get("merchant_reference_no", ""),
                                }
                            }
                        }
                    }
                )

                log_data(message="Payment link generated", event_type='/generate/invoice', log_level=logging.ERROR, 
                            additional_context={"invoice_id": payment_data.get("invoice_id")})
                return jsonify({"invoice_id": payment_data.get("invoice_id"), "tiny_url": payment_data.get("tiny_url")})
            else:
                log_data(message="Invoice linke not gererate", event_type='/generate/invoice', log_level=logging.ERROR, 
                            additional_context={'response_data': payment_data})
                return jsonify({"Error": payment_data})
        else: 
            log_data(message={"HTTP Error": response.status_code}, event_type='/generate/invoice', log_level=logging.ERROR)
            return jsonify({"HTTP Error": response.status_code})

    except requests.exceptions.RequestException as e:
        log_data(message={"Error during API request": str(e)}, event_type='/generate/invoice', log_level=logging.ERROR)
        return jsonify({'error': 'Error during API request', 'details': str(e)}), 500
    
    except Exception as e:
        log_data(message={"An unexpected error occurred" : str(e)}, event_type='/generate/invoice', log_level=logging.ERROR)
        return jsonify({'error': 'An unexpected error occurred', 'details': str(e)}), 500
        

@cca_bp.route('/payment/callback', methods=['POST'])
def ds_new_generate_invoice_():
    try:
        data = request.json
        invoice_id = data['invoice_id']
       
        if not invoice_id:
            return jsonify({'error': 'Invalid user type provided'}), 400

        headers = {
            'Content-Type': 'application/json'
        }
        json_data = {
            "invoice_id": invoice_id
        }
        response = requests.post(f"{FINVESTA_BASE_URL}/ccavenue/callback/status", headers=headers, json=json_data, verify=False)
        payment_status = response.json()

        if response.status_code == 200:
            return payment_status, 200

        else: 
            return jsonify({"error": response.status_code})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500
        
