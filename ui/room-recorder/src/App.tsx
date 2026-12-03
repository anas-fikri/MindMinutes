import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { createEngine, ROOM_ID, type BookmarkKind, type EngineClient, type Meeting, type Participant } from "./engine";
import { canRecord, elapsedMs, initialState, reducer } from "./recorder/machine";
import { EncryptedChunkStore, type ChunkStoreLike } from "./recorder/chunkStore";
import { UploadQueue, resumeSeq, type UploadStatus } from "./recorder/uploadQueue";
import { startCapture, type CaptureSession } from "./recorder/capture";
import { formatDuration, useAudioQuality, useNow, useOnline, useWakeLock } from "./recorder/hooks";
import { Toast } from "./components/basics";
import { MeetingPicker } from "./screens/MeetingPicker";
import { CheckInScreen } from "./screens/CheckInScreen";
import { RecorderScreen } from "./screens/RecorderScreen";
import { DoneScreen, ManualNotesScreen } from "./screens/ManualAndDone";

export interface AppDeps { engine?: EngineClient; store?: ChunkStoreLike }

export default function App({ engine: injectedEngine, store: injectedStore }: AppDeps = {}) {
  const { t } = useTranslation();
  const engine = useMemo(() => injectedEngine ?? createEngine(), [injectedEngine]);
  const store = useMemo(() => injectedStore ?? new EncryptedChunkStore(), [injectedStore]);
  const [upload, setUpload] = useState<UploadStatus>({ pending: 0, uploading: false, failures: 0, lastError: null, nextRetryAt: null });
  const queue = useMemo(() => new UploadQueue(engine, store, { onChange: setUpload }), [engine, store]);
  const [state, dispatch] = useReducer(reducer, initialState);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ msg: string; undo?: () => void } | null>(null);
  const capture = useRef<CaptureSession | null>(null);
  const putChain = useRef<Promise<void>>(Promise.resolve());
  const totalChunks = useRef(0);
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);

  const active = state.phase === "recording" || state.phase === "paused" || state.phase === "manual_notes";
  const now = useNow(active);
  const elapsed = elapsedMs(state, now);
  const quality = useAudioQuality(analyser, state.phase === "recording");
  const online = useOnline();
  useWakeLock(active);

  // Lanjutkan unggahan yang tertunda (mis. setelah perangkat restart) dan saat jaringan kembali.
  useEffect(() => { if (online) void queue.kick(); }, [online, queue]);
  useEffect(() => () => queue.dispose(), [queue]);

  // Rekaman fisik mengikuti fase: jeda otomatis (peserta baru) juga menghentikan MediaRecorder.
  useEffect(() => {
    if (state.phase === "recording") capture.current?.resume();
    if (state.phase === "paused") capture.current?.pause();
  }, [state.phase]);

  useEffect(() => {
    if (!toast) return;
    const id = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(id);
  }, [toast]);

  const onParticipants = useCallback((p: Participant[]) => dispatch({ type: "PARTICIPANTS_UPDATED", participants: p, now: Date.now() }), []);

  const openMeeting = async (m: Meeting) => dispatch({ type: "MEETING_LOADED", meeting: await engine.getMeeting(m.id) });

  const startRecording = async () => {
    if (!state.meeting || !canRecord(state.participants)) return;
    setBusy(true);
    try {
      const res = await engine.startRecording(state.meeting.id);
      if (!res.ok) {
        dispatch({ type: "START_REJECTED", participantIds: res.participantIds });
        onParticipants(await engine.refreshParticipants(state.meeting.id));
        return;
      }
      const recordingId = res.recordingId;
      // Rekaman yang dilanjutkan (tablet di-reload): seq lama sudah dipakai di server/antrean; menimpa = audio dibuang.
      const base = resumeSeq(res.nextSeq, await store.pending(), recordingId);
      totalChunks.current = base;
      capture.current = await startCapture((localSeq, blob) => {
        const seq = base + localSeq;
        totalChunks.current = seq + 1;
        putChain.current = putChain.current
          .then(() => store.put(recordingId, seq, blob))
          .then(() => { dispatch({ type: "CHUNK_CAPTURED" }); void queue.kick(); })
          .catch((e: unknown) => dispatch({ type: "ERROR", message: String(e) }));
      });
      setAnalyser(capture.current.analyser);
      dispatch({ type: "RECORDING_STARTED", recordingId, now: Date.now() });
    } catch (e) {
      dispatch({ type: "ERROR", message: e instanceof Error && e.message === "unsupported" ? t("rec.unsupported") : t("rec.micError") });
    } finally {
      setBusy(false);
    }
  };

  const mark = (kind: BookmarkKind, note?: string) => {
    if (!state.meeting) return;
    const meetingId = state.meeting.id;
    const b = { id: crypto.randomUUID(), kind, at: Math.round(elapsed / 1000), ...(note ? { note } : {}) };
    dispatch({ type: "BOOKMARK_ADDED", bookmark: b });
    engine.addBookmark(meetingId, b).catch(() => { /* engine offline: bookmark dikirim ulang saat selesai (TODO antrean bookmark) */ });
    setToast({
      msg: t("mark.toast", { kind: t(`mark.kind_${kind}`), at: formatDuration(b.at * 1000) }),
      undo: () => { dispatch({ type: "BOOKMARK_REMOVED", id: b.id }); void engine.removeBookmark(meetingId, b.id).catch(() => undefined); setToast(null); },
    });
  };

  const finish = async () => {
    if (!state.meeting) return;
    dispatch({ type: "FINISH_REQUESTED", now: Date.now() });
    if (state.mode === "recorded" && state.recordingId) {
      const recordingId = state.recordingId;
      await capture.current?.stop();
      capture.current = null;
      setAnalyser(null);
      await putChain.current;
      // Niat selesai disimpan di perangkat; antrean mengirimnya setelah semua potongan terunggah, juga setelah
      // engine/jaringan pulih atau aplikasi dibuka ulang.
      const total = totalChunks.current;
      try {
        await store.markFinished(recordingId, total);
      } catch {
        // Penyimpanan perangkat menolak (penuh/mode privat): jalur memori, hilang bila aplikasi ditutup sebelum terkirim.
        void queue.waitIdle().then(() => engine.finishRecording(recordingId, total)).catch(() => undefined);
      }
      dispatch({ type: "FINISHED" });
      void queue.kick();
    } else {
      dispatch({ type: "FINISHED" });
    }
  };

  const saveManual = async (notes: string) => {
    if (!state.meeting) return;
    await engine.saveManualNotes(state.meeting.id, notes, state.bookmarks);
    await finish();
  };

  return (
    <div className="app">
      <header className="app__bar">
        <span className="mm-row" style={{ gap: "var(--space-3)" }}><span className="app__brand">{t("app.name")}</span><span className="mm-cap">{t("app.room")}</span></span>
        {engine.mode === "mock" && <span className="mm-badge mm-badge--warning">{t("app.mockEngine")}</span>}
      </header>
      <main className="app__main">
        {state.error && <p role="alert" className="mm-banner mm-banner--err" style={{ marginBottom: "var(--space-4)" }}>{state.error}</p>}
        {state.phase === "pick" && <MeetingPicker engine={engine} roomId={ROOM_ID} onOpen={(m) => void openMeeting(m)} />}
        {state.phase === "checkin" && state.meeting && (
          <CheckInScreen engine={engine} meeting={state.meeting} participants={state.participants} busy={busy}
            rejected={state.rejectedParticipantIds.length > 0} onParticipants={onParticipants}
            onStartRecording={() => void startRecording()}
            onStartManual={() => dispatch({ type: "MANUAL_NOTES_STARTED", now: Date.now() })}
            onBack={() => dispatch({ type: "RESET" })} />
        )}
        {(state.phase === "recording" || state.phase === "paused" || (state.phase === "finishing" && state.mode === "recorded")) && state.meeting && (
          <RecorderScreen engine={engine} meeting={state.meeting} participants={state.participants} phase={state.phase}
            pauseReason={state.pauseReason} elapsedMs={elapsed} bookmarks={state.bookmarks} quality={quality} upload={upload} online={online}
            onParticipants={onParticipants} onMark={mark}
            onPause={() => dispatch({ type: "PAUSE", now: Date.now(), reason: "user" })}
            onResume={() => dispatch({ type: "RESUME", now: Date.now() })}
            onFinish={() => void finish()} />
        )}
        {state.phase === "manual_notes" && state.meeting && (
          <ManualNotesScreen meeting={state.meeting} elapsedMs={elapsed} bookmarks={state.bookmarks} onMark={mark} onSave={(n) => void saveManual(n)} />
        )}
        {state.phase === "done" && (
          <DoneScreen mode={state.mode} elapsedMs={state.accumulatedMs} chunks={state.chunkCount} marks={state.bookmarks.length}
            upload={upload} onNext={() => dispatch({ type: "RESET" })} />
        )}
      </main>
      {toast && <div className="toast-slot"><Toast message={toast.msg} actionLabel={toast.undo ? t("mark.undo") : undefined} onAction={toast.undo} /></div>}
    </div>
  );
}
