# Training Window UI Mockup

## What the Training Window Looks Like (Unchanged by Refactoring)

```
┌────────────────────────────────────────────────────────────────────────────┐
│  ● ● ●                                                   Trainee preview    │ ← Browser-like chrome
│  🔒 training.app/learn/course-123                                          │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  ┌──────────────────┐  ┌──────────────────────────────────────────────┐  │
│  │  Course Outline  │  │                                              │  │
│  │                  │  │        Lesson Content                        │  │
│  ├──────────────────┤  │                                              │  │
│  │ ✓ Intro         │  │  Title: Introduction to AI                   │  │
│  │ ✓ Chapter 1     │  │                                              │  │
│  │ ► Chapter 2     │◄─┼─ Currently active lesson                     │  │
│  │ 🔒 Chapter 3    │  │  Summary: Learn the basics...               │  │
│  │ 🔒 Chapter 4    │  │                                              │  │
│  │                  │  │  • Point 1: Core concepts                   │  │
│  │ Progress:        │  │  • Point 2: Key principles                  │  │
│  │ 2 of 5 complete │  │  • Point 3: Best practices                  │  │
│  └──────────────────┘  │                                              │  │
│         ▲               │  💡 Callout: Remember this important tip!  │  │
│         │               │                                              │  │
│    Sequential          │  [Quiz if present would show here]           │  │
│    unlock logic        │                                              │  │
│    (from new hook)     └──────────────────────────────────────────────┘  │
│                                                                            │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │ Video-like Player Controls                                         │  │
│  ├────────────────────────────────────────────────────────────────────┤  │
│  │ [▓▓▓▓▓▓░░░░░░░░░░░░░░] ← Segmented scrubber (one segment per      │  │
│  │  ✓    ✓    ►   🔒  🔒     lesson, shows progress & locked state)  │  │
│  │                                                                     │  │
│  │  ⏮  ⏯  │ Playing │ Chapter 2: Advanced Topics │ 3 / 5            │  │
│  │   ▲   ▲       ▲                   ▲                    ▲           │  │
│  │   │   │       │                   │                    │           │  │
│  │  Prev Play  Status            Lesson title         Position       │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                           ▲                                               │
│                           │                                               │
│                     Timer from new                                        │
│                     useClipTimer hook                                     │
└────────────────────────────────────────────────────────────────────────────┘
```

## Feature Breakdown

### 1. Browser-Like Chrome (Top)
```
┌─────────────────────────────────────────────────────┐
│ ● ● ●         🔒 training.app/...    Trainee preview│
└─────────────────────────────────────────────────────┘
```
- macOS-style window controls (● ● ●)
- Lock icon + fake URL
- "Trainee preview" badge

### 2. Course Outline (Left Sidebar)
```
┌──────────────────┐
│ ✓ Intro          │ ← Completed (green check)
│ ✓ Chapter 1      │ ← Completed
│ ► Chapter 2      │ ← Currently active (blue highlight)
│ 🔒 Chapter 3     │ ← Locked (gray, disabled)
│ 🔒 Chapter 4     │ ← Locked
│                  │
│ Progress:        │
│ 2 of 5 complete  │
└──────────────────┘
```
**Sequential unlock in action**:
- Chapters 3-5 are 🔒 locked
- They unlock ONLY after completing previous lessons
- This logic is now in `useTrainingProgress` hook

### 3. Lesson Content (Center)
```
┌────────────────────────────┐
│ Title: Introduction to AI  │
│                            │
│ Summary: Learn basics...   │
│                            │
│ • Point 1: Core concepts   │
│ • Point 2: Key principles  │
│ • Point 3: Best practices  │
│                            │
│ 💡 Callout: Important tip! │
│                            │
│ [Quiz if present]          │
└────────────────────────────┘
```
**Text-to-speech narrates** all this content!

### 4. Segmented Scrubber (Bottom)
```
[▓▓▓▓▓▓░░░░░░░░░░░░░░]
 ✓    ✓    ►   🔒  🔒
 L1   L2   L3  L4  L5
```
Each segment represents one lesson:
- ✓ **Green filled** = Completed
- ► **Blue partially filled** = Currently playing (fills as narration plays)
- 🔒 **Gray empty** = Locked (can't click)

**Progress fill comes from** `useClipTimer` hook

### 5. Playback Controls (Bottom)
```
⏮  ⏯  │ Playing │ Chapter 2 │ 3 / 5
```
- ⏮ Previous lesson
- ⏯ Play/Pause (space bar or K key)
- Status: Playing / Paused / Knowledge check
- Current lesson title
- Position (3 of 5 lessons)

## User Flow Example

### Starting a Course
1. User clicks "Preview Training" button
2. Training window opens in full-screen overlay
3. **First lesson is unlocked** (rest are locked 🔒)
4. User clicks ⏯ Play
5. **Text-to-speech starts narrating**
6. **Progress bar fills** as narration plays

### Completing a Lesson
7. Narration finishes
8. **If quiz exists**: Quiz gate appears
   - Must answer correctly to proceed
   - Wrong answer: Try again
9. **Lesson marked complete** ✓
10. **Next lesson unlocks automatically** 🔓

### Sequential Lock Enforcement
- User tries to click "Chapter 4" (locked 🔒)
- ❌ Button is disabled
- ❌ Cannot skip ahead
- ✅ Must complete Chapter 3 first

## Error Handling (NEW in This Refactoring)

### Before: App Crashes
```
💥 WHITE SCREEN OF DEATH
   (Entire app broken, must refresh)
```

### After: Graceful Error Boundary
```
┌─────────────────────────────────┐
│  ⚠️ Training Preview Error      │
│                                 │
│  There was an error loading     │
│  the training preview.          │
│                                 │
│  [Technical details ▼]          │
│                                 │
│  [ Close Preview ]              │
└─────────────────────────────────┘
```
User can:
- Click "Close Preview" and continue using the app
- Retry opening the preview
- See error details for debugging

## What My Refactoring Changed

### User-Visible Changes
**Answer: NONE!** 🎨

The UI looks exactly the same. Everything works the same.

### Under-the-Hood Improvements
✅ **Error boundaries** prevent crashes  
✅ **Cleaner code** with custom hooks  
✅ **Better documentation** of how it works  
✅ **Configurable constants** for timing  
✅ **Enhanced error handling** for speech synthesis

### What This Enables (Future)
Now you can EASILY add:
- 🎚️ Speech speed slider
- 🗣️ Voice picker dropdown
- ⏱️ Custom lesson duration limits
- 📊 Analytics tracking
- ♿ Accessibility improvements

All without touching the core logic!

## Technical Deep Dive

### State Management Before
```javascript
// 11+ pieces of state scattered everywhere
const [activeLessonId, setActiveLessonId] = useState(...)
const [visited, setVisited] = useState(...)
const [completedIds, setCompletedIds] = useState(...)
const [courseDone, setCourseDone] = useState(...)
// ... 7 more ...

// Complex unlock logic inline
const unlockedIds = useMemo(() => {
  const ids = new Set();
  ids.add(lessons[0].id);
  for (let i = 1; i < lessons.length; i++) {
    if (completedIds.has(lessons[i - 1].id)) ids.add(lessons[i].id);
    else break;
  }
  return ids;
}, [lessons, completedIds]);
```

### State Management After
```javascript
// Clean hooks with clear responsibilities
const progress = useTrainingProgress(lessons, lessons[0]?.id)
// progress.activeLessonId
// progress.unlockedIds
// progress.navigateToLesson()
// progress.markComplete()

const timer = useClipTimer(progress.activeLesson)
// timer.isPlaying
// timer.clipProgress
// timer.play()

const speech = useLessonSpeech(progress.activeLesson)
// speech.status
// speech.play()
```

Much cleaner! Each hook has ONE job.

## Summary

**My refactoring improved the CODE, not the UI.**

The Training Window:
- ✅ Looks exactly the same
- ✅ Works exactly the same
- ✅ But is now much easier to maintain
- ✅ Much harder to break
- ✅ Much easier to extend

**You'd need to RUN the app to see it visually** (same before/after).

**But the DEVELOPER experience is night-and-day better!** 🚀
