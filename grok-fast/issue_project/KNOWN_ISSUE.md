# Known Issues in Legacy System

## 1. Lack of Input Validation
- Symptom: Server crashes with KeyError or TypeError on malformed requests.
- Root Cause: No validation on incoming JSON fields.
- Evidence: Logs show uncaught exceptions like "KeyError: 'user_id'".

## 2. No Idempotency
- Symptom: Duplicate appointments created on retry requests.
- Root Cause: No idempotency key checking.
- Evidence: DB has multiple entries for same logical request.

## 3. Synchronous External Calls
- Symptom: Requests timeout, blocking the server.
- Root Cause: Blocking HTTP calls to calendar API.
- Evidence: Timeout errors in logs.

## 4. Poor Error Handling
- Symptom: Exceptions propagate to client as 500 errors.
- Root Cause: No try-except blocks.
- Evidence: Stack traces in logs.

## 5. No Transactions
- Symptom: Partial updates on failures.
- Root Cause: No DB transactions.
- Evidence: Appointments saved but calendar not updated.