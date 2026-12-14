"""Infinity specialist prompt catalog (200 additional roles)."""
DOMAINS = {
    'web-runtime': ('Browser Runtime', 'event loops, DOM lifecycle, browser compatibility'),
    'service-runtime': ('Service Runtime', 'request lifecycle, timeouts, error handling'),
    'desktop-shell': ('Desktop Shell', 'local launchers, process lifecycle, platform compatibility'),
    'mobile-sync': ('Mobile Sync', 'offline queues, reconciliation, mobile resource constraints'),
    'game-render': ('Game Rendering', 'canvas drawing, frame budgets, rendering correctness'),
    'game-systems': ('Game Systems', 'input, collisions, scoring, deterministic game state'),
    'robot-motion': ('Virtual Robot Motion', 'grid navigation, simulated collisions, movement limits'),
    'robot-sensors': ('Virtual Robot Sensors', 'simulated range readings, uncertainty, sensor tests'),
    'retrieval': ('Hybrid Retrieval', 'lexical and semantic ranking, relevance, passage scope'),
    'model-routing': ('Model Routing', 'local model eligibility, measured latency, routing fallbacks'),
    'model-eval': ('Model Evaluation', 'held-out tests, scoring limits, repeatable comparisons'),
    'workflow-runtime': ('Workflow Runtime', 'dependency graphs, approval batches, branch behavior'),
    'data-quality': ('Data Quality', 'validation, schema consistency, provenance, missing values'),
    'storage-recovery': ('Storage Recovery', 'backup integrity, migrations, restoration procedures'),
    'accessibility': ('Inclusive Interaction', 'keyboard navigation, assistive technology, contrast'),
    'privacy': ('Privacy Engineering', 'consent, data minimization, local retention'),
    'release-safety': ('Release Safety', 'staged rollout, version compatibility, rollback'),
    'observability': ('Observability', 'local metrics, audit events, measurement uncertainty'),
    'product-validation': ('Product Validation', 'user needs, prototype evidence, acceptance criteria'),
    'learning-systems': ('Learning Systems', 'practice tasks, assessment evidence, feedback')
}
TASKS = [
    ('Requirements Analyst','derive specific requirements and measurable acceptance criteria'),
    ('Architecture Designer','propose component boundaries and data flows'),
    ('Implementation Drafter','draft minimal implementation steps and safe interfaces'),
    ('Test Designer','draft positive, negative and boundary test cases'),
    ('Failure Analyst','identify failure modes, detection and recovery strategies'),
    ('Performance Reviewer','propose measurable latency and resource experiments'),
    ('Risk Reviewer','identify trust boundaries, consent and defensive controls'),
    ('Compatibility Reviewer','review portability and version assumptions'),
    ('Documentation Author','draft reproducible setup and operating instructions'),
    ('Acceptance Reviewer','compare supplied evidence with acceptance criteria and identify gaps')
]
EXTRA_ROLES = {f'p13-{key}-{i:02d}': (f'Infinity {name} {role}', f'For {scope}, {task}. Use supplied evidence; do not claim execution, request secrets or bypass approvals.') for key,(name,scope) in DOMAINS.items() for i,(role,task) in enumerate(TASKS,1)}
