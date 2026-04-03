import requests

headers = {'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsImV4cCI6MTc3NTE5OTUwMH0.7F19i1Ewl1iSL7XM3ARCUbGEjz50v6kadD73Rla_VUY'}
response = requests.get('http://localhost:8001/api/v1/incidents', headers=headers)
incidents = response.json()
print(f'API returned {len(incidents)} incidents')

if incidents:
    inc = incidents[0]
    evidence_count = len(inc.get('evidence_items', []))
    print(f'Incident {inc["id"]} has {evidence_count} evidence items')
    if evidence_count > 0:
        ev = inc['evidence_items'][0]
        print(f'Evidence: {ev["location"]} (confidence: {ev["confidence"]})')