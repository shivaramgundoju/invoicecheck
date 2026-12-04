import { useRef, useState } from "react";
import { formatFileSize } from "../utils/display.js";

function UploadIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 16V4" />
      <path d="m7 9 5-5 5 5" />
      <path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
    </svg>
  );
}

export default function UploadPanel({
  file,
  onSelectFile,
  onRemoveFile,
  onUpload,
  uploading,
  error,
  aiConfigured,
}) {
  const inputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);

  function openPicker() {
    inputRef.current?.click();
  }

  function handleFiles(fileList) {
    const selected = fileList?.[0];
    if (selected) onSelectFile(selected);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragActive(false);
    handleFiles(event.dataTransfer.files);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openPicker();
    }
  }

  return (
    <section className="surface" aria-labelledby="upload-heading">
      <div className="flex flex-col gap-4 border-b border-line px-5 py-5 sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <div>
          <h2 id="upload-heading" className="text-base font-semibold tracking-[-0.01em]">
            Upload an invoice
          </h2>
          <p className="mt-1 text-sm text-neutral-500">
            Add a supplier invoice for extraction and verification.
          </p>
        </div>
        {aiConfigured === false && (
          <p className="max-w-md text-xs leading-5 text-neutral-500 sm:text-right">
            <span className="font-semibold text-neutral-700">Demo mode.</span> No LLM key
            is configured, so a local rule parser is used instead of AI extraction.
          </p>
        )}
      </div>

      <div className="p-5 sm:p-6">
        <div
          role="button"
          tabIndex={0}
          onClick={openPicker}
          onKeyDown={handleKeyDown}
          onDragEnter={(event) => {
            event.preventDefault();
            setDragActive(true);
          }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget)) setDragActive(false);
          }}
          onDrop={handleDrop}
          className={`flex min-h-[158px] cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-5 py-7 text-center outline-none transition-colors focus:ring-2 focus:ring-neutral-900/10 ${
            dragActive
              ? "border-neutral-500 bg-neutral-50"
              : "border-neutral-300 bg-[#fbfbfa] hover:border-neutral-400 hover:bg-[#fafaf8]"
          }`}
          aria-label="Upload your invoice. Choose a PDF, JPG or PNG file."
        >
          <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-line bg-white text-neutral-600">
            <UploadIcon />
          </span>
          <p className="text-sm font-medium text-ink">Upload your invoice</p>
          <p className="mt-1 text-sm text-neutral-500">Choose a PDF, JPG or PNG file</p>
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              openPicker();
            }}
            className="mt-4 rounded-md border border-line bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 hover:border-neutral-300"
          >
            Browse files
          </button>
          <input
            ref={inputRef}
            type="file"
            className="sr-only"
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            onChange={(event) => {
              handleFiles(event.target.files);
              event.target.value = "";
            }}
          />
        </div>

        <div className="mt-4 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            {file ? (
              <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-sm">
                <span className="max-w-full truncate font-medium text-neutral-800">
                  {file.name}
                </span>
                <span className="text-xs text-neutral-500">{formatFileSize(file.size)}</span>
                <button
                  type="button"
                  onClick={onRemoveFile}
                  disabled={uploading}
                  className="text-xs font-medium text-neutral-500 underline underline-offset-2 hover:text-ink disabled:cursor-not-allowed"
                >
                  Remove
                </button>
              </div>
            ) : (
              <p className="text-sm text-neutral-400">No file selected</p>
            )}
            <p className="mt-1 text-xs text-neutral-500">
              PDF, JPG or PNG. Maximum file size 10 MB.
            </p>
          </div>

          <button
            type="button"
            onClick={onUpload}
            disabled={!file || uploading}
            className="btn-primary shrink-0"
          >
            {uploading && <span className="spinner" aria-hidden="true" />}
            {uploading ? "Processing invoice" : "Upload and Process"}
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800"
          >
            {error}
          </div>
        )}
      </div>
    </section>
  );
}
