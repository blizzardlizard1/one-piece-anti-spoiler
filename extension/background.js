/**
 * Background Service Worker
 * Handles extension lifecycle and badge updates
 */

// Initialize extension on install
chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === 'install') {
    // Set default values
    chrome.storage.sync.set({
      enabled: true,
      whitelist: [],
      threshold: 0.7,
      spoilersBlocked: 0
    });
    
    console.log('One Piece Spoiler Blocker installed');
    
    // Open welcome page or instructions
    chrome.tabs.create({
      url: chrome.runtime.getURL('welcome.html')
    });
  } else if (details.reason === 'update') {
    console.log('One Piece Spoiler Blocker updated');
  }
});

// Listen for messages from content scripts
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'updateBadge') {
    // Update badge with spoiler count
    updateBadge(message.count);
    
    // Save count to storage
    chrome.storage.sync.set({
      spoilersBlocked: message.count
    });
  }
  
  if (message.action === 'log') {
    // Allow content scripts to log to background console
    console.log(`[${sender.tab?.id}]`, message.data);
  }
  
  return true;
});

/**
 * Update extension badge
 */
function updateBadge(count) {
  if (count > 0) {
    chrome.action.setBadgeText({
      text: count.toString()
    });
    chrome.action.setBadgeBackgroundColor({
      color: '#f44336'
    });
  } else {
    chrome.action.setBadgeText({
      text: ''
    });
  }
}

/**
 * Reset badge when tab is closed or navigated away
 */
chrome.tabs.onRemoved.addListener((tabId) => {
  // Could track per-tab stats here if needed
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'loading') {
    // Reset badge when navigating to new page
    // (content script will update it again if needed)
  }
});

/**
 * Handle extension icon click (optional)
 */
chrome.action.onClicked.addListener((tab) => {
  // This won't fire if popup is defined in manifest
  // But can be used if you remove the popup and want custom behavior
});

/**
 * Context menu items (optional enhancement)
 */
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'addToWhitelist',
    title: 'Add user to whitelist',
    contexts: ['link'],
    documentUrlPatterns: [
      '*://*.reddit.com/*',
      '*://*.twitter.com/*',
      '*://*.x.com/*'
    ]
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === 'addToWhitelist') {
    // Extract username from link
    const url = info.linkUrl;
    let username = null;
    
    if (url.includes('reddit.com/user/')) {
      username = url.split('/user/')[1].split('/')[0];
    } else if (url.includes('twitter.com/') || url.includes('x.com/')) {
      username = url.split('.com/')[1].split('/')[0];
    }
    
    if (username) {
      // Add to whitelist
      chrome.storage.sync.get(['whitelist'], (data) => {
        const whitelist = data.whitelist || [];
        if (!whitelist.includes(username.toLowerCase())) {
          whitelist.push(username.toLowerCase());
          chrome.storage.sync.set({ whitelist });
          
          // Show notification
          chrome.notifications.create({
            type: 'basic',
            iconUrl: 'icons/icon48.png',
            title: 'User Whitelisted',
            message: `@${username} has been added to your whitelist`
          });
          
          // Notify content script to refresh
          chrome.tabs.sendMessage(tab.id, {
            action: 'updateWhitelist',
            whitelist
          });
        }
      });
    }
  }
});

/**
 * Alarm for periodic tasks (optional)
 */
chrome.alarms.create('cleanup', {
  periodInMinutes: 60
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === 'cleanup') {
    // Perform any cleanup tasks
    console.log('Running periodic cleanup...');
  }
});

/**
 * Handle storage changes
 */
chrome.storage.onChanged.addListener((changes, namespace) => {
  if (changes.enabled) {
    console.log('Extension enabled:', changes.enabled.newValue);
  }
  
  if (changes.whitelist) {
    console.log('Whitelist updated:', changes.whitelist.newValue);
  }
  
  if (changes.threshold) {
    console.log('Threshold updated:', changes.threshold.newValue);
  }
});

console.log('One Piece Spoiler Blocker background script loaded');