"""Test the visualize API directly."""
import urllib.request
import json
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
data = b''
data += b'--' + boundary.encode() + b'\r\n'
data += b'Content-Disposition: form-data; name="file"; filename="test_user_code.py"\r\n'
data += b'Content-Type: text/x-python\r\n\r\n'
with open(os.path.join(os.path.dirname(__file__), 'test_user_code.py'), 'rb') as f:
    data += f.read()
data += b'\r\n'
data += b'--' + boundary.encode() + b'--\r\n'

req = urllib.request.Request(
    'http://127.0.0.1:5000/api/visualize',
    data=data,
    headers={'Content-Type': 'multipart/form-data; boundary=' + boundary}
)

try:
    resp = urllib.request.urlopen(req)
    result = json.loads(resp.read().decode())
    print('Full response keys:', list(result.keys()))
    print('OK:', result.get('ok'))
    
    # Debug: print all keys
    for k, v in result.items():
        if isinstance(v, dict):
            print(f'{k} keys: {list(v.keys())}')
        elif isinstance(v, list):
            print(f'{k} len: {len(v)}')
        else:
            print(f'{k}: {v}')
    
    steps_data = result.get('steps_data')
    if steps_data:
        steps = steps_data.get('steps', [])
        print('Steps count:', len(steps))
        print('Source lines:', len(steps_data.get('source_lines', [])))
        if steps:
            print('First step:', json.dumps(steps[0], indent=2))
    else:
        print('steps_data is None')
        
    test_result = result.get('test_result')
    if test_result:
        print(f'Test: {test_result["passed"]}/{test_result["total"]} passed, ratio={test_result["ratio"]}%')
    else:
        print('No test result')
except urllib.error.HTTPError as e:
    print(f'HTTP Error: {e.code}')
    print(e.read().decode())
except Exception as e:
    import traceback
    print(f'Error: {e}')
    traceback.print_exc()
