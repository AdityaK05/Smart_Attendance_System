import { useEffect, useState, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { StudentAvatar, NotSeenPlaceholder } from '../../components/brand/StudentAvatar';
import { PresentStamp } from '../../components/brand/PresentStamp';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import {
  getSessionDetail,
  updateAttendanceRecord,
  submitSession,
  recognizeFrame,
} from '../../services/attendance.service';
import {
  getErrorDetail,
  type AttendanceSessionDetail,
  type AttendanceRecord,
  type AttendanceStatusType,
  type FaceOverlayItem,
} from '../../types/api';
import { ArrowLeft, Camera, Upload, Undo2 } from 'lucide-react';

interface UndoAction {
  studentId: number;
  name: string;
  previousStatus: AttendanceStatusType;
}

export function AttendanceSession() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [session, setSession] = useState<AttendanceSessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [savedStamp, setSavedStamp] = useState(false);
  const [togglingId, setTogglingId] = useState<number | null>(null);
  const [undoStack, setUndoStack] = useState<UndoAction[]>([]);

  // Camera & continuous scan state
  const [showCamera, setShowCamera] = useState(false);
  const [continuousScan, setContinuousScan] = useState(false);
  const [recognizing, setRecognizing] = useState(false);
  const [overlayFaces, setOverlayFaces] = useState<FaceOverlayItem[]>([]);
  const [unknownCount, setUnknownCount] = useState(0);
  const [search, setSearch] = useState('');

  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const scanTimerRef = useRef<number | null>(null);

  usePageMeta({
    title: session
      ? `Sem ${session.semester}${session.section} register — SmartAttend`
      : 'Class register — SmartAttend',
    description: 'Review desks, confirm unclear faces and save attendance.',
    noIndex: true,
  });

  const fetchSession = useCallback(async () => {
    if (!sessionId) return;
    try {
      const data = await getSessionDetail(Number(sessionId));
      setSession(data);
      setError('');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not load this class register.'));
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    fetchSession();
  }, [fetchSession]);

  // Attach camera stream AFTER the modal <video> mounts (fixes black preview)
  useEffect(() => {
    if (showCamera && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
      videoRef.current.play().catch(() => {});
    }
  }, [showCamera]);

  // Stop camera tracks and continuous timer on unmount
  useEffect(() => {
    return () => {
      if (scanTimerRef.current) window.clearInterval(scanTimerRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, []);

  const drawFaceOverlay = (faces: FaceOverlayItem[], srcW: number, srcH: number) => {
    const overlay = overlayCanvasRef.current;
    if (!overlay || !srcW || !srcH) return;
    overlay.width = srcW;
    overlay.height = srcH;
    const ctx = overlay.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, srcW, srcH);

    faces.forEach((face) => {
      const [x1, y1, x2, y2] = face.bbox;
      const w = x2 - x1;
      const h = y2 - y1;
      const color =
        face.status === 'recognized' ? '#146C3C' : face.status === 'uncertain' ? '#FFD23F' : '#B4233F';
      ctx.strokeStyle = color;
      ctx.lineWidth = Math.max(3, Math.round(srcW / 240));
      ctx.strokeRect(x1, y1, w, h);

      const label = face.name || 'Unknown';
      ctx.font = `800 ${Math.max(14, Math.round(srcW / 55))}px Nunito, sans-serif`;
      const textW = ctx.measureText(label).width + 16;
      ctx.fillStyle = color;
      ctx.fillRect(x1, Math.max(0, y1 - 28), textW, 28);
      ctx.fillStyle = face.status === 'uncertain' ? '#1D1B2F' : '#FFFFFF';
      ctx.fillText(label, x1 + 8, Math.max(20, y1 - 8));
    });
  };

  const applyRecordStatus = async (record: AttendanceRecord, status: AttendanceStatusType, pushUndo = true) => {
    if (!session) return;
    try {
      setTogglingId(record.student_id);
      const updated = await updateAttendanceRecord(session.id, record.student_id, { status });
      if (pushUndo) {
        setUndoStack((prev) => [
          ...prev.slice(-19),
          {
            studentId: record.student_id,
            name: record.student_name || record.student_usn || 'Student',
            previousStatus: record.status,
          },
        ]);
      }
      setSession((prev) =>
        prev
          ? {
              ...prev,
              records: prev.records.map((r) => (r.student_id === record.student_id ? { ...r, ...updated } : r)),
            }
          : prev,
      );
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not update student status.'));
    } finally {
      setTogglingId(null);
    }
  };

  const handleUndo = async () => {
    if (!session || undoStack.length === 0) return;
    const last = undoStack[undoStack.length - 1];
    const rec = session.records.find((r) => r.student_id === last.studentId);
    if (!rec) return;
    setUndoStack((prev) => prev.slice(0, -1));
    await applyRecordStatus(rec, last.previousStatus, false);
    showToast(`Undid change for ${last.name}.`, 'info');
  };

  const handleSaveRegister = async () => {
    if (!session) return;
    try {
      setSubmitting(true);
      setError('');
      const updated = await submitSession(session.id);
      setSession((prev) => (prev ? { ...prev, ...updated } : prev));
      setSavedStamp(true);
      showToast('Register saved.', 'success');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not save register.'));
    } finally {
      setSubmitting(false);
    }
  };

  const processBlob = useCallback(
    async (blob: Blob, srcW = 1280, srcH = 720) => {
      if (!session) return;
      try {
        setRecognizing(true);
        setError('');
        const res = await recognizeFrame(session.id, blob);
        const faces = res.faces || [];
        setOverlayFaces(faces);
        setUnknownCount(res.unknown_count || 0);
        drawFaceOverlay(faces, srcW, srcH);
        if (res.error) setError(res.error);
        const refreshed = await getSessionDetail(session.id);
        setSession(refreshed);
        if (res.recognized.length > 0) {
          showToast(`Marked ${res.recognized.length} student(s) present.`, 'success');
        }
      } catch (err: unknown) {
        setError(getErrorDetail(err, 'Could not scan photo.'));
      } finally {
        setRecognizing(false);
      }
    },
    [session, showToast],
  );

  const captureFrame = useCallback(async () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !video.videoWidth || recognizing) return;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(video, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (blob) processBlob(blob, video.videoWidth, video.videoHeight);
      },
      'image/jpeg',
      0.88,
    );
  }, [processBlob, recognizing]);

  useEffect(() => {
    if (showCamera && continuousScan) {
      scanTimerRef.current = window.setInterval(() => {
        captureFrame();
      }, 3000);
    } else if (scanTimerRef.current) {
      window.clearInterval(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    return () => {
      if (scanTimerRef.current) window.clearInterval(scanTimerRef.current);
    };
  }, [showCamera, continuousScan, captureFrame]);

  const startCamera = async () => {
    try {
      setError('');
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      setOverlayFaces([]);
      setShowCamera(true);
    } catch {
      setError('Could not open the camera. Please allow camera permission or upload a class photo.');
    }
  };

  const stopCamera = () => {
    setContinuousScan(false);
    if (scanTimerRef.current) {
      window.clearInterval(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    setShowCamera(false);
  };

  const handlePhotoUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const img = new Image();
    img.onload = () => {
      processBlob(file, img.naturalWidth, img.naturalHeight);
      URL.revokeObjectURL(img.src);
    };
    img.onerror = () => processBlob(file);
    img.src = URL.createObjectURL(file);
    e.target.value = '';
  };

  if (loading) return <PageSkeleton />;
  if (!session) return <ErrorMessage message={error || 'Register not found.'} />;

  const presentRecords = session.records.filter(
    (r) => r.status === 'present' || r.status === 'late' || r.status === 'excused',
  );
  const checkRecords = session.records.filter((r) => r.needs_review && r.status === 'absent');
  const notSeenRecords = session.records.filter((r) => !r.needs_review && r.status === 'absent');
  const activeCheck = checkRecords[0] || null;
  const totalCount = session.records.length;

  const filteredRecords = search.trim()
    ? session.records.filter((r) =>
        `${r.student_name || ''} ${r.student_usn || ''}`.toLowerCase().includes(search.toLowerCase()),
      )
    : session.records;

  const absentNamesText =
    notSeenRecords.length === 0
      ? 'Everyone is marked.'
      : notSeenRecords.length === 1
        ? `${notSeenRecords[0].student_name} was not seen.`
        : notSeenRecords.length === 2
          ? `${notSeenRecords[0].student_name} and ${notSeenRecords[1].student_name} were not seen.`
          : `${notSeenRecords
              .slice(0, 2)
              .map((r) => r.student_name)
              .join(', ')} and ${notSeenRecords.length - 2} more were not seen.`;

  return (
    <div className="space-y-6">
      {/* Header matching Mockup 2 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <button
            type="button"
            onClick={() => navigate('/teacher/attendance')}
            className="min-w-[44px] min-h-[44px] rounded-[12px] border-2 border-border-ink bg-surface text-ink flex items-center justify-center hover:bg-surface-alt shrink-0 cursor-pointer"
            aria-label="Back to registers"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <div>
            <h1 className="font-display text-3xl sm:text-4xl text-ink leading-tight">
              Sem {session.semester} {session.section}
              {session.subject_name ? `, ${session.subject_name}` : ''}
            </h1>
            <p className="text-sm font-semibold text-muted mt-0.5 tabular-nums">
              Period {session.period_number} · {session.date}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          {(session.status === 'submitted' || savedStamp) && (
            <PresentStamp label="Saved" animate={savedStamp} />
          )}
          {undoStack.length > 0 && (
            <Button variant="secondary" onClick={handleUndo}>
              <Undo2 className="w-4 h-4" />
              Undo
            </Button>
          )}
          <Button onClick={handleSaveRegister} isLoading={submitting}>
            Save register
          </Button>
        </div>
      </div>

      <ErrorMessage message={error} />

      {/* Main layout: Desk grid + Right summary side panel (Mockup 2) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Desk Grid (handles 80+ students smoothly) */}
        <div className="lg:col-span-8 space-y-4">
          {totalCount > 20 && (
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Find a student by name or USN..."
              aria-label="Find a student"
              className="w-full min-h-[44px] px-4 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
            />
          )}

          {filteredRecords.length === 0 ? (
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-8 text-center">
              <p className="text-sm font-semibold text-muted">
                No students match this class yet.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-4">
              {filteredRecords.map((rec) => {
                const isPresent = rec.status === 'present' || rec.status === 'late' || rec.status === 'excused';
                const isCheck = !isPresent && Boolean(rec.needs_review);
                const statusText = isPresent
                  ? rec.status === 'late'
                    ? 'Present (late)'
                    : rec.status === 'excused'
                      ? 'Excused'
                      : 'Present'
                  : isCheck
                    ? 'Please check'
                    : 'Not seen';

                const tileStyle = isCheck
                  ? 'bg-surface-check border-2 border-border-ink'
                  : isPresent
                    ? 'bg-surface border-2 border-border-ink'
                    : 'bg-surface-alt border-2 border-dashed border-border-ink';

                const firstName = (rec.student_name || rec.student_usn || 'Student').split(' ')[0];

                return (
                  <button
                    key={rec.student_id}
                    type="button"
                    disabled={togglingId === rec.student_id}
                    onClick={() => applyRecordStatus(rec, isPresent ? 'absent' : 'present')}
                    className={`rounded-[16px] p-3.5 sm:p-4 flex flex-col items-center text-center gap-2 min-h-[144px] cursor-pointer transition-transform active:scale-[0.98] disabled:opacity-60 ${tileStyle}`}
                    aria-label={`${rec.student_name}, ${statusText}. Click to toggle attendance.`}
                  >
                    {isPresent || isCheck ? (
                      <StudentAvatar seed={rec.student_name || rec.student_usn || 's'} size={68} />
                    ) : (
                      <NotSeenPlaceholder size={68} />
                    )}
                    <div className="min-w-0 w-full">
                      <p className="text-sm font-extrabold text-ink truncate">{firstName}</p>
                      <p className="text-xs font-semibold text-muted whitespace-nowrap">{statusText}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Side Panel matching Mockup 2 */}
        <aside className="lg:col-span-4 bg-surface border-2 border-border-ink rounded-[16px] p-5 space-y-5 lg:sticky lg:top-6">
          <div>
            <p className="font-display text-5xl text-ink tabular-nums leading-none">
              {presentRecords.length} of {totalCount}
            </p>
            <p className="text-sm font-semibold text-muted mt-1.5">present so far</p>
          </div>

          <div className="border-t-2 border-line pt-5 space-y-3">
            {activeCheck ? (
              <>
                <h2 className="font-display text-2xl text-ink">
                  Is this {(activeCheck.student_name || '').split(' ')[0]}?
                </h2>
                <p className="text-sm font-semibold text-muted">
                  The face was blurry or at an angle.
                </p>
                <div className="grid grid-cols-2 gap-3 pt-1">
                  <Button onClick={() => applyRecordStatus(activeCheck, 'present')}>
                    Yes
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => applyRecordStatus(activeCheck, 'absent')}
                  >
                    No
                  </Button>
                </div>
              </>
            ) : (
              <p className="text-sm font-semibold text-muted">
                No unclear faces to check right now.
              </p>
            )}
          </div>

          <div className="border-t-2 border-line pt-5 space-y-3">
            <p className="text-sm font-semibold text-ink">{absentNamesText}</p>
            <Button variant="secondary" className="w-full" onClick={startCamera}>
              <Camera className="w-4 h-4" />
              Scan again
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png"
              className="hidden"
              onChange={handlePhotoUpload}
            />
            <Button
              variant="secondary"
              className="w-full"
              isLoading={recognizing && !showCamera}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload className="w-4 h-4" />
              Upload class photo
            </Button>
          </div>
        </aside>
      </div>

      {/* Camera Scan Modal with live box overlay + continuous toggle */}
      <Modal isOpen={showCamera} onClose={stopCamera} title="Scan the room">
        <div className="space-y-4">
          <div className="relative bg-[var(--ink)] rounded-[12px] overflow-hidden border-2 border-border-ink aspect-video">
            <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
            <canvas ref={canvasRef} className="hidden" />
            <canvas
              ref={overlayCanvasRef}
              className="absolute inset-0 w-full h-full pointer-events-none object-cover"
            />
          </div>

          <div className="flex items-center justify-between gap-3 flex-wrap">
            <label className="inline-flex items-center gap-2 text-sm font-extrabold text-ink cursor-pointer min-h-[44px]">
              <input
                type="checkbox"
                checked={continuousScan}
                onChange={(e) => setContinuousScan(e.target.checked)}
                className="w-4 h-4 accent-[var(--blue)]"
              />
              Continuous scan (every 3s)
            </label>
            <span className="text-xs font-extrabold text-muted tabular-nums">
              {presentRecords.length} of {totalCount} present
              {unknownCount > 0 ? ` · ${unknownCount} unknown` : ''}
            </span>
          </div>

          <Button onClick={captureFrame} isLoading={recognizing} className="w-full">
            Take photo & mark faces
          </Button>

          {overlayFaces.length > 0 && (
            <p className="text-xs font-semibold text-muted">
              Found {overlayFaces.length} face(s). Passive anti-spoofing checks are basic; please
              verify unclear faces in person.
            </p>
          )}
        </div>
      </Modal>
    </div>
  );
}
