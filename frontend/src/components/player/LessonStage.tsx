import { useState } from "react";
import type { CourseLesson } from "../../types/course";
import { assetUrl } from "../../api/courseApi";

interface Props {
  lesson: CourseLesson;
  onZoom: (src: string, caption: string) => void;
  highlight?: boolean;
  /** Trainee video mode: hide narration copy; quiz only when gated. */
  traineeMode?: boolean;
  showQuiz?: boolean;
  onQuizPassed?: () => void;
}

export function LessonStage({
  lesson,
  onZoom,
  highlight,
  traineeMode = false,
  showQuiz = false,
  onQuizPassed,
}: Props) {
  const hasImage = Boolean(lesson.slide_image_url);
  const caption = lesson.source_file
    ? `${lesson.source_file}${lesson.source_page ? ` · slide ${lesson.source_page}` : ""}`
    : "";

  if (traineeMode) {
    return (
      <section className={`co-lesson co-lesson--trainee ${hasImage ? "" : "co-lesson--textual"} ${highlight ? "is-flash" : ""}`}>
        <div className="co-trainee-screen">
          {hasImage ? (
            <figure className="co-evidence co-evidence--trainee">
              <button
                type="button"
                className="co-evidence__frame"
                onClick={() => onZoom(assetUrl(lesson.slide_image_url), caption || lesson.title)}
                aria-label="Zoom slide"
              >
                <img src={assetUrl(lesson.slide_image_url)} alt="" />
              </button>
            </figure>
          ) : (
            <div className="co-trainee-blank" aria-hidden>
              <span className="co-trainee-blank__mark">Lesson</span>
            </div>
          )}
        </div>

        {showQuiz && lesson.quiz && (
          <aside className="co-panel co-panel--quiz-gate">
            <QuizBlock
              question={lesson.quiz.question}
              options={lesson.quiz.options}
              correctIndex={lesson.quiz.correct_index}
              onPassed={onQuizPassed}
            />
          </aside>
        )}
      </section>
    );
  }

  return (
    <section className={`co-lesson ${hasImage ? "" : "co-lesson--textual"} ${highlight ? "is-flash" : ""}`}>
      {hasImage && (
        <figure className="co-evidence">
          <button
            type="button"
            className="co-evidence__frame"
            onClick={() => onZoom(assetUrl(lesson.slide_image_url), caption || lesson.title)}
            aria-label="Zoom slide"
          >
            <img src={assetUrl(lesson.slide_image_url)} alt={lesson.title} />
          </button>
          {caption && <figcaption className="co-evidence__caption">Source · {caption}</figcaption>}
        </figure>
      )}

      <aside className="co-panel">
        {lesson.eyebrow && <div className="co-panel__eyebrow">{lesson.eyebrow}</div>}
        <h2 className="co-panel__title">{lesson.title}</h2>
        {lesson.summary && <p className="co-panel__summary">{lesson.summary}</p>}

        {lesson.points.length > 0 && (
          <ul className="co-panel__points">
            {lesson.points.map((point, i) => (
              <li key={i}>{point}</li>
            ))}
          </ul>
        )}

        {lesson.callout && <div className="co-panel__callout">{lesson.callout}</div>}

        {lesson.checkpoint && (
          <div className={`co-checkpoint co-checkpoint--${lesson.checkpoint.kind}`}>
            <span className="co-checkpoint__tag">Checkpoint</span>
            <p>{lesson.checkpoint.prompt}</p>
          </div>
        )}

        {lesson.quiz && (
          <QuizBlock
            question={lesson.quiz.question}
            options={lesson.quiz.options}
            correctIndex={lesson.quiz.correct_index}
          />
        )}
      </aside>
    </section>
  );
}

/** Learner-facing check: grades the attempt without revealing the key. */
function QuizBlock({
  question,
  options,
  correctIndex,
  onPassed,
}: {
  question: string;
  options: string[];
  correctIndex: number;
  onPassed?: () => void;
}) {
  const [selected, setSelected] = useState<number | null>(null);
  const answered = selected !== null;
  const isCorrect = answered && selected === correctIndex;

  function choose(i: number) {
    if (answered) return;
    setSelected(i);
    if (i === correctIndex) onPassed?.();
  }

  return (
    <div className="co-quiz">
      <span className="co-quiz__tag">Knowledge check</span>
      <p className="co-quiz__question">{question}</p>
      <div className="co-quiz__options" role="group" aria-label="Answer choices">
        {options.map((option, i) => {
          let cls = "co-quiz__option";
          if (answered && i === selected) {
            cls += isCorrect ? " is-correct" : " is-wrong";
          }
          return (
            <button
              key={i}
              type="button"
              className={cls}
              onClick={() => choose(i)}
              disabled={answered}
              aria-pressed={selected === i}
            >
              {option}
            </button>
          );
        })}
      </div>
      {answered && (
        <div className="co-quiz__result-row">
          <p className={`co-quiz__result ${isCorrect ? "is-ok" : "is-err"}`}>
            {isCorrect ? "Correct." : "Incorrect. Review the lesson and try again."}
          </p>
          {!isCorrect && (
            <button type="button" className="co-btn co-btn--ghost co-btn--sm" onClick={() => setSelected(null)}>
              Try again
            </button>
          )}
        </div>
      )}
    </div>
  );
}
