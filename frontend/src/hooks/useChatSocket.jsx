import { useCallback, useEffect, useRef, useState } from "react";
import { appConfig } from "../config";

export default function useChatSocket() {
  const socketRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const assistantBufferRef = useRef("");
  const audioQueueRef = useRef([]);
  const audioPlayingRef = useRef(false);
  const currentAudioRef = useRef(null);
  const mountedRef = useRef(true);

  const [messages, setMessages] = useState([]);
  const [streamingText, setStreamingText] = useState("");
  const [assistantSpeaking, setAssistantSpeaking] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState("connecting");

  const playNextAudio = useCallback(() => {
    if (audioPlayingRef.current || audioQueueRef.current.length === 0) return;
    const url = audioQueueRef.current.shift();
    const audio = new Audio(url);
    currentAudioRef.current = audio;
    audioPlayingRef.current = true;
    audio.onended = () => {
      URL.revokeObjectURL(url);
      audioPlayingRef.current = false;
      currentAudioRef.current = null;
      playNextAudio();
    };
    audio.onerror = () => {
      URL.revokeObjectURL(url);
      audioPlayingRef.current = false;
      currentAudioRef.current = null;
      playNextAudio();
    };
    audio.play().catch(() => {
      URL.revokeObjectURL(url);
      audioPlayingRef.current = false;
      currentAudioRef.current = null;
      playNextAudio();
    });
  }, []);

  const connect = useCallback(() => {
    if (!mountedRef.current) return;
    if (socketRef.current?.readyState === WebSocket.OPEN || socketRef.current?.readyState === WebSocket.CONNECTING) return;

    setConnectionStatus("connecting");
    const socket = new WebSocket(appConfig.wsUrlWithApiKey);
    socket.binaryType = "blob";
    socketRef.current = socket;

    socket.onopen = () => {
      reconnectAttemptsRef.current = 0;
      setConnectionStatus("connected");
    };

    socket.onmessage = (event) => {
      if (event.data instanceof Blob) {
        const audioUrl = URL.createObjectURL(new Blob([event.data], { type: "audio/wav" }));
        audioQueueRef.current.push(audioUrl);
        playNextAudio();
        return;
      }

      let msg;
      try { msg = JSON.parse(event.data); } catch { return; }

      if (msg.type === "token") {
        assistantBufferRef.current += msg.value || "";
        setStreamingText(assistantBufferRef.current);
        setAssistantSpeaking(true);
      }

      if (msg.type === "done") {
        const finalText = assistantBufferRef.current;
        if (finalText.trim()) setMessages((prev) => [...prev, { role: "assistant", text: finalText }]);
        assistantBufferRef.current = "";
        setStreamingText("");
        setAssistantSpeaking(false);
      }

      if (msg.type === "assistant" || msg.type === "error") {
        assistantBufferRef.current = "";
        setStreamingText("");
        setAssistantSpeaking(false);
        if (msg.value?.trim()) setMessages((prev) => [...prev, { role: "assistant", text: msg.value }]);
      }

      if (msg.type === "interrupted") {
        assistantBufferRef.current = "";
        setStreamingText("");
        setAssistantSpeaking(false);
      }
    };

    socket.onerror = () => setConnectionStatus("offline");

    socket.onclose = () => {
      if (!mountedRef.current) return;
      setConnectionStatus("offline");
      const delay = Math.min(1000 * 2 ** reconnectAttemptsRef.current, 8000);
      reconnectAttemptsRef.current += 1;
      reconnectTimerRef.current = window.setTimeout(connect, delay);
    };
  }, [playNextAudio]);

  useEffect(() => {
    mountedRef.current = true;
    connect();
    return () => {
      mountedRef.current = false;
      window.clearTimeout(reconnectTimerRef.current);
      socketRef.current?.close();
      audioQueueRef.current.forEach((url) => URL.revokeObjectURL(url));
      audioQueueRef.current = [];
    };
  }, [connect]);

  const sendText = useCallback((text) => {
    const trimmed = text.trim();
    if (!trimmed || socketRef.current?.readyState !== WebSocket.OPEN) return false;
    socketRef.current.send(JSON.stringify({ text: trimmed }));
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    return true;
  }, []);

  const interrupt = useCallback(() => {
    if (socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send("__interrupt__");
    assistantBufferRef.current = "";
    setStreamingText("");
    setAssistantSpeaking(false);
    currentAudioRef.current?.pause();
    currentAudioRef.current = null;
    audioPlayingRef.current = false;
    audioQueueRef.current.forEach((url) => URL.revokeObjectURL(url));
    audioQueueRef.current = [];
  }, []);

  useEffect(() => {
    const clear = () => {
      setMessages([]);
      assistantBufferRef.current = "";
      setStreamingText("");
      setAssistantSpeaking(false);
    };
    window.addEventListener("soc:clear-chat", clear);
    return () => window.removeEventListener("soc:clear-chat", clear);
  }, []);

  return { messages, streamingText, assistantSpeaking, sendText, interrupt, connectionStatus };
}
