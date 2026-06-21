import requests, json, time, random
from uuid import uuid4

# 1. Create mail.tm account
r = requests.get('https://api.mail.tm/domains', timeout=10)
domain = r.json()['hydra:member'][0]['domain']
print('Domain:', domain)

local = str(uuid4()).split('-')[0] + str(random.randint(100, 999))
email = local + '@' + domain
password = 'TestPass123!'
print('Creating: ' + email)

r = requests.post('https://api.mail.tm/accounts',
    json={'address': email, 'password': password},
    headers={'Content-Type': 'application/json'}, timeout=10)
print('Account created: ' + str(r.status_code))

# 2. Get token
r = requests.post('https://api.mail.tm/token',
    json={'address': email, 'password': password},
    headers={'Content-Type': 'application/json'}, timeout=10)
token = r.json()['token']
headers = {'Authorization': 'Bearer ' + token}

# 3. Create tempuser on staging API with this email
phone = '+97798' + str(random.randint(10000000, 99999999))
r = requests.post('https://stage.cloudedu.com.au/api/tempuser/',
    json={'first_name': 'MailTM', 'last_name': 'Test',
          'email_address': email, 'password': 'Test@1234',
          'phone_number': phone}, timeout=15)
print('TempUser created: ' + str(r.status_code) + ' id=' + str(r.json().get('id')))

# 4. Poll mail.tm inbox for up to 3 minutes
for i in range(30):
    time.sleep(6)
    r = requests.get('https://api.mail.tm/messages', headers=headers, timeout=10)
    msgs = r.json().get('hydra:member', [])
    print('Poll ' + str(i+1) + ': ' + str(len(msgs)) + ' messages')
    if msgs:
        for msg in msgs:
            print('  Subject: ' + str(msg.get('subject', '')))
            print('  From: ' + str(msg.get('from', {}).get('address', '')))
            mid = msg['id']
            r2 = requests.get('https://api.mail.tm/messages/' + mid, headers=headers, timeout=10)
            data = r2.json()
            body = data.get('text', '') or ''
            html = data.get('html', '') or ''
            print('  Text body: ' + body[:1000])
            if html:
                print('  HTML body: ' + html[:1000])
        break
else:
    print('No email received after 30 polls (3 minutes)')
