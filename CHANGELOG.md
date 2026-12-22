# Changelog

## 2.0.0 — Professional refresh

- Consolidated duplicate FastAPI implementations into one backend application.
- Added verified HMAC-signed bearer tokens and stronger PBKDF2 password hashing.
- Added legacy password-hash verification and automatic rehash on successful login.
- Added task and registration validation, safe due-date clearing, and status/completion synchronisation.
- Added authenticated CSV export and overdue/due-today dashboard metrics.
- Improved search, sorting, tags, upcoming deadlines, mobile navigation, and keyboard shortcuts.
- Rebuilt the login and dashboard interfaces and added a custom TaskFlow logo.
- Added tests, environment configuration, startup script, and professional documentation.
