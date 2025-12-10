# Legacy Appointment Booking System

This is the legacy system for booking appointments. It has several known issues that make it unreliable and hard to maintain.

## Known Issues

- **Functionality**: Crashes on invalid input due to lack of validation.
- **Reliability**: No idempotency; duplicate requests can create multiple appointments.
- **Performance**: Synchronous calls to external calendar API can cause timeouts.
- **Security**: No input sanitization, potential for injection attacks.
- **Maintainability**: Monolithic code, hard to extend.
- **Cost**: High failure rates due to poor error handling.

## Architecture

Simple Flask app with SQLAlchemy for DB, synchronous requests to calendar API.

## API

POST /appointments

Body: {"user_id": "string", "datetime": "ISO string", "service": "string"}

Response: {"id": int, "status": "booked"}