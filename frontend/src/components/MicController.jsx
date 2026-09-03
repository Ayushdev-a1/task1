import { useEffect, useRef, useState } from "react";
import { Mic, MicOff } from "lucide-react";
import { appConfig } from "../config";

export default function MicController({ interrupt, onText, disabled = false }) {
  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const [isRecording, setIsRecording] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => () => {
    mediaRecorderRef.current?.stop();
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);

  const startRecording = async () => {
    if (disabled || isRecording) return;
    setError("");
    try {
      interrupt();
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };

      recorder.onstop = async () => {
        setIsRecording(false);
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        const audioBlob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (!audioBlob.size) return;

        try {
          const formData = new FormData();
          formData.append("file", audioBlob, "voice-query.webm");
          const headers = appConfig.apiKey ? { "x-api-key": appConfig.apiKey } : {};
          const response = await fetch(`${appConfig.apiBaseUrl}/stt`, { method: "POST", body: formData, headers });
          const data = await response.json().catch(() => ({}));
          if (!response.ok) throw new Error(data.detail || "Speech transcription failed.");
          if (data.text?.trim()) onText(data.text.trim());
        } catch (requestError) {
          setError(requestError.message || "Unable to transcribe audio.");
          window.setTimeout(() => setError(""), 3000);
        }
      };

      recorder.start();
      setIsRecording(true);
    } catch (requestError) {
      setError(requestError.name === "NotAllowedError" ? "Microphone permission denied." : "Microphone unavailable.");
      window.setTimeout(() => setError(""), 3000);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current?.state === "recording") mediaRecorderRef.current.stop();
  };

  return (
    <div className="mic-wrap">
      <button
        type="button"
        onPointerDown={(event) => { event.currentTarget.setPointerCapture?.(event.pointerId); startRecording(); }}
        onPointerUp={stopRecording}
        onPointerCancel={stopRecording}
        onPointerLeave={(event) => { if (isRecording) event.currentTarget.releasePointerCapture?.(event.pointerId); }}
        disabled={disabled}
        className={`mic-button ${isRecording ? "recording" : ""}`}
        aria-label={isRecording ? "Stop recording" : "Record security query"}
        title={isRecording ? "Release to transcribe" : "Hold to speak"}
      >
        {isRecording ? <MicOff size={17} /> : <Mic size={17} />}
      </button>
      {error && <span className="mic-error">{error}</span>}
    </div>
  );
}
