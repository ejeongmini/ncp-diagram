import requests
import time
import hmac
import hashlib
import base64

BASE_URL = "https://ncloud.apigw.gov-ntruss.com"

def make_signature(method, url_path, timestamp, access_key, secret_key):
    message = f"{method} {url_path}\n{timestamp}\n{access_key}"
    signing_key = bytes(secret_key, 'UTF-8')
    message_bytes = bytes(message, 'UTF-8')
    signature = base64.b64encode(
        hmac.new(signing_key, message_bytes, digestmod=hashlib.sha256).digest()
    )
    return signature

def call_api(url_path, access_key, secret_key, params=None):
    method = "GET"
    query = "responseFormatType=json"
    if params:
        for k, v in params.items():
            query += f"&{k}={v}"
    url_path_with_query = f"{url_path}?{query}"
    url = BASE_URL + url_path_with_query
    timestamp = str(int(time.time() * 1000))
    signature = make_signature(method, url_path_with_query, timestamp, access_key, secret_key)

    headers = {
        "x-ncp-apigw-timestamp": timestamp,
        "x-ncp-iam-access-key": access_key,
        "x-ncp-apigw-signature-v2": signature,
    }
    response = requests.get(url, headers=headers)
    return response.json()

def get_vpc_list(access_key, secret_key):
    return call_api("/vpc/v2/getVpcList", access_key, secret_key)

def get_subnet_list(access_key, secret_key):
    return call_api("/vpc/v2/getSubnetList", access_key, secret_key)

def get_server_list(access_key, secret_key):
    return call_api("/vserver/v2/getServerInstanceList", access_key, secret_key)

def get_targetgroup_list(access_key, secret_key, vpc_no):
    return call_api("/vloadbalancer/v2/getTargetGroupList", access_key, secret_key, params={"vpcNo": vpc_no})

def get_target_list(access_key, secret_key, target_group_no):
    return call_api("/vloadbalancer/v2/getTargetList", access_key, secret_key, params={"targetGroupNo": target_group_no})

def get_loadbalancer_list(access_key, secret_key):
    return call_api("/vloadbalancer/v2/getLoadBalancerInstanceList", access_key, secret_key)