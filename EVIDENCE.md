# Evidence checklist

Status: design phase. No runtime behavior has been implemented or verified.

- [ ] 40+ licensed images across 4+ categories; manifest records source and license
- [ ] Vision output validates against schema; invalid output is rejected
- [ ] Low confidence is flagged for review
- [ ] Batch tagging/embedding job retries and reports progress
- [ ] Per-call vision and embedding cost/usage records exist
- [ ] Stored semantic vectors rank equivalent wording (fox / Vulpes vulpes)
- [ ] Fox article ranks fox first; dog/wolf rank lower
- [ ] Forced wolf candidate for fox post is refused with subject mismatch explanation
- [ ] No-good-image query returns no confident match and reasons
- [ ] Human review approve/reject API is persisted and idempotent
- [ ] 10+ labeled queries produce top-1 precision; README number matches output
- [ ] Migrations, tenant/security boundaries, exact setup instructions verified
