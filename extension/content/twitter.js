/**
 * Twitter/X Content Script
 * Monitors Twitter for One Piece spoilers and blurs them
 */

// Import TensorFlow.js
const script = document.createElement('script');
script.src = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.11.0/dist/tf.min.js';
document.head.appendChild(script);

script.onload = async () => {
  const detectorScript = document.createElement('script');
  detectorScript.src = chrome.runtime.getURL('utils/detector.js');
  document.head.appendChild(detectorScript);
  
  detectorScript.onload = () => {
    console.log('One Piece Spoiler Blocker initialized on Twitter/X');
    initTwitterMonitor();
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
  
  isEnabled = data.enabled !== false;
  whitelist = data.whitelist || [];
  
  if (data.threshold) {
    spoilerDetector.setThreshold(data.threshold);
  }
}

/**
 * Check if user is whitelisted
 */
function isWhitelisted(username) {
  return whitelist.includes(username.toLowerCase().replace('@', ''));
}

/**
 * Extract text from tweet
 */
function extractTweetText(tweetElement) {
  // Twitter/X uses data-testid attributes
  const textEl = tweetElement.querySelector('[data-testid="tweetText"]');
  return textEl ? textEl.textContent : '';
}

/**
 * Extract username from tweet
 */
function extractUsername(tweetElement) {
  // Look for username link
  const usernameEl = tweetElement.querySelector('[data-testid="User-Name"] a[href*="/"]');
  if (usernameEl) {
    const href = usernameEl.getAttribute('href');
    const match = href.match(/\/([^\/]+)$/);
    return match ? match[1] : null;
  }
  return null;
}

/**
 * Create spoiler warning overlay
 */
function createSpoilerOverlay(element) {
  const overlay = document.createElement('div');
  overlay.className = 'spoiler-blocker-overlay spoiler-blocker-twitter';
  overlay.innerHTML = `
    <div class="spoiler-blocker-content">
      <div class="spoiler-blocker-icon">⚠️</div>
      <div class="spoiler-blocker-title">Potential One Piece Spoiler</div>
      <div class="spoiler-blocker-subtitle">AI detected possible spoiler content</div>
      <button class="spoiler-blocker-reveal">Show Anyway</button>
    </div>
  `;
  
  const revealBtn = overlay.querySelector('.spoiler-blocker-reveal');
  revealBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    element.classList.remove('spoiler-blurred');
    overlay.remove();
  });
  
  return overlay;
}

/**
 * Blur tweet element
 */
function blurTweet(element, confidence) {
  element.classList.add('spoiler-blurred');
  element.setAttribute('data-spoiler-confidence', confidence);
  
  const overlay = createSpoilerOverlay(element);
  
  element.style.position = 'relative';
  element.insertBefore(overlay, element.firstChild);
  
  spoilersBlocked++;
  
  chrome.runtime.sendMessage({
    action: 'updateBadge',
    count: spoilersBlocked
  });
}

/**
 * Process a single tweet
 */
async function processTweet(tweetElement) {
  if (tweetElement.hasAttribute('data-spoiler-checked')) {
    return;
  }
  tweetElement.setAttribute('data-spoiler-checked', 'true');
  
  const username = extractUsername(tweetElement);
  if (username && isWhitelisted(username)) {
    console.log(`Skipping whitelisted user: @${username}`);
    return;
  }
  
  const text = extractTweetText(tweetElement);
  if (!text || text.length < 10) {
    return;
  }
  
  try {
    const result = await spoilerDetector.detect(text);
    
    if (result.isSpoiler) {
      console.log(`Spoiler detected (${result.confidence}): ${text.substring(0, 50)}...`);
      blurTweet(tweetElement, result.confidence);
    }
    
  } catch (error) {
    console.error('Error processing tweet:', error);
  }
}

/**
 * Scan for tweets on the page
 */
async function scanTweets() {
  if (!isEnabled) return;
  
  // Twitter uses article elements for tweets
  const tweets = document.querySelectorAll('article[data-testid="tweet"]');
  
  if (tweets.length === 0) return;
  
  // Process in batches
  const batchSize = 5;
  const tweetsArray = Array.from(tweets);
  
  for (let i = 0; i < tweetsArray.length; i += batchSize) {
    const batch = tweetsArray.slice(i, i + batchSize);
    await Promise.all(batch.map(tweet => processTweet(tweet)));
    await new Promise(resolve => setTimeout(resolve, 100));
  }
}

/**
 * Setup mutation observer for infinite scroll
 */
function setupObserver() {
  const observer = new MutationObserver((mutations) => {
    clearTimeout(window.spoilerScanTimeout);
    window.spoilerScanTimeout = setTimeout(() => {
      scanTweets();
    }, 500);
  });
  
  // Observe the timeline
  const timeline = document.querySelector('[data-testid="primaryColumn"]') || document.body;
  
  observer.observe(timeline, {
    childList: true,
    subtree: true
  });
  
  return observer;
}

/**
 * Initialize Twitter monitor
 */
async function initTwitterMonitor() {
  await loadSettings();
  
  if (!isEnabled) {
    console.log('One Piece Spoiler Blocker is disabled');
    return;
  }
  
  await spoilerDetector.initialize();
  
  console.log('Performing initial scan...');
  await scanTweets();
  
  setupObserver();
  
  console.log('Twitter monitoring active');
}

/**
 * Listen for messages
 */
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === 'toggle') {
    isEnabled = message.enabled;
    if (isEnabled) {
      scanTweets();
    } else {
      document.querySelectorAll('.spoiler-blocker-overlay').forEach(el => el.remove());
      document.querySelectorAll('.spoiler-blurred').forEach(el => {
        el.classList.remove('spoiler-blurred');
      });
    }
  }
  
  if (message.action === 'updateWhitelist') {
    whitelist = message.whitelist;
    document.querySelectorAll('[data-spoiler-checked]').forEach(el => {
      el.removeAttribute('data-spoiler-checked');
    });
    scanTweets();
  }
  
  if (message.action === 'getStats') {
    sendResponse({ spoilersBlocked });
  }
});