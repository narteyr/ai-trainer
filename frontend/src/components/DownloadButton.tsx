import { outputUrl } from "../api/trainingApi";

interface Props {
  jobId: string;
  disabled?: boolean;
}

export function DownloadButton({ jobId, disabled }: Props) {
  return (
    <a
      className={`btn btn--primary ${disabled ? "btn--disabled" : ""}`}
      href={disabled ? undefined : outputUrl(jobId)}
      download
    >
      ⬇ Download PPTX
    </a>
  );
}
