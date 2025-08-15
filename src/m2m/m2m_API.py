import sys
import json
import requests
import os
from dotenv import load_dotenv
import re
from pprint import pprint
load_dotenv()

serviceUrl = 'https://m2m.cr.usgs.gov/api/api/json/stable/'

def sendRequest(url, data, apiKey=None):
    pos = url.rfind('/') + 1
    endpoint = url[pos:]
    json_data = json.dumps(data)

    if apiKey is None:
        response = requests.post(url, json_data)
    else:
        headers = {'X-Auth-Token': apiKey}
        response = requests.post(url, json_data, headers=headers)

    try:
        httpStatusCode = response.status_code
        if response is None:
            print("No output from service")
            sys.exit()
        output = json.loads(response.text)
        if output['errorCode'] is not None:
            print("Failed Request ID", output['requestId'])
            print(output['errorCode'], "-", output['errorMessage'])
            sys.exit()
        if httpStatusCode == 404:
            print("404 Not Found")
            sys.exit()
        elif httpStatusCode == 401:
            print("401 Unauthorized")
            sys.exit()
        elif httpStatusCode == 400:
            print("Error Code", httpStatusCode)
            sys.exit()
    except Exception as e:
        response.close()
        pos = serviceUrl.find('api')
        print(
            f"Failed to parse request {endpoint} response. Re-check the input {json_data}. The input examples can be found at {url[:pos]}api/docs/reference/#{endpoint}\n")
        sys.exit()
    response.close()
    print(f"Finished request {endpoint} with request ID {output['requestId']}\n")

    return output['data']

def login():
    user_name = os.getenv("USER_NAME")
    login_token = os.getenv("LOGIN_TOKEN")

    # login-token
    payload = {'username': user_name, 'token': login_token}

    apiKey = sendRequest(serviceUrl + "login-token", payload)

    print("API Key: " + apiKey + "\n")

    return apiKey

def get_filters(dataset_name, key):
    payload = {'datasetName': dataset_name}

    print('Getting filters...\n')

    dFilters = sendRequest(serviceUrl + "dataset-filters", payload, key),

    pprint(dFilters)

def create_search_payload(dataset_name):
    search_payload = {
        'datasetName': dataset_name,
        'sceneFilter': {
            'acquisitionFilter'
        }
    }

def get_dataset(dataset_name, key):
    spatialFilter = {'filterType': "mbr",
                     'lowerLeft': {'latitude': 30, 'longitude': -120},
                     'upperRight': {'latitude': 40, 'longitude': -140}}

    temporalFilter = {'start': '2024-12-10', 'end': '2005-12-10'}

    payload = {'datasetName': dataset_name,
               'spatialFilter': spatialFilter,
               'temporalFilter': temporalFilter}

    print("Searching datasets...\n")
    datasets = sendRequest(serviceUrl + "dataset", payload, key)

    print("Found ", len(datasets), " datasets\n")

    print(datasets)

def logout(key):
    # Logout so the API Key cannot be used anymore
    endpoint = "logout"
    if sendRequest(serviceUrl + endpoint, None, key) is None:
        print("Logged Out\n\n")
    else:
        print("Logout Failed\n\n")

api_key = login()
datasetName = "landsat_ot_c2_l2"
# get_dataset(datasetName, api_key)
get_filters(datasetName, api_key)
logout(api_key)
