"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle } from "lucide-react";
import { Dropzone } from "@/components/scan/dropzone";
import { ScanningAnimation } from "@/components/scan/scanning-animation";
import { Button } from "@/components/ui/button";
import { scanApi, ApiError } from "@/lib/api";

type Phase = "idle" | "uploading" | "analyzing" | "error";

export default function UploadPage() {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>("idle");
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  async function handleFile(selected: File) {
    setFile(selected);
    setError(null);
    setProgress(0);
    setPhase("uploading");

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const result = await scanApi.upload(
        selected,
        (pct) => {
          setProgress(pct);
          if (pct >= 100) setPhase("analyzing");
        },
        controller.signal,
      );
      router.push(`/dashboard/results/${result.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.isCancelled) {
        // User-initiated -- back to the dropzone, no error banner.
        reset();
        return;
      }
      setPhase("error");
      setError(err instanceof ApiError ? err.message : "Upload failed. Check your connection and try again.");
    } finally {
      abortControllerRef.current = null;
    }
  }

  function cancelUpload() {
    abortControllerRef.current?.abort();
  }

  function reset() {
    setPhase("idle");
    setFile(null);
    setProgress(0);
    setError(null);
  }

  return (
    <div className="mx-auto max-w-2xl">
      <AnimatePresence mode="wait">
        {phase === "idle" && (
          <motion.div key="idle" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <Dropzone onFileSelected={handleFile} />
          </motion.div>
        )}

        {(phase === "uploading" || phase === "analyzing") && file && (
          <motion.div key="scanning" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <ScanningAnimation
              fileName={file.name}
              fileSize={file.size}
              uploadProgress={progress}
              phase={phase}
              onCancel={phase === "uploading" ? cancelUpload : undefined}
            />
          </motion.div>
        )}

        {phase === "error" && (
          <motion.div
            key="error"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="glass-panel flex flex-col items-center gap-3 rounded-2xl p-10 text-center"
          >
            <AlertTriangle className="h-10 w-10 text-alarm" />
            <p className="font-display text-base font-semibold text-mist">Scan failed</p>
            <p className="max-w-sm text-sm text-haze">{error}</p>
            <Button className="mt-2" onClick={reset}>
              Try again
            </Button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
