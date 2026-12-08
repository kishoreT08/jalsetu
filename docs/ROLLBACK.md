# JalSetu Rollback Plan (Pre-Multi-GP Safe Recovery)

Use this procedure if any schema change, data migration, or feature on `feature/multi-gp` breaks production or staging.

---

## 1. Roll Back Database to Pre-Migration State

### A. If Using PostgreSQL / Render Postgres / Supabase (`USE_SQLITE=false`)
1. Put backend in maintenance or pause deployments so active requests stop writing during restore.
2. Restore the native dump from the M0 backup folder:
   ```powershell
   psql "$env:PRODUCTION_DATABASE_URL" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
   psql "$env:PRODUCTION_DATABASE_URL" -f "C:\path\to\backup\db_native_postgres.sql"
   ```
   *(Or if using portable `database.json`, run `scripts/restore_test.py --backup-dir <dir> --target-url <clean-db-url>` against a freshly created database and point `DATABASE_URL` to it.)*

### B. If Using MySQL (`USE_SQLITE=false`)
```powershell
mysql "$env:PRODUCTION_DATABASE_URL" < "C:\path\to\backup\db_native_mysql.sql"
```

### C. If Using SQLite (`USE_SQLITE=true`)
1. Stop the backend server cleanly.
2. Replace `jalsetu.db` with the backed-up `db_native_sqlite.db`:
   ```powershell
   Copy-Item "C:\Users\kishore\jalsetu_backups\jalsetu_m0_<timestamp>\db_native_sqlite.db" ".\jalsetu.db" -Force
   ```
3. Restore evidence files back into `backend/static/evidence/`:
   ```powershell
   Copy-Item "C:\Users\kishore\jalsetu_backups\jalsetu_m0_<timestamp>\evidence_files\*" "backend\static\evidence\" -Recurse -Force
   ```

---

## 2. Redeploy Known-Good `pre-multi-gp` Code Snapshot

### Git Checkout
```powershell
git fetch --tags
git checkout pre-multi-gp
```

### Vercel (Frontend SPA)
1. Open **Vercel Dashboard -> `jalsetu` -> Deployments**.
2. Locate the production deployment built from tag `pre-multi-gp` (or `main` commit before the merge), click the `...` menu -> **Promote to Production** (instant rollback without rebuilding), **or** deploy a hotfix branch created from `pre-multi-gp`.
3. Confirm **Settings -> Environment Variables -> Production -> `VITE_API_URL`** still points to the production Render backend URL.

### Render (Backend API)
1. Open **Render Dashboard -> `jalsetu-backend` -> Events / Deploys**.
2. Trigger **Manual Deploy -> Deploy commit `pre-multi-gp`** (or revert the `main` branch to `pre-multi-gp` via `git revert`).
3. Verify Render **Environment** still has Production `DATABASE_URL` / `USE_SQLITE` and `SECRET_KEY`.

---

## 3. Post-Rollback Verification Checklist
1. `GET <backend-url>/api/v1/health` returns `{"status": "ok"}`.
2. `GET <backend-url>/api/v1/indicators/score?gp_id=1` returns **10 indicators** and non-zero composite PAI score.
3. Open the production Vercel frontend in a private browser window:
   - Verify **Scorecard & 10 Indicators** loads cleanly.
   - Verify **Households Directory**, **Water Assets Map**, and **Remedial Tasks** load expected rows.
   - Sign in as Officer and verify `Audit Logs` and `Gram Sabha` load cleanly.
4. Run backup-integrity verification against the restored DB (`scripts/restore_test.py` dry run or row-count check against `manifest.json`).
