/**
 * Configuration constants for the training preview and speech synthesis features.
 * These values control timing, speech parameters, and UI behavior.
 */

export const TRAINING_CONFIG = {
  /**
   * Speech synthesis settings
   */
  speech: {
    /** Average characters per second for narration (used to estimate duration) */
    charsPerSecond: 14,
    
    /** Speech rate (1.0 = normal speed) */
    rate: 1.0,
    
    /** Speech pitch (1.0 = normal pitch) */
    pitch: 1.0,
  },

  /**
   * Duration constraints for the lesson scrubber/timeline
   */
  duration: {
    /** Minimum lesson duration in milliseconds */
    minMs: 5_000,
    
    /** Maximum lesson duration in milliseconds (3 minutes) */
    maxMs: 180_000,
  },

  /**
   * Progress tracking settings
   */
  progress: {
    /** Progress bar update interval in milliseconds */
    updateIntervalMs: 100,
  },
} as const;

/**
 * Get the effective training configuration.
 * In the future, this could merge with user preferences.
 */
export function getTrainingConfig() {
  return TRAINING_CONFIG;
}
