/**
 * Spoiler Detector using TensorFlow.js
 * Handles model loading and inference
 */

class SpoilerDetector {
  constructor() {
    this.model = null;
    this.vocabulary = null;
    this.config = null;
    this.isReady = false;
    this.threshold = 0.7; // Confidence threshold for spoiler detection
  }

  /**
   * Initialize the detector by loading model and vocabulary
   */
  async initialize() {
    if (this.isReady) {
      return;
    }

    try {
      console.log('Loading TensorFlow.js model...');
      
      // Load model
      const modelPath = chrome.runtime.getURL('models/model.json');
      this.model = await tf.loadGraphModel(modelPath);
      
      // Load vocabulary
      const vocabPath = chrome.runtime.getURL('models/vocabulary.json');
      const vocabResponse = await fetch(vocabPath);
      this.vocabulary = await vocabResponse.json();
      
      // Load config
      const configPath = chrome.runtime.getURL('models/config.json');
      const configResponse = await fetch(configPath);
      this.config = await configResponse.json();
      
      this.isReady = true;
      console.log('Spoiler detector initialized successfully');
      console.log(`Vocabulary size: ${this.config.vocab_size}`);
      console.log(`Max length: ${this.config.max_length}`);
      
    } catch (error) {
      console.error('Failed to initialize spoiler detector:', error);
      throw error;
    }
  }

  /**
   * Clean and preprocess text
   */
  cleanText(text) {
    if (!text) return '';
    
    text = text.toLowerCase();
    
    // Remove URLs
    text = text.replace(/http\S+|www.\S+/g, ' url ');
    
    // Remove user mentions
    text = text.replace(/@\w+/g, ' mention ');
    
    // Handle hashtags - keep the word
    text = text.replace(/#(\w+)/g, '$1');
    
    // Remove special characters but keep some punctuation
    text = text.replace(/[^a-z0-9\s!?.,]/g, ' ');
    
    // Remove excessive whitespace
    text = text.replace(/\s+/g, ' ').trim();
    
    return text;
  }

  /**
   * Convert text to sequence of integers
   */
  textToSequence(text) {
    const words = text.split(' ');
    const sequence = words.map(word => {
      return this.vocabulary[word] !== undefined ? this.vocabulary[word] : 1; // 1 is <UNK>
    });
    
    // Pad or truncate to max_length
    const maxLength = this.config.max_length;
    
    if (sequence.length < maxLength) {
      // Pad with zeros
      return [...sequence, ...Array(maxLength - sequence.length).fill(0)];
    } else {
      // Truncate
      return sequence.slice(0, maxLength);
    }
  }

  /**
   * Detect if text contains spoilers
   * @param {string} text - Text to analyze
   * @returns {Promise<{isSpoiler: boolean, confidence: number}>}
   */
  async detect(text) {
    if (!this.isReady) {
      await this.initialize();
    }

    try {
      // Preprocess text
      const cleanedText = this.cleanText(text);
      
      if (!cleanedText || cleanedText.length === 0) {
        return { isSpoiler: false, confidence: 0 };
      }

      // Convert to sequence
      const sequence = this.textToSequence(cleanedText);
      
      // Create tensor (batch size of 1)
      const inputTensor = tf.tensor2d([sequence], [1, this.config.max_length]);
      
      // Run inference
      const prediction = this.model.predict(inputTensor);
      const confidence = (await prediction.data())[0];
      
      // Clean up tensors
      inputTensor.dispose();
      prediction.dispose();
      
      const isSpoiler = confidence >= this.threshold;
      
      return {
        isSpoiler,
        confidence: parseFloat(confidence.toFixed(3))
      };
      
    } catch (error) {
      console.error('Error during spoiler detection:', error);
      return { isSpoiler: false, confidence: 0, error: error.message };
    }
  }

  /**
   * Batch detection for multiple texts
   * More efficient than calling detect() multiple times
   */
  async detectBatch(texts) {
    if (!this.isReady) {
      await this.initialize();
    }

    try {
      // Preprocess all texts
      const sequences = texts.map(text => {
        const cleaned = this.cleanText(text);
        return this.textToSequence(cleaned);
      });
      
      // Create batch tensor
      const inputTensor = tf.tensor2d(sequences, [texts.length, this.config.max_length]);
      
      // Run inference
      const predictions = this.model.predict(inputTensor);
      const confidences = await predictions.data();
      
      // Clean up
      inputTensor.dispose();
      predictions.dispose();
      
      // Format results
      return Array.from(confidences).map(confidence => ({
        isSpoiler: confidence >= this.threshold,
        confidence: parseFloat(confidence.toFixed(3))
      }));
      
    } catch (error) {
      console.error('Error during batch detection:', error);
      return texts.map(() => ({ isSpoiler: false, confidence: 0, error: error.message }));
    }
  }

  /**
   * Set detection threshold
   */
  setThreshold(threshold) {
    this.threshold = Math.max(0, Math.min(1, threshold));
    console.log(`Detection threshold set to ${this.threshold}`);
  }

  /**
   * Get current threshold
   */
  getThreshold() {
    return this.threshold;
  }
}

// Create singleton instance
const spoilerDetector = new SpoilerDetector();