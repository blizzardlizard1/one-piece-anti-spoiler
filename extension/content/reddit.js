/**
 * Reddit Content Script
 * Monitors Reddit for One Piece spoilers and blurs them
 */

// Import TensorFlow.js (injected via manifest)
const script = document.createElement('script');
script.src = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.11.0/dist/tf.min.js';
document.head.appendChild(script);

// Wait for TensorFlow.js and detector to load
script.onload = async () => {
  // Load detector utility
  const detectorScript = document.createElement('script');
  detectorScript.src = chrome.runtime.getURL('utils/detector.js');
  document.head.appendChild(detectorScript);
  
  detectorScript.onload = () => {
    console.log('One Piece Spoiler Blocker initialized on Reddit');
    initRedditMonitor();
  };
};

let isEnabled = true;
let whitelist = [];
let spoilersBlocked = 0;

/**
 * Load extension settings
 */
async function loadSettings() {
  const data = await chrome.storage.sync.get(['enabled', 'whitelist', 'threshold']);
  
  isEnabled = data.enabled !== false; // Default to true
  whitelist = data.whitelist || [];
  
  if (data.threshold) {
    spoilerDetector.setThreshold(data.threshold);
  }
}

/**
 * Check if user is whitelisted
 */
function isWhitelisted(username) {
  return whitelist.includes(username.toLowerCase());
}

/**
 * Extract text from Reddit post
 */
function extractPostText(postElement) {
  // Try multiple selectors for different Reddit layouts
  const titleEl = postElement.querySelector('[data-test-id="post-content"] h3') ||
                  postElement.querySelector('h3') ||
                  postElement.querySelector('[slot="title"]');
  
  const bodyEl = postElement.querySelector('[data-test-id="post-content"] > div:last-child') ||
                 postElement.querySelector('[data-click-id="text"]');
  
  const title = titleEl ? titleEl.textContent : '';
  const body = bodyEl ? bodyEl.textContent : '';
  
  return `${title} ${body}`.trim();
}

/**
 * Extract username from Reddit post
 */
function extractUsername(postElement) {
  const authorLink = postElement.querySelector('a[href*="/user/"]');
  if (authorLink) {
    const href = authorLink.getAttribute('href');
    const match = href.match(/\/user\/([^\/]+)/);
    return match ? match[1] : null;
  }
  return null;
}

/**
 * Create spoiler warning overlay
 */
function createSpoilerOverlay(element) {
  const overlay = document.createElement('div');
  overlay.className = 'spoiler-blocker-overlay';
  overlay.innerHTML = `
    <div class="spoiler-blocker-content">
      <div class="spoiler-blocker-icon">⚠️</div>
      <div class="spoiler-blocker-title">Potential One Piece Spoiler Detected</div>
      <div class="spoiler-blocker-subtitle">AI detected possible spoiler content</div>
      <button class="spoiler-blocker-reveal">Show Anyway</button>
    </div>
  `;
  
  // Reveal button handler
  const revealBtn = overlay.querySelector('.spoiler-blocker-reveal');
  revealBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    element.classList.remove('spoiler-blurred');
    overlay.remove();
  });
  
  return overlay;
}

/**
 * Blur element and add overlay
 */
function blurElement(element, confidence) {
  // Add blur class
  element.classList.add('spoiler-blurred');
  
  // Add data attribute for debugging
  element.setAttribute('data-spoiler-confidence', confidence);
  
  // Create and insert overlay
  const overlay = createSpoilerOverlay(element);
  
  // Insert overlay relative to element
  element.style.position = 'relative';
  element.insertBefore(overlay, element.firstChild);
  
  // Increment counter
  spoilersBlocked++;
  
  // Update badge
  chrome.runtime.sendMessage({
    action: 'updateBadge',
    count: spoilersBlocked
  });
}

/**
 * Process a single Reddit post
 */
async function processPost(postElement) {
  // Skip if already processed
  if (postElement.hasAttribute('data-spoiler-checked')) {
    return;
  }
  postElement.setAttribute('data-spoiler-checked', 'true');
  
  // Extract username
  const username = extractUsername(postElement);
  if (username && isWhitelisted(username)) {
    console.log(`Skipping whitelisted user: ${username}`);
    return;
  }
  
  // Extract text
  const text = extractPostText(postElement);
  if (!text || text.length < 20) {
    return; // Skip very short posts
  }
  
  try {
    // Detect spoilers
    const result = await spoilerDetector.detect(text);
    
    if (result.isSpoiler) {
      console.log(`Spoiler detected (${result.confidence}): ${text.substring(0, 50)}...`);
      blurElement(postElement, result.confidence);
    }
    
  } catch (error) {
    console.error('Error processing post:', error);
  }
}

/**
 * Find and process all posts
 */
async function scanPosts() {
  if (!isEnabled) return;
  
  // Reddit uses different selectors based on layout
  const postSelectors = [
    'shreddit-post',
    '[data-testid="post-container"]',
    'div[data-click-id="background"]'
  ];
  
  let posts = [];
  for (const selector of postSelectors) {
    const elements = document.querySelectorAll(selector);
    if (elements.length > 0) {
      posts = Array.from(elements);
      break;
    }
  }
  
  // Process posts in batches to avoid overwhelming the page
  const batchSize = 5;
  for (let i = 0; i < posts.length; i += batchSize) {
    const batch = posts.slice(i, i + batchSize);
    await Promise.all(batch.map(post => processPost(post)));
    
    // Small delay between batches
    await new Promise(resolve => setTimeout(resolve, 100));
  }
}

/**
 * Monitor for new posts (infinite scroll)
 */
function setupObserver() {
  const observer = new MutationObserver((mutations) => {
    // Debounce: wait a bit before scanning
    clearTimeout(window.spoilerScanTimeout);
    window.spoilerScanTimeout = setTimeout(() => {
      scanPosts();
    }, 500);
  });
  
  observer.observe(document.body, {
    childList: true,
    subtree: true
  });
  
  return observer;
}

/**
 * Initialize Reddit monitor
 */
async function initRedditMonitor() {
  // Load settings
  await loadSettings();
  
  if (!isEnabled) {
    console.log('One Piece Spoiler Blocker is disabled');
    return;
  }
  
  // Wait for detector to be ready
  await spoilerDetector.initialize();
  
  // Initial scan
  console.log('Performing initial scan...');
  await scanPosts();
  
  // Setup mutation observer for new posts
  setupObserver();
  
  console.log('Reddit monitoring active');
}

/**
 * Listen for messages from popup/background
 */
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'toggle') {
    isEnabled = message.enabled;
    if (isEnabled) {
      scanPosts();
    } else {
      // Remove all overlays
      document.querySelectorAll('.spoiler-blocker-overlay').forEach(el => el.remove());
      document.querySelectorAll('.spoiler-blurred').forEach(el => {
        el.classList.remove('spoiler-blurred');
      });
    }
  }
  
  if (message.action === 'updateWhitelist') {
    whitelist = message.whitelist;
    // Re-scan with new whitelist
    document.querySelectorAll('[data-spoiler-checked]').forEach(el => {
      el.removeAttribute('data-spoiler-checked');
    });
    scanPosts();
  }
  
  if (message.action === 'getStats') {
    sendResponse({ spoilersBlocked });
  }
});