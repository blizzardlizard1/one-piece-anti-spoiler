/**
 * Popup UI Logic
 */

let whitelist = [];
let spoilersBlocked = 0;

// DOM Elements
const enableToggle = document.getElementById('enableToggle');
const statusText = document.getElementById('statusText');
const thresholdSlider = document.getElementById('thresholdSlider');
const thresholdValue = document.getElementById('thresholdValue');
const usernameInput = document.getElementById('usernameInput');
const addUserBtn = document.getElementById('addUserBtn');
const whitelistDisplay = document.getElementById('whitelistDisplay');
const spoilersBlockedEl = document.getElementById('spoilersBlocked');
const whitelistCountEl = document.getElementById('whitelistCount');
const clearStatsBtn = document.getElementById('clearStatsBtn');
const refreshBtn = document.getElementById('refreshBtn');

/**
 * Load saved settings
 */
async function loadSettings() {
  const data = await chrome.storage.sync.get([
    'enabled',
    'whitelist',
    'threshold',
    'spoilersBlocked'
  ]);
  
  // Set toggle
  const enabled = data.enabled !== false; // Default to true
  enableToggle.checked = enabled;
  updateStatus(enabled);
  
  // Set threshold
  const threshold = data.threshold || 0.7;
  thresholdSlider.value = threshold * 100;
  thresholdValue.textContent = `${Math.round(threshold * 100)}%`;
  
  // Set whitelist
  whitelist = data.whitelist || [];
  updateWhitelistDisplay();
  
  // Set stats
  spoilersBlocked = data.spoilersBlocked || 0;
  updateStats();
}

/**
 * Update status text
 */
function updateStatus(enabled) {
  statusText.textContent = enabled ? 'Enabled' : 'Disabled';
  statusText.style.color = enabled ? '#4caf50' : '#f44336';
}

/**
 * Update statistics display
 */
function updateStats() {
  spoilersBlockedEl.textContent = spoilersBlocked;
  whitelistCountEl.textContent = whitelist.length;
}

/**
 * Update whitelist display
 */
function updateWhitelistDisplay() {
  whitelistDisplay.innerHTML = '';
  
  if (whitelist.length === 0) {
    const emptyMsg = document.createElement('li');
    emptyMsg.className = 'empty-message';
    emptyMsg.textContent = 'No whitelisted users';
    whitelistDisplay.appendChild(emptyMsg);
    return;
  }
  
  whitelist.forEach(username => {
    const li = document.createElement('li');
    li.className = 'whitelist-item';
    
    const span = document.createElement('span');
    span.textContent = `@${username}`;
    
    const removeBtn = document.createElement('button');
    removeBtn.className = 'remove-btn';
    removeBtn.textContent = '×';
    removeBtn.addEventListener('click', () => removeUser(username));
    
    li.appendChild(span);
    li.appendChild(removeBtn);
    whitelistDisplay.appendChild(li);
  });
  
  updateStats();
}

/**
 * Add user to whitelist
 */
async function addUser() {
  const username = usernameInput.value.trim().toLowerCase().replace('@', '');
  
  if (!username) {
    showNotification('Please enter a username', 'error');
    return;
  }
  
  if (whitelist.includes(username)) {
    showNotification('User already whitelisted', 'warning');
    usernameInput.value = '';
    return;
  }
  
  whitelist.push(username);
  await saveWhitelist();
  updateWhitelistDisplay();
  usernameInput.value = '';
  
  showNotification(`Added @${username} to whitelist`, 'success');
}

/**
 * Remove user from whitelist
 */
async function removeUser(username) {
  whitelist = whitelist.filter(u => u !== username);
  await saveWhitelist();
  updateWhitelistDisplay();
  
  showNotification(`Removed @${username} from whitelist`, 'success');
}

/**
 * Save whitelist to storage
 */
async function saveWhitelist() {
  await chrome.storage.sync.set({ whitelist });
  
  // Notify content scripts
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (tabs[0]) {
      chrome.tabs.sendMessage(tabs[0].id, {
        action: 'updateWhitelist',
        whitelist
      }).catch(() => {}); // Ignore errors if content script not loaded
    }
  });
}

/**
 * Show notification
 */
function showNotification(message, type = 'info') {
  // Simple notification using the status text temporarily
  const originalText = statusText.textContent;
  const originalColor = statusText.style.color;
  
  statusText.textContent = message;
  statusText.style.color = type === 'success' ? '#4caf50' : 
                            type === 'error' ? '#f44336' : '#2196f3';
  
  setTimeout(() => {
    statusText.textContent = originalText;
    statusText.style.color = originalColor;
  }, 2000);
}

/**
 * Event Listeners
 */

// Toggle enable/disable
enableToggle.addEventListener('change', async (e) => {
  const enabled = e.target.checked;
  await chrome.storage.sync.set({ enabled });
  updateStatus(enabled);
  
  // Notify content scripts
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (tabs[0]) {
      chrome.tabs.sendMessage(tabs[0].id, {
        action: 'toggle',
        enabled
      }).catch(() => {});
    }
  });
  
  showNotification(enabled ? 'Extension enabled' : 'Extension disabled');
});

// Threshold slider
thresholdSlider.addEventListener('input', async (e) => {
  const value = e.target.value / 100;
  thresholdValue.textContent = `${e.target.value}%`;
  
  await chrome.storage.sync.set({ threshold: value });
  
  // Notify content scripts
  chrome.tabs.query({}, (tabs) => {
    tabs.forEach(tab => {
      chrome.tabs.sendMessage(tab.id, {
        action: 'updateThreshold',
        threshold: value
      }).catch(() => {});
    });
  });
});

// Add user button
addUserBtn.addEventListener('click', addUser);

// Enter key in input
usernameInput.addEventListener('keypress', (e) => {
  if (e.key === 'Enter') {
    addUser();
  }
});

// Clear statistics
clearStatsBtn.addEventListener('click', async () => {
  spoilersBlocked = 0;
  await chrome.storage.sync.set({ spoilersBlocked: 0 });
  updateStats();
  
  // Reset badge
  chrome.action.setBadgeText({ text: '' });
  
  showNotification('Statistics reset', 'success');
});

// Refresh page
refreshBtn.addEventListener('click', () => {
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (tabs[0]) {
      chrome.tabs.reload(tabs[0].id);
      showNotification('Page refreshing...', 'info');
    }
  });
});

// Query current tab stats
chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
  if (tabs[0]) {
    chrome.tabs.sendMessage(tabs[0].id, {
      action: 'getStats'
    }, (response) => {
      if (response && response.spoilersBlocked) {
        spoilersBlocked = response.spoilersBlocked;
        updateStats();
      }
    });
  }
});

// Initialize
loadSettings();