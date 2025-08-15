import json
import requests
import sys
import os
from dotenv import load_dotenv, dotenv_values
load_dotenv()
serviceUrl = "https://m2m.cr.usgs.gov/api/api/json/stable/"
url = serviceUrl + "login-token"
# login-token
payload = {"username" : os.getenv("USER_NAME"), "token" : os.getenv("LOGIN_TOKEN")}
json_data = json.dumps(payload)
print(json_data)
response = requests.post(url, json_data)
try:
    httpStatusCode = response.status_code
    if response is None:
        print("No output from service")
        sys.exit()
    output = json.loads(response.text)
    if output['errorCode'] is not None:
        print(output)
        sys.exit()
    if httpStatusCode == 404:
        print("404 Not Found")
        sys.exit()
    elif httpStatusCode == 403:
        print("401 Unauthorized")
        sys.exit()
    elif httpStatusCode == 500:
        print("Error Code", httpStatusCode)
        sys.exit()
except Exception as e:
    response.close()
    print(e)

response.close()
apiKey = output['data']
print("API Key: " + apiKey)