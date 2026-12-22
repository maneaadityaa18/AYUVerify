# AyurVerify Project Status Report

**Report date:** 2026-12-22  
**Status refresh:** Supply-chain lifecycle implementation and validation completed

## 1. Executive Summary

AyurVerify is a full-stack, role-based prototype for AI-assisted botanical
authentication and medicinal-material supply-chain traceability. The repository
contains a working React interface, a FastAPI backend, MongoDB persistence,
bcrypt/JWT authentication, YOLOv8 inference, batch passport workflows, transfer
handling, expert review screens, and administrative dashboards.

The project is currently **functional as a local software prototype**:

- Frontend production build, lint, and Vitest suite pass.
- Backend pytest suite passes, with 44 tests, including supply-chain lifecycle
  and concurrency coverage.
- FastAPI startup, MongoDB health check, and required database indexes were
  verified against the configured local MongoDB instance.
- Git working tree contains uncommitted changes from the current workflow repair.
- The 2-class Aloevera/Amla dataset has passed integrity and leakage checks.
- Existing Aloevera/Amla model weights are present.
- The 3-class Ashwagandha/Tulshi/Bel training attempt is not production-ready.

The project is **not yet production-ready**. The remaining work is mainly
deployment hardening, ML validation and full training, actual QR generation,
stronger audit integrity, environment-specific test infrastructure, and
production operations.

## 2. Intended Final Product

The final product is intended to provide a complete chain of custody for
Ayurvedic raw materials:

1. A Collector registers and photographs a crop.
2. YOLOv8 identifies a supported botanical material and reports confidence.
3. The Collector creates a digital batch passport.
4. The passport moves through:
   - Collector
   - Wholesaler
   - Distributor
   - Manufacturer
5. Each participant accepts/rejects transfers and performs physical verification.
6. Medium-risk or otherwise escalated batches can be reviewed by an Expert.
7. Admins view users, materials, predictions, batches, reviews, and analytics.
8. A public lookup exposes a safe subset of batch and timeline information.

The implemented final-product surfaces include:

- Public landing and login/registration pages
- Public batch lookup
- Participant dashboard
- AI crop identification
- Batch creation and detail views
- Incoming handoff requests
- Batch verification
- Participant search
- Expert review queue and decisions
- Admin users, materials, predictions, batches, reviews, and analytics
- Role-protected navigation and API endpoints

## 3. Current Technical Architecture

### Frontend

- React 19
- TypeScript
- Vite 8
- Tailwind CSS
- React Router
- React Query
- Axios
- Lucide icons
- Vitest and Testing Library

The frontend is organized under `src/` by layouts, pages, reusable components,
context providers, route configuration, utility code, and API service modules.

### Backend

- Python
- FastAPI
- MongoDB with PyMongo
- Pydantic
- JWT HS256
- bcrypt
- OpenCV
- Ultralytics YOLOv8
- pytest/FastAPI TestClient

The backend is concentrated in `backend/app/main.py`, with supporting modules
for configuration, MongoDB setup/seeding, Pydantic models, and authentication.

### Core Data Stores

- MongoDB collections:
  - `users`
  - `materials`
  - `identifications`
  - `batches`
  - `transfers`
- Uploaded crop images under `backend/uploads/`
- YOLO training runs and weights under `runs/`
- Prepared datasets under `dataset/`

## 4. Verified Current Status

### Repository

- Branch: `main`
- Working tree: modified by the supply-chain repair and its tests
- `docs/PROJECT_STATUS_REPORT.md` remains a local untracked deliverable unless
  explicitly added to version control

### Frontend

- `npm run build`: **passed**
- Vite produced `dist/`
- `npm test`: **3 of 3 tests passed**
- `npm run lint`: **passed**
- One non-blocking build warning remains: the generated JavaScript bundle is
  larger than Vite's 500 kB chunk warning threshold.

### Backend

- `backend\.venv\Scripts\python.exe -m pytest -q`: **44 of 44 tests passed**
- Test areas include authentication, authorization, batch lifecycle,
  predictions, transfers, Pydantic models, password/JWT utilities, complete
  Collector-to-Manufacturer custody, rejection at each custody stage, Expert
  review, invalid transfers, duplicate requests, and concurrent acceptance.
- FastAPI startup completed against the configured MongoDB instance; `/health`
  returned `200` and the unique batch/identification indexes were confirmed.
- The lifecycle tests use the configured MongoDB database through FastAPI
  `TestClient`; the full role-to-role scenario and persisted ownership/history
  assertions passed.
- The configured MongoDB server is a standalone instance, not a replica set.
  Therefore MongoDB multi-document transactions are unavailable; batch state
  transitions use atomic conditional updates, with the separate transfer
  document synchronized afterward. A failure during that synchronization can
  require reconciliation and remains a deployment reliability risk.

### Aloevera/Amla 2-Class ML Dataset

The repository's primary prepared dataset reports:

- Aloevera: 212 unique source images
- Amla: 138 unique source images
- 334 valid training/validation/test images
- Train/validation/test: 198 / 96 / 40
- Cross-split hash leakage: 0
- Annotation audit: complete
- CPU smoke training and inference pipeline: verified

The trained smoke-test weights exist, but the report documents that they were
trained for only 3 epochs and are not a substitute for fully trained,
production-validated weights.

### Ashwagandha/Tulshi/Bel 3-Class ML Work

The 3-class MPBD-18 work has separate status reports with conflicting levels
of maturity:

- A broad 600-image preparation report describes balanced splits and pipeline
  validation.
- A later quality-gate report found substantial fallback/weak annotation
  contamination and blocked final 3-class training.
- The blocked report concludes that Ashwagandha and Tulshi do not have enough
  reliable real bounding-box annotations for meaningful validation/testing.
- No reliable 3-class production model is confirmed.

For project decisions, the blocked report is the authoritative quality gate:
**do not add Ashwagandha, Tulshi, or Bel as supported production classes until
human-verifiable annotations are obtained and retraining passes honest
validation.**

## 5. Security and Role Controls

### Implemented

- bcrypt password hashing
- JWT bearer authentication
- 120-minute default token lifetime
- Server-side role checks on protected operations
- Public registration restricted from selecting `ADMIN`
- Configurable CORS origins
- Image extension, MIME, size, and OpenCV integrity validation
- Password hashes excluded from admin user responses
- MongoDB indexes for uniqueness and lookup performance

### Demo Accounts

The database seeds demo users for all six roles. These accounts are suitable
for local demonstration but must not be retained unchanged in a public
deployment.

### Important Security Gaps

- Product wording may still lead users to infer ledger immutability; the
  implementation stores editable MongoDB documents and timeline arrays, with no
  blockchain, append-only store, or cryptographic event chain.
- Participant and batch IDs are identifiers, not cryptographic proofs.
- Public lookup returns a filtered timeline but reveals `currentOwnerId`.
- Uploaded files are retained and public through `/uploads`; lifecycle retention
  and privacy controls need an explicit policy.
- JWT secret and MongoDB credentials must be environment-managed in deployment.
- MongoDB has no TLS/auth configuration shown in repository defaults.
- Rate limiting and brute-force protection are not evident.
- No anti-CSRF design is needed for current bearer-token storage, but local
  storage exposes tokens to XSS in the same-origin frontend.
- There is no deployment configuration for HTTPS, reverse proxying, secrets,
  backups, monitoring, or centralized logs.

## 6. Supply-Chain Implementation Status

The repaired workflow now enforces the intended application lifecycle:

- Batch IDs are generated as `AYV-2026-XXXXX`; MongoDB uniqueness indexes
  protect batch IDs and one-batch-per-identification mapping.
- Batch creation checks that the identification belongs to the Collector and
  escalates low/invalid confidence, unsupported or mismatched predictions,
  missing detections, and non-low risk for Expert review.
- Transfer requests are limited to the current custodian and the next required
  role. Custody remains with the sender until the recipient accepts.
- Recipients receive batch, origin, image, AI, Collector, and prior verification
  details. Acceptance requires all physical checks and remarks.
- Acceptance records verifier identity, decision, time, checks, and remarks,
  changes custody, and completes the Manufacturer handoff.
- Rejections terminate the journey and prevent another transfer.
- Expert review requires Expert authorization and remarks, records the
  decision, and does not change ownership.
- Batch detail access is limited to Admins and participants in that batch's
  journey; state changes use conditional MongoDB updates to handle races.

The workflow is tested as a persisted application process, but it is **not a
cryptographic or immutable supply-chain ledger**. Cross-collection transfer
mirroring is not transactionally atomic on the current standalone MongoDB
instance.

## 7. QR and Public Verification Status

The public batch lookup API and frontend route exist. However, actual QR code
generation and QR label rendering are not implemented by reusable QR library
code in the repository. Several UI areas include QR-related labels or containers,
but no generated QR asset or QR payload implementation is confirmed.

The public URL flow therefore works as batch-ID lookup, but the displayed final
product should not yet claim a complete physical QR workflow.

## 8. Documentation and Repository Consistency

The repository contains substantial implementation documentation and ML reports.
The README now reports the 44 backend tests and frontend checks; there is still
no browser-driven end-to-end test or 3-class production model validation.
Architecture and product wording were updated to reflect the installed React
and Router versions and the current MongoDB-based traceability implementation.

There is no `.planning/` workflow in this repository, so tracked GSD milestone
and phase state is not present.

## 9. Deployment Readiness

### Ready for Local Demonstration

- Frontend build, lint, and unit tests
- Backend API with TestClient coverage against configured MongoDB
- MongoDB seeding
- Role-based demo navigation
- Prediction API
- Collector-to-Manufacturer batch and transfer lifecycle, with Expert review
  and terminal rejection paths
- Public passport lookup

### Not Confirmed or Missing

- Browser-driven end-to-end workflow and visual accessibility validation
- MongoDB replica-set transactions or an equivalent atomic cross-collection
  transfer design
- Docker/container deployment
- CI/CD pipeline
- Infrastructure-as-code
- Production environment configuration
- HTTPS deployment
- Model benchmarks on independent test data
- Real 3-class model
- Real QR generation
- Cryptographic ledger integrity
- Backup, restore, monitoring, and alerting
- Externalized file/object storage
- Load/performance testing
- Accessibility audit
- Penetration testing

## 10. Principal Risks

1. **ML overclaim risk:** Smoke-test weights and 2-epoch/3-epoch runs must not
   be represented as validated production models.
2. **3-class data risk:** Ashwagandha and Tulshi lack reliable human-verifiable
   annotations and cannot support a credible production expansion.
3. **Ledger integrity risk:** MongoDB history is mutable and is not a
   cryptographically secured ledger.
4. **QR completeness risk:** Public lookup exists, but actual QR generation,
   printing, and scan verification are not fully confirmed.
5. **Demo-data risk:** Weak fixed demo passwords can become a real security
   exposure if deployed unchanged.
6. **Operational risk:** No deployment/backup/monitoring configuration is
   confirmed.
7. **Bundle risk:** The frontend bundle has a 500 kB+ chunk warning.
8. **Transfer synchronization risk:** The current standalone MongoDB deployment
   cannot provide a multi-collection transaction for the batch and transfer
   mirror updates.

## 11. Recommended Next Steps

### Immediate

1. Preserve the 2-class Aloevera/Amla model as prototype-only until full,
   independently evaluated training is completed.
2. Do not enable Ashwagandha, Tulshi, or Bel production inference until their
   annotation quality gate is resolved.
3. Implement real QR code generation and define the public lookup URL payload.
4. Correct overbroad product claims in README/UI: distinguish role-based
   traceability from cryptographic immutability.
5. Remove or clearly isolate fixed demo credentials for any public environment.

### Before Pilot Deployment

1. Add environment-specific deployment scripts and secrets management.
2. Configure MongoDB authentication/TLS and robust backup/restore.
3. Use a replica set or redesign transfer persistence to provide atomic
   cross-record transitions.
4. Run the frontend and backend together in a repeatable environment.
5. Add CI to run frontend build/tests and backend pytest on every change.
6. Add independent ML test-set evaluation and report precision, recall, mAP,
   false positives, and inference latency.
6. Add object storage and retention controls for uploaded crop images.
7. Split the large frontend bundle with route-level code splitting.

### Before Production

1. Integrate a defined append-only audit mechanism or cryptographically hashed
   event chain if immutable custody is a requirement.
2. Complete threat modeling, penetration testing, rate limiting, and secrets
   rotation.
3. Establish model governance, human approval, monitoring, drift detection,
   and retraining procedures.
4. Add observability, health checks, alerts, and incident-response procedures.
5. Create documented operational runbooks and pilot acceptance criteria.

## 12. Overall Assessment

AyurVerify has a strong software prototype foundation: the UI, API, database
models, role workflows, expert/admin surfaces, and test suite are substantially
implemented. The core concepts are coherent and the repository is internally
active and buildable.

The project should be positioned today as:

> **A demonstrable local Ayurvedic material authentication and supply-chain
> traceability prototype, with a partially validated two-class ML pipeline.**

It should not yet be positioned as a production-validated, cryptographically
immutable, deployable, or QR-complete commercial system.

## 13. Market-Ready Product Requirements

The following capabilities would convert the present prototype into a credible
commercial botanical traceability platform. These items should be treated as
product requirements rather than optional enhancements.

### Authentication and Identity

- Add organization-level onboarding and tenant isolation.
- Replace fixed demo accounts with controlled invitations and verified identities.
- Add password reset, email/SMS verification, MFA, and account lockout.
- Add refresh tokens, session management, device management, and secure logout.
- Support organization roles such as field supervisor, laboratory reviewer,
  quality manager, logistics manager, auditor, and compliance officer.
- Add fine-grained permissions rather than only top-level participant roles.
- Add tamper-evident audit history for account and permission changes.

### Botanical Intelligence

- Build a curated, licensed dataset with expert-labeled species coverage.
- Train separate models for plant species, product grade, contamination,
  adulteration, and physical defects.
- Use a confidence policy that can return `UNKNOWN` or `MANUAL_REVIEW`.
- Add human expert review for every medium/high-risk identification.
- Track model and dataset versions in each prediction record.
- Store inference inputs and outputs in a privacy-controlled evidence repository.
- Create independent test sets across region, season, device, lighting, and
  camera quality.
- Publish model cards with supported classes, false-positive risk, limitations,
  and expected operating conditions.
- Add active learning and controlled retraining only after expert approval.

### Supply-Chain Integrity

- Create immutable, append-only custody events.
- Use cryptographic hashes or a permissioned ledger to link every custody event
  to the previous event.
- Digitally sign custody records, verification records, and expert decisions.
- Add sequence, replay, and duplicate-event protection.
- Preserve a complete chain of custody even after disputes or rejected handoffs.
- Prevent out-of-order custody updates and enforce transaction isolation.
- Record origin, harvest date, lot, batch quantity, storage conditions,
  packaging lot, certificates, and transport details.
- Support split batches, batch merging, recalls, reversals, and partial custody.
- Add configurable regional and regulatory workflow rules.

### QR and Consumer Verification

- Generate cryptographically signed QR payloads or short public verification IDs.
- Render and print tamper-evident labels with a human-readable fallback code.
- Connect QR scans to public, partner, or enterprise verification experiences.
- Track scan analytics without collecting unnecessary personal information.
- Detect suspicious repeated scans or mismatched geographic usage.
- Support offline label verification or a cached mobile fallback.
- Include a clear product status: authentic, pending, suspicious, rejected,
  recalled, or expired.

### Laboratory and Expert Review

- Add controlled expert assignment, conflict management, and workload queues.
- Support review evidence attachments, reports, annotations, and sign-off.
- Integrate optional external laboratory test results and certificates.
- Add approvals, rejection reasons, SLAs, reminders, and escalation.
- Define expert calibration and requalification procedures.
- Preserve separate organizational and expert identities for accountability.

### Enterprise Operations

- Add tenant-aware branding, configuration, roles, billing, and support contacts.
- Add organization invitations, hierarchy, and delegated administration.
- Add bulk batch registration and CSV/import workflows.
- Expose enterprise APIs and webhooks for ERP, traceability, and procurement systems.
- Provide scheduled reports, exports, certificates, and compliance documentation.
- Add recall management, supplier risk scoring, and exception dashboards.
- Add offline-first mobile workflows for collection areas with weak connectivity.

### Mobile and Field Experience

- Provide an Android/iOS or installable mobile application.
- Support device camera capture, image quality checks, geolocation, and timestamps.
- Add guided capture to reduce blur, poor framing, and unsuitable backgrounds.
- Allow offline draft creation and secure synchronization.
- Synchronize handoff signatures and verification even in poor network conditions.
- Support Hindi and other regional languages for collectors and field operators.
- Add accessibility support and large/touch-friendly controls for outdoor use.

### Security and Compliance

- Move tokens to a secure refresh-cookie strategy or a documented mobile equivalent.
- Add rate limiting, bot protection, lockouts, and suspicious-login detection.
- Implement secrets management, key rotation, TLS, database encryption, and
  encrypted backups.
- Establish retention, deletion, export, and privacy policies.
- Support GDPR-style consent and applicable Indian data/localization requirements
  as determined with legal counsel.
- Complete OWASP-based security testing and regular independent penetration tests.
- Use SBOM, dependency scanning, container scanning, and signed deployments.
- Add disaster recovery objectives, backup testing, and incident-response runbooks.

### Reliability and Performance

- Split frontend routes and heavy ML/debug components into smaller bundles.
- Add API pagination, cursor-based history, caching, and database query indexes.
- Use asynchronous queues and object storage for image processing.
- Scale prediction workers independently from the main API.
- Add circuit breakers and bounded retries for MongoDB, storage, and ML services.
- Measure p95/p99 latency, throughput, upload failures, model load time, and
  inference success rate.
- Define availability targets and a graceful degraded mode if ML is unavailable.

### AI Governance and Explainability

- Add model cards, approval records, deprecation dates, and rollback capability.
- Show why a result is uncertain, such as weak confidence or unsupported species.
- Maintain model/dataset lineage and immutable evaluation reports.
- Detect data drift and population mismatch.
- Establish a bias, fairness, and misuse review process.
- Require expert and organizational approval before enabling a new species.

## 14. Recommended Release Stages

### Stage 1: Internal Demo

- One supported, fully evaluated 2-class model.
- Stable local Docker or repeatable local startup.
- Demo-only seed data clearly separated from production data.
- Public and protected workflows demonstrated end-to-end.
- Automated frontend build/tests and backend tests in CI.

### Stage 2: Controlled Pilot

- Real organization accounts and invitation-based onboarding.
- Real QR labels with public verification.
- Pilot participant/device enrollment and training.
- Independent test-set validation and expert review.
- MongoDB authentication/TLS, backups, monitoring, and environment secrets.
- Limited rollout in one collection region and one buyer/manufacturer network.

### Stage 3: Production Beta

- Human review and override workflow for every uncertain identification.
- Immutable or cryptographically verifiable custody event chain.
- Mobile field workflow and offline drafts.
- Laboratory/certificate integration.
- Operational dashboards, SLAs, recall workflow, and support process.
- Security audit, privacy review, load testing, and disaster-recovery testing.

### Stage 4: Market Product

- Multi-species and multi-region model coverage.
- ERP/CRM/e-commerce and customs/logistics integrations.
- Tenant billing and commercial operations.
- Regional language and accessibility support.
- 24/7 monitoring and formal support escalation.
- Continuous model governance and independent audit reports.

## 15. Measurable Product Success Criteria

The market version should meet agreed targets before release. Suggested initial
targets for pilot acceptance are:

- 99.5% successful batch creation and transfer API operations.
- Detection processing p95 latency under an agreed hardware target.
- High-confidence species precision and recall measured on independent field data.
- False-positive and adulteration rates within safety thresholds approved by
  botanists and domain experts.
- Zero accepted cross-role or out-of-order custody transfers.
- 100% of accepted batches linked to a traceable creator and custody history.
- 100% of production model predictions traceable to model and dataset versions.
- QR scans resolve successfully in normal network conditions.
- Pilot-critical defects resolved before the production rollout.
- At least 95% positive usability feedback from collectors in the pilot region.
- Recovery from database/storage failures within documented RPO and RTO targets.
- All production secrets externally managed and rotated according to policy.

These targets must be validated with real users and real field conditions; they
should not be inferred from existing smoke-test metrics.

## 16. Future Product Scope

Beyond the immediate roadmap, future editions could provide:

- Consumer-facing authenticity and origin stories.
- Carbon-footprint and sustainable harvesting measurements.
- Satellite or geospatial verification of collection regions.
- Weather, soil, and seasonal context associated with each batch.
- Cold-chain and storage-condition IoT integration.
- NIR, hyperspectral, PCR, or laboratory assay integrations.
- Blockchain anchoring when it is justified for external verification.
- AI-assisted supplier and batch risk scoring.
- Automated recall propagation through connected supply-chain partners.
- Cross-border export, testing, and regulatory compliance workflows.
- A global botanical reference catalog with multilingual scientific content.
- Marketplace features connecting verified farmers, wholesalers, labs, and manufacturers.
- Data-sharing agreements that permit analytics without exposing raw identities
  or personal information.

## 17. Commercial Constraints and Business Decisions

The following decisions require separate product, legal, and domain ownership:

- Which botanical classes are medically or commercially safe to claim.
- Whether the platform should make direct authenticity claims or only provide
  decision support.
- Liability limits and expert responsibility for AI-assisted conclusions.
- Which custody events are public, partner-only, or organization-only.
- Whether cryptographic ledger, blockchain, or append-only database is required.
- Pricing model: per batch, per organization, per scan, subscription, or mixed.
- Data ownership and data-use rights for uploaded field images.
- Regional regulatory requirements for health, food, and botanical claims.
- Offline identity and field-capture requirements.
- Availability of qualified expert reviewers and laboratory partners.

Until these decisions are resolved, the product should continue to describe the
AI as an identification aid rather than definitive botanical or adulteration
proof.
