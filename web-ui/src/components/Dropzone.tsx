import { useCallback, useRef, useState } from "react";

interface Props {
  file: File | null;
  onFile: (file: File | null) => void;
  disabled: boolean;
}

export default function Dropzone({ file, onFile, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const accept = useCallback(
    (list: FileList | null) => {
      const picked = list?.[0];
      if (picked && picked.name.toLowerCase().endsWith(".pdf")) onFile(picked);
    },
    [onFile],
  );

  return (
    <div
      className={`dropzone ${dragging ? "dragging" : ""} ${file ? "filled" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (!disabled) accept(e.dataTransfer.files);
      }}
      onClick={() => !disabled && inputRef.current?.click()}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if ((e.key === "Enter" || e.key === " ") && !disabled)
          inputRef.current?.click();
      }}
      aria-label="Choose a PDF file"
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,application/pdf"
        hidden
        onChange={(e) => accept(e.target.files)}
      />
      {file ? (
        <>
          <span className="file-name">{file.name}</span>
          <span className="file-size">{(file.size / 1e6).toFixed(1)} MB</span>
          <button
            type="button"
            className="link"
            onClick={(e) => {
              e.stopPropagation();
              onFile(null);
              if (inputRef.current) inputRef.current.value = "";
            }}
          >
            change
          </button>
        </>
      ) : (
        <>
          <span className="drop-icon" aria-hidden>
            ⬆
          </span>
          <span>
            Drop a scanned PDF here, or <span className="link">browse</span>
          </span>
        </>
      )}
    </div>
  );
}
