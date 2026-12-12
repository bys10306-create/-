export interface ActivationCode {
  id: number;
  code_last4: string;
  kind: 'plan' | 'course';
  plan_id: number | null;
  course_id: number | null;
  face_value: number;
  duration_days: number | null;
  batch_label: string | null;
  max_uses: number;
  used_count: number;
  status: 'active' | 'disabled' | 'exhausted';
  expires_at: string | null;
  created_at: string | null;
}

export interface CodeBatch {
  batch_label: string | null;
  codes: string[];
  created: ActivationCode[];
}

export interface CodeBatchPayload {
  kind: 'plan' | 'course';
  count: number;
  plan_id?: number | null;
  course_id?: number | null;
  face_value?: number;
  duration_days?: number | null;
  batch_label?: string | null;
  expires_at?: string | null;
  max_uses?: number;
}

export interface RedeemResult {
  kind: 'plan' | 'course';
  message: string;
  subscription_id: number | null;
  course_id: number | null;
  enrollment_id: number | null;
}
