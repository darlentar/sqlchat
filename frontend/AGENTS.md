# Repository Guidelines

## Project Structure & Module Organization
The frontend lives entirely in `app/`, where each route module (see `app/routes` and `app/welcome`) co-locates its loader, action, and component. `app/root.tsx` defines the document shell and shared layout concerns, while `react-router.config.ts` and `vite.config.ts` hold router/runtime and bundler tweaks. Static assets belong in `public/`; generated server and client bundles land in `build/` after a production build. Keep feature-specific assets near their routes to simplify code-splitting and data dependencies.

## Build, Test, and Development Commands
- `pnpm install` – install dependencies pinned in `pnpm-lock.yaml`.
- `pnpm dev` – run `react-router dev` for HMR at `http://localhost:5173`.
- `pnpm build` – produce SSR-ready client/server bundles under `build/`.
- `pnpm start` – serve the already-built app via `react-router-serve`.
- `pnpm typecheck` – run route type generation plus `tsc` for baseline safety.

## Coding Style & Naming Conventions
Code is TypeScript-first with ES modules and 2-space indentation. Prefer `PascalCase` for components, `camelCase` for variables/functions, and filesystem-friendly `kebab-case` for route folders (e.g., `app/routes/dashboard-summary.tsx`). Favor named exports so loaders/actions tree-shake cleanly. UI styling mixes Tailwind utility classes (already configured) with minimal entries in `app/app.css`; keep design tokens centralized there. Run the formatter bundled with your editor or `biome/prettier` plugin set to two spaces to avoid churn.

## Testing Guidelines
There is no dedicated test script today, so `pnpm typecheck` and manual walkthroughs of the affected routes are the minimum bar before review. When you add automated coverage, standardize on Vitest plus React Testing Library and place specs alongside their subjects using the `.test.tsx` suffix (for example, `app/routes/welcome.test.tsx`). Once configured, run suites with `pnpm vitest --run` for CI parity or `pnpm vitest --watch` while iterating, and document any manual QA that complements those runs.

## Commit & Pull Request Guidelines
Follow the existing history’s imperative, scope-aware style (`verb: scope`, e.g., `add: onboarding form`). Keep commits focused, include migration notes when touching config files, and reference ticket IDs when available. Pull requests should outline the problem, the solution, impacted routes, and testing evidence (screenshots for UI, command outputs for backend). Request at least one reviewer familiar with the touched route tree, and avoid force-pushes after review unless you call them out.

## Environment & Configuration Tips
Use `.env` files only for non-secret defaults and load sensitive values through the deployment platform; never commit secrets. When touching router or Vite configs, describe why the change is necessary because both influence build output and Docker behavior. Rebuild (`pnpm build`) before pushing config changes to confirm SSR and static asset generation still succeed.
