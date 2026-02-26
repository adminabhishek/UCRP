import { useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from "react";
import type { ApiRequestOptions } from "../contexts/AuthContext";
import type { ComplaintAIResponse, ComplaintSummary } from "../lib/types";
import { niceLabel } from "../lib/utils";
import MapPicker from "../components/MapPicker";

const categoryToDepartment: Record<string, string> = {
  garbage_sanitation: "Sanitation Department",
  water_leakage: "Water Works Department",
  electricity_streetlight: "Electricity & Streetlight Cell",
  road_pothole: "Roads & Infrastructure Department",
  sewer_blockage: "Sewerage Department",
  police_safety: "Police & Public Safety",
  other: "Civic Operations Desk",
};

const CATEGORIES = Object.keys(categoryToDepartment);
const FIXED_VIDEO_DURATION_SECONDS = 10;
const MAX_MEDIA_BYTES = 5 * 1024 * 1024;

function filterValidMedia(files: File[]): { valid: File[]; rejected: File[] } {
  const valid: File[] = [];
  const rejected: File[] = [];
  for (const file of files) {
    if (file.size > MAX_MEDIA_BYTES) { rejected.push(file); continue; }
    valid.push(file);
  }
  return { valid, rejected };
}

function inferCategory(text: string): string {
  const n = text.toLowerCase();
  if (/garbage|trash|waste|sanitation/.test(n)) return "garbage_sanitation";
  if (/water|leak|pipeline/.test(n)) return "water_leakage";
  if (/electric|street.?light|power/.test(n)) return "electricity_streetlight";
  if (/road|pothole|street|crack/.test(n)) return "road_pothole";
  if (/sewer|drain|blockage/.test(n)) return "sewer_blockage";
  if (/crime|theft|unsafe|police/.test(n)) return "police_safety";
  return "other";
}

function inferSeverity(text: string): "low" | "medium" | "high" | "critical" {
  const n = text.toLowerCase();
  if (/urgent|accident|danger|critical|injury|fire/.test(n)) return "critical";
  if (/unsafe|major|blocked|flood/.test(n)) return "high";
  if (/issue|problem|delay|broken/.test(n)) return "medium";
  return "low";
}

interface SubmitComplaintPageProps {
  cityChoices: { city_id: string; state_id: string; label: string }[];
  complaints: ComplaintSummary[];
  overview: null;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  onSubmit: (payload: {
    title: string;
    description: string;
    category: string;
    city_id: string;
    state_id: string;
    files: File[];
    videos?: File[];
    ai_meta?: Record<string, unknown>;
    location?: {
      latitude: number;
      longitude: number;
      address_text?: string;
      state?: string;
      city?: string;
      ward?: string;
      pincode?: string;
    };
  }) => Promise<void>;
}

export default function SubmitComplaintPage({ cityChoices, complaints, apiRequest, onSubmit }: SubmitComplaintPageProps) {

  // ── Step 1: Basic Details ──────────────────────────────────────────────
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  // ── Step 2: Category & Department ─────────────────────────────────────
  const [category, setCategory] = useState("other");
  const [department, setDepartment] = useState(categoryToDepartment.other);
  const [urgency, setUrgency] = useState<"low" | "medium" | "high" | "critical">("medium");
  const [isPublic, setIsPublic] = useState(true);
  const [aiCategory, setAiCategory] = useState("other");
  const [aiSeverity, setAiSeverity] = useState<"low" | "medium" | "high" | "critical">("low");
  const [aiDuplicate, setAiDuplicate] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  // ── Step 3: Location ───────────────────────────────────────────────────
  const [selectedCityId, setSelectedCityId] = useState(cityChoices[0]?.city_id ?? "");
  const [stateField, setStateField] = useState("");
  const [cityField, setCityField] = useState("");
  const [wardField, setWardField] = useState("");
  const [pincodeField, setPincodeField] = useState("");
  const [latLngLabel, setLatLngLabel] = useState("");
  const [mapPoint, setMapPoint] = useState<{ lat: number; lng: number } | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState("");

  // ── Step 4: Attachments ────────────────────────────────────────────────
  const [mediaFiles, setMediaFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [captureError, setCaptureError] = useState("");
  const [mediaAiError, setMediaAiError] = useState("");
  const [mediaAiLoading, setMediaAiLoading] = useState(false);
  const [mediaAiResult, setMediaAiResult] = useState<ComplaintAIResponse | null>(null);
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [preferDirectAi, setPreferDirectAi] = useState(false);
  const [chatMessage, setChatMessage] = useState("");
  const [chatReason, setChatReason] = useState("");
  const [chatPendingUpdate, setChatPendingUpdate] = useState<Record<string, string> | null>(null);
  const [chatBusy, setChatBusy] = useState(false);
  const [manualCategoryTouched, setManualCategoryTouched] = useState(false);
  const [cameraOn, setCameraOn] = useState(false);
  const [recording, setRecording] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(FIXED_VIDEO_DURATION_SECONDS);
  const videoPreviewRef = useRef<HTMLVideoElement | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const countdownRef = useRef<number | null>(null);

  // ── Submit ─────────────────────────────────────────────────────────────
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    if (!selectedCityId && cityChoices[0]) setSelectedCityId(cityChoices[0].city_id);
  }, [cityChoices, selectedCityId]);

  // AI inference on title+description change
  useEffect(() => {
    if (!title && !description) return;
    setAnalyzing(true);
    const timer = window.setTimeout(() => {
      const text = `${title} ${description}`.trim();
      const cat = inferCategory(text);
      const sev = inferSeverity(text);
      setAiCategory(cat);
      setAiSeverity(sev);

      const dup = complaints.find((c) => {
        const a = c.title.toLowerCase();
        const b = title.toLowerCase();
        const shared = b.split(" ").filter((w) => w.length > 3 && a.includes(w)).length;
        return shared >= 2 && c.status !== "resolved" && c.status !== "closed";
      });
      setAiDuplicate(dup?.ticket_number ?? null);
      setAnalyzing(false);
    }, 600);
    return () => window.clearTimeout(timer);
  }, [title, description, complaints]);

  const previews = useMemo(
    () => mediaFiles.map((f) => ({ name: f.name, type: f.type, url: URL.createObjectURL(f) })),
    [mediaFiles]
  );
  useEffect(() => () => { for (const p of previews) URL.revokeObjectURL(p.url); }, [previews]);
  useEffect(() => {
    setMediaAiResult(null);
    setMediaAiError("");
    setManualCategoryTouched(false);
  }, [mediaFiles.length]);

  const imageFiles = mediaFiles.filter((f) => f.type.startsWith("image/"));
  const videoFiles = mediaFiles.filter((f) => f.type.startsWith("video/"));
  const selectedCity = cityChoices.find((c) => c.city_id === selectedCityId);

  // ── Camera helpers ────────────────────────────────────────────────────
  const stopCamera = () => {
    if (countdownRef.current) { window.clearInterval(countdownRef.current); countdownRef.current = null; }
    recorderRef.current = null;
    setRecording(false);
    setSecondsLeft(FIXED_VIDEO_DURATION_SECONDS);
    mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
    mediaStreamRef.current = null;
    if (videoPreviewRef.current) videoPreviewRef.current.srcObject = null;
    setCameraOn(false);
  };

  const startCamera = async () => {
    setCaptureError("");
    try {
      if (mediaStreamRef.current) { setCameraOn(true); return; }
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 640 }, height: { ideal: 360 } }, audio: true });
      mediaStreamRef.current = stream;
      if (videoPreviewRef.current) { videoPreviewRef.current.srcObject = stream; await videoPreviewRef.current.play(); }
      setCameraOn(true);
    } catch { setCaptureError("Unable to start camera. Check browser permissions."); }
  };

  const capturePhoto = async () => {
    if (!videoPreviewRef.current) return;
    const v = videoPreviewRef.current;
    if (!v.videoWidth) { setCaptureError("Camera not ready yet. Try again in a second."); return; }
    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth; canvas.height = v.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) { setCaptureError("Unable to capture."); return; }
    ctx.drawImage(v, 0, 0);
    canvas.toBlob((blob) => {
      if (!blob) return;
      const file = new File([blob], `capture-${Date.now()}.jpg`, { type: "image/jpeg" });
      const { valid, rejected } = filterValidMedia([file]);
      if (rejected.length) { setCaptureError("Photo exceeded 5MB limit."); return; }
      setMediaFiles((prev) => [...prev, ...valid].slice(0, 6));
    }, "image/jpeg", 0.9);
  };

  const recordFixedVideo = async () => {
    if (!mediaStreamRef.current) { await startCamera(); if (!mediaStreamRef.current) return; }
    if (recording) return;
    setCaptureError("");
    setRecording(true);
    setSecondsLeft(FIXED_VIDEO_DURATION_SECONDS);
    const chunks: Blob[] = [];
    try {
      const recorder = new MediaRecorder(mediaStreamRef.current, { mimeType: "video/webm", videoBitsPerSecond: 1_000_000 });
      recorderRef.current = recorder;
      recorder.ondataavailable = (e) => { if (e.data?.size > 0) chunks.push(e.data); };
      recorder.onstop = () => {
        const file = new File([new Blob(chunks, { type: "video/webm" })], `capture-${Date.now()}.webm`, { type: "video/webm" });
        const { valid, rejected } = filterValidMedia([file]);
        if (rejected.length) { setCaptureError("Video exceeded 5MB. Try photo instead."); setRecording(false); return; }
        setMediaFiles((prev) => [...prev, ...valid].slice(0, 6));
        setRecording(false);
        setSecondsLeft(FIXED_VIDEO_DURATION_SECONDS);
        if (countdownRef.current) { window.clearInterval(countdownRef.current); countdownRef.current = null; }
      };
      recorder.start();
      let rem = FIXED_VIDEO_DURATION_SECONDS;
      countdownRef.current = window.setInterval(() => { rem -= 1; setSecondsLeft(Math.max(rem, 0)); }, 1000);
      window.setTimeout(() => { if (recorder.state === "recording") recorder.stop(); }, FIXED_VIDEO_DURATION_SECONDS * 1000);
    } catch { setCaptureError("Video recording failed. Browser may not support this."); setRecording(false); }
  };

  useEffect(() => () => stopCamera(), []);

  // ── Location ──────────────────────────────────────────────────────────
  const detectLocation = async () => {
    if (!navigator.geolocation) { setLocationError("Location not supported in this browser."); return; }
    setLocating(true); setLocationError("");
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude: lat, longitude: lon } = pos.coords;
        setLatLngLabel(`${lat.toFixed(5)}, ${lon.toFixed(5)}`);
        setMapPoint({ lat, lng: lon });
        try {
          const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lon}`);
          const data = await res.json();
          const a = data?.address ?? {};
          setStateField(a.state ?? "");
          setCityField(a.city ?? a.town ?? a.village ?? "");
          setWardField(a.suburb ?? a.neighbourhood ?? a.county ?? "");
          setPincodeField(a.postcode ?? "");
          const match = cityChoices.find((c) => c.label.toLowerCase().includes((a.city ?? "").toLowerCase()));
          if (match) setSelectedCityId(match.city_id);
        } catch { setLocationError("Location detected. Fill address fields manually."); }
        finally { setLocating(false); }
      },
      () => { setLocationError("Location access denied. Please allow and retry."); setLocating(false); },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  // ── Submit ────────────────────────────────────────────────────────────
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitError("");
    if (!selectedCity) { setSubmitError("No service area configured. Contact admin."); return; }
    if (!mapPoint) { setLocationError("Please pin the exact location on the map before submitting."); return; }
    if (mustManuallySelectCategory && !manualCategoryTouched) {
      setSubmitError("AI confidence is low. Please manually select the category before submit.");
      return;
    }
    const { rejected } = filterValidMedia(mediaFiles);
    if (rejected.length) { setSubmitError("Some attachments exceed 5MB. Remove them first."); return; }
    setSubmitting(true);
    try {
      await onSubmit({
        title, description, category,
        city_id: selectedCity.city_id,
        state_id: selectedCity.state_id,
        files: imageFiles,
        videos: videoFiles,
        ai_meta: mediaAiResult
          ? {
              analysis_request_id: mediaAiResult.request_id,
              ai_suggestions: mediaAiResult.ai_suggestions,
              routing_validation: mediaAiResult.routing_validation,
              duplicate_info: mediaAiResult.duplicate_info,
              confidence_score: mediaAiResult.ai_suggestions.confidence,
              requires_user_confirmation: mediaAiResult.requires_user_confirmation,
              risk_flags: mediaAiResult.risk_flags,
              user_overrides: {
                category_changed: category !== mediaAiResult.ai_suggestions.category,
                severity_changed: urgency !== mediaAiResult.ai_suggestions.severity,
                summary_changed:
                  description.trim().length > 0 &&
                  description.trim() !== mediaAiResult.ai_suggestions.summary.trim(),
              },
            }
          : undefined,
        location: {
          latitude: mapPoint.lat,
          longitude: mapPoint.lng,
          address_text: [wardField, cityField, stateField, pincodeField].filter(Boolean).join(", "),
          state: stateField || undefined,
          city: cityField || undefined,
          ward: wardField || undefined,
          pincode: pincodeField || undefined,
        },
      });
      setTitle(""); setDescription(""); setCategory("other");
      setDepartment(categoryToDepartment.other); setUrgency("medium");
      setIsPublic(true); setMediaFiles([]); setMapPoint(null); setLatLngLabel("");
      setMediaAiResult(null); setMediaAiError("");
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Submission failed.");
    } finally { setSubmitting(false); }
  };

  const onDropFiles = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault(); setDragging(false);
    const { valid, rejected } = filterValidMedia(Array.from(e.dataTransfer.files ?? []));
    if (rejected.length) setCaptureError(`${rejected.length} file(s) too large (max 5MB each).`);
    setMediaFiles((prev) => [...prev, ...valid].slice(0, 6));
  };

  const analyzeMediaWithAI = async () => {
    setMediaAiError("");
    const targetFile = mediaFiles[0];
    if (!targetFile) {
      setMediaAiError("Attach at least one image or video before AI analysis.");
      return;
    }
    if (!selectedCity) {
      setMediaAiError("Select a service area before AI analysis.");
      return;
    }

    const dataPayload = {
      state_id: selectedCity.state_id,
      city_id: selectedCity.city_id,
      media_type: targetFile.type.startsWith("video/") ? "video" : "image",
      user_text: `${title} ${description}`.trim() || undefined,
      location: mapPoint
        ? {
            latitude: mapPoint.lat,
            longitude: mapPoint.lng,
            address_text: [wardField, cityField, stateField, pincodeField].filter(Boolean).join(", ") || undefined,
            state: stateField || undefined,
            city: cityField || undefined,
            ward: wardField || undefined,
            pincode: pincodeField || undefined,
          }
        : undefined,
    };

    const formData = new FormData();
    formData.append("data", JSON.stringify(dataPayload));
    formData.append("media", targetFile);

    setMediaAiLoading(true);
    if (preferDirectAi) {
      try {
        const direct = await apiRequest<ComplaintAIResponse>("/api/v1/ai/analyze-complaint-upload", {
          method: "POST",
          formData,
        });
        setMediaAiResult(direct);
        setAiCategory(direct.ai_suggestions.category);
        setAiSeverity(direct.ai_suggestions.severity);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "AI analysis failed.";
        setMediaAiResult(null);
        setMediaAiError(msg.toLowerCase().includes("failed to fetch")
          ? "Cannot reach backend AI service. Check backend is running and API base URL/CORS are correct."
          : msg);
      } finally {
        setMediaAiLoading(false);
      }
      return;
    }
    try {
      const queued = await apiRequest<{ analysis_id: string; status: string; message: string }>(
        "/api/v1/ai/analyze-complaint-upload-async",
        {
          method: "POST",
          formData,
        }
      );
      setAnalysisId(queued.analysis_id);
      setMediaAiResult(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "AI analysis failed.";
      const isNetworkError = msg.toLowerCase().includes("failed to fetch");
      if (isNetworkError) {
        try {
          const direct = await apiRequest<ComplaintAIResponse>("/api/v1/ai/analyze-complaint-upload", {
            method: "POST",
            formData,
          });
          setMediaAiResult(direct);
          setAiCategory(direct.ai_suggestions.category);
          setAiSeverity(direct.ai_suggestions.severity);
          setMediaAiLoading(false);
          return;
        } catch (fallbackErr) {
          const fallbackMsg = fallbackErr instanceof Error ? fallbackErr.message : "AI analysis failed.";
          setMediaAiResult(null);
          setMediaAiLoading(false);
          setMediaAiError(fallbackMsg.toLowerCase().includes("failed to fetch")
            ? "Cannot reach backend AI service. Check backend is running and API base URL/CORS are correct."
            : fallbackMsg);
          return;
        }
      }
      setMediaAiResult(null);
      setMediaAiLoading(false);
      setMediaAiError(msg);
    }
  };

  useEffect(() => {
    if (!analysisId) return;
    let cancelled = false;
    const poll = async () => {
      try {
        const status = await apiRequest<{
          analysis_id: string;
          status: "queued" | "processing" | "completed" | "failed";
          result?: ComplaintAIResponse;
          error?: string | null;
        }>(`/api/v1/ai/analyze-complaint-result/${analysisId}`, {
          method: "GET",
        });
        if (cancelled) return;
        if (status.status === "completed" && status.result) {
          setMediaAiResult(status.result);
          setAiCategory(status.result.ai_suggestions.category);
          setAiSeverity(status.result.ai_suggestions.severity);
          setMediaAiLoading(false);
          setAnalysisId(null);
          return;
        }
        if (status.status === "failed") {
          setMediaAiError(status.error ?? "AI analysis failed.");
          setMediaAiLoading(false);
          setAnalysisId(null);
          return;
        }
      } catch (err) {
        if (cancelled) return;
        const msg = err instanceof Error ? err.message : "AI status polling failed.";
        if (msg.toLowerCase().includes("failed to fetch")) {
          setMediaAiError("Polling failed. Switching to direct analysis mode and retrying...");
          setAnalysisId(null);
          setPreferDirectAi(true);
          void analyzeMediaWithAI();
          return;
        }
        setMediaAiError(msg);
        setMediaAiLoading(false);
        setAnalysisId(null);
        return;
      }
      window.setTimeout(() => { void poll(); }, 1200);
    };
    void poll();
    return () => { cancelled = true; };
  }, [analysisId, apiRequest]);

  const applyAISuggestions = () => {
    if (!mediaAiResult) return;
    const suggestion = mediaAiResult.ai_suggestions;
    setCategory(suggestion.category);
    setDepartment(suggestion.suggested_department_name ?? categoryToDepartment[suggestion.category] ?? categoryToDepartment.other);
    setUrgency(suggestion.severity);

    // Only fill descriptive text if user has not written it yet.
    if (!title.trim()) {
      setTitle(suggestion.summary.slice(0, 120));
    }
    if (!description.trim()) {
      const objects = suggestion.vision.detected_objects.slice(0, 6).join(", ");
      setDescription(objects ? `${suggestion.summary} Detected: ${objects}.` : suggestion.summary);
    }
  };

  const clearAiState = () => {
    setMediaAiResult(null);
    setMediaAiError("");
    setAnalysisId(null);
  };

  const startAiAfterUpload = () => {
    if (mediaFiles.length === 0 || !selectedCity || mediaAiLoading) return;
    void analyzeMediaWithAI();
  };

  useEffect(() => {
    if (mediaFiles.length > 0 && selectedCity) {
      startAiAfterUpload();
    }
  }, [mediaFiles.length, selectedCityId]);

  /*
   * keep manual retry button available in UI;
   * async polling handles non-blocking analysis lifecycle.
   */

  const retryAnalyzeMediaWithAI = async () => {
    clearAiState();
    await analyzeMediaWithAI();
  };

  const askAiRefinement = async () => {
    const text = chatMessage.trim();
    if (!text) return;
    setChatBusy(true);
    setChatReason("");
    setChatPendingUpdate(null);
    try {
      const resp = await apiRequest<{ proposed_update: Record<string, string>; reason: string }>(
        "/api/v1/ai/refine-complaint",
        {
          method: "POST",
          body: {
            message: text,
            current_category: category,
            current_sub_category: mediaAiResult?.ai_suggestions.sub_category ?? "general",
            current_severity: urgency,
          },
        }
      );
      setChatReason(resp.reason);
      setChatPendingUpdate(resp.proposed_update ?? null);
    } catch (err) {
      setChatReason(err instanceof Error ? err.message : "Unable to process refinement.");
      setChatPendingUpdate(null);
    } finally {
      setChatBusy(false);
    }
  };

  const applyChatUpdate = () => {
    if (!chatPendingUpdate) return;
    const nextSeverity = chatPendingUpdate.severity;
    if (nextSeverity === "low" || nextSeverity === "medium" || nextSeverity === "high" || nextSeverity === "critical") {
      setUrgency(nextSeverity);
    }
    if (chatPendingUpdate.sub_category && mediaAiResult) {
      setMediaAiResult({
        ...mediaAiResult,
        ai_suggestions: {
          ...mediaAiResult.ai_suggestions,
          sub_category: chatPendingUpdate.sub_category,
        },
      });
    }
    setChatPendingUpdate(null);
  };

  const canApplySuggestion =
    !!mediaAiResult &&
    (mediaAiResult.ai_suggestions.confidence >= 0.5 ||
      mediaAiResult.ai_suggestions.category !== "other");

  const mustManuallySelectCategory =
    !!mediaAiResult && mediaAiResult.ai_suggestions.confidence < 0.5;

  const aiStatusText = mediaAiLoading ? "Analyzing issue..." : mediaAiResult ? "AI analysis complete." : "";

  // replaced synchronous analyze path below
  /*
      const result = await apiRequest<ComplaintAIResponse>("/api/v1/ai/analyze-complaint-upload", {
        method: "POST",
        formData,
      });
  */

  // ─────────────────────────────────────────────────────── RENDER ──────
  return (
    <form className="submit-main card" onSubmit={submit} style={{ maxWidth: 780, margin: "0 auto" }}>

      {/* Page header */}
      <header className="submit-header" style={{ borderBottom: "1px solid var(--border)", paddingBottom: 14, marginBottom: 6 }}>
        <h2 style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 22 }}>📋</span> File a Complaint
        </h2>
        <p>Complete each section in order. AI will assist after you describe the issue.</p>
      </header>

      {/* ── STEP 1 ── Describe the issue ──────────────────────────────── */}
      <section className="submit-section">
        <h3>Step 1 — Describe the Issue</h3>

        <label>
          Issue Title <span style={{ color: "var(--danger)", fontSize: 13 }}>*</span>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Garbage pile near Main Street bus stop"
            required minLength={10}
          />
        </label>

        <label>
          Detailed Description <span style={{ color: "var(--danger)", fontSize: 13 }}>*</span>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the problem clearly — what, where, since when, and impact on residents."
            required minLength={20}
          />
        </label>

        {/* AI inline feedback */}
        {analyzing && (
          <div className="ai-loader">
            <span className="loader-dot" />
            <span style={{ fontSize: 13, color: "var(--chakra-blue)" }}>AI is analysing your description…</span>
          </div>
        )}
        {!analyzing && (title || description) && (
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <span style={{ fontSize: 12, color: "var(--muted)", fontWeight: 600 }}>AI suggests:</span>
            <span className="status-badge" style={{ background: "var(--chakra-blue-light)", color: "var(--chakra-blue)" }}>
              AI Suggested Category: {niceLabel(aiCategory)}
            </span>
            <span className={`severity severity-${aiSeverity}`}>{aiSeverity.charAt(0).toUpperCase() + aiSeverity.slice(1)} severity</span>
            {aiDuplicate && (
              <span className="duplicate-warn" style={{ fontSize: 12, padding: "4px 10px" }}>
                ⚠ Possible duplicate: {aiDuplicate}
              </span>
            )}
          </div>
        )}
        {aiStatusText && <p className="muted" style={{ margin: 0, fontSize: 12 }}>{aiStatusText}</p>}
        {mustManuallySelectCategory && (
          <p className="error" style={{ margin: 0, fontSize: 12 }}>
            Low AI confidence. Please set category manually before submit.
          </p>
        )}
      </section>

      {/* ── STEP 2 ── Category & Priority ─────────────────────────────── */}
      <section className="submit-section">
        <h3>Step 2 — Category &amp; Priority</h3>

        <div className="location-grid">
          <label>
            Category <span style={{ color: "var(--danger)", fontSize: 13 }}>*</span>
            <select
              value={category}
              onChange={(e) => {
                const v = e.target.value;
                setCategory(v);
                setDepartment(categoryToDepartment[v] ?? categoryToDepartment.other);
                if (mustManuallySelectCategory) setManualCategoryTouched(true);
              }}
            >
              {CATEGORIES.map((k) => (
                <option key={k} value={k}>{niceLabel(k)}</option>
              ))}
            </select>
            {!analyzing && aiCategory !== category && (
              <button type="button" className="small-btn" style={{ marginTop: 6, marginLeft: 0 }}
                onClick={() => { setCategory(aiCategory); setDepartment(categoryToDepartment[aiCategory] ?? categoryToDepartment.other); }}>
                Use AI suggestion: {niceLabel(aiCategory)}
              </button>
            )}
          </label>

          <label>
            AI Suggested Department (editable)
            <input value={department} onChange={(e) => setDepartment(e.target.value)} />
          </label>

          <label>
            Priority / Urgency <span style={{ color: "var(--danger)", fontSize: 13 }}>*</span>
            <select value={urgency} onChange={(e) => setUrgency(e.target.value as typeof urgency)}>
              <option value="low">Low — Minor inconvenience</option>
              <option value="medium">Medium — Needs attention</option>
              <option value="high">High — Significant disruption</option>
              <option value="critical">Critical — Danger / Emergency</option>
            </select>
          </label>

          <label>
            Service Area <span style={{ color: "var(--danger)", fontSize: 13 }}>*</span>
            <select value={selectedCityId} onChange={(e) => setSelectedCityId(e.target.value)} required>
              {cityChoices.length === 0 && <option value="">No service areas configured</option>}
              {cityChoices.map((c) => (
                <option key={c.city_id} value={c.city_id}>{c.label}</option>
              ))}
            </select>
          </label>
        </div>

        <label className="toggle-row" style={{ marginTop: 4 }}>
          <input type="checkbox" checked={isPublic} onChange={(e) => setIsPublic(e.target.checked)} />
          <span>Make visible to community (public complaint)</span>
        </label>
      </section>

      {/* ── STEP 3 ── Location ─────────────────────────────────────────── */}
      <section className="submit-section">
        <h3>Step 3 — Incident Location</h3>

        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <button type="button" className="small-btn detect-btn" onClick={() => void detectLocation()} disabled={locating}>
            {locating ? "Detecting…" : "📍 Auto-detect My Location"}
          </button>
          {latLngLabel && <span className="muted" style={{ fontSize: 12 }}>📌 {latLngLabel}</span>}
        </div>

        {locationError && <p className="error">{locationError}</p>}

        <div className="location-grid">
          <label>State <input value={stateField} onChange={(e) => setStateField(e.target.value)} placeholder="e.g. Maharashtra" /></label>
          <label>City / District <input value={cityField} onChange={(e) => setCityField(e.target.value)} placeholder="e.g. Pune" /></label>
          <label>Ward / Area <input value={wardField} onChange={(e) => setWardField(e.target.value)} placeholder="e.g. Shivajinagar" /></label>
          <label>Pincode <input value={pincodeField} onChange={(e) => setPincodeField(e.target.value)} placeholder="e.g. 411005" /></label>
        </div>

        <div className="map-block">
          <p className="muted" style={{ fontSize: 13 }}>
            🗺 Pin the exact spot on the map — required before submission.
          </p>
          <MapPicker
            value={mapPoint}
            onChange={(coords) => {
              setMapPoint(coords);
              setLatLngLabel(`${coords.lat.toFixed(5)}, ${coords.lng.toFixed(5)}`);
            }}
          />
        </div>
      </section>

      {/* ── STEP 4 ── Attachments ──────────────────────────────────────── */}
      <section className="submit-section">
        <h3>Step 4 — Attach Evidence <span style={{ fontWeight: 400, fontSize: 12, color: "var(--muted)" }}>(optional — max 6 files, 5MB each)</span></h3>

        {/* Drop zone */}
        <div
          className={dragging ? "drop-zone dragging" : "drop-zone"}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDropFiles}
        >
          <p>📂 Drag &amp; drop photos or videos here, or browse files</p>
          <input
            type="file" accept="image/*,video/*" multiple
            onChange={(e) => {
              const { valid, rejected } = filterValidMedia(Array.from(e.target.files ?? []));
              if (rejected.length) setCaptureError(`${rejected.length} file(s) rejected — exceeded 5MB.`);
              setMediaFiles((prev) => [...prev, ...valid].slice(0, 6));
            }}
          />
          <small>{mediaFiles.length}/6 files selected</small>
        </div>

        {/* Live Camera */}
        <div className="capture-panel">
          <p style={{ margin: "0 0 8px", fontSize: 13, fontWeight: 600, color: "var(--chakra-blue)" }}>📷 Live Camera Capture</p>
          <div className="capture-actions">
            {!cameraOn && (
              <button type="button" className="small-btn" onClick={() => void startCamera()}>Start Camera</button>
            )}
            {cameraOn && (
              <>
                <button type="button" className="small-btn" onClick={() => void capturePhoto()}>Capture Photo</button>
                <button type="button" className="small-btn" onClick={() => void recordFixedVideo()} disabled={recording}>
                  {recording ? `Recording… ${secondsLeft}s` : `Record ${FIXED_VIDEO_DURATION_SECONDS}s Video`}
                </button>
                <button type="button" className="small-btn" onClick={stopCamera}>Stop Camera</button>
              </>
            )}
          </div>
          <video ref={videoPreviewRef} className="capture-preview" autoPlay muted playsInline
            style={{ display: cameraOn ? "block" : "none" }} />
          {captureError && <p className="error" style={{ margin: "6px 0 0" }}>{captureError}</p>}
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <button type="button" className="small-btn" onClick={() => void retryAnalyzeMediaWithAI()} disabled={mediaAiLoading}>
            {mediaAiLoading ? "Analyzing issue..." : "Re-run AI Analysis"}
          </button>
          {canApplySuggestion && (
            <button type="button" className="small-btn" onClick={applyAISuggestions}>
              Apply AI Suggestions
            </button>
          )}
        </div>

        {mediaAiError && <p className="error">{mediaAiError}</p>}
        {mediaAiResult && (
          <div className="card" style={{ padding: 12, borderRadius: 12 }}>
            <p style={{ margin: "0 0 8px", fontSize: 13, fontWeight: 700, color: "var(--chakra-blue)" }}>
              AI Summary
            </p>
            <p style={{ margin: 0, fontSize: 13 }}>{mediaAiResult.ai_suggestions.summary}</p>
            <p className="muted" style={{ margin: "8px 0 0", fontSize: 12 }}>
              Scene: {niceLabel(mediaAiResult.ai_suggestions.vision.scene_type)} | Suggested department: {mediaAiResult.ai_suggestions.suggested_department_name ?? "N/A"}
            </p>
            {mediaAiResult.routing_validation.was_overridden && (
              <p className="muted" style={{ margin: "8px 0 0", fontSize: 12 }}>
                Department adjusted by routing rules: {mediaAiResult.routing_validation.final_department_name ?? "N/A"}.
              </p>
            )}
            <p className="muted" style={{ margin: "8px 0 0", fontSize: 12 }}>
              Confidence: {(mediaAiResult.ai_suggestions.confidence * 100).toFixed(0)}%
            </p>
            {mediaAiResult.duplicate_info.is_duplicate && (
              <p className="error" style={{ margin: "8px 0 0", fontSize: 12 }}>
                Possible duplicate detected ({(mediaAiResult.duplicate_info.similarity_score * 100).toFixed(0)}%).
              </p>
            )}
          </div>
        )}

        <div className="card" style={{ padding: 12, borderRadius: 12 }}>
          <p style={{ margin: "0 0 8px", fontSize: 13, fontWeight: 700, color: "var(--chakra-blue)" }}>
            AI Chat Assistant
          </p>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <input
              value={chatMessage}
              onChange={(e) => setChatMessage(e.target.value)}
              placeholder='e.g. "This is blocking a drain"'
              style={{ flex: 1, minWidth: 220 }}
            />
            <button type="button" className="small-btn" onClick={() => void askAiRefinement()} disabled={chatBusy}>
              {chatBusy ? "Thinking..." : "Ask AI"}
            </button>
          </div>
          {chatReason && <p className="muted" style={{ margin: "8px 0 0", fontSize: 12 }}>{chatReason}</p>}
          {chatPendingUpdate && Object.keys(chatPendingUpdate).length > 0 && (
            <div style={{ marginTop: 8, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <span className="status-badge" style={{ background: "var(--chakra-blue-light)", color: "var(--chakra-blue)" }}>
                Proposed update: {JSON.stringify(chatPendingUpdate)}
              </span>
              <button type="button" className="small-btn" onClick={applyChatUpdate}>Yes, apply</button>
              <button type="button" className="small-btn" onClick={() => setChatPendingUpdate(null)}>No</button>
            </div>
          )}
        </div>

        {/* Thumbnails */}
        {previews.length > 0 && (
          <div className="thumb-grid">
            {previews.map((p, i) => (
              <article key={p.name} className="thumb-card">
                {p.type.startsWith("image/") ? <img src={p.url} alt={p.name} /> : <video src={p.url} controls />}
                <p>{p.name}</p>
                <button
                  type="button"
                  className="danger-btn"
                  style={{ marginTop: 4, padding: "3px 8px", fontSize: 11 }}
                  onClick={() => setMediaFiles((prev) => prev.filter((_, idx) => idx !== i))}
                >
                  Remove
                </button>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* ── REVIEW & SUBMIT ────────────────────────────────────────────── */}
      <section className="submit-section" style={{ background: "linear-gradient(145deg, #FFFDF8, #FFF8F0)", borderColor: "rgba(255,107,0,0.2)" }}>
        <h3 style={{ color: "var(--saffron)" }}>Review &amp; Submit</h3>

        {cityChoices.length === 0 && (
          <p className="error">No service area configured for your account. Contact admin before submitting.</p>
        )}

        {/* Summary */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 10, fontSize: 13 }}>
          <div className="context-metric"><p>Category</p><b style={{ fontSize: "1rem" }}>{niceLabel(category)}</b></div>
          <div className="context-metric"><p>Priority</p><b style={{ fontSize: "1rem" }}><span className={`severity severity-${urgency}`}>{urgency.charAt(0).toUpperCase() + urgency.slice(1)}</span></b></div>
          <div className="context-metric"><p>Location pinned</p><b style={{ fontSize: "1rem" }}>{mapPoint ? "✅ Yes" : "❌ No"}</b></div>
          <div className="context-metric"><p>Attachments</p><b style={{ fontSize: "1rem" }}>{mediaFiles.length} file{mediaFiles.length !== 1 ? "s" : ""}</b></div>
        </div>

        {submitError && <p className="error-box">{submitError}</p>}

        <button
          className="primary-btn"
          type="submit"
          disabled={submitting || cityChoices.length === 0 || (mustManuallySelectCategory && !manualCategoryTouched)}
          style={{ width: "100%", padding: 14, fontSize: "1rem" }}
        >
          {submitting ? "Submitting…" : "🇮🇳 Submit Complaint"}
        </button>
        <p className="muted" style={{ fontSize: 12, textAlign: "center", margin: "6px 0 0" }}>
          Your complaint will be routed to the relevant department and tracked transparently.
        </p>
      </section>

    </form>
  );
}
