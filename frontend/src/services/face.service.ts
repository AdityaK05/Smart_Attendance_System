import { get, post, del } from '../lib/api-client';
import type {
  FaceRegistrationResponse,
  FaceStatusResponse,
  RecognitionTestResponse,
  ReRegistrationRequestItem,
} from '../types/api';

export function getFaceStatus(): Promise<FaceStatusResponse> {
  return get<FaceStatusResponse>('/face/student/status');
}

export function saveBiometricConsent(accepted: boolean, consentVersion: string): Promise<{ message: string; face_opted_out: boolean }> {
  return post('/face/student/consent', { accepted, consent_version: consentVersion });
}

export function deleteMyFaceData(): Promise<{ message: string }> {
  return del('/face/student/data');
}

export function requestFaceReRegistration(reason: string): Promise<ReRegistrationRequestItem> {
  return post<ReRegistrationRequestItem>('/face/student/reregister-request', { reason });
}

export function getReRegistrationRequests(): Promise<ReRegistrationRequestItem[]> {
  return get<ReRegistrationRequestItem[]>('/face/reregister-requests');
}

export function approveReRegistration(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/face/reregister-requests/${id}/approve`, {});
}

export function rejectReRegistration(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/face/reregister-requests/${id}/reject`, {});
}

export function registerFace(frames: Blob[]): Promise<FaceRegistrationResponse> {
  const formData = new FormData();
  frames.forEach((frame, index) => {
    formData.append('frames', frame, `frame_${index}.jpg`);
  });
  return post<FaceRegistrationResponse>('/face/student/register', formData);
}

export function reregisterFace(frames: Blob[]): Promise<FaceRegistrationResponse> {
  const formData = new FormData();
  frames.forEach((frame, index) => {
    formData.append('frames', frame, `frame_${index}.jpg`);
  });
  return post<FaceRegistrationResponse>('/face/student/reregister', formData);
}

export function testRecognition(image: Blob): Promise<RecognitionTestResponse> {
  const formData = new FormData();
  formData.append('image', image, 'test.jpg');
  return post<RecognitionTestResponse>('/face/test-recognition', formData);
}
