import { useState, useRef, useCallback, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { PresentStamp } from '../../components/brand/PresentStamp';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import {
  getFaceStatus,
  saveBiometricConsent,
  registerFace,
  reregisterFace,
  requestFaceReRegistration,
  deleteMyFaceData,
} from '../../services/face.service';
import { getErrorDetail, type FaceStatusResponse } from '../../types/api';
import { Camera, Loader2 } from 'lucide-react';

const LIVENESS_PROMPTS = [
  'Look straight at the camera',
  'Blink once slowly',
  'Turn your head slightly left',
  'Turn your head slightly right',
  'Hold still for the final photo',
];

export function FaceRegistration() {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [status, setStatus] = useState<FaceStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [isCapturing, setIsCapturing] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [reRegReason, setReRegReason] = useState('');

  usePageMeta({
    title: 'My face — SmartAttend',
    description: 'Manage your biometric consent and face enrolment.',
    noIndex: true,
  });

  const loadStatus = useCallback(async () => {
    try {
      const s = await getFaceStatus();
      setStatus(s);
      setError('');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not load your face status.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  // Attach stream after <video> mounts (fixes black camera preview)
  useEffect(() => {
    if (isCameraActive && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
      videoRef.current.play().catch(() => {});
    }
  }, [isCameraActive]);

  // Stop camera tracks on unmount
  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    };
  }, []);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    setIsCameraActive(false);
  }, []);

  const startCamera = async () => {
    try {
      setError('');
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
        audio: false,
      });
      streamRef.current = stream;
      setIsCameraActive(true);
    } catch {
      setError('Could not access the camera. Please allow camera permission.');
    }
  };

  const handleConsent = async (accepted: boolean) => {
    if (!status) return;
    try {
      setError('');
      await saveBiometricConsent(accepted, status.required_consent_version);
      showToast(
        accepted ? 'Consent saved.' : 'You opted out. Teachers will mark you manually.',
        'success',
      );
      loadStatus();
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not save your choice.'));
    }
  };

  const handleDeleteFace = async () => {
    try {
      await deleteMyFaceData();
      setDeleteDialogOpen(false);
      setSuccess(false);
      stopCamera();
      showToast('Your face data was deleted.', 'success');
      loadStatus();
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not delete your face data.'));
    }
  };

  const handleRequestReReg = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await requestFaceReRegistration(reRegReason || 'Asked to update face photo');
      setReRegReason('');
      showToast('Request sent to your teacher or HOD.', 'success');
      loadStatus();
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not send request.'));
    }
  };

  const captureFrames = async () => {
    if (!videoRef.current || !isCameraActive || !status) return;
    setIsCapturing(true);
    setError('');
    const frames: Blob[] = [];

    try {
      for (let i = 0; i < 5; i++) {
        setStepIndex(i);
        await new Promise((r) => setTimeout(r, 700));
        const canvas = document.createElement('canvas');
        canvas.width = videoRef.current.videoWidth;
        canvas.height = videoRef.current.videoHeight;
        const ctx = canvas.getContext('2d');
        if (ctx) {
          ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
          const blob = await new Promise<Blob>((resolve, reject) => {
            canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Capture failed'))), 'image/jpeg', 0.9);
          });
          frames.push(blob);
        }
      }

      if (status.face_registered && status.reregistration_approved) {
        await reregisterFace(frames);
      } else {
        await registerFace(frames);
      }
      stopCamera();
      setSuccess(true);
      loadStatus();
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not save your face. Try again in brighter light.'));
    } finally {
      setIsCapturing(false);
    }
  };

  if (loading) return <PageSkeleton />;

  const needsConsent = !status?.consent_version || status.consent_version !== status.required_consent_version;
  const canCapture =
    Boolean(status?.consent_version) && (!status?.face_registered || Boolean(status?.reregistration_approved));

  return (
    <div className="max-w-xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-4">
        <h1 className="font-display text-4xl text-ink">My face</h1>
        {status?.face_registered && <PresentStamp label="Ready" />}
      </div>

      <ErrorMessage message={error} />

      {/* Consent Screen */}
      {needsConsent && (
        <Card>
          <CardContent className="space-y-4">
            <h2 className="font-display text-2xl text-ink">
              Permission (version {status?.required_consent_version})
            </h2>
            <p className="text-sm font-semibold text-ink leading-relaxed">
              SmartAttend stores a mathematical summary of your face so your teacher can mark
              attendance from a class photo. Raw photos are never saved.
            </p>
            <p className="text-sm font-semibold text-muted leading-relaxed">
              This is optional. If you decline, your teacher will mark you by hand with no penalty.
              You can delete your face data from this page at any time.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Button onClick={() => handleConsent(true)}>I agree</Button>
              <Button variant="secondary" onClick={() => handleConsent(false)}>
                Opt out (manual only)
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Opted out notice */}
      {status?.face_opted_out && (
        <Card className="bg-surface-alt">
          <CardContent className="space-y-3">
            <h2 className="font-extrabold text-lg text-ink">Manual attendance only</h2>
            <p className="text-sm font-semibold text-muted">
              You opted out of face attendance. Your teacher will mark you by hand.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Already enrolled — require approval to re-enrol */}
      {status?.face_registered && !status.reregistration_approved && !success && (
        <Card>
          <CardContent className="space-y-4">
            <h2 className="font-display text-2xl text-ink">Your face is saved</h2>
            <p className="text-sm font-semibold text-muted">
              To prevent mix-ups, updating your face needs approval from your teacher or HOD.
            </p>
            {status.pending_reregistration_request ? (
              <p className="text-sm font-extrabold text-blue">
                Your update request is waiting for approval.
              </p>
            ) : (
              <form onSubmit={handleRequestReReg} className="space-y-3">
                <input
                  value={reRegReason}
                  onChange={(e) => setReRegReason(e.target.value)}
                  placeholder="Why do you need to update? (e.g., new glasses)"
                  maxLength={500}
                  className="w-full min-h-[44px] px-3.5 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold text-sm"
                />
                <Button type="submit" variant="secondary">
                  Request update
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      )}

      {/* Enrolment Camera */}
      {canCapture && (
        <Card>
          <CardContent className="space-y-4">
            {success ? (
              <div className="text-center py-6 space-y-4">
                <PresentStamp label="Saved" animate />
                <h2 className="font-display text-2xl text-ink">You are all set</h2>
                <p className="text-sm font-semibold text-muted">
                  Your teacher can now spot you in class photos.
                </p>
                <Button onClick={() => navigate('/student')}>Back to home</Button>
              </div>
            ) : !isCameraActive ? (
              <div className="text-center py-6 space-y-4">
                <Camera className="w-10 h-10 text-ink mx-auto" aria-hidden="true" />
                <p className="text-sm font-semibold text-muted max-w-sm mx-auto">
                  We will take 5 quick frames. Blink or turn your head slightly when prompted so we
                  know it is really you.
                </p>
                <Button onClick={startCamera}>Open camera</Button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="relative bg-[var(--ink)] rounded-[12px] overflow-hidden border-2 border-border-ink aspect-video">
                  <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
                  {isCapturing && (
                    <div className="absolute inset-0 bg-[var(--ink)]/55 flex flex-col items-center justify-center gap-2 text-[var(--white)] p-4 text-center">
                      <Loader2 className="w-8 h-8 animate-spin" />
                      <p className="font-extrabold text-base">{LIVENESS_PROMPTS[stepIndex]}</p>
                      <p className="text-xs font-semibold tabular-nums">Frame {stepIndex + 1} of 5</p>
                    </div>
                  )}
                </div>
                <p className="text-xs font-semibold text-muted">
                  Honest note: basic liveness checks stop static photos and blurry shots, not
                  advanced video replays. Teachers confirm unclear matches in class.
                </p>
                <div className="flex justify-end gap-3">
                  <Button variant="secondary" onClick={stopCamera} disabled={isCapturing}>
                    Cancel
                  </Button>
                  <Button onClick={captureFrames} isLoading={isCapturing}>
                    Capture 5 photos
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Delete my face data option */}
      {status?.face_registered && (
        <div className="pt-2 border-t-2 border-line flex items-center justify-between gap-4">
          <p className="text-xs font-semibold text-muted">
            Want to switch back to manual attendance?
          </p>
          <Button variant="danger" size="sm" onClick={() => setDeleteDialogOpen(true)}>
            Delete my face data
          </Button>
        </div>
      )}

      <ConfirmDialog
        isOpen={deleteDialogOpen}
        title="Delete face data?"
        message="We will remove your stored face vectors right away. Your teacher will mark you manually from now on."
        confirmLabel="Delete data"
        isDestructive
        onCancel={() => setDeleteDialogOpen(false)}
        onConfirm={handleDeleteFace}
      />
    </div>
  );
}
