import requests

headers = {'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsImV4cCI6MTc3NTE5OTUwMH0.7F19i1Ewl1iSL7XM3ARCUbGEjz50v6kadD73Rla_VUY'}

# Test takedown action
takedown_data = {
    "incident_id": 2,
    "action_type": "takedown",
    "target_url": "https://example.com/search?q=%22Test+Asset%22+%22Test+Owner%22",
    "notes": "Automated takedown test"
}

response = requests.post('http://localhost:8001/api/v1/enforcement/actions', 
                        json=takedown_data, headers=headers)
print(f'Takedown response: {response.status_code}')
if response.status_code == 200:
    action = response.json()
    print(f'Created enforcement action: {action["id"]} - {action["status"]}')

# Check enforcement actions
response = requests.get('http://localhost:8001/api/v1/enforcement/actions', headers=headers)
actions = response.json()
print(f'Total enforcement actions: {len(actions)}')
if actions:
    act = actions[0]
    print(f'Action {act["id"]}: {act["action_type"]} on incident {act["incident_id"]} - {act["status"]}')