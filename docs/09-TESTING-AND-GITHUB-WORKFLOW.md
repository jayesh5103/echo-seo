# 09 — Testing Discipline & GitHub Maintenance (`jayesh5103`)

## 1. Test-After-Every-Module Rule (Mandatory)
No module or public function is considered "done" until:
1. **Unit tests** cover normal behavior, edge cases, boundary inputs, and error/SSRF/null paths.
2. **Integration tests** verify API contract, DB persistence, and mocked external HTTP/Google API boundaries.
3. **Static checks** pass with zero errors (`ruff check`, `mypy`, `eslint`, `tsc --noEmit`).
4. **Accessibility & UI tests** (`vitest` + `axe-core` + `playwright`) pass for any frontend component or route added.

### Verification Command Matrix
| Scope | Command | Required Gate |
|---|---|---|
| Backend Unit & Integration | `cd backend && pytest --cov=app --cov-report=term-missing` | 100% pass, `>= 90%` coverage on `services/engines` & `core/` |
| Backend Lint & Types | `cd backend && ruff check . && mypy app` | 0 errors, 0 warnings |
| Frontend Unit & A11y | `cd frontend && npm run test` | 100% pass including `axe-core` checks |
| Frontend Types & Build | `cd frontend && npm run typecheck && npm run lint && npm run build` | Clean production build |
| Full E2E | `cd frontend && npx playwright test` | Core flows pass at `1440x900` and `375x812` |

---

## 2. Deterministic Testing Strategy (Zero Flakiness)
- **HTML & DOM Engines**: Test against saved HTML fixtures (`backend/tests/fixtures/`) covering valid, malformed, CSR-only, broken-canonical, deprecated-schema, contrast-failing, and missing-ARIA pages.
- **SSRF Guard (`url_safety.py`)**: Explicitly test IPv4 loopback, IPv6 `::1`, IPv4-mapped IPv6 (`::ffff:127.0.0.1`), RFC1918, `169.254.169.254`, DNS-rebinding mock, and redirect-to-private-IP rejection.
- **Google Connectors (`gsc_client`, `ga4_client`, `psi_client`)**: Mock HTTP responses via `respx` including pagination, `429` rate limits, `invalid_grant` token refresh failures, and secret-redaction assertions.
- **WCAG 2.2 Engine**: Unit-test relative luminance math (`#000` on `#FFF` = `21.0`, `#777` on `#FFF` = `4.48` fail AA normal / pass large), alpha blending, touch target bounding box thresholds (`23x24` fail vs `24x24` pass), and alt-text classification.

---

## 3. GitHub Maintenance Workflow (`jayesh5103`)
- **Repository**: `https://github.com/jayesh5103/echo-seo` (created via `gh` when user authorizes remote creation/push).
- **Branching**:
  - `main`: Always green, protected by CI checks.
  - Feature branches per milestone/module: e.g., `feat/core-url-safety`, `feat/wcag-engine`, `feat/gsc-ga4-connector`, `feat/ui-command-center`.
- **Commit Convention (Conventional Commits)**:
  - `docs(plan): ...`, `feat(engine): ...`, `test(wcag): ...`, `fix(crawler): ...`, `chore(ci): ...`
- **CI Pipeline (`.github/workflows/ci.yml`)**:
  - Runs automatically on every push & PR to `main`.
  - Jobs: `backend-quality-and-tests`, `frontend-quality-and-tests`, `security-secret-scan`.
- **Agent Commit Rule**: Before concluding any coding milestone, verify tests pass, update `.agent/memory/STATE.json` + `.agent/memory/PROGRESS.md` + `progress.txt`, commit cleanly, and only push to `jayesh5103` when tests are green and user has approved pushing (or per workflow rules).
