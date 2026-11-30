"use client";

import { useEffect, useRef, useState } from "react";
import {
  MediaType,
  JobStatus,
  fetchQualities,
  createJob,
  getJob,
  downloadJobFile,
} from "@/lib/api";

const STORAGE_ACCESS_CODE = "vext_access_code";

export default function Home() {
  const [urlsText, setUrlsText] = useState("");
  const [mediaType, setMediaType] = useState<MediaType>("video");
  const [qualityOptions, setQualityOptions] = useState<{ video: string[]; audio: string[] }>({
    video: [],
    audio: [],
  });
  const [quality, setQuality] = useState("");
  const [accessCode, setAccessCode] = useState("");
  const [job, setJob] = useState<JobStatus | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem(STORAGE_ACCESS_CODE);
    if (saved) setAccessCode(saved);
    fetchQualities()
      .then((q) => {
        setQualityOptions(q);
        setQuality(q.video[0] || "");
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const opts = qualityOptions[mediaType];
    if (opts && opts.length && !opts.includes(quality)) {
      setQuality(opts[0]);
    }
  }, [mediaType, qualityOptions]);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  function persistAccessCode(value: string) {
    setAccessCode(value);
    localStorage.setItem(STORAGE_ACCESS_CODE, value);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const urls = urlsText
      .split("\n")
      .map((u) => u.trim())
      .filter(Boolean);
    if (urls.length === 0) {
      setError("Nhập ít nhất 1 URL video.");
      return;
    }

    setSubmitting(true);
    setJob(null);
    try {
      const jobId = await createJob(urls, mediaType, quality, accessCode);
      if (pollRef.current) clearInterval(pollRef.current);
      pollRef.current = setInterval(async () => {
        try {
          const status = await getJob(jobId, accessCode);
          setJob(status);
          if (status.status === "done" || status.status === "error") {
            if (pollRef.current) clearInterval(pollRef.current);
          }
        } catch (err: any) {
          setError(err.message);
          if (pollRef.current) clearInterval(pollRef.current);
        }
      }, 1500);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDownload() {
    if (!job || !job.result_filename) return;
    try {
      await downloadJobFile(job.id, job.result_filename, accessCode);
    } catch (err: any) {
      setError(err.message);
    }
  }

  const currentQualityOptions = qualityOptions[mediaType] || [];
  const isBusy = submitting || job?.status === "pending" || job?.status === "processing";

  return (
    <main className="container">
      <h1>Video Extract Tool</h1>
      <p className="subtitle">Dán URL video, chọn loại media và chất lượng để tải.</p>

      {error && <div className="error-banner">{error}</div>}

      <form onSubmit={handleSubmit}>
        <div className="field">
          <label>URL video (mỗi dòng 1 link)</label>
          <textarea
            value={urlsText}
            onChange={(e) => setUrlsText(e.target.value)}
            placeholder={"https://youtube.com/watch?v=...\nhttps://facebook.com/..."}
          />
        </div>

        <div className="row">
          <div className="field">
            <label>Loại media</label>
            <select value={mediaType} onChange={(e) => setMediaType(e.target.value as MediaType)}>
              <option value="video">Video</option>
              <option value="audio">Âm thanh (mp3)</option>
            </select>
          </div>
          <div className="field">
            <label>Chất lượng</label>
            <select value={quality} onChange={(e) => setQuality(e.target.value)}>
              {currentQualityOptions.map((q) => (
                <option key={q} value={q}>
                  {q}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="field">
          <label>Mã truy cập</label>
          <input
            type="password"
            value={accessCode}
            onChange={(e) => persistAccessCode(e.target.value)}
            placeholder="Nhập access code"
          />
        </div>

        <button type="submit" disabled={isBusy}>
          {isBusy ? "Đang xử lý..." : "Bắt đầu tải"}
        </button>
      </form>

      {job && (
        <div className="job-panel">
          {job.items.map((item, idx) => (
            <div className="item-row" key={idx}>
              <div className="item-url">{item.url}</div>
              <div className="item-title">
                {item.title || "(chưa có tiêu đề)"}
                <span className={`status-badge status-${item.status}`}>{item.status}</span>
              </div>
              {item.status === "downloading" && (
                <div className="progress-bar">
                  <div className="progress-fill" style={{ width: `${item.percent}%` }} />
                </div>
              )}
              {item.status === "error" && <div className="error-banner">{item.error}</div>}
              {item.status === "done" && item.best_available && item.resolved_target && (
                <div className="item-url">
                  Chất lượng thực tế: {item.resolved_target}
                  {mediaType === "video" ? "p" : "kbps"} (nguồn có tối đa {item.best_available}
                  {mediaType === "video" ? "p" : "kbps"})
                </div>
              )}
            </div>
          ))}

          {job.status === "done" && (
            <button className="download-btn" onClick={handleDownload}>
              Tải xuống {job.result_is_zip ? "(.zip)" : ""}
            </button>
          )}
        </div>
      )}
    </main>
  );
}
