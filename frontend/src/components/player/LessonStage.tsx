import { useState } from "react";
import type { CourseLesson } from "../../types/course";
import { assetUrl } from "../../api/courseApi";

interface Props {
  lesson: CourseLesson;
  onZoom: (src: string, caption: string) => void;
}

export function LessonStage({ lesson, onZoom }: Props) {
  const hasImage = Boolean(lesson.slide_image_url);
  const caption = lesson.source_file
    ? `${lesson.source_file}${lesson.source_page ? ` · slide ${lesson.source_page}` : ""}`
    : "";

  return (
    <section className={`co-lesson ${hasImage ? "" : "co-lesson--textual"}`}>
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

        {lesson.quiz && <QuizBlock question={lesson.quiz.question} options={lesson.quiz.options} correctIndex={lesson.quiz.correct_index} />}
      </aside>
    </section>
  );
}

function QuizBlock({ question, options, correctIndex }: { question: string; options: string[]; correctIndex: number }) {
  const [selected, setSelected] = useState<number | null>(null);
  return (
    <div className="co-quiz">
      <span className="co-quiz__tag">Knowledge check</span>
      <p className="co-quiz__question">{question}</p>
      <div className="co-quiz__options">
        {options.map((option, i) => {
          let cls = "co-quiz__option";
          if (selected !== null) {
            if (i === correctIndex) cls += " is-correct";
            else if (i === selected) cls += " is-wrong";
          }
          return (
            <button key={i} type="button" className={cls} onClick={() => setSelected(i)} disabled={selected !== null}>
              {option}
            </button>
          );
        })}
      </div>
      {selected !== null && (
        <p className="co-quiz__result">
          {selected === correctIndex ? "Correct." : `Not quite — the correct answer is highlighted.`}
        </p>
      )}
    </div>
  );
}
