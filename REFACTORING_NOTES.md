# High Priority Refactoring - Training Window

## Summary

This refactoring addresses the high-priority issues identified in the commit review of `9becc92d`:

## Changes Made

### 1. ✅ CSS Audit
**Outcome**: No major issues found.
- `styles.css` contains general app styles (~991 lines)
- `course.css` contains course player styles with `.co-` namespace (~2677 lines)
- Both files use shared typography variables from `fluent-typography.css`
- Good separation of concerns, no significant duplication
- The size is due to feature richness, not poor organization

### 2. ✅ Error Boundaries
**New file**: `frontend/src/components/ErrorBoundary.tsx`
- React error boundary component for graceful error handling
- Prevents the entire app from crashing on component failures
- Provides user-friendly error messages with optional details
- Applied to `TrainingWindow` in `CoursePage.tsx`

### 3. ✅ Extract Complex State Management
**New hooks created**:

#### `frontend/src/hooks/useTrainingProgress.ts`
- Manages training progress, visited lessons, and completion state
- Implements sequential unlock logic with comprehensive documentation
- Provides navigation functions: `navigateToLesson`, `goToNext`, `goToPrevious`
- Handles course completion detection
- **115 lines of well-documented, reusable code**

#### `frontend/src/hooks/useClipTimer.ts`
- Manages the lesson progress timer/scrubber
- Handles play/pause/seek functionality
- Estimates lesson duration based on content length
- Provides smooth progress updates
- **156 lines of focused timer logic**

**Refactored**: `frontend/src/components/player/TrainingWindow.tsx`
- Reduced from 428 lines with 11+ pieces of state to cleaner hook-based architecture
- Removed manual state management for progress tracking
- Eliminated complex ref-based timer logic
- Improved readability and maintainability

### 4. ✅ Documentation
**Enhanced documentation in**:
- `useTrainingProgress.ts`: Detailed JSDoc for sequential unlock algorithm
- `useClipTimer.ts`: Timer behavior and integration with speech synthesis
- `useLessonSpeech.ts`: Browser support, voice selection, error handling
- `TrainingWindow.tsx`: Component-level documentation of features and business rules

**Key algorithm documented**: Sequential Unlock Logic
```
- First lesson is always unlocked
- Lesson N+1 unlocks when lesson N is completed
- Completion requires:
  1. Watching the full lesson (progress bar reaches end)
  2. Passing any knowledge check/quiz if present
- Users cannot skip ahead; they must complete lessons in order
```

### 5. ✅ Configurable Magic Numbers
**New file**: `frontend/src/config/trainingConfig.ts`
- Centralized configuration for training features
- Speech synthesis settings (charsPerSecond, rate, pitch)
- Duration constraints (minMs, maxMs)
- Progress tracking settings (updateIntervalMs)
- All magic numbers now have descriptive names and comments
- Future-ready: `getTrainingConfig()` function for user preferences

**Values extracted**:
- `14` chars/sec → `TRAINING_CONFIG.speech.charsPerSecond`
- `1.0` rate → `TRAINING_CONFIG.speech.rate`
- `1.0` pitch → `TRAINING_CONFIG.speech.pitch`
- `5000`ms → `TRAINING_CONFIG.duration.minMs`
- `180000`ms → `TRAINING_CONFIG.duration.maxMs`
- `100`ms → `TRAINING_CONFIG.progress.updateIntervalMs`

### 6. ✅ Improved Error Handling
**Enhanced**: `frontend/src/hooks/useLessonSpeech.ts`
- Added `"error"` status type
- Better error handling with try-catch around `speak()` calls
- Error callback option: `onError?: (error: SpeechSynthesisErrorEvent) => void`
- Returns `lastError` state for UI display
- Comprehensive error logging for debugging

## Benefits

### Code Quality
- **Reduced complexity**: TrainingWindow state management simplified
- **Better separation of concerns**: Hooks handle specific responsibilities
- **Improved testability**: Hooks can be tested in isolation
- **Enhanced maintainability**: Clear documentation and single responsibility

### User Experience
- **Graceful error handling**: App doesn't crash on speech synthesis errors
- **Better error messages**: Users see meaningful error feedback
- **Consistent behavior**: Configurable constants ensure uniform timing

### Developer Experience
- **Self-documenting code**: Extensive JSDoc comments
- **Easier debugging**: Named constants instead of magic numbers
- **Future-ready**: Configuration structure supports user preferences
- **Reusable hooks**: Progress tracking logic can be used elsewhere

## Testing Recommendations

1. **Error Boundary**: Force errors in TrainingWindow to verify graceful handling
2. **Sequential Unlock**: Test edge cases (first lesson, last lesson, quiz gates)
3. **Timer Accuracy**: Verify progress bar matches actual speech duration
4. **Configuration**: Test changing config values and observing behavior
5. **Browser Compatibility**: Test speech synthesis across Chrome, Safari, Firefox

## Migration Path

Existing functionality is preserved. No breaking changes.
Users and other components will see no difference in behavior, only improved reliability and maintainability.

## Future Enhancements

With this refactoring in place, we can now easily add:
- User-configurable speech rate (UI slider to adjust `TRAINING_CONFIG.speech.rate`)
- Voice selection preferences (save to `StudioSettings`)
- Analytics on completion rates (hook into `markComplete`)
- Accessibility improvements (screenreader announcements)
- A/B testing different unlock strategies (modify `useTrainingProgress`)
