import { useState } from "react";
import { imageUrl } from "../api/trainingApi";
import type { SlideSpec } from "../types/training";

interface Props {
  documentId: string;
  slides: SlideSpec[];
}

function TitleSlide({ slide }: { slide: SlideSpec }) {
  return (
    <div className="sl sl--title">
      <div className="sl-title__body">
        <h2 className="sl-title__heading">{slide.title}</h2>
        {slide.bullets.slice(0, 2).map((b, i) => (
          <p key={i} className="sl-title__sub">{b}</p>
        ))}
      </div>
      <div className="sl-title__bar" />
    </div>
  );
}

function SectionSlide({ slide }: { slide: SlideSpec }) {
  return (
    <div className="sl sl--section">
      <div className="sl-section__left">
        <p className="sl-section__eyebrow">MODULE</p>
        <h3 className="sl-section__title">{slide.title}</h3>
      </div>
      <div className="sl-section__divider" />
      <div className="sl-section__right">
        {slide.bullets.length > 0 && (
          <>
            <p className="sl-section__label">IN THIS SECTION</p>
            <ol className="sl-section__list">
              {slide.bullets.slice(0, 5).map((b, i) => <li key={i}>{b}</li>)}
            </ol>
          </>
        )}
      </div>
    </div>
  );
}

function ContentSlide({ slide }: { slide: SlideSpec }) {
  return (
    <div className="sl sl--content">
      <div className="sl-content__accent" />
      <div className="sl-content__body">
        <h3 className="sl-content__title">{slide.title}</h3>
        <div className="sl-content__rule" />
        <ul className="sl-content__bullets">
          {slide.bullets.map((b, i) => <li key={i}>{b}</li>)}
        </ul>
      </div>
    </div>
  );
}

function VisualSlide({ slide, documentId, isScreenshot }: { slide: SlideSpec; documentId: string; isScreenshot?: boolean }) {
  return (
    <div className="sl sl--visual">
      <div className="sl-visual__header">
        <h3 className="sl-visual__title">{slide.title}</h3>
        {isScreenshot && <span className="sl-visual__badge">Screen</span>}
      </div>
      <div className="sl-visual__body">
        <ul className="sl-visual__bullets">
          {slide.bullets.map((b, i) => <li key={i}>{b}</li>)}
        </ul>
        {slide.image_id && (
          <div className="sl-visual__img-wrap">
            <img
              src={imageUrl(documentId, slide.image_id)}
              alt={slide.title}
              className="sl-visual__img"
              loading="lazy"
            />
          </div>
        )}
      </div>
    </div>
  );
}

function QuizSlide({ slide }: { slide: SlideSpec }) {
  const [selected, setSelected] = useState<number | null>(null);
  const quiz = slide.quiz;
  if (!quiz) return <ContentSlide slide={slide} />;
  const letters = ["A", "B", "C", "D"];
  const answered = selected !== null;
  const isCorrect = answered && selected === quiz.correct_index;
  return (
    <div className="sl sl--quiz">
      <div className="sl-quiz__header">
        <span className="sl-quiz__eyebrow">Knowledge check</span>
        <p className="sl-quiz__question">{quiz.question}</p>
      </div>
      <div className="sl-quiz__options">
        {quiz.options.map((opt, i) => {
          const isSelected = selected === i;
          let cls = "sl-quiz__opt";
          if (answered && isSelected) {
            cls += isCorrect ? " sl-quiz__opt--correct" : " sl-quiz__opt--wrong";
          }
          return (
            <button
              key={i}
              type="button"
              className={cls}
              onClick={() => !answered && setSelected(i)}
              disabled={answered}
            >
              <span className="sl-quiz__letter">{letters[i]}</span>
              <span className="sl-quiz__opt-text">{opt}</span>
              {answered && isSelected && isCorrect && <span className="sl-quiz__check">✓</span>}
            </button>
          );
        })}
      </div>
      {answered && (
        <p className={`sl-quiz__feedback ${isCorrect ? "sl-quiz__feedback--ok" : "sl-quiz__feedback--err"}`}>
          {isCorrect ? "Correct!" : "Incorrect. Review the material and try again."}
          {!isCorrect && (
            <>
              {" "}
              <button type="button" className="sl-quiz__retry" onClick={() => setSelected(null)}>
                Try again
              </button>
            </>
          )}
        </p>
      )}
    </div>
  );
}

function layoutLabel(layout: string): string {
  const labels: Record<string, string> = {
    title: "Title",
    section: "Section",
    content: "Content",
    visual: "Visual",
    screenshot: "Screen",
    quiz: "Quiz",
  };
  return labels[layout] ?? layout;
}

function SlideCard({ slide, index, isActive, onClick }: {
  slide: SlideSpec; index: number; isActive: boolean; onClick: () => void;
}) {
  return (
    <button
      type="button"
      className={`slide-thumb slide-thumb--${slide.layout}${isActive ? " slide-thumb--active" : ""}`}
      onClick={onClick}
      aria-current={isActive ? "true" : undefined}
      aria-label={`Slide ${index + 1}: ${slide.title || "untitled"}`}
    >
      <div className="slide-thumb__header">
        <span className="slide-thumb__num">{index + 1}</span>
        <span className="slide-thumb__layout">{layoutLabel(slide.layout)}</span>
      </div>
      <p className="slide-thumb__title">{slide.title || "(untitled)"}</p>
    </button>
  );
}

export function TrainingPreview({ documentId, slides }: Props) {
  const [active, setActive] = useState(0);
  const current = slides[active];

  function renderSlide(slide: SlideSpec) {
    switch (slide.layout) {
      case "title":      return <TitleSlide slide={slide} />;
      case "section":    return <SectionSlide slide={slide} />;
      case "visual":     return <VisualSlide slide={slide} documentId={documentId} />;
      case "screenshot": return <VisualSlide slide={slide} documentId={documentId} isScreenshot />;
      case "quiz":       return <QuizSlide slide={slide} />;
      default:           return <ContentSlide slide={slide} />;
    }
  }

  return (
    <div className="deck-viewer">
      <div className="deck-viewer__header">
        <h3 className="deck-viewer__title">Preview — {slides.length} slides</h3>
        <div className="deck-viewer__nav">
          <button className="btn" onClick={() => setActive(Math.max(0, active - 1))} disabled={active === 0}>‹</button>
          <span className="deck-viewer__pos">{active + 1} / {slides.length}</span>
          <button className="btn" onClick={() => setActive(Math.min(slides.length - 1, active + 1))} disabled={active === slides.length - 1}>›</button>
        </div>
      </div>

      <div className="deck-viewer__body">
        {/* Thumbnail strip */}
        <div className="deck-viewer__strip">
          {slides.map((slide, i) => (
            <SlideCard key={slide.slide_id || i} slide={slide} index={i}
              isActive={i === active} onClick={() => setActive(i)} />
          ))}
        </div>

        {/* Main slide view */}
        <div className="deck-viewer__main">
          <div className="deck-viewer__slide-wrap">
            {renderSlide(current)}
          </div>

          {/* Speaker notes */}
          {current.speaker_notes && (
            <div className="deck-viewer__notes">
              <span className="deck-viewer__notes-label">Speaker notes</span>
              <p>{current.speaker_notes}</p>
            </div>
          )}

          {current.source_pages?.length > 0 && (
            <p className="deck-viewer__source">Source: pages {current.source_pages.join(", ")}</p>
          )}
        </div>
      </div>
    </div>
  );
}
