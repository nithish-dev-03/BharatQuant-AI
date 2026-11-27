# ADR-004: SMS Notifications via MSG91 & Safety Defaults

## Status
Accepted

## Context
Indian commercial/transactional SMS delivery requires TRAI DLT registration (Principal Entity ID, Sender ID, and approved DLT Template ID). MSG91 v5 Flow API maps a `template_id` (Flow ID) and `sender` to a DLT-approved template.

## Decision
1. Implement `SMSProvider` interface with `MSG91SMSProvider` (using `httpx.AsyncClient` calling `https://control.msg91.com/api/v5/flow/`) and `MockSMSProvider`.
2. Default `SMS_ENABLED=false` and `SMS_PROVIDER=mock` in development and testing so no accidental external SMS charges or deliveries occur.
3. Enforce Redis-backed cooldowns and signal-state deduplication (`symbol + timeframe + strategy + signal`) before queuing SMS deliveries.
4. Mask recipient mobile numbers in API responses and redact `MSG91_AUTH_KEY` from all logs.

## Consequences
- Safe local development and automated testing.
- Straightforward production activation once the owner completes MSG91 DLT onboarding and sets credentials in `.env`.
