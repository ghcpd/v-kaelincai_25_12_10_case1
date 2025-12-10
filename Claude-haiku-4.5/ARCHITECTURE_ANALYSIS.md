# Architecture Analysis & Greenfield Design: MNIST Classification System

**Engagement**: Senior Architecture & Delivery Engineering  
**Date**: December 10, 2025  
**Scope**: Analyze legacy `issue_project` (MNIST v1.1) and design greenfield replacement (v2)

---

## 1. Clarification & Data Collection

### 1.1 Missing Data / Assumptions

| Category | Status | Finding |
|----------|--------|---------|
| **Codebase** | ✅ Complete | `issue_project/src/mnist_classifier.py` (135 lines) |
| **Test Suite** | ✅ Complete | 7 unit/integration tests in `test_regression.py` |
| **Model Artifacts** | ✅ Complete | Mock model weights in `models/mnist_model.npy` |
| **Test Data** | ✅ Complete | 2 test images (`test_digit_7.png`, `test_digit_3.png`) |
| **Production Logs** | ⚠️ Absent | No runtime logs, metrics, or SLOs provided |
| **Traffic Patterns** | ⚠️ Absent | No QPS, latency baseline, or SLA requirements |
| **Integration Points** | ⚠️ Implied | Standalone classifier; API/REST layer assumed |
| **Deployment Target** | ✅ Clear | Windows 11, Python 3.8+, pytest-based validation |
| **Scale Requirements** | ⚠️ Implicit | Single-image prediction; batch size unknown |
| **Monitoring/Alerting** | ⚠️ Absent | No observability baseline |

### 1.2 Collection Checklist (If Available)

- [x] **Code**: `src/mnist_classifier.py`, `tests/test_regression.py`
- [x] **Test Data**: Images + generated model
- [x] **Docs**: README, KNOWN_ISSUE, PROJECT_STRUCTURE
- [ ] **Production Logs** (not provided)
- [ ] **Metrics Baseline** (not provided)
- [ ] **Traffic Trace** (not provided)
- [ ] **API Schema** (assumed REST/gRPC)
- [ ] **DB Schema** (stateless classifier; not applicable)

**Assumptions for Greenfield Design**:
1. **Exposure**: REST API with request/response logging
2. **Lifecycle**: Single prediction request → response cycle
3. **Concurrency**: Stateless; horizontal scaling assumed
4. **Data**: Request ID + timestamp + prediction + confidence + audit trail
5. **Failure Modes**: Input validation, model load errors, timeouts, resource exhaustion

---

## 2. Background Reconstruction (Current Legacy System)

### 2.1 Business Context

**Core Problem**: Handwritten digit classification using MNIST dataset.

**Inputs**:
- Grayscale 28×28 pixel image (PNG, JPG, etc.)

**Outputs**:
- Predicted digit (0–9)
- Confidence score [0, 1]

**Use Case Lifecycle**:
```
User/Client
  ↓
(POST /classify or predict(image_path))
  ↓
MNISTClassifier.predict_with_confidence()
  ↓
preprocess_image() → forward pass → softmax
  ↓
Response: {digit: int, confidence: float, probs: [10]}
```

### 2.2 Current Architecture (v1.1)

```
┌─────────────────────────────────────────────────────────────┐
│                    Application Layer                         │
│                   (Monolithic)                               │
├──────────────────────────────────────────────────────────────┤
│  MNISTClassifier (single class, 135 lines)                   │
│                                                               │
│  ├─ __init__(model_path)         # Load weights              │
│  │                                                             │
│  ├─ preprocess_image()           # ⚠️ BUG: Missing norm      │
│  │   ├─ Image.open()                                         │
│  │   ├─ Resize 28×28 (LANCZOS)                               │
│  │   ├─ np.array()                                           │
│  │   ├─ [MISSING: img = img / 255.0]  ← BUG                  │
│  │   └─ Flatten → 784-d vector                               │
│  │                                                             │
│  ├─ _relu(x)                     # Hidden layer activation   │
│  │                                                             │
│  ├─ _softmax(x)                  # Output layer activation   │
│  │                                                             │
│  ├─ predict(image_path)          # Returns argmax(probs)     │
│  │                                                             │
│  └─ predict_with_confidence()    # Returns (pred, conf, ps)  │
│                                                               │
├──────────────────────────────────────────────────────────────┤
│  Storage Layer                                                │
│  ├─ Model: models/mnist_model.npy (w1, b1, w2, b2)          │
│  └─ Data: data/test_digit_*.png                              │
└──────────────────────────────────────────────────────────────┘
```

### 2.3 Service Boundaries & Dependencies

| Layer | Component | Deps | Risk |
|-------|-----------|------|------|
| **Application** | MNISTClassifier | numpy, PIL | Single point of failure |
| **Model** | mnist_model.npy | File I/O | No versioning, no caching |
| **Data** | Test images | File system | No validation, no schema |
| **External** | None identified | — | Stateless; no remotes |

### 2.4 Data Flows

**Happy Path**:
```
1. Client calls MNISTClassifier.predict(image_path)
2. preprocess_image() loads PNG → raw pixel array [0, 255]
3. [BUG] Missing: normalize to [0, 1]
4. flatten() → 784-d input vector X
5. Forward pass:
   - z1 = X @ w1 + b1 (784 → 128)
   - a1 = relu(z1)
   - z2 = a1 @ w2 + b2 (128 → 10)
   - probs = softmax(z2) → [10]
6. Return argmax(probs) ∈ {0..9}
```

**Error Cases**:
- Image file not found → `FileNotFoundError`
- Image not 28×28 and resize fails → `PIL.Image` exception
- Model weights corrupt → `np.load()` fails
- Input dtype mismatch → `ValueError` in matrix multiply

---

## 3. Current-State Scan & Root-Cause Analysis

### 3.1 Issues by Category

| Category | Symptom | Likely Root Cause | Evidence | Severity |
|----------|---------|-------------------|----------|----------|
| **Functionality** | Wrong digit predictions | Missing pixel normalization (removed in v1.1) | `test_preprocessing_output_range` max=255 vs 1.0 | **CRITICAL** |
| **Functionality** | Low confidence scores | Input scale 255× larger than training | `test_predict_digit_7_with_confidence` (0.32 < 0.5) | **HIGH** |
| **Functionality** | Batch inconsistency | Poor numerical stability with denormalized inputs | `test_batch_prediction_consistency` flaky | **MEDIUM** |
| **Reliability** | No error handling | No try/catch on file ops, model load, shape mismatches | Code audit: `Image.open()`, `np.load()` unguarded | **MEDIUM** |
| **Reliability** | No input validation | Image size, format, dtype not validated pre-processing | Missing assertions in `preprocess_image()` | **MEDIUM** |
| **Observability** | No logging | No request IDs, predictions, errors, latency tracked | Code audit: zero log statements | **HIGH** |
| **Maintainability** | Single-file monolith | All logic in one class; hard to unit-test, mock, deploy | Single `MNISTClassifier` class | **MEDIUM** |
| **Maintainability** | No version control | Model versioning, weights checksums absent | Fixed path `models/mnist_model.npy` | **MEDIUM** |
| **Security** | Path traversal risk | No input sanitization on `image_path` parameter | `Image.open(image_path)` unchecked | **MEDIUM** |
| **Performance** | No caching | Model reloaded on every predict call | `__init__()` always called | **LOW** |
| **Performance** | No async/batch | Single-image only; no bulk prediction | Sequential predict loop required | **LOW** |

### 3.2 Critical Issue Deep Dive: Normalization Bug

**Hypothesis Chain**:

1. **Observation**: Test `test_preprocessing_output_range` fails with max=255.0 instead of ≤1.0
   
2. **Root Cause**: Line removed in v1.1
   ```python
   # v1.0 (correct)
   img = img / 255.0
   
   # v1.1 (buggy)
   # [missing above line]
   ```
   
3. **Propagation**:
   ```
   Denormalized Input [0, 255]
        ↓
   Layer 1: z1 = X @ w1 + b1
            X is 255× larger than expected
            Activations are 255× larger
   ↓
   ReLU(z1) clips values incorrectly
   ↓
   Layer 2: z2 = a1 @ w2 + b2
            Activations are saturated/wrong
   ↓
   Softmax becomes unstable
   ↓
   Predictions wrong, confidence arbitrary
   ```

4. **Evidence**:
   - **Code**: Explicit comment in `preprocess_image()` marks the missing line
   - **Test Failure**: `test_preprocessing_output_range` shows max_value=255.0
   - **Test Failure**: `test_predict_digit_7_with_confidence` predicts wrong digit
   - **Test Failure**: `test_predict_digit_3_basic` predicts wrong digit
   - **Test Failure**: `test_batch_prediction_consistency` shows inconsistent predictions

5. **Fix Validation**:
   - Add single line: `img = img / 255.0` after `np.array(img)`
   - Rerun all 7 tests → expect 7/7 pass
   - Verify preprocessing range: max ≤ 1.0, min ≥ 0.0

---

## 4. New System Design (Greenfield Replacement - v2)

### 4.1 Strategic Goals for v2

| Goal | Rationale | v1 → v2 |
|------|-----------|---------|
| **Correctness** | Fix normalization bug | Comprehensive preprocessing validation |
| **Reliability** | No uncaught exceptions | Structured error handling + retry strategy |
| **Observability** | Zero visibility → full tracing | Request ID + structured logs + metrics |
| **Idempotency** | No request deduplication | Unique request IDs + audit log |
| **Testability** | Unit tests only → integration tests | Mock API, dual-path testing, pre/post comparison |
| **Maintainability** | Monolith → modular | Separate concerns: API, classifier, logger, validator |
| **Security** | No input validation → validated inputs | Schema validation, path sanitization, rate limiting |
| **Scalability** | Single model load per instance → shared | Model cache layer + version management |

### 4.2 v2 Architecture (Greenfield)

```
┌────────────────────────────────────────────────────────────────┐
│                     API Gateway Layer (NEW)                    │
│  POST /v2/classify                                             │
│  ├─ Input validation (schema, bounds)                          │
│  ├─ Rate limiter + circuit breaker                             │
│  └─ Request context (ID, timestamp, user)                      │
└───────────────────┬────────────────────────────────────────────┘
                    │
        ┌───────────┴──────────────┐
        │                          │
        ▼                          ▼
┌──────────────────┐      ┌──────────────────┐
│   v2 Classifier  │      │   Request Log    │
│  (fixed v1 code) │      │   Handler (NEW)  │
├──────────────────┤      ├──────────────────┤
│preprocess_image()│      │Append to audit   │
│  ✅ Normalized   │      │trace:            │
│  ✅ Validated    │      │- request_id      │
│  ✅ Logged       │      │- timestamp       │
│                  │      │- status          │
│forward_pass()    │      │- prediction      │
│  ✅ Error hdl    │      │- confidence      │
│  ✅ Timeout mgmt │      │- duration        │
│                  │      │- errors (if any) │
└──────┬───────────┘      └──────────────────┘
       │
       ├──────────────────────┐
       │                      │
       ▼                      ▼
┌────────────────┐    ┌──────────────────┐
│  Model Cache   │    │  Structured      │
│  (NEW)         │    │  Logger (NEW)    │
├────────────────┤    ├──────────────────┤
│ version: str   │    │JSON logs with:   │
│ weights: dict  │    │- timestamp       │
│ checksum: str  │    │- request_id      │
│ loaded_at: ts  │    │- level (DEBUG..) │
│ ttl: seconds   │    │- component       │
│                │    │- message         │
│                │    │- context (masked)│
└────────────────┘    └──────────────────┘
       │
       ▼
┌──────────────────────┐
│  File Storage Layer  │
├──────────────────────┤
│ models/              │
│  v2/model.npy       │
│  v2/model.checksum  │
│ data/                │
│  test_*.png          │
│ logs/                │
│  predictions.jsonl   │
│  errors.jsonl        │
└──────────────────────┘
```

### 4.3 Key Interfaces & Schemas

#### 4.3.1 Request Schema

```json
{
  "request_id": "uuid-1234",
  "image_data": "base64(...)",
  "or_image_path": "/path/to/image.png",
  "model_version": "v2.0.0",
  "timeout_ms": 5000,
  "retry_count": 0,
  "metadata": {
    "user_id": "user_123",
    "session_id": "sess_456",
    "source": "web|mobile|api"
  }
}
```

**Validation**:
- `request_id`: Non-empty string, max 256 chars
- `image_data` OR `image_path`: Exactly one present
- `image_data`: Valid base64
- `image_path`: Sanitized (no `..`, absolute path preferred)
- `model_version`: Semantic version, matches available models
- `timeout_ms`: Integer, 100–60000
- `retry_count`: Integer, 0–5

#### 4.3.2 Response Schema (Success)

```json
{
  "request_id": "uuid-1234",
  "status": "success",
  "prediction": {
    "digit": 7,
    "confidence": 0.95,
    "probabilities": [0.01, 0.02, ..., 0.95],
    "model_version": "v2.0.0"
  },
  "metadata": {
    "preprocessing_range": { "min": 0.0, "max": 1.0 },
    "inference_time_ms": 12,
    "total_time_ms": 45
  },
  "timestamp": "2025-12-10T14:30:00Z"
}
```

#### 4.3.3 Response Schema (Error)

```json
{
  "request_id": "uuid-1234",
  "status": "error",
  "error": {
    "code": "PREPROCESSING_FAILED",
    "message": "Image file not found",
    "details": {
      "path": "[REDACTED]",
      "attempted_fixes": ["resize", "convert_grayscale"]
    }
  },
  "timestamp": "2025-12-10T14:30:00Z"
}
```

**Error Codes**:
- `INVALID_REQUEST`: Request validation failed
- `FILE_NOT_FOUND`: Image path doesn't exist
- `INVALID_IMAGE_FORMAT`: Image not readable
- `PREPROCESSING_FAILED`: Resize, normalization, etc.
- `MODEL_NOT_LOADED`: Model weights missing or corrupt
- `INFERENCE_TIMEOUT`: Prediction exceeded timeout
- `CIRCUIT_BREAKER_OPEN`: Too many recent failures
- `INTERNAL_ERROR`: Unexpected exception

#### 4.3.4 Structured Log Schema

```json
{
  "timestamp": "2025-12-10T14:30:00.123Z",
  "level": "INFO",
  "request_id": "uuid-1234",
  "component": "MNISTClassifierV2",
  "message": "Prediction completed",
  "event_type": "PREDICTION_SUCCESS",
  "data": {
    "image_shape": [28, 28],
    "preprocessing_range": { "min": 0.0, "max": 1.0 },
    "prediction": 7,
    "confidence": 0.95,
    "inference_time_ms": 12
  },
  "context": {
    "user_id": "[REDACTED]",
    "model_version": "v2.0.0",
    "retry_attempt": 0
  }
}
```

### 4.4 Failure Modes & Mitigation

| Failure Mode | Detection | Mitigation | Fallback |
|--------------|-----------|-----------|----------|
| **Missing Normalization** | Preprocessing range check | Validation + test coverage | N/A (design fix) |
| **File Not Found** | `FileNotFoundError` on Image.open | Retry with exponential backoff | Return 404 + log |
| **Invalid Image Format** | PIL exception on load | Try multiple formats; return 400 | N/A |
| **Model Load Failure** | np.load() exception | Retry model load; circuit breaker | Return 503 |
| **Inference Timeout** | elapsed_time > timeout_ms | Enforce timeout; return 504 | N/A |
| **Numerical Instability** | NaN/Inf in softmax output | Clamp logits; log anomaly | Return predicted digit with confidence=0.1 |
| **Memory Exhaustion** | MemoryError | Limit batch size; add quota | Return 429 (too many requests) |
| **Duplicate Requests** | request_id match in audit log | Return cached result + log dedup | N/A (idempotency) |

### 4.5 Idempotency & Retry Strategy

**Request Deduplication**:
```
1. Client sends: {request_id: "req-001", image: ...}
2. Server stores in audit log: (request_id, timestamp, response)
3. Server returns response + cache_key
4. If same request_id arrives within TTL (5 min):
   - Return cached response
   - Increment idempotency counter
   - Log: "Duplicate request detected, using cached result"
5. If TTL expires:
   - Discard cache entry (no duplicate behavior)
```

**Retry Logic (Client-side)**:
```
attempt = 0
while attempt < max_retries (3):
  try:
    response = POST /v2/classify with request_id
    if response.status in [200, 400, 404]:
      return response  # Don't retry 4xx
    elif response.status in [429, 503, 504]:
      wait backoff(attempt)
      attempt += 1
    else:
      return response
  except timeout, connection_error:
    wait backoff(attempt)
    attempt += 1
  except validation_error:
    return error (don't retry)
```

**Backoff Strategy**: Exponential with jitter
```
wait_ms = min(1000 * (2 ** attempt) + random(0, 1000), 30000)
```

### 4.6 Circuit Breaker Pattern

```
State: [CLOSED] → (consecutive failures ≥ 5) → [OPEN]
                ← (timeout 30s) →
                [HALF_OPEN] → (success) → [CLOSED]
                           → (fail) → [OPEN]

When OPEN:
  - Return 503 immediately
  - Log circuit breaker event
  - Try HALF_OPEN after timeout
```

### 4.7 Migration Strategy (v1 → v2)

#### Phase 1: Shadow Traffic (Week 1)
```
User Request
  ↓
├─→ v1 Classifier (primary) → Response A
│
└─→ v2 Classifier (shadow) → Response B
     ├─ Log comparison (A vs B)
     ├─ No client impact
     └─ Detect regressions/improvements
```

#### Phase 2: Canary (Week 2)
```
User Requests
  ├─ 90% → v1 (primary)
  └─ 10% → v2 (canary)
       ├─ Monitor error rates
       ├─ Check latency
       └─ Validate predictions
```

#### Phase 3: Blue-Green Cutover (Week 3)
```
Before: v1 [ACTIVE]  v2 [STANDBY]
  ↓
Point-in-time cutover:
  ↓
After:  v1 [STANDBY]  v2 [ACTIVE]
```

**Rollback**: If v2 error rate > 1% or latency p95 > 100ms, swap back to v1.

---

## 5. Testing & Acceptance (Integration Test Suite)

### 5.1 Test Coverage Map

| Risk / Crash Point | Test Case | Preconditions | Steps | Expected Outcome | Observability |
|-------------------|-----------|---------------|-------|------------------|---------------|
| **Preprocessing Regression** | `test_preprocessing_normalized_range` | valid image | Load image → preprocess → check range | max ≤ 1.0, min ≥ 0.0 | `preprocessing_range` log |
| **Normalization Correctness** | `test_normalization_applied` | image with known values | Send pixel array [0, 255] → preprocess → verify output | output matches [0, 1] | preprocessing result logged |
| **Idempotent Prediction** | `test_idempotency_same_request_id` | same request_id × 2 | POST /v2/classify twice (same req_id) → check responses | 2nd response = 1st (cached) | `idempotency_hit` metric |
| **Retry with Backoff** | `test_retry_on_timeout` | mock timeout (first 2 calls) | Send request → timeout → backoff → retry → success | eventual success after backoff | retry counts in log |
| **Timeout Propagation** | `test_timeout_enforced` | set timeout_ms=1000 | Mock slow model (5000ms) → POST with timeout | 504 after 1000ms | `timeout_exceeded` error |
| **Circuit Breaker** | `test_circuit_breaker_open_after_failures` | 5 consecutive failures | Trigger 5 errors (e.g., bad model) → next request | 503 immediately (no attempt) | circuit_breaker_open event |
| **Audit/Reconciliation** | `test_audit_log_completeness` | successful prediction | POST request → check audit log | request_id, timestamp, prediction, confidence logged | JSONL audit trail |
| **Idempotent Success Path** | `test_healthy_path_idempotent` | 10× same valid request | Send same request 10 times (same req_id) | all return same result, 9 from cache | 10 total calls, 9 cache hits |
| **Retry + Idempotency** | `test_retry_idempotency_interaction` | request times out, then retries | 1st attempt times out → retry with same req_id → success | one audit entry (idempotency) | audit shows single entry |
| **Compensation/Error Handling** | `test_partial_failure_recovery` | image load fails → fallback | POST with bad path → retry → good path | 1st fails (400), 2nd succeeds | dual entries in audit log |
| **Structured Logging** | `test_log_schema_valid` | any prediction | Predict → parse log JSON | all required fields present, no PII | JSON schema validation |
| **Sensitive Data Masking** | `test_sensitive_masking` | request with user_id | Log the request | user_id field = "[REDACTED]" | audit log inspection |

### 5.2 Test Fixture (One-Click Test Command)

**File**: `run_all_tests.sh` (PowerShell)

```powershell
# Run all integration tests, collect artifacts, generate report
.\run_all_tests.ps1
```

**Output**:
```
results/
  ├─ test_results_v2.json        # Pass/fail per test
  ├─ metrics_aggregated.json     # Success rate, retry counts, durations
  ├─ audit_log_v2.jsonl          # All prediction events
  ├─ comparison_report.md        # v1 vs v2 diff
  └─ timing_report.txt           # p50, p95, p99 latencies
```

### 5.3 Test Scenarios (5+ Canonical Cases)

#### Scenario 1: Happy Path (Normal Digit 7)
**Preconditions**: Valid image file `test_digit_7.png`
**Steps**:
```python
1. request_id = uuid()
2. POST /v2/classify {"image_path": "data/test_digit_7.png", "request_id": request_id}
3. Verify response.status == 200
4. Verify response.prediction.digit == 7
5. Verify response.prediction.confidence > 0.8
6. Verify preprocessing_range.max <= 1.0
7. Verify audit log contains request_id + prediction + confidence
```
**Expected Outcome**: ✅ Prediction correct, confidence high, audit logged
**Observability**:
- `request_id` in response
- `preprocessing_range` in metadata
- `inference_time_ms` reported
- Event logged at level=INFO

#### Scenario 2: Preprocessing Range Validation
**Preconditions**: Any test image
**Steps**:
```python
1. Load test_digit_7.png
2. Call preprocess_image()
3. Assert np.max(output) <= 1.0
4. Assert np.min(output) >= 0.0
5. Assert output.shape == (784,)
6. Assert output.dtype == float
```
**Expected Outcome**: ✅ Range [0, 1], shape (784,), float type
**Observability**: `preprocessing_range` in audit log

#### Scenario 3: Idempotency (Same Request ID)
**Preconditions**: Successful first call
**Steps**:
```python
1. request_id = "req-idempotent-001"
2. response_1 = POST /v2/classify with request_id
3. Store response_1
4. response_2 = POST /v2/classify with same request_id (within 5 min TTL)
5. Assert response_1.prediction == response_2.prediction
6. Assert response_1.timestamp == response_2.timestamp (or very close)
7. Check audit log: only 1 actual inference, 1 cache hit
```
**Expected Outcome**: ✅ Identical responses, cache hit recorded
**Observability**: `idempotency_hit=true`, `inference_time_ms=0` for 2nd call

#### Scenario 4: Retry with Exponential Backoff
**Preconditions**: Mock temporary failure (e.g., model not ready)
**Steps**:
```python
1. Introduce delay in model loading (simulate slow disk I/O)
2. Set timeout_ms=10000 (generous)
3. Send request (client will retry on 503)
4. Verify first attempt fails with 503
5. Client waits backoff(0) = ~1000 + jitter ms
6. Verify second attempt succeeds (200)
7. Check audit log: `retry_attempt=1` in second entry
```
**Expected Outcome**: ✅ First fails, backoff, second succeeds, metrics recorded
**Observability**: Retry count, backoff duration, final status in log

#### Scenario 5: Timeout Propagation
**Preconditions**: Inference exceeds timeout
**Steps**:
```python
1. Set timeout_ms=500 ms
2. Mock slow model inference (2000 ms)
3. POST /v2/classify with timeout_ms=500
4. Monitor elapsed time
5. Verify response.status == 504 (Gateway Timeout)
6. Verify elapsed_time >= 500 ms (hard deadline)
7. Verify error.code == "INFERENCE_TIMEOUT"
8. Check audit log: `timeout_exceeded=true`, `elapsed_ms=500+`
```
**Expected Outcome**: ✅ Timeout enforced, 504 returned, logged
**Observability**: `total_time_ms ≈ 500`, `error.code=INFERENCE_TIMEOUT`

---

## 6. Deliverable Structure

```
Claude-haiku-4.5/
├── ARCHITECTURE_ANALYSIS.md          # This document
├── README.md                         # How to run, interpret, rollout strategy
│
├── src/
│   ├── __init__.py
│   ├── mnist_classifier_v2.py        # Fixed classifier (greenfield)
│   ├── api_handler.py                # REST API layer (NEW)
│   ├── logger.py                     # Structured logging (NEW)
│   ├── model_cache.py                # Model version + caching (NEW)
│   ├── request_validator.py          # Schema validation (NEW)
│   └── circuit_breaker.py            # Failure detection (NEW)
│
├── mocks/
│   ├── api_v2_mock.py                # /v2/classify endpoints (immediate, pending, delayed)
│   └── responses_fixture.json        # Canned responses
│
├── data/
│   ├── test_data.json                # ≥5 canonical test cases
│   ├── expected_postchange.json       # Expected outputs (for comparison)
│   └── test_digit_*.png              # Test images (copied from issue_project)
│
├── tests/
│   ├── __init__.py
│   ├── test_preprocessing.py         # Unit: normalization, range, validation
│   ├── test_idempotency.py           # Integration: request deduplication
│   ├── test_retry_backoff.py         # Integration: retry strategy
│   ├── test_timeout.py               # Integration: timeout propagation
│   ├── test_circuit_breaker.py       # Integration: circuit breaker
│   ├── test_audit_log.py             # Integration: audit trail, reconciliation
│   ├── test_healthy_path.py          # Integration: happy path (10× scenarios)
│   ├── conftest.py                   # Pytest fixtures, mocks, setup
│   └── test_comparison_v1_vs_v2.py   # Integration: pre/post correctness diff
│
├── logs/
│   ├── predictions_v2.jsonl          # Audit trail (generated)
│   ├── errors_v2.jsonl               # Error events (generated)
│   └── timing_report.txt             # Latency metrics (generated)
│
├── results/
│   ├── test_results_v2.json          # Per-test pass/fail
│   ├── metrics_aggregated.json       # Success rate, retry counts, timing
│   ├── comparison_report.md          # v1 vs v2: correctness, latency, errors
│   └── timing_report.txt             # p50/p95/p99 latencies
│
├── requirements.txt                  # numpy, Pillow, pytest, requests
├── setup.sh                          # Install deps, generate test data
├── run_tests.sh                      # Run test suite, collect artifacts
├── run_all.sh                        # Run both v1 (legacy) and v2, compare
└── pytest.ini                        # Pytest config
```

---

## 7. Acceptance Criteria & Metrics

### 7.1 Functional Acceptance

| Criterion | Metric | Target | Method |
|-----------|--------|--------|--------|
| **Correctness** | % tests passing | ≥ 95% | `pytest tests/ -v` |
| **Normalization** | Range validation | max ≤ 1.0, min ≥ 0.0 | `test_preprocessing_normalized_range` |
| **Idempotency** | Cache hit rate | ≥ 95% for duplicate requests | `test_idempotency_same_request_id` |
| **Retry Success** | Eventual success rate | ≥ 99% after backoff | `test_retry_on_timeout` |
| **Timeout Enforcement** | Hard deadline met | ≤ timeout_ms + 100ms skew | `test_timeout_enforced` |
| **Circuit Breaker** | Fast-fail response | ≤ 50ms when OPEN | `test_circuit_breaker_open_after_failures` |
| **Audit Trail** | Log completeness | 100% of predictions logged | `test_audit_log_completeness` |

### 7.2 Non-Functional Acceptance

| Criterion | Metric | Target | Method |
|-----------|--------|--------|--------|
| **Latency (p50)** | ms | ≤ 20 ms | Measure from `inference_time_ms` |
| **Latency (p95)** | ms | ≤ 50 ms | Measure from `total_time_ms` |
| **Latency (p99)** | ms | ≤ 100 ms | Measure from `total_time_ms` |
| **Success Rate** | % | ≥ 99.5% | (success_count / total_count) |
| **Error Rate** | % | ≤ 0.5% | (error_count / total_count) |
| **Model Load Time** | ms | ≤ 500 ms | Measured on first request |
| **Memory Usage** | MB | ≤ 200 MB | Baseline measurement |

### 7.3 Given-When-Then Acceptance Criteria

**AC 1**: Normalization is applied correctly
```gherkin
Given a 28×28 grayscale image with pixel values [0, 255]
When the image is preprocessed by MNISTClassifierV2
Then the output range should be [0.0, 1.0]
  And the max value should be ≤ 1.0
  And the shape should be (784,)
```

**AC 2**: Predictions are idempotent
```gherkin
Given two identical requests with the same request_id
When both are sent within the TTL window (5 minutes)
Then the second request should return a cached result
  And the audit log should show 1 inference, 1 cache hit
  And both responses should have identical predictions
```

**AC 3**: Timeouts are enforced
```gherkin
Given a request with timeout_ms=500
When the inference would take 2000 ms
Then the server should return 504 (Gateway Timeout)
  And the total elapsed time should not exceed timeout_ms + 100ms
  And the error code should be "INFERENCE_TIMEOUT"
```

**AC 4**: Audit trail is complete
```gherkin
Given a successful prediction
When the prediction is completed
Then an audit log entry should be written with:
  - request_id
  - timestamp
  - prediction digit
  - confidence score
  - preprocessing_range (min, max)
  - inference_time_ms
  And the entry should be valid JSON
```

---

## 8. Summary & Rollout Strategy

### 8.1 Why Greenfield (Not In-Place Refactor)

| Aspect | In-Place Refactor | Greenfield Replacement |
|--------|------------------|----------------------|
| **Risk** | High (touching legacy code) | Low (isolated new system) |
| **Validation** | Hard (dependencies unclear) | Easy (shadow traffic, canary) |
| **Rollback** | Complex (version rollback) | Simple (route switch) |
| **Learning** | Incremental fixes | Holistic redesign |
| **Testing** | Incremental regression | Comprehensive suite |
| **Time to Value** | Longer (interleaved risk) | Shorter (parallel delivery) |

**Decision**: Greenfield allows us to fix root causes (missing normalization, no logging, no error handling) while running v1 in production and proving v2 correctness before cutover.

### 8.2 Rollout Phases

| Phase | Timeline | Activities | Success Metrics |
|-------|----------|-----------|-----------------|
| **Dev** | Week 1 | Build v2 code, unit tests, logging | 95%+ unit tests pass |
| **Shadow** | Week 2 | Deploy v2 alongside v1; log all responses | v1 and v2 agree on 100% of test cases |
| **Canary** | Week 2–3 | Route 10% → v2; monitor errors, latency | Error rate ≤ 0.5%, p95 latency ≤ 50ms |
| **Blue-Green** | Week 3 | Cut traffic to v2; v1 on standby | No regression; success rate ≥ 99.5% |
| **Monitor** | Week 4+ | Track metrics, audit logs, alerts | Sustained performance, zero critical incidents |

### 8.3 Rollback Plan

**Trigger**: If any of these occur during/after cutover:
- Error rate > 1.0% for 5 consecutive minutes
- p95 latency > 100ms for 5 consecutive minutes
- Circuit breaker OPEN for > 30s
- Audit trail shows missing entries

**Action**:
1. Detect anomaly (automated alert or manual)
2. Switch route 100% → v1 (≤ 30 seconds)
3. Disable new requests to v2
4. Investigate root cause
5. Fix, retest, restart rollout

---

## Appendix A: Known Unknowns

1. **Production SLA/SLO**: No target availability, latency, or error budget defined
2. **Scale**: Unknown QPS, batch sizes, concurrent users
3. **Model Versioning**: No mechanism to compare models, A/B test weights
4. **Database**: No persistent storage shown; all in-memory/file-based
5. **Integration Points**: No known downstream systems, webhooks, or callbacks
6. **Monitoring Stack**: No APM, logs aggregation, or alerting tool specified

**Recommendation**: Before final rollout, confirm SLOs, scale assumptions, and integrate with production monitoring (CloudWatch, DataDog, ELK, etc.).

---

## Appendix B: Detailed Error Analysis Table

| Error | Code | HTTP | Root Cause | Mitigation | Retry |
|-------|------|------|-----------|-----------|-------|
| Image file missing | `FILE_NOT_FOUND` | 404 | Path doesn't exist | Validate path, suggest alternatives | No |
| Invalid image format | `INVALID_IMAGE_FORMAT` | 400 | PIL can't decode | Try multiple formats, return error | No |
| Image too small/large | `PREPROCESSING_FAILED` | 400 | Resize failed | Clamp to max size, try different algorithm | No |
| Model weights corrupt | `MODEL_NOT_LOADED` | 503 | np.load() fails | Reload from disk, retry (backoff) | Yes |
| Inference timeout | `INFERENCE_TIMEOUT` | 504 | Exceeded timeout_ms | Return early, client retry | Yes |
| Circuit breaker open | `CIRCUIT_BREAKER_OPEN` | 503 | Too many failures | Fast-fail, try again after timeout | Yes |
| Out of memory | `OUT_OF_MEMORY` | 429 | Memory exhausted | Reject request, scale horizontally | Yes |
| Invalid request | `INVALID_REQUEST` | 400 | Schema validation fails | Return detailed error message | No |

---

**End of Architecture Analysis**
