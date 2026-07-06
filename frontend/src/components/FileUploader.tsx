import { useRef, useState } from "react";

interface Props {
  onFileSelected: (file: File) => void;
  selectedFile: File | null;
  disabled?: boolean;
}

const ACCEPT = ".pdf,.pptx";

export function FileUploader({ onFileSelected, selectedFile, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);

  function handleFiles(files: FileList | null) {
    if (files && files.length > 0) {
      onFileSelected(files[0]);
    }
  }

  return (
    <div
      className={`dropzone ${dragActive ? "dropzone--active" : ""} ${
        disabled ? "dropzone--disabled" : ""
      }`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragActive(true);
      }}
      onDragLeave={() => setDragActive(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragActive(false);
        if (!disabled) handleFiles(e.dataTransfer.files);
      }}
      onClick={() => !disabled && inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPT}
        hidden
        onChange={(e) => handleFiles(e.target.files)}
        disabled={disabled}
      />
      <div className="dropzone__icon">📄</div>
      {selectedFile ? (
        <div>
          <strong>{selectedFile.name}</strong>
          <p className="muted">{(selectedFile.size / 1024 / 1024).toFixed(2)} MB · click to change</p>
        </div>
      ) : (
        <div>
          <strong>Drop a PDF or PowerPoint here</strong>
          <p className="muted">or click to browse · PDF / PPTX</p>
        </div>
      )}
    </div>
  );
}
