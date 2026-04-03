import requests

token='eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsImV4cCI6MTc3NTE5OTUwMH0.7F19i1Ewl1iSL7XM3ARCUbGEjz50v6kadD73Rla_VUY'
for port in [8080,8000,8001]:
    try:
        r=requests.get(f'http://localhost:{port}/api/v1/incidents', headers={'Authorization': f'Bearer {token}'}, timeout=5)
        if r.status_code==200:
            incidents=r.json();
            print('port',port,'incidents',len(incidents))
            if incidents:
                ev=incidents[0].get('evidence_items',[])
                print('evidence URL', ev[0].get('location') if ev else 'no evidence')
            break
        else:
            print('port',port,'status',r.status_code)
    except Exception as e:
        print('port',port,'err',e)
