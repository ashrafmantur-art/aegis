"use client";

import { useCallback, useRef, useState } from "react";
import { UploadCloud, FileWarning } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

// Mirrors backend/app/core/config.py's ALLOWED_EXTENSIONS default -- kept
// in sync by hand since the browser can't read the server's .env. The
// backend is still the source of truth and re-validates on upload.
const ALLOWED_EXTENSIONS = [
  "exe", "dll", "sys", "scr", "ocx", "cpl", "bin", "msi",
  "ps1", "vbs", "js", "bat", "jar", "apk",
  "zip", "rar", "7z", "pdf", "doc", "docx", "xls", "xlsx",
];
const MAX_SIZE_MB = 100;

interface DropzoneProps {
  onFileSelected: (file: File) => void;
  disabled?: boolean;
}

export function Dropzone({ onFileSelected, disabled }: DropzoneProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const validate = useCallback((file: File): string | null => {
    const ext = file.name.split(".").pop()?.toLowerCase();
    if (!ext || !ALLOWED_EXTENSIONS.includes(ext)) {
      return `.${ext ?? "unknown"} isn't an accepted extension. Allowed: ${ALLOWED_EXTENSIONS.join(", ")}`;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      return `File is larger than the ${MAX_SIZE_MB} MB limit.`;
    }
    if (file.size === 0) {
      return "File is empty.";
    }
    return null;
  }, []);

  const handleFile = useCallback(
    (file: File) => {
      const err = validate(file);
      if (err) {
        setError(err);
        return;
      }
      setError(null);
      onFileSelected(file);
    },
    [validate, onFileSelected],
  );

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          if (disabled) return;
          const file = e.dataTransfer.files?.[0];
          if (file) handleFile(file);
        }}
        className={cn(
          "glass-panel relative flex min-h-[320px] flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition-colors",
          isDragging ? "border-signal bg-signal/5" : "border-line",
          disabled && "pointer-events-none opacity-60",
        )}
      >
        <div
          className={cn(
            "mb-5 flex h-20 w-20 items-center justify-center rounded-full border border-signal/30 bg-signal/10 transition-transform",
            isDragging && "scale-110",
          )}
        >
          <UploadCloud className="h-9 w-9 text-signal-bright" />
        </div>
        <p className="font-display text-lg font-semibold text-mist">
          Drag & drop a file to scan
        </p>
        <p className="mt-1.5 max-w-sm text-sm text-haze">
          Executables, scripts, documents, and archives up to {MAX_SIZE_MB} MB. Analysis runs
          entirely server-side against static heuristics, YARA rules, and the trained classifier.
        </p>
        <Button
          type="button"
          variant="secondary"
          className="mt-6"
          onClick={() => inputRef.current?.click()}
          disabled={disabled}
        >
          Choose file
        </Button>
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFile(file);
            e.target.value = "";
          }}
        />
      </div>
      {error && (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">
          <FileWarning className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}
    </div>
  );
}
