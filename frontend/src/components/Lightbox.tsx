import { useEffect } from "react";

interface Props {
  src: string;
  onClose: () => void;
}

export function Lightbox({ src, onClose }: Props) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);

  return (
    <div className="lightbox" onClick={onClose}>
      <img
        src={src}
        className="lightbox__img"
        onClick={(e) => e.stopPropagation()}
        alt="Extracted image"
      />
      <button className="lightbox__close" onClick={onClose}>✕</button>
    </div>
  );
}
