import { imageUrl } from "../api/trainingApi";
import type { SlideSpec } from "../types/training";

interface Props {
  documentId: string;
  slides: SlideSpec[];
}

function SlideCard({ documentId, slide, index }: { documentId: string; slide: SlideSpec; index: number }) {
  return (
    <div className={`slide slide--${slide.layout}`}>
      <div className="slide__num">{index + 1}</div>
      <div className="slide__layout-tag">{slide.layout}</div>
      <h4 className="slide__title">{slide.title || "(untitled)"}</h4>

      {slide.image_id && (
        <img
          className="slide__img"
          src={imageUrl(documentId, slide.image_id)}
          alt={slide.title}
          loading="lazy"
        />
      )}

      {slide.bullets.length > 0 && (
        <ul className="slide__bullets">
          {slide.bullets.map((b, i) => (
            <li key={i}>{b}</li>
          ))}
        </ul>
      )}

      {slide.quiz && (
        <div className="quiz">
          <p className="quiz__q">{slide.quiz.question}</p>
          <ol type="A" className="quiz__opts">
            {slide.quiz.options.map((o, i) => (
              <li key={i} className={i === slide.quiz!.correct_index ? "quiz__opt--correct" : ""}>
                {o}
              </li>
            ))}
          </ol>
        </div>
      )}

      {slide.speaker_notes && (
        <details className="slide__notes">
          <summary>Speaker notes</summary>
          <p>{slide.speaker_notes}</p>
        </details>
      )}

      {slide.source_pages.length > 0 && (
        <div className="slide__source">Source: pages {slide.source_pages.join(", ")}</div>
      )}
    </div>
  );
}

export function TrainingPreview({ documentId, slides }: Props) {
  return (
    <div>
      <h3>Generated deck · {slides.length} slides</h3>
      <div className="slide-grid">
        {slides.map((slide, i) => (
          <SlideCard key={slide.slide_id || i} documentId={documentId} slide={slide} index={i} />
        ))}
      </div>
    </div>
  );
}
