// API Base URL
const API_BASE = '/api';

// Auth state
let accessToken = localStorage.getItem('accessToken');

// Modal handling
const loginModal = document.getElementById('login-modal');
const loginBtn = document.getElementById('login-btn');
const logoutBtn = document.getElementById('logout-btn');
const closeLogin = document.getElementById('close-login');

if (loginBtn) {
  loginBtn.addEventListener('click', () => {
    loginModal.style.display = 'block';
  });
}

if (closeLogin) {
  closeLogin.addEventListener('click', () => {
    loginModal.style.display = 'none';
  });
}

if (logoutBtn) {
  logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('accessToken');
    accessToken = null;
    updateAuthUI();
    location.reload();
  });
}

// Login form
const loginForm = document.getElementById('login-form');
if (loginForm) {
  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const endpoint = `${API_BASE}/auth/login`;
    
    console.log('Attempting login to:', endpoint);
    console.log('API_BASE:', API_BASE);

    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ username, password })
      });
      console.log('Response status:', response.status);
      
      const data = await response.json();
      console.log('Response data:', data);
      
      if (response.ok) {
        accessToken = data.access_token;
        localStorage.setItem('accessToken', accessToken);
        loginModal.style.display = 'none';
        updateAuthUI();
        loadDashboard();
      } else {
        alert('Login failed: ' + (data.detail || JSON.stringify(data)));
      }
    } catch (error) {
      console.error('Login error:', error);
      alert('Login error: ' + error.message);
    }
  });
}

// Update UI based on auth state
function updateAuthUI() {
  if (accessToken) {
    if (loginBtn) loginBtn.style.display = 'none';
    if (logoutBtn) logoutBtn.style.display = 'inline';
  } else {
    if (loginBtn) loginBtn.style.display = 'inline';
    if (logoutBtn) logoutBtn.style.display = 'none';
  }
}

// API call helper with auth
async function apiCall(endpoint, options = {}) {
  const headers = { ...options.headers };
  if (accessToken) {
    headers['Authorization'] = `Bearer ${accessToken}`;
  }
  return fetch(`${API_BASE}${endpoint}`, { ...options, headers });
}

// Upload Asset Form
const uploadForm = document.getElementById('upload-form');

// Toggle between file upload and URI input
const uploadMethods = document.querySelectorAll('input[name="upload-method"]');
uploadMethods.forEach(radio => {
  radio.addEventListener('change', (e) => {
    const fileInput = document.getElementById('media-file');
    const uriInput = document.getElementById('source-uri');
    if (e.target.value === 'file') {
      fileInput.style.display = 'block';
      uriInput.style.display = 'none';
      uriInput.removeAttribute('required');
      fileInput.setAttribute('required', '');
    } else {
      fileInput.style.display = 'none';
      uriInput.style.display = 'block';
      fileInput.removeAttribute('required');
      uriInput.setAttribute('required', '');
    }
  });
});

if (uploadForm) {
  uploadForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!accessToken) {
      alert('Please login first');
      return;
    }
    
    const uploadMethod = document.querySelector('input[name="upload-method"]:checked').value;
    const assetKey = document.getElementById('asset-key').value;
    const title = document.getElementById('title').value;
    const rightsOwner = document.getElementById('rights-owner').value;
    const contentTypeSelect = document.getElementById('content-type').value;
    
    let contentType = contentTypeSelect;
    let response;
    
    try {
      if (uploadMethod === 'file') {
        // File upload via multipart/form-data
        const fileInput = document.getElementById('media-file');
        const file = fileInput.files[0];
        
        if (!file) {
          alert('Please select a file to upload');
          return;
        }
        
        // Auto-detect content type if not specified
        if (!contentType || contentType === '') {
          contentType = file.type || 'application/octet-stream';
        }
        
        const formData = new FormData();
        formData.append('asset_key', assetKey);
        formData.append('title', title);
        formData.append('rights_owner', rightsOwner);
        formData.append('file', file);
        formData.append('content_type', contentType);
        formData.append('watermark_profile', 'premium-release');
        formData.append('watermark_strength', '0.85');
        formData.append('metadata_json', '{}');
        
        response = await fetch(`${API_BASE}/assets/upload-file`, {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${accessToken}` },
          body: formData
        });
      } else {
        // URI-based upload
        const sourceUri = document.getElementById('source-uri').value;
        const data = {
          asset_key: assetKey,
          title: title,
          rights_owner: rightsOwner,
          source_uri: sourceUri,
          content_type: contentType,
          watermark_profile: 'premium-release',
          watermark_strength: 0.85,
          metadata_json: {}
        };
        
        response = await apiCall('/assets/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        });
      }
      
      const result = await response.json();
      if (response.ok) {
        alert('Asset uploaded successfully!');
        loadAssets();
      } else {
        alert('Error: ' + result.detail);
      }
    } catch (error) {
      alert('Network error: ' + error.message);
    }
  });
}

// Scan Form
const scanForm = document.getElementById('scan-form');
if (scanForm) {
  scanForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!accessToken) {
      alert('Please login first');
      return;
    }
    const assetId = document.getElementById('scan-asset-id').value;
    const targets = Array.from(document.getElementById('scan-targets').selectedOptions).map(o => o.value);
    const priority = document.getElementById('scan-priority').value;

    try {
      const response = await apiCall('/scans', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ asset_id: parseInt(assetId), targets, priority })
      });
      const result = await response.json();
      if (response.ok) {
        alert('Scan queued successfully.');
        const scanOverview = document.getElementById('scan-overview');
        if (scanOverview) {
          scanOverview.innerHTML = `Scan #${result.id} queued: status=${result.status}, phase=${result.orchestration_state.phase}.`;
        }
        fetchScanHistory();

        // Poll scan status until finished, then refresh incidents/dashboard
        const scanId = result.id;
        const pollId = setInterval(async () => {
          const pollResp = await apiCall(`/scans/${scanId}`);
          if (!pollResp.ok) return;
          const updatedScan = await pollResp.json();
          if (['completed', 'failed'].includes(updatedScan.status)) {
            clearInterval(pollId);
            fetchScanHistory();
            loadIncidents();
            loadSystemAnalytics();
            const scanOverview2 = document.getElementById('scan-overview');
            if (scanOverview2) {
              scanOverview2.innerHTML = `Scan #${scanId} ${updatedScan.status}.`;
            }
          }
        }, 3000);
      } else {
        alert('Error: ' + (result.detail || 'unknown')); 
      }
    } catch (error) {
      alert('Network error: ' + error.message);
    }
  });
}

// Load Assets for dropdown
async function loadAssets() {
  if (!accessToken) return;
  try {
    const response = await apiCall('/assets');
    const assets = await response.json();
    const select = document.getElementById('scan-asset-id');
    if (select) {
      select.innerHTML = '<option value="">Select Asset</option>';
      assets.forEach(asset => {
        select.innerHTML += `<option value="${asset.id}">${asset.title} (${asset.asset_key})</option>`;
      });
    }
  } catch (error) {
    console.error('Error loading assets:', error);
  }
}

// Load Scans
async function fetchScanHistory() {
  if (!accessToken) return;
  try {
    const response = await apiCall('/scans');
    const scans = await response.json();
    updateActivityList(scans.slice(0, 10));
    const scanOverview = document.getElementById('scan-overview');
    if (scanOverview) {
      scanOverview.innerHTML = scans.length
        ? `Latest scan #${scans[0].id} is ${scans[0].status}.` : 'No scans yet.';
    }
    renderScanResults(scans);
    renderScanAnalytics(scans);
    // Keep incidents/analytics up-to-date when scan history changes
    loadIncidents();
  } catch (error) {
    const activityList = document.getElementById('activity-list');
    if (activityList) activityList.innerHTML = 'Error loading scan history.';
    console.error('Scan load error', error);
  }
}

function renderScanResults(scans) {
  const results = document.getElementById('scan-results');
  if (!results) return;
  if (!scans.length) {
    results.innerHTML = '<p>No scan results available.</p>';
    return;
  }
  results.innerHTML = scans.map(scan => {
    const phase = scan.orchestration_state?.phase || 'unknown';
    const matches = scan.orchestration_state?.summary?.matches || [];
    const matchHtml = matches.length
      ? '<ul>' + matches.map(m => `<li>${m.platform}: similarity ${m.similarity}</li>`).join('') + '</ul>'
      : phase === 'queued' ? '<p>Scan is queued for processing.</p>' : '<p>No matches found.</p>';
    return `<div class="scan-card">
      <h4>Scan #${scan.id} (${scan.status})</h4>
      <p>Asset: ${scan.asset_id} / Targets: ${scan.targets.join(', ')}</p>
      <p>Phase: ${phase}</p>
      ${matchHtml}
    </div>`;
  }).join('');
}

function renderScanAnalytics(scans) {
  const stats = {
    completed: 0,
    queued: 0,
    failed: 0,
    total: scans.length,
  };
  scans.forEach(scan => {
    stats[scan.status] = (stats[scan.status] || 0) + 1;
  });
  const chartArea = document.getElementById('scan-analytics');
  if (!chartArea) return;
  chartArea.innerHTML = `
    <div class="analytics-row">
      <div>Total scans: ${stats.total}</div>
      <div>Completed: ${stats.completed}</div>
      <div>Queued: ${stats.queued}</div>
      <div>Failed: ${stats.failed}</div>
    </div>`;
}

async function loadSystemAnalytics() {
  if (!accessToken) return;
  try {
    const response = await apiCall('/analytics/stats');
    const stats = await response.json();
    const analyticsSection = document.getElementById('system-analytics');
    if (analyticsSection) {
      analyticsSection.innerHTML = `
        <div class="analytics-row">
          <div>Total Assets: ${stats.total_assets}</div>
          <div>Total Scans: ${stats.total_scans}</div>
          <div>Total Incidents: ${stats.total_incidents}</div>
        </div>
        <div class="analytics-row">
          <div>Scan Status: ${JSON.stringify(stats.scan_status_counts)}</div>
        </div>
        <div class="analytics-row">
          <div>Incident Platforms: ${JSON.stringify(stats.incident_platforms)}</div>
        </div>
      `;
    }
  } catch (error) {
    console.error('Analytics load error', error);
  }
}


// Load Incidents for analytics
async function loadIncidents() {
  if (!accessToken) return;
  try {
    const response = await apiCall('/incidents');
    const incidents = await response.json();
    updateAnalytics(incidents);
    updateTakedownList(incidents);
  } catch (error) {
    console.error('Error loading incidents:', error);
  }
}

// Update activity list
function updateActivityList(scans) {
  const list = document.getElementById('activity-list');
  if (list) {
    list.innerHTML = scans.map(scan => `
      <div class="activity-item">
        <strong>Scan ${scan.id}</strong> - ${scan.status} (${scan.targets.join(', ')})
      </div>
    `).join('');
  }
}

// Update analytics charts
function updateAnalytics(incidents) {
  // Platform chart
  const platformData = {};
  incidents.forEach(inc => {
    const platform = inc.asset?.title || 'Unknown';
    platformData[platform] = (platformData[platform] || 0) + 1;
  });

  const platformCtx = document.getElementById('platform-chart');
  if (platformCtx) {
    new Chart(platformCtx, {
      type: 'pie',
      data: {
        labels: Object.keys(platformData),
        datasets: [{
          data: Object.values(platformData),
          backgroundColor: ['#72e1ff', '#97f3c5', '#ffcf70', '#ff7676']
        }]
      }
    });
  }

  // Confidence chart
  const confidenceRanges = { '0-0.3': 0, '0.3-0.6': 0, '0.6-0.9': 0, '0.9-1.0': 0 };
  incidents.forEach(inc => {
    const conf = inc.infringement_confidence;
    if (conf < 0.3) confidenceRanges['0-0.3']++;
    else if (conf < 0.6) confidenceRanges['0.3-0.6']++;
    else if (conf < 0.9) confidenceRanges['0.6-0.9']++;
    else confidenceRanges['0.9-1.0']++;
  });

  const confidenceCtx = document.getElementById('confidence-chart');
  if (confidenceCtx) {
    new Chart(confidenceCtx, {
      type: 'bar',
      data: {
        labels: Object.keys(confidenceRanges),
        datasets: [{
          label: 'Incidents',
          data: Object.values(confidenceRanges),
          backgroundColor: '#72e1ff'
        }]
      }
    });
  }

  // Timeline chart (simplified)
  const timelineData = {};
  incidents.forEach(inc => {
    const date = new Date(inc.created_at).toDateString();
    timelineData[date] = (timelineData[date] || 0) + 1;
  });

  const timelineCtx = document.getElementById('timeline-chart');
  if (timelineCtx) {
    new Chart(timelineCtx, {
      type: 'line',
      data: {
        labels: Object.keys(timelineData),
        datasets: [{
          label: 'Incidents Over Time',
          data: Object.values(timelineData),
          borderColor: '#97f3c5',
          fill: false
        }]
      }
    });
  }
}

// Update takedown list
function updateTakedownList(incidents) {
  const list = document.getElementById('incidents-list');
  if (list) {
    if (!incidents.length) {
      list.innerHTML = '<p>No incidents detected.</p>';
      return;
    }

    list.innerHTML = incidents.map(inc => {
      const confidence = (inc.infringement_confidence * 100).toFixed(1);
      const urgency = (inc.urgency_score * 100).toFixed(1);
      const matches = inc.evidence_items || [];

      const matchesHtml = matches.length
        ? `<div class="matches-list">
            ${matches.map(match => `
              <div class="match-item">
                <a href="${match.location}" target="_blank" class="match-link">
                  ${match.location}
                </a>
                <span class="match-score">Similarity: ${(match.confidence * 100).toFixed(1)}%</span>
                <span class="match-platform">${match.evidence_type}</span>
              </div>
            `).join('')}
           </div>`
        : '<p>No specific matches found.</p>';

      const takedownButton = inc.status === 'open' && inc.urgency_score > 0.5
        ? `<button onclick="initiateTakedown(${inc.id})" class="button takedown-btn">Initiate Takedown</button>`
        : '';

      return `
        <div class="incident-card">
          <div class="incident-header">
            <h4>Incident #${inc.id} - ${inc.attack_type}</h4>
            <div class="incident-scores">
              <span class="confidence">Confidence: ${confidence}%</span>
              <span class="urgency">Urgency: ${urgency}%</span>
              <span class="status status-${inc.status}">${inc.status}</span>
            </div>
          </div>
          <div class="incident-summary">
            <p>${inc.summary}</p>
            ${inc.attribution_hypothesis ? `<p><strong>Attribution:</strong> ${inc.attribution_hypothesis}</p>` : ''}
          </div>
          <div class="incident-matches">
            <h5>Detected Matches:</h5>
            ${matchesHtml}
          </div>
          <div class="incident-actions">
            ${takedownButton}
          </div>
        </div>
      `;
    }).join('');
  }
}

// Takedown action
async function initiateTakedown(incidentId) {
  if (!accessToken) {
    alert('Please login first');
    return;
  }
  try {
    const response = await apiCall(`/incidents/respond`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        incident_id: incidentId,
        action: 'generate_takedown',
        include_evidence: true
      })
    });
    if (response.ok) {
      alert('Takedown initiated!');
      loadIncidents();
    } else {
      alert('Error initiating takedown');
    }
  } catch (error) {
    alert('Network error: ' + error.message);
  }
}

// Load data on page load
document.addEventListener('DOMContentLoaded', () => {
  updateAuthUI();
  if (accessToken) {
    loadDashboard();
  }
});

function loadDashboard() {
  loadAssets();
  fetchScanHistory();
  loadIncidents();
  loadSystemAnalytics();
}
