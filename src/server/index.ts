import "dotenv/config";
import express from "express";
import multer from "multer";
import path from "node:path";
import fs from "node:fs/promises";
import { existsSync } from "node:fs";
import { spawn, spawnSync } from "node:child_process";

const app = express();
const upload = multer();

app.use(express.json({ limit: "2mb" }));

const DATA_ROOT = path.resolve(process.cwd(), "data");
const UPLOAD_DIR = path.join(DATA_ROOT, "uploads");
const OUTPUT_DIR = path.resolve(process.cwd(), "outputs");
const SUPPORTED_EXTENSIONS = new Set([".xlsx", ".xlsm", ".xls", ".csv"]);

let cachedPythonBinary: string | null = null;

const resolvePythonBinary = (): string => {
  if (cachedPythonBinary) {
    return cachedPythonBinary;
  }

  const manual = process.env.PYTHON_BIN?.trim();
  if (manual) {
    cachedPythonBinary = manual;
    return manual;
  }

  if (process.platform === "win32") {
    const probe = spawnSync("py", ["-c", "import sys; print(sys.executable)"], {
      encoding: "utf8",
      stdio: "pipe",
    });
    if (probe.status === 0) {
      const resolved = probe.stdout.trim();
      if (resolved) {
        cachedPythonBinary = resolved;
        return resolved;
      }
    }
  }

  const candidates = process.platform === "win32"
    ? ["python3", "python", "python.exe"]
    : ["python3", "python"];
  const locator = process.platform === "win32" ? "where" : "which";

  for (const candidate of candidates) {
    const result = spawnSync(locator, [candidate], { encoding: "utf8", stdio: "pipe" });
    if (result.status === 0) {
      const resolved = result.stdout
        .split(/\r?\n/)
        .map((line) => line.trim())
        .find(Boolean);
      cachedPythonBinary = resolved ?? candidate;
      return cachedPythonBinary;
    }
  }

  throw new Error(
    "Python executable not found. Install Python 3.x or set the PYTHON_BIN environment variable to its location.",
  );
};

interface UploadedFileInfo {
  originalName: string;
  storedName: string;
}

interface RejectedFileInfo {
  originalName: string;
  reason: string;
}

const ensureDir = async (dir: string) => {
  await fs.mkdir(dir, { recursive: true });
};

const makeStoredName = (originalName: string): string => {
  const ext = path.extname(originalName).toLowerCase();
  const base = path.basename(originalName, ext).replace(/[^a-z0-9_-]+/gi, "-").replace(/-+/g, "-");
  const safeBase = base || "dataset";
  const timestamp = Date.now();
  return `${safeBase}-${timestamp}${ext}`;
};

const listUploadedFiles = async (): Promise<string[]> => {
  if (!existsSync(UPLOAD_DIR)) {
    return [];
  }
  const entries = await fs.readdir(UPLOAD_DIR);
  return entries.filter((entry) => SUPPORTED_EXTENSIONS.has(path.extname(entry).toLowerCase()));
};

app.post("/api/uploads", upload.array("files"), async (req, res) => {
  try {
    const files = req.files as Express.Multer.File[] | undefined;
    if (!files || files.length === 0) {
      return res.status(400).json({ error: "No files uploaded." });
    }

    await ensureDir(UPLOAD_DIR);

    const uploaded: UploadedFileInfo[] = [];
    const rejected: RejectedFileInfo[] = [];

    for (const file of files) {
      const ext = path.extname(file.originalname).toLowerCase();
      if (!SUPPORTED_EXTENSIONS.has(ext)) {
        rejected.push({
          originalName: file.originalname,
          reason: `Unsupported file type ${ext}. Upload Excel or CSV files.`,
        });
        continue;
      }

      const storedName = makeStoredName(file.originalname);
      const target = path.join(UPLOAD_DIR, storedName);
      await fs.writeFile(target, file.buffer);
      uploaded.push({ originalName: file.originalname, storedName });
    }

    if (uploaded.length === 0) {
      return res.status(400).json({
        error: "No supported files were uploaded.",
        rejected,
      });
    }

    res.json({ uploaded, rejected });
  } catch (error) {
    console.error("Upload failed", error);
    res.status(500).json({ error: "Failed to save uploaded files." });
  }
});

app.get("/api/uploads", async (_req, res) => {
  try {
    const files = await listUploadedFiles();
    res.json({ files });
  } catch (error) {
    console.error("Failed to list uploads", error);
    res.status(500).json({ error: "Failed to list uploaded files." });
  }
});

app.delete("/api/uploads", async (_req, res) => {
  try {
    if (!existsSync(UPLOAD_DIR)) {
      return res.status(204).end();
    }
    const entries = await fs.readdir(UPLOAD_DIR);
    await Promise.all(entries.map((entry) => fs.unlink(path.join(UPLOAD_DIR, entry))));
    res.status(204).end();
  } catch (error) {
    console.error("Failed to clear uploads", error);
    res.status(500).json({ error: "Failed to clear uploads." });
  }
});

const runAnalysis = async (args: string[]): Promise<void> => {
  const pythonBin = resolvePythonBinary();
  const env = { ...process.env, PYTHONPATH: path.resolve(process.cwd(), "src") };

  await new Promise<void>((resolve, reject) => {
    const child = spawn(pythonBin, args, {
      cwd: process.cwd(),
      env,
    });

    let stderr = "";
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });

    child.on("error", (error) => {
      const message =
        error instanceof Error ? error.message : typeof error === "string" ? error : "Unknown error";
      reject(new Error(`Failed to start Python process (${pythonBin}): ${message}`));
    });

    child.on("close", (code) => {
      if (code === 0) {
        resolve();
      } else {
        const detail = stderr.trim();
        const message = detail.length > 0 ? detail : `Process exited with code ${code}`;
        reject(new Error(`Python analysis failed (${pythonBin}): ${message}`));
      }
    });
  });
};

const runChat = async (
  question: string,
  history: Array<{ role: string; content: string }>,
): Promise<string> => {
  const pythonBin = resolvePythonBinary();
  const env = { ...process.env, PYTHONPATH: path.resolve(process.cwd(), "src") };

  return await new Promise((resolve, reject) => {
    const args = [
      "-m",
      "agent.chat_cli",
      "--data-dir",
      UPLOAD_DIR,
      "--question",
      question,
    ];

    if (history.length > 0) {
      args.push("--history", JSON.stringify(history));
    }

    const child = spawn(pythonBin, args, {
      cwd: process.cwd(),
      env,
    });

    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });

    child.on("error", (error) => {
      const message =
        error instanceof Error ? error.message : typeof error === "string" ? error : "Unknown error";
      reject(new Error(`Failed to start Python process (${pythonBin}): ${message}`));
    });

    child.on("close", (code) => {
      if (code === 0) {
        resolve(stdout.trim());
      } else {
        const detail = stderr.trim() || stdout.trim();
        const message = detail.length > 0 ? detail : `Process exited with code ${code}`;
        reject(new Error(`Python chat failed (${pythonBin}): ${message}`));
      }
    });
  });
};

app.post("/api/analyze", async (req, res) => {
  const title: string =
    typeof req.body?.title === "string" && req.body.title.trim()
      ? req.body.title.trim()
      : "Investor Update";

  try {
    const dataFiles = await listUploadedFiles();
    if (dataFiles.length === 0) {
      return res.status(400).json({ error: "Upload Excel or CSV files before running the analysis." });
    }

    await ensureDir(OUTPUT_DIR);

    const timestamp = new Date().toISOString().replace(/[-:.TZ]/g, "");
    const pptxName = `analysis-${timestamp}.pptx`;
    const jsonName = `analysis-${timestamp}.json`;
    const pptxPath = path.join(OUTPUT_DIR, pptxName);
    const jsonPath = path.join(OUTPUT_DIR, jsonName);

    const pythonArgs = [
      "-m",
      "agent.cli",
      "--data-dir",
      UPLOAD_DIR,
      "--output",
      pptxPath,
      "--title",
      title,
      "--json-output",
      jsonPath,
    ];

    if (req.body?.template) {
      pythonArgs.push("--template", path.resolve(process.cwd(), String(req.body.template)));
    }

    await runAnalysis(pythonArgs);

    const jsonRaw = await fs.readFile(jsonPath, "utf8");
    const report = JSON.parse(jsonRaw);

    res.json({
      generatedAt: new Date().toISOString(),
      deckPath: `/outputs/${pptxName}`,
      report,
      title,
    });
  } catch (error) {
    console.error("Analysis failed", error);
    const message = error instanceof Error ? error.message : "Failed to generate the presentation.";
    res.status(500).json({ error: message });
  }
});

app.post("/api/chat", async (req, res) => {
  const question =
    typeof req.body?.question === "string" && req.body.question.trim()
      ? req.body.question.trim()
      : "";
  if (!question) {
    return res.status(400).json({ error: "Provide a question to ask the workspace data." });
  }

  try {
    const dataFiles = await listUploadedFiles();
    if (dataFiles.length === 0) {
      return res
        .status(400)
        .json({ error: "Upload Excel or CSV files before asking questions." });
    }

    const rawHistory = Array.isArray(req.body?.history) ? req.body.history : [];
    const historyEntries = rawHistory
      .filter(
        (entry: unknown): entry is { role: string; content: string } => {
          if (!entry || typeof entry !== "object") {
            return false;
          }
          const candidate = entry as { role?: unknown; content?: unknown };
          return typeof candidate.role === "string" && typeof candidate.content === "string";
        },
      )
      .slice(-10);

    const raw = await runChat(question, historyEntries);
    try {
      const payload = JSON.parse(raw);
      return res.json(payload);
    } catch (error) {
      throw new Error("Failed to parse chat response.");
    }
  } catch (error) {
    console.error("Chat failed", error);
    const message = error instanceof Error ? error.message : "Failed to answer the question.";
    res.status(500).json({ error: message });
  }
});

app.use("/outputs", express.static(OUTPUT_DIR));

const PORT = Number(process.env.PORT ?? 3001);
app.listen(PORT, () => {
  console.log(`API listening on http://localhost:${PORT}`);
});

