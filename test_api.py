"""Test the visualize API."""
import urllib.request
import json
import os

boundary = '----TestBoundary'
data = b''
data += b'--' + boundary.encode() + b'\r\n'
data += b'Content-Disposition: form-data; name="file"; filename="test_user_code.py"\r\n'
data += b'Content-Type: text/x-python\r\n\r\n'
with open(os.path.join(os.path.dirname(__file__), 'test_user_code.py'), 'rb') as f:
    data += f.read()
data += b'\r\n'
data += b'--' + boundary.encode() + b'--\r\n'

req = urllib.request.Request(
    'http://127.0.0.1:5002/api/visualize',
    data=data,
    headers={'Content-Type': 'multipart/form-data; boundary=' + boundary}
)

resp = urllib.request.urlopen(req)
result = json.loads(resp.read().decode())
print("ok:", result.get("ok"))
print()

test_result = result.get("test_result")
if test_result:
    print(f"Tests: {test_result['passed']}/{test_result['total']} passed ({test_result['ratio']}%)")
print()

steps_data = result.get("steps_data")
if steps_data:
    steps = steps_data.get("steps", [])
    print(f"Steps recorded: {len(steps)}")
    if steps:
        print("\nFirst step:")
        print(json.dumps(steps[0], indent=2, ensure_ascii=False))
        # Show steps with pointers
        for i, s in enumerate(steps):
            if s.get("pointers"):
                print(f"\nStep {i} (line {s['line']}): pointers = {s['pointers']}, found = {s['found']}")
                if i > 10:
                    # just show first few
                    pass
    print(f"\nSource lines: {len(steps_data.get('source_lines', []))}")
else:
    print("No steps data recorded!")

print("\n--- SUCCESS ---")

