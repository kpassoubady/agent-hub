# Multi-Agent Orchestrator: Project Overview

## Executive Summary

The **Multi-Agent Orchestrator** is a Claude Code native framework that automates the complete development and validation cycle through coordinated AI agents. Instead of manually handoff steps between planning, coding, testing, and verification—a single command (`/validate-change`) orchestrates an entire workflow: a plan is created and reviewed, developer agents implement changes (optionally in parallel), a browser-based tester validates the changes with real Playwright assertions, and the loop automatically retries on failure up to 3 times.

**Current State:** Built for any web/frontend project stack; tested with HTML, React, Docker-based backends, and more.

---

## What This Project Does

### Core Problem Solved

Modern development requires coordination between multiple steps:
- **Planning** – understanding the requirement and deriving a solution
- **Implementation** – writing code across multiple files
- **Testing** – validating changes work correctly
- **Iteration** – debugging failures and retrying

Traditional workflows require manual context switching and communication between these phases. The Orchestrator automates all of this through a five-step pipeline.

### The Five-Step Pipeline

```
1. User describes change in English
                ↓
2. Orchestrator analyzes project, builds plan, asks for confirmation
                ↓
3. Developer agents implement changes (parallel if multiple file groups)
                ↓
4. Tester opens real browser, runs Playwright assertions
                ↓
5. Loop: On FAIL → send QA details back to Developer (max 3 attempts)
   Loop: On PASS → pause for visual human confirmation
```

### How It Works in Practice

**Input:** A plain English description of a change
```
/validate-change
  target_project: /Users/you/my-app
  task: move the submit button to the right side of the header
```

**Output:**
1. Orchestrator scans the project, identifies relevant files, derives a plan
2. User reviews and approves the plan (or edits it)
3. Developer implements the changes
4. Tester validates with real browser assertions
5. If test passes → done. If fails → developer retries with exact error details
6. Final report with status, changed files, and evidence

### Key Features

| Feature | What It Enables | Benefit |
|---------|-----------------|---------|
| **Parallel Development** | Multiple Developer agents run simultaneously for independent file groups | Faster implementation for complex changes |
| **Intelligent Retry Loop** | QA failures feed directly back to Developer with exact details (selector, metrics, error) | No manual debugging; developer fixes precisely what broke |
| **Real Browser Testing** | Playwright runs in actual Chromium against the live app | Catches CSS, layout, and interaction bugs impossible to detect in unit tests |
| **Visual Confirmation** | Browser stays open after PASS for human eye-check before closing | Prevents false positives and catches edge cases |
| **Project Auto-Detection** | Framework detects dev server, entry points, and QA needs from project structure | Works with HTML, React, Vue, Docker, etc. without config |
| **No Custom Code** | All behavior defined in Markdown role files in `.claude/` | Extend framework by editing text, not writing code |

---

## Current Architecture

### File Structure

```
multi-agent-orchestrator/
├── README.md                                  # User-facing setup guide
├── CLAUDE.md                                  # Project guardrails
├── package.json                               # Playwright dependency
├── docs/
│   ├── workflow.md                            # Visual flowchart of the pipeline
│   └── PROJECT_OVERVIEW.md                    # This file
├── scripts/
│   └── playwright-validate.js                 # Browser validation engine (fixed, reusable)
└── .claude/
    ├── commands/
    │   └── validate-change.md                 # Main orchestration loop (entry point)
    ├── skills/
    │   └── validate-change/
    │       ├── SKILL.md                       # Skill metadata and input schema
    │       ├── orchestrator.md                # Orchestrator role: plan derivation
    │       ├── developer.md                   # Developer role: file edits & implementation
    │       └── tester.md                      # Tester role: Playwright execution
    ├── learning/
    │   ├── locator-memory.md                  # Cached CSS selectors per project (learns over time)
    │   └── project-patterns.md                # Common implementation patterns per project
    └── rules/
        ├── coding-standards.md                # Enforce idiomatic code
        └── testing-standards.md               # Define pixel-level QA checks
```

### Agent Roles

#### 1. **Orchestrator**
- **When it runs:** Once, before any code changes
- **What it does:**
  - Scans the target project (structure, entry points, existing code patterns)
  - Identifies files that need to change
  - Derives how to restart the app (Vite, docker-compose, other)
  - Generates Playwright QA assertions from the task description
  - Returns a full plan in JSON format
- **Output:** Structured plan for user review; never executes code
- **Constraints:** PLAN mode only (never EXECUTE)

#### 2. **Developer**
- **When it runs:** After plan approval; retries on QA failure
- **What it does:**
  - Reads the code in identified files
  - Implements the change according to the plan
  - On retries: receives exact QA failure details (selector, error, bounding box) and fixes only that issue
  - Returns changed files and summary
- **Parallelization:** Attempt 1 spawns multiple agents (one per file group) if changes span independent areas; retries use a single agent
- **Output:** Changed files + brief implementation summary

#### 3. **Tester**
- **When it runs:** After Developer implementation; continuously in the feedback loop
- **What it does:**
  - Writes QA steps to a file (derived from Orchestrator or user input)
  - Starts the dev server (if not running)
  - Runs the fixed Playwright script (`playwright-validate.js`)
  - Polls for a VERDICT file
  - Returns full assertion output (pass/fail, measurements, errors)
- **Output:** QA results fed back to Developer on FAIL, or confirmation loop on PASS
- **Key insight:** Always uses the same fixed script; no custom Playwright code per test

### Control Flow

```
User input (/validate-change with task, target_project, etc.)
      │
      ▼
  Orchestrator Agent
      │ generates plan.json
      ▼
  User reviews plan (confirm/edit)
      │
      ▼
  Developer Agent(s) – parallel if multiple file groups
      │ implements changes
      ▼
  Main session: restart app
      │
      ▼
  Tester Agent
      │ runs Playwright assertions
      ▼
  Verdict: PASS or FAIL + details
      │
      ├─→ PASS: Stay on visual confirmation; user confirms via `/tmp/qa-confirmed`
      │         → Final Report
      │
      └─→ FAIL (attempt < 3): Feed exact error to Developer
          │ developer retries
          ▼ [restart app]
          [loop back to Tester]
          │
          └─→ FAIL × 3 attempts: Final Report with retry history
```

### Current Supported QA Checks

Tester can assert without writing custom Playwright code:

| Check Type | Validates | Example |
|------------|-----------|---------|
| `is-visible` | Element exists and has bounding box | `{ selector: "#submit", check: "is-visible" }` |
| `is-right` | Element center in right 40% of viewport | `{ selector: "#menu", check: "is-right" }` |
| `is-left` | Element center in left 40% of viewport | `{ selector: ".sidebar", check: "is-left" }` |
| `is-top` | Element center in top 40% of viewport | `{ selector: ".header", check: "is-top" }` |
| `is-bottom` | Element center in bottom 40% of viewport | `{ selector: ".footer", check: "is-bottom" }` |
| `is-centered-x` | Element center within middle 20% horizontally | `{ selector: ".modal", check: "is-centered-x" }` |
| `css` | Computed CSS property matches | `{ selector: "#btn", check: "css", property: "background-color", value: "rgb(0,0,255)" }` |
| `has-text` | Element text contains string | `{ selector: ".message", check: "has-text", value: "Success" }` |

---

## Generalizing to Any Project (Non-ServiceNow)

The framework is **already generic**, but here are the features that must be implemented for any new platform or project type:

### Core Features Required for ANY Project

#### 1. **Project Discovery & Initialization**
- **Feature:** Auto-detect project type and technology stack
- **Implementation:**
  - Scan `package.json`, `Dockerfile`, `compose.yaml`, `requirements.txt`, etc.
  - Identify entry points (main file, index.html, server port)
  - Determine start command (Vite, Next.js, Flask, Django, Rails, etc.)
  - Detect test framework (Jest, Playwright, Pytest, RSpec, etc.)
- **Current Status:** Partially implemented; works with Vite and Docker
- **Needed Extensions:** Support for more frameworks (Next.js, Rails, Django, Go, Rust, etc.)

#### 2. **Code Analysis & File Mapping**
- **Feature:** Understand project structure and identify relevant files
- **Implementation:**
  - Parse code to identify components, routes, handlers, models
  - Extract CSS/styling approach (CSS Modules, Tailwind, styled-components, etc.)
  - Identify state management (Redux, Zustand, Pinia, Context, etc.)
  - Map dependencies and imports
- **Current Status:** Works for general web projects
- **Needed Extensions:** Language-specific parsers (Python, Go, Java, C#, etc.)

#### 3. **Intelligent Plan Generation**
- **Feature:** Derive implementation plan without user QA specs
- **Implementation:**
  - From task description, identify which files/components need changes
  - Suggest CSS selectors for QA assertions
  - Propose test steps based on typical user workflows
  - Generate expected outcomes
- **Current Status:** Implemented for web/UI changes
- **Needed Extensions:** API endpoint testing, database queries, backend logic validation

#### 4. **Multi-Language Code Implementation**
- **Feature:** Developer agents implement changes in any language
- **Implementation:**
  - Language-specific coding standards and patterns
  - Framework-aware code generation (e.g., React hooks vs. class components)
  - Proper error handling and logging for each language
- **Current Status:** JavaScript/TypeScript focused
- **Needed Extensions:** Python, Java, Go, C#, Ruby, PHP, etc.

#### 5. **Application Startup & Server Management**
- **Feature:** Automatically start and restart the app for testing
- **Implementation:**
  - Support all common dev servers and frameworks
  - Detect port, handle startup delays
  - Manage Docker containers, kill hanging processes
  - Support hot-reload frameworks (HMR for faster iteration)
- **Current Status:** Vite and Docker-compose supported
- **Needed Extensions:** Next.js, Nuxt, Rails, Django, Flask, Spring Boot, etc.

#### 6. **Testing & Validation Framework**
- **Feature:** Run QA assertions in a real environment
- **Implementation:** 
  - Web/UI: Playwright (current), Selenium, Cypress alternatives
  - API: REST assertions, GraphQL validation, gRPC checks
  - CLI: Command output capture and regex matching
  - Database: Query validation, migration checks
  - E2E: Full stack testing combining UI + API + DB
- **Current Status:** Playwright for browser-based UI testing
- **Needed Extensions:** API, CLI, database, and E2E testing frameworks

#### 7. **Feedback & Debugging**
- **Feature:** When tests fail, provide detailed, actionable error messages
- **Implementation:**
  - Exact error message and stack trace
  - Visual evidence (screenshot, diff)
  - Metrics (bounding boxes, timing, response codes)
  - Suggestion for fix
- **Current Status:** Implemented for UI assertions
- **Needed Extensions:** API error details, database constraint violations, performance metrics

#### 8. **Parallel Execution & Optimization**
- **Feature:** Speed up changes that span independent areas
- **Implementation:**
  - Identify independent file groups that don't conflict
  - Spawn multiple agents in parallel (one per group)
  - Merge results safely
  - Fallback to serial on complex dependencies
- **Current Status:** Implemented
- **Needed Extensions:** Smarter dependency analysis for complex projects

#### 9. **Extensibility & Customization**
- **Feature:** Allow projects to customize behavior without modifying framework
- **Implementation:**
  - Project-level rules (coding standards, naming conventions)
  - Custom QA check types
  - Custom startup/shutdown hooks
  - Per-project patterns and learnings
- **Current Status:** Implemented via `.claude/rules/` and `.claude/learning/`
- **Needed Extensions:** Plugin system for third-party integrations

#### 10. **Retry Logic & Context Persistence**
- **Feature:** Smart retries with escalating context
- **Implementation:**
  - Attempt 1: Full plan, fresh perspective
  - Attempt 2: Exact failure details only
  - Attempt 3: Add full error traces and prior attempts
  - Max 3 attempts; fail gracefully with report
- **Current Status:** Implemented
- **Needed Extensions:** Smarter failure analysis (root cause detection, suggestion database)

---

## Feature Checklist for Genericization

### Phase 1: Core Multi-Language Support
- [ ] Python project detection and startup
- [ ] Go project detection and startup
- [ ] Java/Spring Boot project detection and startup
- [ ] Language-agnostic code parser
- [ ] Framework-specific code generation templates

### Phase 2: Expanded Testing
- [ ] REST API assertion builder
- [ ] GraphQL query validator
- [ ] CLI command assertion runner
- [ ] Database query validator
- [ ] Performance metric assertions

### Phase 3: Advanced Features
- [ ] Multi-environment support (dev, staging, prod)
- [ ] Database migration validator
- [ ] Infrastructure-as-Code diff validator
- [ ] Config file change validator
- [ ] Documentation consistency checker

### Phase 4: Intelligence & Learning
- [ ] Project pattern library (grows over time)
- [ ] Cross-project pattern sharing
- [ ] Failure pattern recognition
- [ ] Auto-suggestion for common fixes
- [ ] Cost optimization tracking

### Phase 5: Integration & Ecosystem
- [ ] GitHub/GitLab integration for PR creation
- [ ] Slack notifications
- [ ] CI/CD pipeline hooks
- [ ] Monitoring/observability platform integration
- [ ] Code review automation

---

## Key Design Principles

### 1. **Separation of Concerns**
- **Orchestrator** ← analysis & planning only
- **Developer** ← code implementation only
- **Tester** ← validation only
- Main session ← orchestration & user interaction

### 2. **Async, Non-Blocking Loop**
- Agents run independently; main session polls for results
- No blocking I/O; browser can stay open while agents work
- User can interrupt and refine at any point

### 3. **Evidence-Based Feedback**
- Never just say "PASS" or "FAIL"
- Include measurements, screenshots, error traces
- Developer uses failure details to fix, not guesses

### 4. **Plain English Throughout**
- Users describe tasks in English
- Orchestrator returns plans in readable format
- QA steps are natural language (or JSON) but never custom code
- No Playwright writing required from users

### 5. **Minimal Framework, Maximal Reusability**
- Core loop in `.claude/commands/validate-change.md`
- Roles in `.claude/skills/validate-change/`
- Fixed scripts (e.g., `playwright-validate.js`) that never change
- Learning/memory in `.claude/learning/` grows per project

### 6. **Graceful Degradation**
- Missing info? Derive it or ask user
- Auto-detection fails? Fall back to manual input
- Unsupported project type? Provide helpful error, don't break
- Max retries reached? Report what was tried and why

---

## Comparison with Other Approaches

| Aspect | Multi-Agent Orchestrator | Traditional CI/CD | Manual Development |
|--------|-------------------------|------------------|-------------------|
| **Planning** | Automated, visible | Implicit in config | Ad-hoc in head |
| **Implementation** | AI agents (parallel) | Human writes code | Human writes code |
| **Testing** | Automated (real browser) | Unit/integration tests | Manual QA or none |
| **Feedback** | Immediate, detailed | Delayed test results | Slow feedback loop |
| **Iteration** | Automatic retry loop | Human reruns | Manual retry |
| **Evidence** | Screenshots, metrics | Test output | None |
| **Cost** | Low (Claude API) | Low (server) | High (human hours) |
| **Speed** | Minutes (with retries) | Minutes (CI) | Hours/days |
| **Confidence** | High (visual + assertions) | Medium (test coverage) | Variable (skill-dependent) |

---

## Success Metrics

A good implementation of this framework should achieve:

| Metric | Target | Why |
|--------|--------|-----|
| **Turnaround time** | < 5 min per change | From description to validated | deployed |
| **Success rate** | > 90% first attempt | If < 90%, plan derivation needs improvement |
| **False positive rate** | < 5% | Test assertions should be reliable |
| **Parallel speedup** | 1.5–2x for multi-file changes | Parallelization overhead vs. benefit |
| **Developer cognitive load** | Minimal | Dev should only debug, not manage workflow |

---

## Future Roadmap

### Short Term (1–3 months)
- [ ] Support for Next.js, Nuxt, Rails
- [ ] REST API testing (GET, POST, PUT, DELETE assertions)
- [ ] Database migration validation
- [ ] Cross-browser testing (Firefox, Safari)

### Medium Term (3–6 months)
- [ ] Python/Go/Java full support
- [ ] Multi-environment validation (dev → staging → prod)
- [ ] Performance regression detection
- [ ] Automated PR creation & GitHub integration

### Long Term (6+ months)
- [ ] Project pattern library & AI-learned optimizations
- [ ] Infrastructure validation (Terraform, CloudFormation)
- [ ] Cost optimization suggestions
- [ ] Industry-specific templates (SaaS, mobile, etc.)

---

## Conclusion

The Multi-Agent Orchestrator is a **reusable framework** for automating the full development cycle. It's currently focused on web/frontend projects but is fundamentally generic. To extend it to any project type, implement the 10 core features above in priority order.

**The key insight:** By automating planning, implementation, testing, and iteration all at once, with real feedback between steps, you compress development cycles from hours to minutes while increasing confidence.

