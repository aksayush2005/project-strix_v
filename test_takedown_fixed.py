import requests

headers = {'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsImV4cCI6MTc3NTE5OTUwMH0.7F19i1Ewl1iSL7XM3ARCUbGEjz50v6kadD73Rla_VUY'}

# Test takedown action using the correct endpoint
takedown_data = {
    "incident_id": 2,
    "action": "generate_takedown",
    "include_evidence": True,
    "notes": "Automated takedown test"
}

response = requests.post('http://localhost:8001/api/v1/incidents/respond',
                        json=takedown_data, headers=headers)
print(f'Takedown response: {response.status_code}')
if response.status_code == 201:
    action = response.json()
    print(f'Created enforcement action: {action["id"]} - {action["status"]} - {action["action_type"]}')
else:
    print(f'Error: {response.text}')

# Check if we can list enforcement actions - let's check incidents to see if actions are included
response = requests.get('http://localhost:8001/api/v1/incidents', headers=headers)
incidents = response.json()
print(f'Total incidents: {len(incidents)}')
for inc in incidents:
    print(f'Incident {inc["id"]}: status={inc["status"]}, actions would be in relationships')