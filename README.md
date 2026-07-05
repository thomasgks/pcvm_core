# PCVM Core

**Printechs Customer Value Management Core** — foundation framework for a modular Customer Value Management platform on ERPNext.

## Phase 0 Scope

- App and module structure
- PCVM Settings and PCVM Profile
- Module activation framework
- Role and permission foundation
- Audit log, notification, API gateway, and scheduler foundations
- Common utilities and dashboard workspace

## Installation

```bash
bench get-app pcvm_core
bench --site <site> install-app pcvm_core
bench migrate
```

## API Endpoints

| Method | Path |
|--------|------|
| GET/POST | `/api/method/pcvm_core.pcvm_core.api.health.ping` |
| POST | `/api/method/pcvm_core.pcvm_core.api.customer.get_pcvm_profile` |
| POST | `/api/method/pcvm_core.pcvm_core.api.customer.create_pcvm_profile` |
| POST | `/api/method/pcvm_core.pcvm_core.api.gateway.check_module_enabled` |

## License

MIT
# pcvm_core
