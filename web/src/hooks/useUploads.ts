import { useCallback, useEffect, useState } from "react";
import { UploadResponsePayload } from "../types";

const normalizeFileName = (value: string): string => {
  if (!value) {
    return "";
  }
  const base = value.split(/[\\/]/).pop() ?? value;
  return base.toLowerCase();
};

const shiftFromBucket = <T>(map: Map<string, T[]>, name: string): T | undefined => {
  const key = normalizeFileName(name);
  const bucket = map.get(key);
  if (bucket && bucket.length > 0) {
    const match = bucket.shift();
    if (bucket.length === 0) {
      map.delete(key);
    }
    return match;
  }
  return undefined;
};

export interface UploadableFile {
  file: File;
  id: string;
  status: "pending" | "uploading" | "uploaded" | "error";
  progress: number;
  error?: string;
  storedName?: string;
}

export const useUploads = () => {
  const [files, setFiles] = useState<UploadableFile[]>([]);
  const [serverFiles, setServerFiles] = useState<string[]>([]);
  const [isUploading, setIsUploading] = useState(false);

  const refreshServerFiles = useCallback(async () => {
    try {
      const response = await fetch("/api/uploads");
      if (!response.ok) {
        return;
      }
      const payload = await response.json();
      if (Array.isArray(payload.files)) {
        setServerFiles(payload.files);
      }
    } catch (error) {
      console.error("Failed to refresh uploads", error);
    }
  }, []);

  useEffect(() => {
    void refreshServerFiles();
  }, [refreshServerFiles]);

  const onDrop = useCallback((incoming: FileList | File[]) => {
    const next = Array.from(incoming);
    setFiles((prev) => [
      ...prev,
      ...next.map((file) => ({
        file,
        id: crypto.randomUUID(),
        status: "pending" as const,
        progress: 0,
      })),
    ]);
  }, []);

  const removeLocal = useCallback((id: string) => {
    setFiles((prev) => prev.filter((file) => file.id !== id));
  }, []);

  const upload = useCallback(async () => {
    const pending = files.filter((file) => file.status === "pending");
    if (pending.length === 0) {
      return null;
    }

    const body = new FormData();
    pending.forEach(({ file }) => body.append("files", file, file.name));

    setIsUploading(true);
    setFiles((prev) =>
      prev.map((file) =>
        file.status === "pending"
          ? { ...file, status: "uploading", progress: 25, error: undefined }
          : file
      )
    );

    let response: Response;
    try {
      response = await fetch("/api/uploads", {
        method: "POST",
        body,
      });
    } catch (error) {
      console.error("Upload request failed", error);
      setFiles((prev) =>
        prev.map((file) =>
          file.status === "uploading"
            ? { ...file, status: "error", error: "Network error", progress: 0 }
            : file
        )
      );
      setIsUploading(false);
      throw error;
    }

    let payload: UploadResponsePayload | null = null;
    try {
      payload = (await response.json()) as UploadResponsePayload;
    } catch (error) {
      console.error("Failed to parse upload response", error);
    }

    if (!response.ok || !payload) {
      const message = payload?.error ?? response.statusText ?? "Upload failed";
      setFiles((prev) =>
        prev.map((file) =>
          file.status === "uploading"
            ? { ...file, status: "error", error: message, progress: 0 }
            : file
        )
      );
      setIsUploading(false);
      if (!response.ok) {
        throw new Error(message);
      }
      return payload;
    }

    const uploadedMap = new Map<string, { originalName: string; storedName: string }[]>();
    for (const info of payload.uploaded ?? []) {
      const key = normalizeFileName(info.originalName);
      const bucket = uploadedMap.get(key) ?? [];
      bucket.push(info);
      uploadedMap.set(key, bucket);
    }

    const rejectedMap = new Map<string, { originalName: string; reason: string }[]>();
    for (const info of payload.rejected ?? []) {
      const key = normalizeFileName(info.originalName);
      const bucket = rejectedMap.get(key) ?? [];
      bucket.push(info);
      rejectedMap.set(key, bucket);
    }

    setFiles((prev) =>
      prev.map((file) => {
        if (file.status !== "uploading") {
          return file;
        }
        const uploadedMatch = shiftFromBucket(uploadedMap, file.file.name);
        if (uploadedMatch) {
          return {
            ...file,
            status: "uploaded" as const,
            storedName: uploadedMatch.storedName,
            progress: 100,
          };
        }
        const rejectedMatch = shiftFromBucket(rejectedMap, file.file.name);
        if (rejectedMatch) {
          return {
            ...file,
            status: "error" as const,
            error: rejectedMatch.reason ?? "Unsupported file type",
            progress: 0,
          };
        }
        return {
          ...file,
          status: "error" as const,
          error: payload?.error ?? "Upload failed",
          progress: 0,
        };
      })
    );

    setIsUploading(false);
    void refreshServerFiles();
    return payload;
  }, [files, refreshServerFiles]);

  const clearServerFiles = useCallback(async () => {
    await fetch("/api/uploads", { method: "DELETE" });
    await refreshServerFiles();
  }, [refreshServerFiles]);

  const resetLocal = useCallback(() => {
    setFiles([]);
  }, []);

  return {
    files,
    serverFiles,
    isUploading,
    onDrop,
    upload,
    removeLocal,
    clearServerFiles,
    resetLocal,
  };
};
