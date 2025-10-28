from collections import defaultdict
import logging

from flask import Flask, jsonify, request
from flasgger import Swagger
from flask_cors import CORS
from pydantic import ValidationError
import requests

from config import DISTRIBUTOR, DISTRIBUTOR_DETAILS, DISTRIBUTOR_FILE, FINVESTA_BASE_URL, FINVESTA_USERS, FINVESTA_USERS_DETAILS, REDIS_CLIENT
from distributor.log import log_data
from distributor.utils import add_time, decrypt_data, encrypt_data, generate_otp, send_sms_otp, upload_file_to_s3

from distributor.payments import  cca_bp

app = Flask(__name__)
CORS(app)
app.register_blueprint(cca_bp)
swagger = Swagger(app)


@app.route('/', methods=['GET'])
def index():
    return "Distributor on-boarding v.01"


@app.route("/sms/otp", methods=["POST"])
def send_mess():
    try:
        data = request.get_json()
        if 'mobile_number_1' not in data:
            return jsonify({'error': 'mobile_number not provided'}), 400

        distributor = DISTRIBUTOR.find_one({'mobile_number': data['mobile_number_1']})
        if not distributor:
            return jsonify({"error": "Distributor not found. check the mobile number"}), 404
        
        if distributor.get('ops_vky_status'):
            return jsonify({"error": "This mobile number is already registered. Please log in to continue or use a different number to sign up"}), 404

        mobile_number  = f"Distributor_{data['mobile_number_1']}"
        otp = generate_otp()
        REDIS_CLIENT.setex(mobile_number, 120, otp)

        message = f"Dear Customer, Use OTP {otp} for Agent Onboarding. FIA"
        send_sms_otp(data['mobile_number_1'], message)
        return jsonify({'message': 'OTP sent successfully'}), 200
 
    except Exception as e:
        return jsonify({'error': 'Internal Server Error'}), 500


@app.route('/sms/otp/verify', methods=['POST'])
def verify_sms():
    try:

        data = request.get_json()
        if 'mobile_number_1' not in data or 'otp' not in data:
            return jsonify({'error': 'Missing parameters: mobile_number or otp'}), 400

        distributor = DISTRIBUTOR.find_one({'mobile_number': data['mobile_number_1']})
        if not distributor:
            return jsonify({"error": "Distributor not found. check the mobile number"}), 404
 
        mobile_number = f"Distributor_{data['mobile_number_1']}"
        user_otp = str(data['otp'])
        stored_otp = REDIS_CLIENT.get(mobile_number)

        if stored_otp is None:
            return jsonify({'error': 'Please enter valid OTP'}), 404
        
        if stored_otp.decode() == user_otp:
            if REDIS_CLIENT.ttl(mobile_number) > 0:
                ds_info = {
                    "first_name": distributor.get('first_name'),
                    "last_name": distributor.get('last_name'),
                    "mobile_number": distributor.get('mobile_number'),
                    "email_address": distributor.get('email_address'),
                    "retail_address": distributor.get('retail_address'),
                    "retail_pincode": distributor.get('retail_pincode'),
                    "retail_state": distributor.get('retail_state'),
                    "retail_district": distributor.get('retail_district'),
                    "retail_sub_district": distributor.get('retail_sub_district'),
                    "retail_city_village": distributor.get('retail_city_village'),
                    "user_type": distributor.get('user_type')
                }
                return jsonify({'message': 'Mobile number verified successfully', 'distributor_data': ds_info}), 200
            else:
                return jsonify({'error': 'OTP has expired'}), 400
        else:
            return jsonify({'error': 'Incorrect OTP.'}), 400
 
    except Exception as e:
        return jsonify({'error': 'Internal Server Error'}), 500


@app.route('/aadhar/number/check', methods=['POST'])
def aadhar_number_check():
    try:
        aadhar_number = request.json.get('aadhar_number')
        if not aadhar_number:
            return jsonify({"error": "Aadhar number is required"}), 400

        encrypt_aadhar_number =  encrypt_data(aadhar_number)
        existing_aadhar = DISTRIBUTOR.find_one({'aadhar_number': encrypt_aadhar_number})
        # existing_aadhar = DISTRIBUTOR_DETAILS.find_one({'aadhar_number': encrypt_aadhar_number})

        if existing_aadhar:
            user_id = str(existing_aadhar['_id'])
            user_name = existing_aadhar.get('first_name', '') + " " + existing_aadhar.get('last_name', '')            
            return jsonify({"error": f"Aadhaar number {aadhar_number} already exists for a user", "user_id": user_id, "user_name": user_name}), 400
        
        return jsonify({"message": f"Aadhaar number {aadhar_number} is available"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/pan/number/check', methods=['POST'])
def pan_number_check():
    try:
        pan_number = request.json.get('pan_number')
        if not pan_number:
            return jsonify({"error": "PAN number is required"}), 400

        encrypted_pan = encrypt_data(pan_number)
        collections_to_check = [
            (DISTRIBUTOR, 'distributor_users'),
            (DISTRIBUTOR_DETAILS, 'distributor_users_details'),
            (FINVESTA_USERS, 'finvesta_users'),
            (FINVESTA_USERS_DETAILS, 'finvesta_users_details')
        ]

        for collection, source in collections_to_check:
            user = collection.find_one({'pan_number': encrypted_pan})
            if user:
                user_id = str(user.get('_id'))
                user_name = user.get('first_name', '') + " " + user.get('last_name', '')
                return jsonify({
                    "error": f"PAN number {pan_number} already exists for a user",
                    "_id": user_id,
                    "user_name": user_name.strip(),
                }), 400

        return jsonify({"message": f"PAN number {pan_number} is available"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# <-------------------------------  Distributor (Solo/Individual) self-onboarding via Moblie link Details and KYC document's Add  ---------------------------------------------------------------->

@app.route('/distributor', methods=['POST'])
def distributor_update_details():
    try:
        data = request.form
        files_by_doc = defaultdict(list)
        for key in request.files:
            for file in request.files.getlist(key):
                files_by_doc[key].append(file)

        distributor_data = data.to_dict()

        distributor = DISTRIBUTOR.find_one({
            'mobile_number': distributor_data['mobile_number_1'], 
            'email_address': distributor_data['email_address']
        })

        if not distributor:
            return jsonify({"error": "Distributor not found via provided credentials"}), 404
        
        required_fields = ['mobile_number_1', 'email_address', 'aadhar_number', 'pan_number', 'aadhaar_name', 'dob', 'father_name']
        missing_fields = [field for field in required_fields if field not in distributor_data]

        if missing_fields:
            return jsonify({"error": f"Missing required fields: {', '.join(missing_fields)}"}), 400

        distributor_data['user_id'] = str(distributor['_id'])
        distributor_data['added_at'] = add_time()

        distributor_data['aadhar_number'] =  encrypt_data(distributor_data['aadhar_number'])
        distributor_data['pan_number'] = encrypt_data(distributor_data['pan_number'])

        DISTRIBUTOR_DETAILS.insert_one(distributor_data)
        
        document_urls = {}
        for document_name, files in files_by_doc.items():
            document_urls[document_name] = []
            for file in files:
                file_url = upload_file_to_s3(file)
                if not file_url:
                    log_data(
                        message={"error": f"Failed to upload {document_name}"},
                        event_type='/distributor/solo',
                        log_level=logging.ERROR
                    )
                    return jsonify({"error": f"Failed to upload {document_name}"}), 500
                document_urls[document_name].append(file_url)

        final_document = {
            "user_id": distributor_data['user_id'],
            "added_at": add_time(),
            **document_urls
        }
        
        DISTRIBUTOR_FILE.insert_one(final_document)

        headers = {
            'Content-Type': 'application/json'
        }
        
        json_data= {
            "home_address": distributor_data['home_address'],
            "home_district": distributor_data['home_district'],
            "home_house": distributor_data['home_address'],
            "home_pincode": distributor_data['home_pincode'],
            "home_state": distributor_data['home_state'],
            "home_village": distributor_data['home_city_village'],
            "aadhar_name" : distributor_data['aadhaar_name'],
            "aadhar_dob" : distributor_data['dob'],
            "user_type" : distributor.get('user_type'),
        }
        response = requests.post(f"{FINVESTA_BASE_URL}/aadhar-idfy/generate/link", headers=headers, json = json_data, verify=False)
        kyc_data = response.json()
        log_data(message = "Response from VKYC server", event_type='/distributor', log_level=logging.INFO,
                 additional_context={"payload_data_json": json_data,"response_data": kyc_data})
        
        update_fields = {
            'aadhaar_name': distributor_data.get('aadhaar_name'),
            'aadhar_number': distributor_data.get('aadhar_number'),
            'pan_number': distributor_data.get('pan_number'),
            'dob': distributor_data.get('dob'),
            'gender': distributor_data.get('gender'),
            'father_name': distributor_data.get('father_name'),
            'ops_vky_status': "Pending",
            'video_kyc': kyc_data,
            'submitted_at': add_time()
        }

        # Check Fos user type
        if distributor.get('user_type') == 'fos':
            update_fields['sh_fos_status_updated'] = False
            update_fields['rm_fos_status_updated'] = False
        
        # Check if the distributor user type
        else:
            update_fields['gm_ds_status_updated'] = False

        DISTRIBUTOR.update_one(
            {'_id': distributor['_id']},
            {'$set': update_fields}
        )
        log_data(message = "Distributor Details Added", event_type='/distributor', log_level=logging.INFO,
                 additional_context={"request_data": data, "return_data": {"message": "Distributor Details Added", "Video_kyc":kyc_data}})
        return {"message": "Distributor Details Added", "Video_kyc":kyc_data }, 201

    except ValidationError as e:
        log_data(message = e.errors(), event_type='/distributor', log_level=logging.ERROR)
        return {"errors": e.errors()}, 400

    except Exception as e:
        log_data(message = str(e), event_type='/distributor', log_level=logging.ERROR)
        return {"error": str(e)}, 500

