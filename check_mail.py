import requests, json, time

email = 'directtest92355@web-library.net'
password = 'TempPass123!'

r = requests.post('https://api.mail.tm/token',
                  json={'address': email, 'password': password},
                  headers={'Content-Type': 'application/json'},
                  timeout=10)
print('Token status:', r.status_code)
if r.status_code == 200:
    token = r.json()['token']
    headers = {'Authorization': 'Bearer ' + token}
    for i in range(10):
        time.sleep(3)
        r = requests.get('https://api.mail.tm/messages', headers=headers, timeout=10)
        msgs = r.json().get('hydra:member', [])
        print(f'Poll {i+1}: status={r.status_code}, messages={len(msgs)}')
        if msgs:
            for msg in msgs:
                print('Subject:', msg.get('subject'))
                print('From:', msg.get('from', {}).get('name'))
                msg_id = msg['id']
                r2 = requests.get('https://api.mail.tm/messages/' + msg_id, headers=headers, timeout=10)
                data = r2.json()
                print('Body:', (data.get('text', '') or '')[:500])
            break
else:
    print('Token error:', r.text[:300])
