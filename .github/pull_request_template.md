## Linked Issue & Scope

- **Issue:** Refs #<!-- issue number --> <!-- or Closes #... -->
- **Charter Success Criterion / MVP ID:** <!-- e.g. SC-2, MVP-1 -->
- **Baseline commit SHA:** <!-- e.g. 993303b -->

## Summary of Changes

- <!-- Describe what changed and why -->

## Automated QA

Record commands run, totals, failures, and any retests:

- [ ] Backend tests (`cd backend && python -m unittest discover -s tests -v`): <!-- e.g. 68/68 PASS -->
- [ ] Offline diagnostics (`python docs/evidence/check_backend_current.py`): <!-- e.g. 16/16 PASS -->
- [ ] Neon Function tests (`npm test`): <!-- e.g. 7/7 PASS, or N/A -->
- [ ] Flutter tests / analyze / release Web build (if `mobile/` touched): <!-- e.g. 17/17 PASS, or N/A -->
- [ ] Documentation relative-link check (if `README.md` or `docs/` touched): <!-- e.g. 0 broken links -->

## Manual & Peer QA

- [ ] Positive scenario and negative/failure path verified (or N/A for docs-only changes)
- [ ] Documentation matches actual repository tree and links resolve cleanly
- [ ] Confirmed no secrets, API keys, database URLs, `.env`, or `.env.local` files are committed

## Migration & Rollback

- **Database migrations:** <!-- e.g. None, or list backend/migrations/*.sql -->
- **Rollback plan:** <!-- e.g. git revert <merge-sha> (or restore pre-migration snapshot) -->

## Independent Peer Review Gate

- [ ] Assigned peer reviewer (`@Swoksaar0` for backend/data; `@Bekbauly` for mobile/cloud/workspace)
- [ ] Changes arrive via PR branch only (zero direct pushes to `main`)
- [ ] Formal GitHub `Approve` obtained from the peer reviewer before merge
