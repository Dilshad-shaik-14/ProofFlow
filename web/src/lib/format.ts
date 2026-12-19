/** Human-friendly formatting helpers adhering to ProofFlow wording rules. */

export const CATEGORY_LABELS: Record<string, string> = {
  pothole: "Pothole",
  drain_blockage: "Drain blockage",
  streetlight: "Streetlight",
};

export const STATUS_LABELS: Record<string, string> = {
  reported: "Reported",
  triaged: "Triaged",
  assigned: "Assigned",
  in_progress: "In progress",
  repair_claimed: "Repair claimed",
  verification: "Verification",
  verified: "Verified",
  monitoring: "Monitoring (warranty)",
  needs_review: "Needs review",
  closed: "Closed",
};

export const VERDICT_LABELS: Record<string, string> = {
  verified: "Verified",
  needs_review: "Needs review",
  suspicious: "Suspicious",
};

export const EVENT_LABELS: Record<string, string> = {
  issue_reported: "Issue reported",
  linked_citizen_report_added: "Linked citizen report added",
  warranty_recurrence_reopened: "Recurrence reopened inside warranty window",
  issue_triaged: "Issue triaged",
  issue_assigned: "Assigned to field officer",
  work_started: "Field work started",
  repair_claim_submitted: "Repair claim submitted",
  verification_started: "Trust Engine check started",
  claim_verified: "Consistent with provenance checks",
  claim_flagged_for_review: "Flagged for human review",
  trust_recheck_recorded: "Trust re-evaluation recorded",
  citizen_confirmed_repair: "Citizen confirmed repair",
  citizen_disputed_repair: "Citizen disputed repair",
  community_confirmation_added: "Nearby resident confirmation (supporting)",
  warranty_monitoring_started: "Warranty monitoring window started",
  warranty_window_completed: "Warranty window completed (no repeat)",
  admin_review_accepted: "Admin accepted claim",
  admin_review_rejected_reinspect: "Admin sent back for reinspection",
  officer_appeal_submitted: "Officer appealed flagged verdict",
  escalation_fired: "SLA escalation alert",
  policy_updated: "Policy threshold updated",
};

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatINR(amount: number | null | undefined): string {
  const n = Number(amount || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(n);
}

export function daysRemaining(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const diff = new Date(iso).getTime() - Date.now();
  return Math.max(0, Math.ceil(diff / (1000 * 60 * 60 * 24)));
}
